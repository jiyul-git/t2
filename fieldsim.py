"""필드 전체를 실제로 돌린다. 확률 모델 없이 모든 탈락이 실제 파산에서 나온다."""
import copy, json, os, math, random, time
import play, session as SE, persona as PS, reads as RD, field as FLD
import formats as FM, context as CTX, dynamics as DY
import timing as TMG
from table import BLINDS, orders as position_orders

D = os.path.dirname(os.path.abspath(__file__))
MAXSEAT = 8  # legacy fallback; Field instances use fmt['seats']
import storage_paths as _SP
# 상태 경로에서 나온다. live2 가 워커용으로 잠시 덮어쓰므로 모듈 전역이다.
BOT_SUFFIX = _SP.namespace()
# 켜면 핸드 실패를 삼키지 않고 즉시 올린다. 디버깅·검증용.
STRICT = bool(os.environ.get('T2_STRICT'))


class Table:
    """토너먼트 테이블의 고정 좌석 + TDA dead-button blind state.

    핵심은 BTN이 아니라 BB 진행이다. BB는 매 핸드 다음 생존자로 이동하고,
    SB/BTN은 그 진행을 따라간다. 따라서 탈락에 따라 SB나 BTN 마커가 빈 좌석
    (dead small / dead button)에 놓일 수 있다.
    """
    def __init__(self, tid, players, button=None, max_seat=MAXSEAT,
                 button_seat=None, sb_seat=None, bb_seat=None):
        self.id = tid
        self.players = players          # [{'pid','prof','stack'}]
        self.button = int(button or 0)   # 구 저장본 호환용 live-index
        self.button_seat = button_seat   # 물리 BTN 마커. 빈 좌석일 수 있다.
        self.sb_seat = sb_seat           # 물리 SB 마커. 빈 좌석일 수 있다.
        self.bb_seat = bb_seat           # BB는 실제 생존자가 있는 좌석이어야 한다.
        self.hands = 0
        # 봇 전용 테이블의 독립 가상시계. HERO 테이블은 UI wall-clock이 원본이고,
        # 이 값은 다른 테이블 선계산/브레이크 동기화에만 사용한다.
        self.virtual_seconds = 0.0
        self.max_seat = int(max_seat or MAXSEAT)
        self.seats = [None] * self.max_seat
        for i, p in enumerate(players[:self.max_seat]):
            self.seats[i] = p['pid']
        self.restore_positions(
            self.button, button_seat, sb_seat, bb_seat,
            legacy_dead_hint=False)

    def _marker(self, seat):
        try:
            s = int(seat)
        except (TypeError, ValueError):
            return None
        return s if 1 <= s <= self.max_seat else None

    def _next_slot(self, seat, step=1):
        s = self._marker(seat)
        if s is None:
            s = self.max_seat
        return ((s - 1 + int(step)) % self.max_seat) + 1

    def seat_of(self, pid):
        return self.seats.index(pid) + 1 if pid in self.seats else None

    def player_at(self, seat):
        s = self._marker(seat)
        if s is None:
            return None
        pid = self.seats[s - 1]
        if pid is None:
            return None
        return next((p for p in self.players
                     if p['pid'] == pid and p['stack'] > 0), None)

    def sit(self, p, seat=None):
        """빈 좌석에 앉힌다. seat=None이면 첫 빈 좌석(legacy 호출)."""
        if seat is None:
            candidates = [i + 1 for i, pid in enumerate(self.seats) if pid is None]
            if not candidates:
                raise ValueError('테이블 좌석 초과: max_seat=%d' % self.max_seat)
            seat = candidates[0]
        seat = self._marker(seat)
        if seat is None or self.seats[seat - 1] is not None:
            raise ValueError('앉을 수 없는 좌석: %s' % seat)
        self.seats[seat - 1] = p['pid']
        p['seat'] = seat - 1
        return seat

    def stand(self, pid):
        if pid in self.seats:
            i = self.seats.index(pid)
            self.seats[i] = None
            p = next((x for x in self.players if x['pid'] == pid), None)
            if p is not None:
                p['seat'] = None

    def alive(self):
        return [p for p in self.players if p['stack'] > 0]

    def ordered_alive(self):
        """고정 물리 좌석의 시계방향 순서로 생존자를 반환한다."""
        # 관전 대기(레이트 입장 첫 판): 자리는 있지만 이번 판엔 카드도
        # 블라인드도 없다. build_hand 가 그 판에만 잠깐 넣는다.
        _wait = getattr(self, 'waiting', None) or ()
        return sorted(
            (p for p in self.alive() if self.seat_of(p['pid']) is not None
             and p['pid'] not in _wait),
            key=lambda p: self.seat_of(p['pid'])
        )

    def _live_seats(self):
        return [self.seat_of(p['pid']) for p in self.ordered_alive()]

    def _next_live_after(self, marker, live=None):
        live = set(self._live_seats() if live is None else live)
        if not live:
            return None
        start = self._marker(marker)
        if start is None:
            start = self.max_seat
        for d in range(1, self.max_seat + 1):
            cand = ((start - 1 + d) % self.max_seat) + 1
            if cand in live:
                return cand
        return None

    def _clockwise_live_after(self, marker, live=None):
        live = set(self._live_seats() if live is None else live)
        if not live:
            return []
        start = self._marker(marker)
        if start is None:
            start = self.max_seat
        out = []
        for d in range(1, self.max_seat + 1):
            cand = ((start - 1 + d) % self.max_seat) + 1
            if cand in live:
                out.append(cand)
        return out

    def _between(self, start, end):
        """물리적으로 start 다음부터 end 직전까지의 좌석."""
        a = self._marker(start); b = self._marker(end)
        if a is None or b is None or a == b:
            return []
        out = []
        for d in range(1, self.max_seat):
            cand = ((a - 1 + d) % self.max_seat) + 1
            if cand == b:
                break
            out.append(cand)
        return out

    def _sync_legacy_button(self):
        live = self._live_seats()
        if not live:
            self.button = 0
            return
        if self.button_seat in live:
            self.button = live.index(self.button_seat)
        else:
            nxt = self._next_live_after(self.button_seat, live)
            self.button = live.index(nxt) if nxt in live else 0

    def restore_positions(self, button=None, button_seat=None,
                          sb_seat=None, bb_seat=None,
                          legacy_dead_hint=False):
        """저장 상태를 복원한다.

        구 저장본은 SB/BB 마커가 없다. 그런 경우 현재 BTN 바로 다음 물리 슬롯이
        비어 있으면 '직전 BB 탈락 뒤 dead SB'일 가능성을 보존하는 1회 migration
        힌트를 쓴다. 새 저장본은 세 마커를 모두 명시하므로 추정하지 않는다.
        """
        live = self._live_seats()
        if not live:
            self.button = 0
            self.button_seat = self._marker(button_seat)
            self.sb_seat = self._marker(sb_seat)
            self.bb_seat = self._marker(bb_seat)
            return None

        btn = self._marker(button_seat)
        if btn is None:
            btn = live[int(button or 0) % len(live)]
        self.button_seat = btn

        if len(live) == 1:
            self.sb_seat = None
            self.bb_seat = live[0]
            self._sync_legacy_button()
            return btn

        sb = self._marker(sb_seat)
        bb = self._marker(bb_seat)

        if len(live) == 2:
            if bb not in live:
                bb = self._next_live_after(btn, live)
            sb = next(s for s in live if s != bb)
            self.button_seat = sb
            self.sb_seat = sb
            self.bb_seat = bb
            self._sync_legacy_button()
            return self.button_seat

        if bb not in live:
            if sb is not None:
                bb = self._next_live_after(sb, live)
            elif legacy_dead_hint:
                physical_next = self._next_slot(btn)
                sb = physical_next
                bb = self._next_live_after(sb, live)
            else:
                sb = self._next_live_after(btn, live)
                bb = self._next_live_after(sb, live)

        if sb is None:
            sb = self._next_live_after(btn, live)

        self.sb_seat = sb
        self.bb_seat = bb
        self._sync_legacy_button()
        return self.button_seat

    def restore_button(self, button=None, button_seat=None):
        """구 호출부 호환. 새 코드는 restore_positions를 사용한다."""
        return self.restore_positions(
            button, button_seat, self.sb_seat, self.bb_seat,
            legacy_dead_hint=False)

    def dealer_seat(self):
        """현재 BTN 마커. dead button이면 빈 물리 좌석을 그대로 반환한다."""
        return self.button_seat

    def _maximize_dead_button_for_open_seats(self):
        """TDA 36-B: dead BTN 뒤의 연속 빈 좌석을 최대한 통과시킨다.

        블라인드(SB/BB)는 건드리지 않는다. BTN이 빈 자리이고 BTN->SB 사이에
        추가 빈 자리가 연속돼 있으면 BTN을 SB 직전 빈 자리까지 전진시킨다.
        이렇게 해야 새/브레이크 플레이어가 들어올 수 있는 좌석을 최대화하면서
        누구도 BB를 건너뛰거나 연속으로 내지 않는다.
        """
        live = set(self._live_seats())
        if len(live) < 3 or self.button_seat in live or self.sb_seat is None:
            return self.button_seat

        cur = self._marker(self.button_seat)
        if cur is None:
            return self.button_seat

        while True:
            nxt = self._next_slot(cur)
            if nxt == self.sb_seat:
                break
            if nxt in live:
                break
            cur = nxt

        self.button_seat = cur
        self._sync_legacy_button()
        return self.button_seat

    def reconcile_next_hand(self):
        """좌석 이동/테이블 브레이크 뒤 다음 핸드 마커를 유효하게 만든다.

        BTN/SB의 dead 상태는 보존하고, 반드시 실제 플레이어가 필요한 BB만
        다음 생존자로 넘긴다. HU가 되면 BTN=SB를 강제한다.
        """
        live = self._live_seats()
        if not live:
            self.button = 0
            self.bb_seat = None
            return
        if len(live) == 1:
            self.button_seat = live[0]
            self.sb_seat = None
            self.bb_seat = live[0]
            self._sync_legacy_button()
            return

        if len(live) == 2:
            bb = (
                self.bb_seat
                if self.bb_seat in live
                else self._next_live_after(
                    self.bb_seat or self.button_seat, live)
            )
            sb = next(s for s in live if s != bb)
            self.button_seat = sb
            self.sb_seat = sb
            self.bb_seat = bb
            self._sync_legacy_button()
            return

        if self.button_seat is None:
            self.button_seat = live[0]
        if self.sb_seat is None:
            self.sb_seat = self._next_live_after(self.button_seat, live)
        if self.bb_seat not in live:
            self.bb_seat = self._next_live_after(
                self.bb_seat if self.bb_seat is not None else self.sb_seat,
                live)
        self._maximize_dead_button_for_open_seats()
        self._sync_legacy_button()

    def hand_layout(self):
        """현재 핸드의 TDA 포지션/액션 순서를 한 곳에서 만든다."""
        self.reconcile_next_hand()
        live = self._live_seats()
        n = len(live)
        if n < 2:
            raise ValueError('생존 좌석 부족: %s' % live)

        if n == 2:
            sb = self.sb_seat
            bb = self.bb_seat
            pos = {sb: 'SB', bb: 'BB'}
            return {
                'button': self.button_seat, 'sb': sb, 'bb': bb,
                'pos': pos, 'pre_seats': [sb, bb], 'post_seats': [bb, sb],
                'dead_button': False, 'dead_sb': False,
            }

        btn_live = self.button_seat in live
        sb_live = self.sb_seat in live
        effective_n = n + (0 if btn_live else 1) + (0 if sb_live else 1)
        if effective_n > self.max_seat or effective_n > 9:
            raise ValueError(
                'dead-button 포지션 슬롯 초과: live=%d effective=%d max=%d'
                % (n, effective_n, self.max_seat))

        _seat_order, pre_template, _post_template = position_orders(effective_n)
        labels = [
            p for p in pre_template
            if not (p == 'BTN' and not btn_live)
            and not (p == 'SB' and not sb_live)
        ]
        pre_seats = self._clockwise_live_after(self.bb_seat, live)
        if len(labels) != len(pre_seats):
            raise ValueError(
                '포지션 수 불일치: labels=%s seats=%s' % (labels, pre_seats))
        pos = dict(zip(pre_seats, labels))
        post_seats = self._clockwise_live_after(self.button_seat, live)

        return {
            'button': self.button_seat,
            'sb': self.sb_seat,
            'bb': self.bb_seat,
            'pos': pos,
            'pre_seats': pre_seats,
            'post_seats': post_seats,
            'dead_button': not btn_live,
            'dead_sb': not sb_live,
        }

    def advance_button(self):
        """한 핸드 종료 후 TDA dead-button 방식으로 다음 blind state로 이동.

        기준은 BB다. 다음 BB는 직전 BB 다음 생존자, 다음 SB 마커는 직전 BB
        자리, 다음 BTN 마커는 직전 SB 자리다. 그래서 탈락하면 SB/BTN이
        자연스럽게 dead가 된다. HU는 BTN=SB이며 누구도 BB를 연속으로 내지 않는다.
        """
        # 중요: hand 결과가 반영된 직후에는 현재 SB/BB 플레이어가
        # 이미 stack=0일 수 있다. 여기서 reconcile_next_hand()를 호출하면
        # '현재 핸드의 busted BB'를 다음 생존자로 먼저 당겨버린 뒤 다시
        # advance해서 BB가 두 칸 이동한다. 현재 핸드의 물리 blind marker를
        # 그대로 기준으로 다음 핸드를 계산해야 한다.
        live = self._live_seats()
        if (self.button_seat is None or self.bb_seat is None or
                (len(live) > 2 and self.sb_seat is None)):
            # 초기/legacy 상태에서 marker 자체가 없을 때만 복원한다.
            self.restore_positions(
                self.button, self.button_seat, self.sb_seat, self.bb_seat,
                legacy_dead_hint=False)

        old_sb = self.sb_seat
        old_bb = self.bb_seat

        if len(live) < 2:
            if live:
                self.button_seat = live[0]
                self.sb_seat = None
                self.bb_seat = live[0]
            self._sync_legacy_button()
            return self.button_seat

        next_bb = self._next_live_after(old_bb, live)

        if len(live) == 2:
            next_sb = next(s for s in live if s != next_bb)
            self.button_seat = next_sb
            self.sb_seat = next_sb
            self.bb_seat = next_bb
        else:
            # 2026 TDA Rule 36-B: normal blind progression을 보존하면서
            # vacant seats를 최대한 쓸 수 있게 BTN은 새 SB 바로 전 물리 슬롯까지
            # 전진할 수 있다. 따라서 오래된 dead gap에 BTN을 남겨두지 않는다.
            self.sb_seat = old_bb
            self.button_seat = self._next_slot(self.sb_seat, -1)
            self.bb_seat = next_bb
            self._maximize_dead_button_for_open_seats()

        self._sync_legacy_button()
        return self.button_seat

    def player_after_button(self, offset):
        """legacy helper: 현재 BTN 마커 뒤 생존자 offset번째."""
        order = self._clockwise_live_after(self.button_seat)
        if not order:
            return None
        idx = max(0, int(offset) - 1) % len(order)
        return self.player_at(order[idx])

    def next_bb_player(self):
        """다음 핸드에 BB를 낼 플레이어. TDA table-balance 이동 대상."""
        self.reconcile_next_hand()
        return self.player_at(self.bb_seat)

    def broken_open_seats(self):
        """broken-table 유입 가능 좌석. BTN~SB 사이만 금지(Rule 11)."""
        forbidden = set(self._between(self.button_seat, self.sb_seat))
        return [
            i + 1 for i, pid in enumerate(self.seats)
            if pid is None and (i + 1) not in forbidden
        ]

    def worst_open_seat(self):
        """balance 이동의 destination: SB 제외, BB가 가장 빨리 오는 빈자리."""
        self.reconcile_next_hand()
        candidates = [
            i + 1 for i, pid in enumerate(self.seats)
            if pid is None and (i + 1) != self.sb_seat
        ]
        if not candidates:
            return None

        live = set(self._live_seats())

        def score(seat):
            if seat == self.bb_seat:
                return (0, seat)
            passed_live = 0
            start = self._marker(self.bb_seat) or self.max_seat
            for d in range(1, self.max_seat + 1):
                cand = ((start - 1 + d) % self.max_seat) + 1
                if cand == seat:
                    return (1 + passed_live, seat)
                if cand in live:
                    passed_live += 1
            return (self.max_seat + 1, seat)

        return min(candidates, key=score)

    def n(self): return len(self.alive())

    def chips(self): return sum(p['stack'] for p in self.players)



def book_view(d, pids):
    """텔레메트리용 장부 일부: 이 테이블 사람끼리의 기록만, 최근 창 이력 제외.

    장부가 대회 내내 유지되므로(L161) 통째로 기록하면 핸드마다 크기가 커진다.
    이력(_hand_hist)은 판단 기록이 아니라 최근 창 계산용 저장이다.
    """
    ps = {str(p) for p in pids}
    out = {}
    for k, v in (d or {}).items():
        i, _, j = str(k).partition('>')
        if i in ps and j in ps:
            out[k] = {kk: copy.deepcopy(vv) for kk, vv in v.items() if kk != '_hand_hist'}
    return out

def _json_keys(obj):
    """JSON 은 튜플 키를 못 쓴다. 계획(h.plans)이 (좌석, ...) 튜플 키라서
    예전에는 레이즈 팟이 플랍까지 간 핸드 기록이 직렬화에서 실패하고
    아래 except 에 조용히 삼켜졌다(봇 로그의 약 28%). 키만 문자열로 바꾼다."""
    if isinstance(obj, dict):
        return {(k if isinstance(k, (str, int, float, bool)) or k is None
                 else str(k)): _json_keys(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_json_keys(v) for v in obj]
    return obj


class Field:
    """전 테이블을 실제로 굴리는 필드."""

    def __init__(self, entries=100, start_stack=30000, hero_pid=0, seed=None,
                 hands_per_level=12, itm_frac=0.15, fmt=None, format_rules=None):
        self.seed = seed if seed is not None else int.from_bytes(os.urandom(4), 'big')
        self.rng = random.Random(self.seed)
        # 관찰 장부는 대회 하나에 하나다(ledger L161). 예전에는 봇 테이블이
        # 핸드마다 play.Hand 안에서 새 Book 을 만들어 상대 기억이 전혀 쌓이지
        # 않았다. 키가 pid 쌍이라 테이블을 옮겨도 기억이 따라간다.
        self.book = RD.Book()
        self.entries = entries
        self.start_stack = start_stack
        self.hands_per_level = hands_per_level
        self.itm = max(1, int(round(entries*itm_frac)))
        self.hand_no = 0
        self.level = 1
        self.busted_order = []           # 탈락 순서 (뒤에서부터 순위)
        self.hero_pid = hero_pid
        self.hero_moves = 0
        self.notes = []
        self.errors = []          # 삼킨 예외 기록. 비어 있지 않으면 문제가 있다
        # 시간 규칙(timing.py, T7 기본 ON). off: 예전 고정 시간(호환) / record: 계산·뱅크 정산만, 행동 불변 /
        # enforce: 사람과 같은 타임아웃 적용. 뱅크는 pid 를 따라간다(이동·재입장 무관).
        self.timing_mode = TMG.mode()
        self.time_banks = {}

        self._init_runtime(fmt, rules=format_rules)
        q = self.field_q
        self.players = {}
        for pid in range(entries):
            prof = (PS.make_player(self.rng, 0.9, pid) if pid == hero_pid
                    else PS.make_player(self.rng, q, pid))
            self.players[pid] = {'pid': pid, 'prof': prof, 'stack': start_stack,
                                 'table': None, 'seat': None}
        self.set_book_caps()
        # 테이블 배치
        ids = list(self.players)
        self.rng.shuffle(ids)
        ntab = math.ceil(entries / self.max_seat)
        self.tables = {}
        for t in range(ntab):
            chunk = ids[t*self.max_seat:(t+1)*self.max_seat]
            if not chunk: continue
            tb = Table(t, [self.players[p] for p in chunk], button=0,
                       max_seat=self.max_seat)
            self.tables[t] = tb
            for i, p in enumerate(chunk):
                self.players[p]['table'] = t
                self.players[p]['seat'] = i

        # ceil(entries/max_seat) 로 마지막 테이블이 1명만 남을 수 있다
        # (예: 100명 9-max = 9x11 + 1). 첫 핸드 전에 균등화하지 않으면
        # 그 한 명만 블라인드를 내지 않고 한 핸드를 쉬게 된다.
        self._balance(notify=False)

    # ---------- 조회 ----------
    def _init_runtime(self, fmt=None, tilt_state=None, rules=None):
        """포맷에서 파생되는 실행 상태를 만든다.

        __init__ 과 역직렬화(live2._load_field) 양쪽에서 부른다.
        복원 쪽이 속성을 수동으로 나열하면 새 속성을 추가할 때마다
        한쪽만 고쳐져 그 경로에서 터진다(실제로 그랬다).
        """
        self.fmt = FM.get(fmt)
        if rules is not None:
            self.format_rules = dict(rules)
            self.fmt.update(self.format_rules)
        self.max_seat = int(self.fmt.get('seats', MAXSEAT))
        if not (2 <= self.max_seat <= FM.MAX_SEATS):
            raise ValueError('잘못된 테이블 좌석 수: %s' % self.max_seat)
        self.payouts = FM.payouts(self.itm, self.fmt['payout_flat'])
        self.field_q = FLD.field_quality(self.entries, self.fmt['buyin_level'])
        self.ctx = CTX.Context()
        self.tilt = DY.Tilt()
        if tilt_state:
            self.tilt.state = dict(tilt_state)
        return self

    def pid_profiles(self):
        """pid → 프로필. **대회 전체**다.

        틸트 감쇠(dynamics.Tilt.decay_all)는 상태에 있는 모든 pid 를 훑는데
        한 핸드가 아는 프로필은 그 테이블 8명분뿐이다. 나머지는 프로필을
        못 찾아 기본 temper 로 감쇠했다 — 사람마다 다른 회복 속도가 죽는다.

        players 의 구성은 대회 중 바뀌지 않고(탈락자도 stack 0 으로 남는다)
        prof 객체도 그대로라 한 번만 만들면 된다. 길이가 달라지면(역직렬화로
        새로 채워진 경우) 다시 만든다.
        """
        m = getattr(self, '_pid_prof', None)
        if m is None or len(m) != len(self.players):
            m = self._pid_prof = {str(p['pid']): p['prof']
                                  for p in self.players.values()}
        return m

    def stamp(self, h):
        """핸드에 대회 문맥을 심는다. 드라이버가 직접 h.xxx = 하지 않는다.

        live / live2 / fieldsim 이 각자 심다가 목록이 어긋나서
        경로마다 다른 기능이 죽어 있었다. 여기 하나로 모은다.
        """
        bb = self.blinds()[1]
        frozen = getattr(self, '_frozen_field', None)
        _fz = frozen if frozen is not None else self.field_snapshot()
        # The frozen field is a common logical round-start baseline. Other
        # tables may have finished by the time this particular hand acts.
        # Never silently relabel that baseline as decision-current.
        snapshot_scope = ('simultaneous_frozen' if frozen is not None
                          else 'decision_current')
        self.ctx.update(
            field_q=self.field_q,
            field_remaining=_fz['remaining'],
            field_itm=self.itm,
            field_avg_stack=_fz['avg_stack'],
            field_stacks=_fz['stacks'],
            field_pid_stacks=_fz['pid_stacks'],
            field_snapshot_id=_fz['epoch_id'],
            field_snapshot_hand_no=_fz['hand_no'],
            field_snapshot_level=_fz['level'],
            field_snapshot_scope=snapshot_scope,
            payouts=self.payouts,
            payout_flat=self.fmt['payout_flat'],
            ante=(bb if self.level >= self.fmt['ante_from'] else 0),
            dyn=self.tilt,
            pid_prof=self.pid_profiles(),
            erosion_per_hand=CTX.erosion(self.hands_per_level,
                                         self.fmt['blind_mult']),
            reentry=self.fmt['reentry'],
            progress=CTX.progress_of(_fz['remaining'], self.entries),
            money_jump=CTX.money_jump_context(
                _fz['remaining'], self.itm, self.payouts),
        )
        self.ctx.apply(h, strict=True)
        # Transient, non-serialized reference to the actual live tournament
        # roster. Read it on each BF consumption, not only at stamp time.
        # No scheduling, player mutation, RNG, or action order changes.
        h._field_epoch_owner = self
        h._field_frozen_epoch_ref = frozen
        return h

    def blinds(self):
        lv = min(self.level, len(BLINDS))
        _, sb, bb = BLINDS[lv-1]
        return sb, bb

    def field_snapshot(self):
        """핸드에 심는 대회 전체 문맥(남은 인원·평균 스택·전체 스택)."""
        rem = self.remaining()
        live = [p for p in self.players.values() if p['stack'] > 0]
        pid_stacks = {p['pid']: p['stack'] for p in live}
        epoch_hand = getattr(self, 'hand_no', None)
        epoch_level = getattr(self, 'level', None)
        return {'remaining': rem,
                'avg_stack': self.entries*self.start_stack / max(1, rem),
                'stacks': tuple(p['stack'] for p in live),
                'pid_stacks': pid_stacks,
                'hand_no': epoch_hand,
                'level': epoch_level,
                'epoch_id': play.icm.field_epoch_id(
                    pid_stacks, epoch_hand, epoch_level)}

    def remaining(self):
        return sum(1 for p in self.players.values() if p['stack'] > 0)

    def hero_table(self):
        return self.tables.get(self.players[self.hero_pid]['table'])

    def total_chips(self):
        return sum(p['stack'] for p in self.players.values())

    def avg_stack(self):
        r = self.remaining()
        return self.total_chips()/max(1, r)

    def hero_rank(self):
        """생존자 중 히어로의 칩 순위."""
        alive = sorted((p['stack'] for p in self.players.values() if p['stack'] > 0),
                       reverse=True)
        mine = self.players.get(self.hero_pid, {}).get('stack', 0)
        if mine <= 0: return None
        return alive.index(mine) + 1 if mine in alive else None

    def chip_leader(self):
        alive = [p['stack'] for p in self.players.values() if p['stack'] > 0]
        return max(alive) if alive else 0

    def status(self):
        r = self.remaining()
        return {'entries': self.entries, 'remaining': r, 'itm': self.itm,
                'to_itm': max(0, r - self.itm), 'bubble': self.itm < r <= self.itm*FLD.Field.BUBBLE_HI,
                'avg': self.avg_stack(), 'tables': len(self.tables),
                'level': self.level, 'rank': self.hero_rank(),
                'leader': self.chip_leader(), 'max_seat': self.max_seat}

    # ---------- 한 핸드 ----------
    # 봇 테이블 기록. 0=끄기, 1=요약, 2=전체
    # telemetry가 켜진 실행 폴더에서는 전체 테이블 판단 근거를 남겨야 하므로
    # 환경변수가 더 낮아도 2를 강제한다. 전략에는 영향을 주지 않는다.
    _telemetry_cfg = os.path.join(D, 'telemetry_config.json')
    BOT_LOG = max(
        int(os.environ.get('T2_BOT_LOG', '1')),
        2 if os.path.exists(_telemetry_cfg) else 0)

    def _log_bot_hand(self, tb, h, run):
        """히어로 테이블 밖의 핸드도 남긴다.

        예전에는 히어로가 앉은 테이블만 아카이브했다. 그래서
        '다른 테이블에서 무슨 일이 있었나'와 봇 행동의 통계 검증이
        불가능했다. 다만 400명 x 50테이블이면 양이 크므로 기본은 요약이다.
        """
        if not self.BOT_LOG:
            return
        res = getattr(run, 'result', None) or {}
        rec = {'hand_no': self.hand_no, 'table': tb.id, 'level': self.level,
               'blinds': list(self.blinds()),
               'button': h.button,
               'pos': {str(k): v for k, v in h.pos.items()},
               'pids': {str(k): v for k, v in getattr(h, 'seat_pid', {}).items()},
               'pot': res.get('pot'), 'how': res.get('how'),
               'winners': res.get('winners'),
               'board': res.get('board'),
               'stacks_before': {
                   str(k): v for k, v in getattr(h, '_start_stacks', {}).items()},
               'stacks': {str(k): v for k, v in h.stacks.items()},
               'compute_ms': getattr(h, '_telemetry_compute_ms', None)}
        if self.BOT_LOG >= 2:
            rec['hole'] = {str(k): v for k, v in h.hole.items()}
            rec['full_log'] = res.get('full_log', [])
            rec['full_action_meta'] = copy.deepcopy(
                getattr(run, 'full_action_meta', []) or [])
            # Read-only audit provenance for preflop-only bot hands.
            # Without this, other-table opens/calls/squeezes that end preflop
            # cannot be traced back to their range/context judgment.
            rec['pf_seed'] = copy.deepcopy(getattr(h, 'pf_seed', {}) or {})
            rec['intents'] = copy.deepcopy(getattr(h, 'intents', []) or [])
            rec['plans'] = copy.deepcopy(getattr(h, 'plans', {}) or {})
            rec['decision_cache'] = copy.deepcopy(getattr(run, 'recorded', []) or [])
            rec['preflop_errors'] = copy.deepcopy(
                getattr(run, 'preflop_errors', []) or [])
            rec['money_jump_obs'] = copy.deepcopy(
                getattr(h, 'money_jump_obs', []) or [])
            rec['reads'] = copy.deepcopy(getattr(h, 'reads_log', []) or [])
            rec['range_fallback_audit'] = copy.deepcopy(
                getattr(h, 'range_fallback_audit', []) or [])
            rec['book_before'] = copy.deepcopy(
                getattr(h, '_telemetry_book_before', {}) or {})
            rec['book_after'] = book_view(
                getattr(h.book, 'd', {}) or {},
                [str(x) for x in (getattr(h, 'seat_pid', {}) or {}).values()])
            rec['tilt_before'] = copy.deepcopy(
                getattr(h, '_telemetry_tilt_before', {}) or {})
            rec['tilt_after'] = copy.deepcopy(
                getattr(h, '_telemetry_tilt_after', {}) or {})
            rec['street_outcomes'] = copy.deepcopy(
                getattr(h, 'street_outcomes', {}) or {})
            rec['uncalled_returns'] = copy.deepcopy(
                getattr(h, 'uncalled_returns', []) or [])
            rec['field_context'] = {
                'remaining': getattr(h, 'field_remaining', None),
                'itm': getattr(h, 'field_itm', None),
                'avg_stack': getattr(h, 'field_avg_stack', None),
                'payout_flat': getattr(h, 'payout_flat', None),
                'progress': getattr(h, 'progress', None),
                'money_jump': copy.deepcopy(getattr(h, 'money_jump', None)),
            }
            rec['result'] = {
                k: copy.deepcopy(v) for k, v in res.items()
                if k != 'full_log'
            }
        try:
            with open(_SP.path_for('bot_log', BOT_SUFFIX, D), 'a',
                      encoding='utf-8') as fp:
                fp.write(json.dumps(
                    _json_keys(rec), ensure_ascii=False, default=str) + '\n')
        except Exception:
            # Telemetry must never turn a valid poker hand into a failed hand.
            # A later round still carries field/player state even if this one
            # rich hand record could not be serialized.
            pass

    def _play_table(self, tb, fast=True, seed=None, return_result=False):
        """봇 전용 테이블 한 핸드. TDA 포지션을 그대로 써서 스택을 갱신한다.

        return_result=True 는 가상시계 선계산기가 이 핸드의 액션 로그로
        실제 가상 소요시간을 계산할 때만 쓴다. 기존 호출은 True/None 계약을 유지한다.
        """
        alive = tb.ordered_alive()
        if len(alive) < 2:
            return None

        layout = tb.hand_layout()
        seats = [tb.seat_of(p['pid']) for p in alive]
        profs = {str(tb.seat_of(p['pid'])): p['prof'] for p in alive}
        stacks = {tb.seat_of(p['pid']): p['stack'] for p in alive}
        sb, bb = self.blinds()

        try:
            if getattr(self, 'book', None) is None:
                self.book = RD.Book()
            # A reserved real player's off-screen seat never uses bot strategy.
            sitout = next((tb.seat_of(p['pid']) for p in alive
                           if p['pid'] in getattr(self, 'sitout_pids', ())), None)
            h = play.Hand(
                seats, profs, stacks, layout['button'], sb, bb, hero=sitout,
                seed=(self.rng.randrange(10**9) if seed is None else seed),
                book=self.book,
                position_map=layout['pos'],
                pre_seats=layout['pre_seats'],
                post_seats=layout['post_seats'],
                sb_seat=layout['sb'],
                bb_seat=layout['bb'])
            h.seat_pid = {tb.seat_of(p['pid']): p['pid'] for p in alive}
            h.table_id = tb.id
            h.table_max_seat = tb.max_seat
            self.stamp(h)
            _pids = [str(p['pid']) for p in alive]
            h._telemetry_tilt_before = {
                pid: copy.deepcopy(self.tilt.state.get(pid, {}))
                for pid in _pids
            }
            h._telemetry_book_before = book_view(
                getattr(h.book, 'd', {}) or {}, _pids)
            run = SE.HandRun(h, timing_ctx=self._timing_ctx())
            _telemetry_t0 = time.perf_counter()
            decision = run.start()
            while sitout is not None and not decision.get('done'):
                decision = run.send('check' if decision.get('tocall', 0) == 0 else 'fold')
            res = run.result or {}
            h._telemetry_compute_ms = round(
                (time.perf_counter() - _telemetry_t0) * 1000.0, 3)
            h._telemetry_tilt_after = {
                pid: copy.deepcopy(self.tilt.state.get(pid, {}))
                for pid in _pids
            }
            for p in alive:
                s = tb.seat_of(p['pid'])
                p['stack'] = int(h.stacks.get(s, p['stack']))
            h.timing_log = run.timing_log      # 시간 규칙 기록(관측용)
            self._log_bot_hand(tb, h, run)
        except Exception as e:
            # 조용히 넘기지 않는다. 예전에는 return None 뿐이라
            # 봇 로직 버그가 필드 전체에서 핸드를 건너뛰게 하고도 드러나지 않았다.
            self.errors.append('%s: %s (테이블 %s, 핸드 %d)'
                               % (type(e).__name__, e, tb.id, self.hand_no))
            if len(self.errors) <= 3:
                self.notes.append('⚠ 핸드 실패 — %s: %s' % (type(e).__name__, e))
            if STRICT:
                raise
            return None
        tb.advance_button()
        tb.hands += 1
        if return_result:
            out = copy.deepcopy(res)
            if getattr(run, 'timing', None):
                out['timing_log'] = list(run.timing_log)
            # 관전(입장 대기) 화면이 이 핸드를 1배속으로 재생할 수 있게 시작 스택을 남긴다.
            # 전략·결과에는 영향이 없는 표시용 값이다.
            out['start_stacks'] = {
                int(k): int(v) for k, v in (getattr(h, '_start_stacks', {}) or {}).items()}
            out['seat_pid'] = {
                int(k): int(v) for k, v in (getattr(h, 'seat_pid', {}) or {}).items()}
            out['button'] = int(getattr(h, 'button', 0) or 0)
            return out
        return True

    def _timing_ctx(self):
        mode = getattr(self, 'timing_mode', 'off')
        if mode not in ('record', 'enforce'):
            return None
        if not hasattr(self, 'time_banks'):
            self.time_banks = {}
        ctx = {'tour_seed': self.seed, 'fmt_key': self.fmt.get('key', 'standard'),
               'banks': self.time_banks, 'enforce': mode == 'enforce',
               # 브레이크 충전 기준 시계: 이 필드(봇 테이블 worker 면 그 테이블)의 활성 플레이 초.
               'clock': getattr(self, 'virtual_play_seconds', None)}
        # 검증 전용: 기본 액션 시간을 짧게 덮어써 타임아웃 경로를 실제로 태운다.
        _bo = os.environ.get('T2_TIMING_TEST_BASE')
        if _bo:
            ctx['base_override'] = float(_bo)
            ctx['fingerprint'] = True
        return ctx

    def plan_others(self):
        """동시 진행용 계획: 테이블 순서대로 이번 라운드 핸드 수와 시드를 미리 뽑는다.

        순차 진행과 같은 건너뛰기 규칙(인원 2 미만, TDA 12-D)과 같은 핸드 수
        추첨을 쓰되, 시드를 결과와 무관하게 미리 뽑는다. 그래서 테이블마다 따로
        (다른 프로세스에서) 돌려도 같은 결과가 나온다.
        """
        ht = self.players[self.hero_pid]['table'] if self.hero_pid in self.players else None
        active_counts = [tb.n() for tb in self.tables.values() if tb.n() >= 2]
        max_n = max(active_counts) if active_counts else 0
        plan = []
        for tid, tb in list(self.tables.items()):
            if tid == ht:
                continue
            n = tb.n()
            if n < 2 or max_n - n >= 3:
                continue
            k = 1
            if n <= 5 and self.rng.random() < 0.45:
                k = 2
            elif n >= 8 and self.rng.random() < 0.20:
                k = 0
            plan.append((tid, [self.rng.randrange(10**9) for _ in range(k)]))
        return plan

    def play_planned(self, tid, seeds):
        """계획된 시드로 한 테이블의 이번 라운드 핸드를 진행한다."""
        tb = self.tables[tid]
        for s in seeds:
            if tb.n() < 2:
                break
            self._play_table(tb, seed=s)

    def step_others(self, settle=True, simultaneous=False, runner=None):
        """히어로 테이블 외 전 테이블을 한 핸드씩(인원 비례로 가감) 돌린다.

        settle=False 면 테이블만 돌리고 탈락 수거·밸런싱은 하지 않는다.
        이 둘은 **히어로 테이블의 최종 결과를 알아야** 한다.
          _collect_busts  busted_order 의 순서가 곧 순위다(rank_of). 다른 테이블
                          탈락을 먼저 넣으면 순위가 바뀐다.
          _balance        히어로를 다른 테이블로 옮길 수 있다. 핸드 진행 중에
                          돌면 그 핸드가 깨진다.
        그래서 '다른 테이블을 미리 돌려두는' 최적화를 하려면 이 둘만 떼어내야 한다.
        기본값은 기존 동작이다. 인자를 안 쓰면 아무것도 바뀌지 않는다.
        """
        if simultaneous:
            # 동시 진행: 모든 테이블이 라운드 시작 시점의 대회 문맥을 본다
            # (실제 대회처럼 서로의 이번 핸드 결과를 모른다). runner 가 있으면
            # 테이블별 계산을 그쪽(예: 여러 프로세스)에 맡긴다.
            plan = self.plan_others()
            self._frozen_field = self.field_snapshot()
            try:
                if runner is None:
                    for tid, seeds in plan:
                        self.play_planned(tid, seeds)
                else:
                    runner(self, plan)
            finally:
                self._frozen_field = None
            if settle:
                self._collect_busts()
                self._balance()
            return
        ht = self.players[self.hero_pid]['table']
        active_counts = [
            tb.n() for tb in self.tables.values()
            if tb.n() >= 2
        ]
        max_n = max(active_counts) if active_counts else 0

        for tid, tb in list(self.tables.items()):
            if tid == ht:
                continue
            n = tb.n()
            if n < 2:
                continue

            # TDA Rule 12-D: 9-handed 기준 '가장 큰 테이블보다 3명 이상
            # 부족'한 테이블은 blinds가 영향을 받는 시점부터 play를 멈춘다.
            # 시뮬레이터는 hand 사이에서만 움직이므로 이 round에서는 건너뛰고,
            # 아래 settle의 _balance가 인원을 복구한 뒤 다음 round에 재개한다.
            if max_n - n >= 3:
                continue

            # 실제 테이블은 인원이 적으면 한 핸드가 빨리 끝날 수 있다.
            # 다만 halt 기준을 넘지 않은 범위에서만 한 round 추가 진행을 허용한다.
            k = 1
            if n <= 5 and self.rng.random() < 0.45:
                k = 2
            elif n >= 8 and self.rng.random() < 0.20:
                k = 0
            for _ in range(k):
                if tb.n() < 2:
                    break
                self._play_table(tb)
        if settle:
            self._collect_busts()
            self._balance()

    # ---------- 파산·밸런싱 ----------
    def _collect_busts(self):
        for p in self.players.values():
            if p['stack'] <= 0 and p['table'] is not None:
                tb = self.tables.get(p['table'])
                if tb and p in tb.players:
                    # stand가 pid의 물리 seat도 지우므로 players에서 빼기 전에 호출.
                    tb.stand(p['pid'])
                    tb.players.remove(p)
                p['table'] = None
                p['seat'] = None
                self.busted_order.append(p['pid'])
                self._forget_busted(p['pid'])

    # ---------- 대회 장부(지연 복원) ----------
    # UI 는 요청마다 상태를 읽어 필드를 복원하지만 장부가 필요한 경우는 핸드
    # 재생·다른 테이블 진행뿐이다. 저장 형태로 받아 두고 처음 쓸 때 한 번 푼다.
    @property
    def book(self):
        b = self.__dict__.get('_book')
        if b is None:
            packed = self.__dict__.pop('_book_packed', None)
            b = RD.Book()
            if packed:
                b.d = RD.unpack_book_d(packed)
            self.__dict__['_book'] = b
            if 'players' in self.__dict__:
                self._apply_book_caps(b)
        return b

    @book.setter
    def book(self, v):
        self.__dict__.pop('_book_packed', None)
        self.__dict__['_book'] = v

    def set_book_packed(self, packed):
        """저장 형태 장부(reads.pack_book_d)를 받아 둔다. 실제 사용 때 푼다."""
        self.__dict__.pop('_book', None)
        self.__dict__['_book_packed'] = packed

    def book_packed(self):
        """저장 형태 장부. 아직 풀지 않았으면 받은 것을 그대로 복사한다."""
        if '_book' not in self.__dict__ and '_book_packed' in self.__dict__:
            return RD.copy_book_d(self.__dict__['_book_packed'] or {})
        return RD.pack_book_d(self.book.d)

    def book_update_packed(self, records):
        """저장 형태 장부 기록 일부를 덮어쓴다(다른 프로세스 결과 합치기)."""
        if not records:
            return
        if '_book' in self.__dict__:
            self.__dict__['_book'].d.update(RD.unpack_book_d(records))
        else:
            # 받아 둔 dict 는 호출자 덤프와 공유될 수 있으므로 바꾸지 않고 새로 만든다.
            pk = dict(self.__dict__.get('_book_packed') or {})
            pk.update(RD.copy_book_d(records))
            self.__dict__['_book_packed'] = pk

    def set_book_caps(self):
        """장부 이력 상한을 봇 관찰자마다 그 기억 창에 맞춘다(히어로는 최대치).

        결과 동일: 관찰자의 추정은 기억 창 시점 스냅숏만 읽는다. 상한이 없으면
        이력이 상대마다 121핸드까지 쌓여 UI 저장 파일이 수 MB 가 된다.
        """
        if '_book' in self.__dict__:
            self._apply_book_caps(self.__dict__['_book'])

    def _apply_book_caps(self, b):
        b.hist_cap = {
            pid: RD.history_cap(p['prof'])
            for pid, p in self.players.items()
            if pid != self.hero_pid and p.get('prof')}

    def _forget_busted(self, pid):
        """탈락자가 관찰자이거나 대상인 장부 기록을 지운다(L161).

        장부가 대회 내내 유지되므로, 다시 쓰일 수 없는 기록(탈락한 사람의 기억,
        탈락한 사람에 대한 기억)을 남기면 크기가 참가자 수의 제곱으로 커진다.
        """
        bk = getattr(self, 'book', None)
        if bk is None or not getattr(bk, 'd', None):
            return
        ps = str(pid)
        for k in [k for k in bk.d if ps in str(k).split('>')]:
            del bk.d[k]

    def _balance(self, notify=True, protected_tid=None):
        """TDA식 테이블 브레이크/밸런싱.

        - Rule 11: broken-table 플레이어는 BTN/SB/BB도 받을 수 있지만
          SB와 BTN 사이 좌석에는 들어가지 않는다. 소프트웨어에서는
          2-step draw와 같은 편향 없는 결과가 되도록 후보 seat를 RNG로 뽑는다.
        - Rule 12-A: 일반 balance는 '다음 BB 예정자'가 이동하며,
          목적지는 BB가 가장 빨리 오는 worst open seat. SB는 절대 목적지가 아니다.
        """
        act = {t: tb for t, tb in self.tables.items() if tb.n() > 0 and t != protected_tid}
        if not act:
            return

        pool_size = (self.remaining() if protected_tid is None
                     else sum(tb.n() for tb in act.values()))
        need_tables = max(1, math.ceil(pool_size/self.max_seat))

        # ---------- 테이블 브레이크 ----------
        while len(act) > need_tables:
            small = min(act.values(), key=lambda x: (x.n(), x.id))
            movers = [p for p in small.players if p['stack'] > 0]
            self.rng.shuffle(movers)
            del self.tables[small.id]
            act = {t: tb for t, tb in self.tables.items() if tb.n() > 0 and t != protected_tid}
            if not act:
                break

            stuck = False
            for m in movers:
                # 인원수가 가장 적은 테이블들의 '허용된 빈 좌석' 전체가 seat pool.
                mn = min(tb.n() for tb in act.values())
                pool = []
                for tgt in sorted(
                        (tb for tb in act.values() if tb.n() == mn),
                        key=lambda x: x.id):
                    tgt.reconcile_next_hand()
                    seats = tgt.broken_open_seats()
                    if not seats:
                        seats = [i + 1 for i, pid in enumerate(tgt.seats)
                                 if pid is None]
                    pool.extend((tgt, s) for s in seats)

                if not pool:
                    # 가장 적은 테이블들이 아직 자리를 비우지 않은 탈락자 때문에 꽉 차 보일 수 있다
                    # (2026-10-28: 100명 연습 게임 202초에 이 경우로 RuntimeError → 게임 정지).
                    # 그때만 빈자리가 있는 다른 테이블까지 넓힌다. 평소 경로(위)는 그대로다.
                    for tgt in sorted(act.values(), key=lambda x: (x.n(), x.id)):
                        tgt.reconcile_next_hand()
                        seats = tgt.broken_open_seats() or [
                            i + 1 for i, pid in enumerate(tgt.seats) if pid is None]
                        pool.extend((tgt, s) for s in seats)
                if not pool:
                    # 옮길 자리가 전혀 없다 — 이번에는 이 테이블을 깨지 않는다(남은 사람은 그대로 앉아 있다).
                    self.tables[small.id] = small
                    stuck = True
                    break

                tgt, seat = self.rng.choice(pool)
                small.stand(m['pid'])
                tgt.players.append(m)
                tgt.sit(m, seat)
                m['table'] = tgt.id
                tgt.reconcile_next_hand()

                if notify and m['pid'] == self.hero_pid:
                    self.hero_moves += 1
                    self.notes.append(
                        '🔄 테이블 브레이크 — 너 자리 이동 (%d번째)'
                        % self.hero_moves)

            if stuck:
                break
            act = {t: tb for t, tb in self.tables.items() if tb.n() > 0 and t != protected_tid}

        # ---------- 인원 균등화 ----------
        for _ in range(24):
            act = {t: tb for t, tb in self.tables.items() if tb.n() > 0 and t != protected_tid}
            if len(act) < 2:
                break
            big = max(act.values(), key=lambda x: (x.n(), -x.id))
            small = min(act.values(), key=lambda x: (x.n(), x.id))
            if big.n() - small.n() <= 1:
                break

            # Rule 12-A: source는 '다음 BB 예정자'.
            mover = big.next_bb_player()
            if mover is None:
                break

            # destination은 SB가 아닌 worst position.
            seat = small.worst_open_seat()
            if seat is None:
                break

            big.players.remove(mover)
            big.stand(mover['pid'])
            big.reconcile_next_hand()

            small.players.append(mover)
            small.sit(mover, seat)
            mover['table'] = small.id
            small.reconcile_next_hand()

            if notify and mover['pid'] == self.hero_pid:
                self.hero_moves += 1
                self.notes.append(
                    '🔄 테이블 밸런싱 — 너 자리 이동 (%d번째)'
                    % self.hero_moves)

        for tb in self.tables.values():
            if tb.n() > 0:
                tb.reconcile_next_hand()

    def advance_level(self):
        clock = getattr(self, 'virtual_play_seconds', None)
        if clock is None:
            new = min(1 + self.hand_no//self.hands_per_level, len(BLINDS))
        else:
            minutes = getattr(self, 'level_minutes', FM.level_minutes(self.fmt.get('key', 'standard')))
            new = min(1 + int(clock // (60 * minutes)), len(BLINDS))
        if new != self.level:
            self.level = new
            sb, bb = self.blinds()
            self.notes.append('⏱ 레벨 %d — %s/%s (%s ante)'
                              % (self.level, f'{sb:,}', f'{bb:,}', f'{bb:,}'))

    def rank_of(self, pid):
        """탈락 시 순위."""
        if pid in self.busted_order:
            idx = self.busted_order.index(pid)
            return self.remaining() + (len(self.busted_order) - idx)
        return self.remaining()
