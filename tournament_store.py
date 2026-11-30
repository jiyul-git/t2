"""Durable play-chip wallet and scheduled tournaments (one local HERO account).

Wallet, entry receipts and the authoritative engine snapshot share a SQLite
transaction. Runtime code/assets are replaceable; T2_DATA_DIR is user data.
"""
import contextlib
import hashlib
import json
import os
import sqlite3
import threading
import time
from decimal import Decimal, ROUND_FLOOR

import formats as FM
import personal_data as PD
from table import BLINDS

PLAYER = 'hero'


def FIELD_BACKEND():
    """Human tables stay real; calibrated unobserved tables use hybrid by default."""
    v = os.environ.get('T2_FIELD_BACKEND', 'hybrid').strip().lower()
    return v if v in ('real', 'hybrid') else 'hybrid'
LEGACY_SCHEDULE = [
    dict(fmt='standard', minute=0, buyin=1000, bot_entries=99,
         late_minutes=60, max_reentries=2),
    dict(fmt='turbo', minute=20, buyin=500, bot_entries=44,
         late_minutes=30, max_reentries=2),
    dict(fmt='deep', minute=40, buyin=5000, bot_entries=179,
         late_minutes=90, max_reentries=2),
]
# One event every hour on the hour (2026-10-07, 사용자 요청). 테스트 기간에는 딥스택을 빼고
# standard/turbo 를 번갈아 연다: UTC 짝수 시 standard, 홀수 시 turbo → KST(UTC+9) 기준
# standard 는 홀수 시(…15/17/19…), turbo 는 짝수 시. 17:00 KST = 08 UTC → standard.
# 딥을 되살리려면 TEST_SKIP_DEEP=False (그때는 3시간 순환, offset standard 2/turbo 0/deep 1).
TEST_SKIP_DEEP = True
if TEST_SKIP_DEEP:
    DEFAULT_SCHEDULE = [dict(spec, minute=0, interval_hours=2, hour_offset=offset)
                        for spec, offset in zip(LEGACY_SCHEDULE[:2], (0, 1))]
else:
    DEFAULT_SCHEDULE = [dict(spec, minute=0, interval_hours=3, hour_offset=offset)
                        for spec, offset in zip(LEGACY_SCHEDULE, (2, 0, 1))]


def scheduled_start(spec, hour):
    interval = spec.get('interval_hours', 1)
    return (int(hour // 3600) % interval == spec.get('hour_offset', 0))


class TournamentError(ValueError):
    def __init__(self, message, code='conflict'):
        super().__init__(message)
        self.code = code


def active_seconds(elapsed):
    """55 minutes play / 5 minutes break, aligned to tournament start."""
    elapsed = max(0.0, float(elapsed))
    cycles, phase = divmod(elapsed, 3600.0)
    return cycles * 3300.0 + min(phase, 3300.0)


def prizes(pool, n_paid, flat):
    """Integer-chip payouts, normalized and conserving every chip."""
    weights = [Decimal(str(x)) for x in FM.payouts(n_paid, flat)]
    total = sum(weights)
    raw = [Decimal(pool) * w / total for w in weights]
    amounts = [int(x.to_integral_value(rounding=ROUND_FLOOR)) for x in raw]
    order = sorted(range(len(raw)), key=lambda i: (-(raw[i] - amounts[i]), i))
    for i in order[:pool - sum(amounts)]:
        amounts[i] += 1
    return amounts


def can_reenter(event, now=None):
    now = time.time() if now is None else now
    entries = [e for e in event['entries'] if e['status'] != 'cancelled']
    return bool(entries and entries[-1]['status'] == 'busted'
                and not event['closed'] and not event['finished'] and now < event['closes_at']
                and event['rules']['reentry']
                and len(entries) <= event['rules']['max_reentries']
                and event['rules']['bot_entries'] + len(entries) < event['rules']['max_entries'])


def _ensure_wal(db, wait=15.0):
    """WAL 은 파일에 영구 저장된다. 이미 WAL 이면 다시 바꾸지 않는다.

    새 파일을 여러 연결이 동시에 열면 journal_mode 변경이 busy handler 없이 바로
    'database is locked' 를 낼 수 있어(최초 설치 동시 생성), busy_timeout 범위 안에서 재시도한다.
    """
    deadline = time.monotonic() + wait
    while True:
        try:
            if str(db.execute('PRAGMA journal_mode').fetchone()[0]).lower() != 'wal':
                db.execute('PRAGMA journal_mode=WAL')
            return
        except sqlite3.OperationalError as exc:
            if 'locked' not in str(exc) or time.monotonic() >= deadline:
                raise
            time.sleep(0.02)


def _public_progress(fd):
    """로비에 보일 진행 정보(공개 정보만): 레벨·블라인드·평균 스택·플레이 시간·칩 리더.

    대회에 참가하지 않아도 로비에서 순위·진행 시간·평균 칩을 볼 수 있어야 한다(사용자 요구).
    """
    if not fd:
        return None
    alive = [int(p.get('stack', 0) or 0) for p in (fd.get('players') or {}).values()
             if int(p.get('stack', 0) or 0) > 0]
    if not alive:
        return None
    level = max(1, int(fd.get('level') or 1))
    row = BLINDS[min(level, len(BLINDS)) - 1]
    sb, bb = int(row[1]), int(row[2])
    avg = sum(alive) / float(len(alive))
    vps = fd.get('virtual_play_seconds')
    return {'level': level, 'sb': sb, 'bb': bb,
            'avg_stack': int(round(avg)), 'avg_bb': round(avg / max(1.0, bb), 1),
            'leader_stack': max(alive), 'remaining': len(alive),
            'play_seconds': None if vps is None else int(vps),
            'hand_no': int(fd.get('hand_no') or 0)}


class Store:
    _RO = threading.local()
    def __init__(self, root=None, initial_chips=None, schedule=None):
        self.root = str(PD.normalized(root) if root is not None else
                        PD.resolve_data_dir(os.path.dirname(__file__)))
        os.makedirs(self.root, exist_ok=True)
        self.path = os.path.join(self.root, 'tournaments.sqlite3')
        self.initial = int(initial_chips if initial_chips is not None else
                           os.environ.get('T2_INITIAL_CHIPS', '100000'))
        if not 0 <= self.initial < 10**12:
            raise ValueError('초기 칩 범위 오류')
        config = os.path.join(self.root, 'schedule.json')
        if schedule is None and os.path.exists(config):
            with open(config, encoding='utf-8') as fp:
                schedule = json.load(fp)
        self.uses_default_schedule = schedule is None
        self.schedule = schedule if schedule is not None else DEFAULT_SCHEDULE
        for spec in self.schedule:
            if any(not isinstance(spec[key], int) or isinstance(spec[key], bool) for key in
                   ('minute', 'buyin', 'bot_entries', 'late_minutes', 'max_reentries')) or any(
                    not isinstance(spec.get(key, default), int) or isinstance(spec.get(key, default), bool)
                    for key, default in (('interval_hours', 1), ('hour_offset', 0))):
                raise ValueError('바이인·인원·시간·횟수는 정수여야 합니다.')
            if (spec['fmt'] not in FM.FORMATS or not 0 <= spec['minute'] < 60
                    or not 1 <= spec['buyin'] < 10**9
                    or not 2 <= spec['bot_entries'] < 1000
                    or not 1 <= spec['late_minutes'] <= 180
                    or not 0 <= spec['max_reentries'] <= 100
                    or not 1 <= spec.get('interval_hours', 1) <= 24
                    or not 0 <= spec.get('hour_offset', 0) < spec.get('interval_hours', 1)):
                raise ValueError('예약 토너먼트 설정 오류')
        with self._db() as db:
            db.executescript('''
                CREATE TABLE IF NOT EXISTS players (
                    id TEXT PRIMARY KEY, balance INTEGER NOT NULL CHECK(balance >= 0));
                CREATE TABLE IF NOT EXISTS ledger (
                    id INTEGER PRIMARY KEY, event_key TEXT NOT NULL UNIQUE,
                    kind TEXT NOT NULL, tournament_id TEXT, entry_no INTEGER,
                    delta INTEGER NOT NULL, balance_after INTEGER NOT NULL,
                    created_at REAL NOT NULL);
                CREATE TABLE IF NOT EXISTS tournaments (
                    id TEXT PRIMARY KEY, starts_at REAL NOT NULL, closes_at REAL NOT NULL,
                    rules TEXT NOT NULL, state TEXT, revision INTEGER NOT NULL DEFAULT 0,
                    closed INTEGER NOT NULL DEFAULT 0, finished INTEGER NOT NULL DEFAULT 0,
                    prize_table TEXT);
                CREATE TABLE IF NOT EXISTS entries (
                    tournament_id TEXT NOT NULL REFERENCES tournaments(id),
                    entry_no INTEGER NOT NULL, created_at REAL NOT NULL,
                    pid INTEGER, status TEXT NOT NULL, rank INTEGER, payout INTEGER,
                    PRIMARY KEY(tournament_id, entry_no));
                CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT);
            ''')
            # executescript commits its preceding transaction. Re-open it so
            # the first grant and account creation are indivisible as well.
            db.execute('BEGIN IMMEDIATE')
            if db.execute('PRAGMA user_version').fetchone()[0] == 0:
                db.execute('PRAGMA user_version=1')
            if not db.execute('SELECT 1 FROM players WHERE id=?', (PLAYER,)).fetchone():
                db.execute('INSERT INTO players VALUES (?, ?)', (PLAYER, self.initial))
                db.execute('INSERT INTO ledger(event_key,kind,delta,balance_after,created_at) '
                           'VALUES (?,?,?,?,?)', ('initial:hero', 'initial', self.initial,
                                                 self.initial, time.time()))

    @contextlib.contextmanager
    def _db(self, write=True):
        """write=False 는 순수 읽기 연결이다.

        예전에는 읽기도 `BEGIN IMMEDIATE` + `synchronous=FULL` commit 을 했다. 그러면
        fsync 와 쓰기 잠금이 붙어 접속 1회가 60ms 를 넘었고, 요청 하나가 상태를
        12~32번 읽는 구조에서 그대로 1~2초가 됐다(2026-11-30 진단 §1.2). 읽기는
        트랜잭션을 열지 않고(query_only) WAL 스냅샷만 읽는다 — 원본/지갑 쓰기의
        내구성 규칙(FULL, 명시적 트랜잭션)은 그대로다.

        읽기 연결은 **스레드별로 재사용**한다. 새 연결은 스키마 페이지를 디스크에서
        다시 읽어 이 환경에서 60ms 였다(연결 자체는 1ms). WAL 자동커밋 읽기는 매
        문장이 최신 스냅샷을 보므로 재사용해도 낡지 않는다.
        """
        if not write:
            conns = getattr(Store._RO, 'conns', None)
            if conns is None:
                conns = Store._RO.conns = {}
            db = conns.get(self.path)
            if db is None:
                db = sqlite3.connect(self.path, timeout=15, isolation_level=None)
                db.row_factory = sqlite3.Row
                db.execute('PRAGMA busy_timeout=15000')
                db.execute('PRAGMA query_only=ON')
                conns[self.path] = db
            yield db
            return
        db = sqlite3.connect(self.path, timeout=15, isolation_level=None)
        db.row_factory = sqlite3.Row
        db.execute('PRAGMA busy_timeout=15000')
        db.execute('PRAGMA foreign_keys=ON')
        _ensure_wal(db)
        db.execute('PRAGMA synchronous=FULL')
        db.execute('BEGIN IMMEDIATE')
        try:
            yield db
            db.commit()
        except BaseException:
            db.rollback()
            raise
        finally:
            db.close()

    def _money(self, db, key, delta, kind, tid, entry_no, now):
        if db.execute('SELECT 1 FROM ledger WHERE event_key=?', (key,)).fetchone():
            return
        balance = db.execute('SELECT balance FROM players WHERE id=?', (PLAYER,)).fetchone()[0]
        if balance + delta < 0:
            raise TournamentError('보유 칩이 부족합니다.', 'insufficient_chips')
        db.execute('UPDATE players SET balance=? WHERE id=?', (balance + delta, PLAYER))
        db.execute('INSERT INTO ledger(event_key,kind,tournament_id,entry_no,delta,'
                   'balance_after,created_at) VALUES (?,?,?,?,?,?,?)',
                   (key, kind, tid, entry_no, delta, balance + delta, now))

    def wallet(self):
        with self._db(write=False) as db:
            return {'balance': db.execute('SELECT balance FROM players WHERE id=?',
                                         (PLAYER,)).fetchone()[0],
                    'transactions': [dict(r) for r in db.execute(
                        'SELECT kind,tournament_id,entry_no,delta,balance_after,created_at '
                        'FROM ledger ORDER BY id DESC LIMIT 30')]}

    def ensure_schedule(self, now=None):
        now = time.time() if now is None else now
        hour = int(now // 3600) * 3600
        with self._db() as db:
            if self.uses_default_schedule:
                # Retire only obsolete built-in slots with no personal receipts
                # or ledger references. Paid/cancelled entries keep their frozen
                # rules and snapshots; explicit schedule.json is never rewritten.
                for row in db.execute('SELECT id,starts_at,rules FROM tournaments t '
                        'WHERE NOT EXISTS (SELECT 1 FROM entries e WHERE e.tournament_id=t.id) '
                        'AND NOT EXISTS (SELECT 1 FROM ledger l WHERE l.tournament_id=t.id)').fetchall():
                    rules = json.loads(row['rules'])
                    legacy = next((s for s in LEGACY_SCHEDULE if all(
                        rules.get(k) == v for k, v in s.items())), None)
                    if not legacy or rules.get('interval_hours', 1) != 1:
                        continue
                    start = row['starts_at']
                    replacement = next((s for s in DEFAULT_SCHEDULE if s['fmt'] == legacy['fmt']), None)
                    if replacement is None or start % 3600 != replacement['minute'] * 60 or not scheduled_start(replacement, start):
                        db.execute('DELETE FROM tournaments WHERE id=?', (row['id'],))
                # 기본 일정이 바뀌면(2시간 → 1시간 순환) 아직 시작 안 했고 아무 기록도 없는
                # 예전 기본 슬롯을 지운다. 같은 시각에 옛 대회와 새 대회가 겹치지 않게 한다.
                for row in db.execute('SELECT id,starts_at,rules FROM tournaments t '
                        'WHERE starts_at>? '
                        'AND NOT EXISTS (SELECT 1 FROM entries e WHERE e.tournament_id=t.id) '
                        'AND NOT EXISTS (SELECT 1 FROM ledger l WHERE l.tournament_id=t.id)',
                        (now,)).fetchall():
                    rules = json.loads(row['rules'])
                    if rules.get('interval_hours', 1) == 1:
                        continue        # 위의 레거시 처리 대상
                    current = next((sp for sp in DEFAULT_SCHEDULE if sp['fmt'] == rules.get('fmt')), None)
                    if (current is None or rules.get('interval_hours') != current['interval_hours']
                            or rules.get('hour_offset') != current['hour_offset']):
                        db.execute('DELETE FROM tournaments WHERE id=?', (row['id'],))
            for h in range(hour - 7200, hour + 86400, 3600):
                for spec in self.schedule:
                    if not scheduled_start(spec, h):
                        continue
                    start = h + spec['minute'] * 60
                    # On first installation, don't simulate expired past tournaments.
                    if start + spec['late_minutes'] * 60 <= now:
                        continue
                    key = '%s:%d' % (spec['fmt'], start)
                    fmt = FM.get(spec['fmt'])
                    rules = dict(spec, name=fmt['name'], seats=9, max_entries=1000,
                                 start_stack=int(fmt['start_bb']) * int(BLINDS[0][2]),
                                 level_minutes=FM.level_minutes(spec['fmt']),
                                 itm_frac=fmt['itm_frac'], payout_flat=fmt['payout_flat'],
                                 reentry=spec['max_reentries'] > 0,
                                 seed=int.from_bytes(hashlib.sha256(key.encode()).digest()[:4], 'big'),
                                 # 진행 방식은 대회 생성 때 고정한다(OBSERVED_FIELD_DESIGN §4).
                                 field_backend=FIELD_BACKEND())
                    db.execute('INSERT OR IGNORE INTO tournaments(id,starts_at,closes_at,rules) '
                               'VALUES (?,?,?,?)',
                               (key, start, start + spec['late_minutes'] * 60, json.dumps(rules)))

    def _event(self, db, tid, with_state=True):
        row = db.execute('SELECT * FROM tournaments WHERE id=?', (tid,)).fetchone()
        if row is None:
            raise TournamentError('토너먼트를 찾을 수 없습니다.', 'not_found')
        out = dict(row)
        out['rules'] = json.loads(out['rules'])
        if with_state:
            out['state'] = json.loads(out['state']) if out['state'] else None
        else:
            out.pop('state', None)   # 저장 경로는 새 상태(st)를 쓰므로 기존 상태를 파싱하지 않는다
        out['entries'] = [dict(r) for r in db.execute(
            'SELECT * FROM entries WHERE tournament_id=? ORDER BY entry_no', (tid,))]
        request = db.execute('SELECT value FROM meta WHERE key=?', ('enter:' + tid,)).fetchone()
        out['enter_requested'] = bool(request and request[0] == '1')
        timestamp = db.execute('SELECT value FROM meta WHERE key=?', ('enter_time:' + tid,)).fetchone()
        out['enter_requested_at'] = float(timestamp[0]) if timestamp else None
        return out

    def event(self, tid):
        with self._db(write=False) as db:
            return self._event(db, tid)

    def active_event(self):
        """활성 대회 id 와 이벤트를 **한 연결**로 읽는다(요청마다 active_id+event 2접속 제거)."""
        with self._db(write=False) as db:
            r = db.execute("SELECT value FROM meta WHERE key='active'").fetchone()
            if not r:
                return None
            return self._event(db, r[0])

    def receipt(self, tid):
        """화면 영수증에 필요한 이벤트 필드 + 지갑을 한 연결로 읽는다."""
        with self._db(write=False) as db:
            row = db.execute('SELECT * FROM tournaments WHERE id=?', (tid,)).fetchone()
            if row is None:
                return None
            out = dict(row)
            out['rules'] = json.loads(out['rules'])
            out['entries'] = [dict(r) for r in db.execute(
                'SELECT * FROM entries WHERE tournament_id=? ORDER BY entry_no', (tid,))]
            wallet = {'balance': db.execute('SELECT balance FROM players WHERE id=?',
                                           (PLAYER,)).fetchone()[0],
                      'transactions': [dict(r) for r in db.execute(
                          'SELECT kind,tournament_id,entry_no,delta,balance_after,created_at '
                          'FROM ledger ORDER BY id DESC LIMIT 30')]}
            return out, wallet

    def active_id(self):
        with self._db(write=False) as db:
            r = db.execute("SELECT value FROM meta WHERE key='active'").fetchone()
            return r[0] if r else None

    def set_active(self, tid):
        with self._db() as db:
            ev = self._event(db, tid)
            if not ev['entries'] or ev['entries'][-1]['status'] == 'cancelled':
                raise TournamentError('먼저 바이인해 주세요.')
            db.execute("INSERT OR REPLACE INTO meta VALUES ('active',?)", (tid,))
        return ev

    def load_active(self):
        """활성 상태 한 덩어리를 한 연결·한 파싱으로 읽는다.

        예전: active_id(접속1) → event(접속1 + rules/state 파싱). 읽기가 쓰기
        트랜잭션이던 시절 130ms 였고, load 는 요청당 12회 넘게 불렸다.
        """
        with self._db(write=False) as db:
            r = db.execute("SELECT value FROM meta WHERE key='active'").fetchone()
            if not r:
                return None
            row = db.execute('SELECT state FROM tournaments WHERE id=?', (r[0],)).fetchone()
            if row is None or not row['state']:
                return None
            return json.loads(row['state'])

    def request_enter(self, tid, requested=True, now=None):
        now = time.time() if now is None else now
        with self._db() as db:
            ev = self._event(db, tid)
            # Releasing a previous selection must work after its pending entry
            # was refunded. Only requesting admission requires a valid receipt.
            if requested and (not ev['entries'] or ev['entries'][-1]['status'] == 'cancelled'):
                raise TournamentError('먼저 바이인해 주세요.')
            if requested and ev['enter_requested']:
                return
            db.execute('INSERT OR REPLACE INTO meta VALUES (?,?)',
                       ('enter:' + tid, '1' if requested else '0'))
            if requested:
                db.execute('INSERT OR REPLACE INTO meta VALUES (?,?)',
                           ('enter_time:' + tid, str(now)))
            if ev['state'] is not None and not requested:
                ev['state']['hero_ready'] = False
                db.execute('UPDATE tournaments SET state=? WHERE id=?',
                           (json.dumps(ev['state']), tid))
            db.execute('UPDATE tournaments SET revision=revision+1 WHERE id=?', (tid,))

    def reserve(self, tid, reentry=False, expected_entry=None, now=None):
        now = time.time() if now is None else now
        with self._db() as db:
            if reentry and (not isinstance(expected_entry, int) or isinstance(expected_entry, bool)
                            or expected_entry < 1):
                raise TournamentError('이전 참가 번호는 양의 정수여야 합니다.')
            ev = self._event(db, tid)
            rules = ev['rules']
            existing = ev['entries']
            latest = existing[-1] if existing else None
            if latest and latest['status'] != 'cancelled':
                if not reentry:
                    return dict(latest, duplicate=True)
                if expected_entry is None or isinstance(expected_entry, bool):
                    raise TournamentError('이전 참가 번호가 필요합니다.')
                if latest['entry_no'] == expected_entry + 1:
                    return dict(latest, duplicate=True)
                if latest['entry_no'] != expected_entry or latest['status'] != 'busted':
                    raise TournamentError('탈락한 참가에 대해서만 재참가할 수 있습니다.')
                if not rules['reentry'] or sum(e['status'] != 'cancelled' for e in existing) > rules['max_reentries']:
                    raise TournamentError('이 대회의 재참가 횟수를 모두 사용했습니다.')
            elif reentry:
                raise TournamentError('재참가할 이전 참가가 없습니다.')
            if ev['closed'] or ev['finished'] or now >= ev['closes_at']:
                raise TournamentError('참가 등록이 마감되었습니다.', 'registration_closed')
            # Admission is durable even while the worker catches up. created_at
            # prevents seating before the request's real tournament time; the
            # existing field is advanced, never replaced with fresh bot stacks.
            count = sum(x['status'] != 'cancelled' for x in existing)
            if rules['bot_entries'] + count >= rules['max_entries']:
                raise TournamentError('최대 1,000엔트리에 도달했습니다.')
            number = (latest['entry_no'] if latest else 0) + 1
            self._money(db, 'buyin:%s:%d' % (tid, number), -rules['buyin'],
                        'reentry' if reentry else 'buyin', tid, number, now)
            status = 'reserved' if now < ev['starts_at'] else 'waiting'
            db.execute('INSERT INTO entries VALUES (?,?,?,?,?,?,?)',
                       (tid, number, now, None, status, None, None))
            db.execute('UPDATE tournaments SET revision=revision+1 WHERE id=?', (tid,))
            return dict(tournament_id=tid, entry_no=number, status=status, duplicate=False)

    def cancel(self, tid, number, now=None):
        now = time.time() if now is None else now
        with self._db() as db:
            if not isinstance(number, int) or isinstance(number, bool) or number < 1:
                raise TournamentError('참가 번호는 양의 정수여야 합니다.')
            ev = self._event(db, tid)
            entry = next((e for e in ev['entries'] if e['entry_no'] == number), None)
            if not entry:
                raise TournamentError('참가 내역이 없습니다.')
            if entry['status'] == 'cancelled':
                return
            if now >= ev['starts_at'] or entry['status'] != 'reserved':
                raise TournamentError('대회 시작 전 예약만 취소할 수 있습니다.')
            self._money(db, 'refund:%s:%d' % (tid, number), ev['rules']['buyin'],
                        'refund', tid, number, now)
            db.execute("UPDATE entries SET status='cancelled' WHERE tournament_id=? AND entry_no=?",
                       (tid, number))
            db.execute('UPDATE tournaments SET revision=revision+1 WHERE id=?', (tid,))
            active = db.execute("SELECT value FROM meta WHERE key='active'").fetchone()
            if active and active[0] == tid:
                db.execute("DELETE FROM meta WHERE key='active'")
            db.execute('DELETE FROM meta WHERE key IN (?,?)', ('enter:' + tid, 'enter_time:' + tid))

    def save_state(self, tid, st, expected_revision=None, assignments=None, now=None):
        now = time.time() if now is None else now
        with self._db() as db:
            if expected_revision is not None and not db.execute(
                    'SELECT 1 FROM tournaments WHERE id=?', (tid,)).fetchone():
                return False  # An unowned legacy slot was retired during an update.
            ev = self._event(db, tid, with_state=False)
            if expected_revision is not None and ev['revision'] != expected_revision:
                return False
            return self._save_state(db, tid, st, assignments, now, ev)

    def _save_state(self, db, tid, st, assignments, now, ev=None):
        """이미 열린 쓰기 트랜잭션 안에서 상태·정산·revision 을 저장한다."""
        if ev is None:
            ev = self._event(db, tid, with_state=False)
        for number, pid in (assignments or {}).items():
            db.execute("UPDATE entries SET pid=?,status='playing' "
                       "WHERE tournament_id=? AND entry_no=? AND status IN ('reserved','waiting')",
                       (pid, tid, number))
        self._settle(db, ev, st, now)
        db.execute('UPDATE tournaments SET state=?,revision=revision+1 WHERE id=?',
                   (json.dumps(st, separators=(',', ':')), tid))
        return True

    def save_active(self, st):
        """활성 대회 저장 — active_id 를 같은 쓰기 연결에서 확인한다(접속 1회 절약).

        `save_state` 를 그대로 부르면 active_id 조회가 별도 접속이 되고, 그 안에서
        `_event` 가 상태 JSON 을 다시 파싱한다. 저장 경로에서는 그 두 비용을 없앤다.
        """
        tid = st.get('tournament_id')
        if not tid:
            raise TournamentError('다른 대회의 저장 상태입니다.')
        with self._db() as db:
            r = db.execute("SELECT value FROM meta WHERE key='active'").fetchone()
            if not r or r[0] != tid:
                raise TournamentError('다른 대회의 저장 상태입니다.')
            self._save_state(db, tid, st, None, time.time())

    def _settle(self, db, ev, st, now):
        fd = st.get('field') or {}
        players = fd.get('players') or {}
        alive = sum(p.get('stack', 0) > 0 for p in players.values())
        rows = [dict(r) for r in db.execute('SELECT * FROM entries WHERE tournament_id=?', (ev['id'],))]
        refunded = False
        for entry in rows:
            if (entry['entry_no'] in st.get('refunded_entries', []) and entry['pid'] is None
                    and entry['status'] in ('reserved', 'waiting')):
                self._money(db, 'refund:%s:%d' % (ev['id'], entry['entry_no']),
                            ev['rules']['buyin'], 'refund', ev['id'], entry['entry_no'], now)
                db.execute("UPDATE entries SET status='cancelled' WHERE tournament_id=? AND entry_no=?",
                           (ev['id'], entry['entry_no']))
                entry['status'] = 'cancelled'
                refunded = True
                if entry['entry_no'] == rows[-1]['entry_no']:
                    db.execute('INSERT OR REPLACE INTO meta VALUES (?,?)', ('enter:' + ev['id'], '0'))
        waiting = sum(e['status'] in ('reserved', 'waiting') for e in rows)
        entrants = ev['rules']['bot_entries'] + sum(e['status'] != 'cancelled' for e in rows)
        itm = max(1, int(round(entrants * ev['rules']['itm_frac'])))
        pool = entrants * ev['rules']['buyin']
        closed = bool(ev['closed'] or st.get('admission_closed') or now >= ev['closes_at'] or
                      (players and not waiting and alive <= itm))
        # No ranks/prizes can settle while an admission is waiting. If wall
        # time closed registration before catch-up rejected that unused receipt,
        # rebuild the still-unpaid pool so refunded chips cannot become a prize.
        if closed and (not ev['prize_table'] or refunded):
            table = prizes(pool, itm, ev['rules']['payout_flat'])
            db.execute('UPDATE tournaments SET closed=1,prize_table=? WHERE id=?',
                       (json.dumps(table), ev['id']))
        else:
            table = json.loads(ev['prize_table']) if ev['prize_table'] else None
        busts = fd.get('busted_order') or []
        pending = st.get('others_pending') or st.get('vclock_settle_pending')
        for entry in rows:
            pid = entry['pid']
            p = players.get(str(pid)) if pid is not None else None
            if not p or entry['status'] in ('cancelled', 'finished'):
                continue
            rank = None
            if p.get('stack', 0) <= 0 and pid in busts and not pending:
                rank = alive + len(busts) - busts.index(pid)
            elif alive == 1 and p.get('stack', 0) > 0 and not waiting and not pending:
                rank = 1
            if rank is None or waiting:
                continue
            # No ITM credit while registration/entry insertion remains open.
            if not closed and rank <= itm:
                continue
            payout = table[rank - 1] if table and rank <= len(table) else 0
            if payout:
                self._money(db, 'prize:%s:%d' % (ev['id'], entry['entry_no']), payout,
                            'prize', ev['id'], entry['entry_no'], now)
            db.execute('UPDATE entries SET status=?,rank=?,payout=? '
                       'WHERE tournament_id=? AND entry_no=?',
                       ('finished' if rank == 1 else 'busted', rank, payout,
                        ev['id'], entry['entry_no']))
            if pid == fd.get('hero_pid'):
                st['busted'] = rank != 1
                st['rank'] = rank
        if players and alive <= 1 and not waiting and not pending:
            db.execute('UPDATE tournaments SET finished=1 WHERE id=?', (ev['id'],))
        st['registration_closed'] = closed
        st['prize_pool'] = pool
        if fd.get('format_rules') is not None:
            fd['format_rules']['reentry'] = bool(ev['rules']['reentry'] and not closed)

    def prepare_recovery(self, now=None):
        """Recover bot fields without changing chips, ranks or wallet receipts."""
        import coarse_sim as CS
        now = time.time() if now is None else now
        changed = 0
        with self._db() as db:
            active = db.execute("SELECT value FROM meta WHERE key='active'").fetchone()
            active = active[0] if active else None
            ids = [r[0] for r in db.execute('SELECT id FROM tournaments WHERE finished=0')]
            for tid in ids:
                ev = self._event(db, tid)
                rules, st = ev['rules'], ev['state']
                obsolete = self.uses_default_schedule and rules['fmt'] not in {
                    spec['fmt'] for spec in DEFAULT_SCHEDULE}
                settled = bool(ev['entries']) and all(
                    e['status'] == 'cancelled' or
                    e['status'] in ('busted', 'finished') and e['rank'] is not None
                    for e in ev['entries'])
                dirty = False
                if obsolete and settled and now >= ev['closes_at']:
                    if not rules.get('retired'):
                        rules['retired'] = True
                        dirty = True
                elif (FIELD_BACKEND() == 'hybrid' and CS.available(rules['fmt'])
                      and rules.get('field_backend') != 'hybrid'):
                    rules['backend_transitions'] = list(rules.get('backend_transitions') or []) + [
                        {'from': rules.get('field_backend', 'real'), 'to': 'hybrid',
                         'reason': 'approved_restart_recovery', 'at': now}]
                    rules['field_backend'] = 'hybrid'
                    if st and not any(st.get(k) for k in
                                      ('hand_seed', 'others_pending', 'vclock_settle_pending')):
                        st['field'].setdefault('format_rules', {})['field_backend'] = 'hybrid'
                        st['background_pending'] = {}
                        st.pop('background_pending_key', None)
                    dirty = True
                if tid != active and ev['enter_requested']:
                    db.execute('INSERT OR REPLACE INTO meta VALUES (?,?)', ('enter:' + tid, '0'))
                    if st:
                        st['hero_ready'] = False
                    dirty = True
                if dirty:
                    db.execute('UPDATE tournaments SET rules=?,state=?,revision=revision+1 WHERE id=?',
                               (json.dumps(rules), json.dumps(st) if st else None, tid))
                    changed += 1
        return changed

    def jobs(self, now=None):
        now = time.time() if now is None else now
        with self._db(write=False) as db:
            ids = [r[0] for r in db.execute('SELECT id FROM tournaments '
                   'WHERE starts_at<=? AND finished=0 AND ((closed=0 AND closes_at>?) OR EXISTS '
                   "(SELECT 1 FROM entries e WHERE e.tournament_id=tournaments.id AND e.status<>'cancelled')) "
                   'ORDER BY starts_at', (now, now))]
            events = [self._event(db, tid) for tid in ids]
            return [ev for ev in events if not ev['rules'].get('retired')]

    def catalog(self, now=None):
        now = time.time() if now is None else now
        self.ensure_schedule(now)
        with self._db() as db:
            ids = {r[0] for r in db.execute('SELECT id FROM tournaments '
                   'WHERE starts_at>? ORDER BY starts_at LIMIT 90', (now - 7200,))}
            # Old participation history must never crowd future events out of
            # the catalog. Retain the latest receipts and the selected event.
            ids.update(r[0] for r in db.execute('SELECT tournament_id FROM entries '
                       'GROUP BY tournament_id ORDER BY MAX(created_at) DESC LIMIT 30'))
            active = db.execute("SELECT value FROM meta WHERE key='active'").fetchone()
            if active and active[0]:
                ids.add(active[0])
            events = []
            for tid in sorted(ids, key=lambda key: db.execute(
                    'SELECT starts_at FROM tournaments WHERE id=?', (key,)).fetchone()[0]):
                ev = self._event(db, tid)
                r = ev['rules']
                fd = (ev['state'] or {}).get('field') or {}
                last = ev['entries'][-1] if ev['entries'] else None
                closed = ev['closed'] or now >= ev['closes_at'] or ev['finished']
                count = r['bot_entries'] + sum(e['status'] != 'cancelled' for e in ev['entries'])
                public_rules = {key: value for key, value in r.items() if key != 'seed'}
                progress = _public_progress(fd)
                if progress is not None:
                    progress['simulated_seconds'] = progress['play_seconds']
                    progress['target_seconds'] = int(active_seconds(now - ev['starts_at']))
                    progress['recovering'] = bool(not ev['finished'] and not r.get('retired') and
                        progress['target_seconds'] - (progress['play_seconds'] or 0) > 60)
                events.append(dict(public_rules, id=tid, key=r['fmt'], starts_at=ev['starts_at'],
                                   progress=progress,
                                   closes_at=ev['closes_at'], entries=count,
                                   remaining=sum(p.get('stack', 0) > 0 for p in fd.get('players', {}).values()) if fd else count,
                                   status='retired' if r.get('retired') else
                                          'finished' if ev['finished'] else
                                          'scheduled' if now < ev['starts_at'] else
                                          'closed' if closed else 'late_registration',
                                   prize_pool=count * r['buyin'],
                                   registration_open=not closed,
                                   my_entry=last,
                                   can_reenter=can_reenter(ev, now),
                                   active=bool(active and active[0] == tid)))
        return {'tournaments': events, 'wallet': self.wallet(), 'server_now': now,
                'can_play': True, 'active_tournament': active[0] if active else None}


def _clear_read_connections_after_fork():
    """fork 한 자식은 부모의 읽기 연결을 물려받는다. 자식(계산 워커)은 저장소를
    쓰지 않으므로 닫아 두면 WAL 파일 설명자가 자식 수명에 묶이지 않는다."""
    conns = getattr(Store._RO, 'conns', None)
    if not conns:
        return
    for db in list(conns.values()):
        try:
            db.close()
        except Exception:
            pass
    conns.clear()


if hasattr(os, 'register_at_fork'):
    os.register_at_fork(after_in_child=_clear_read_connections_after_fork)
