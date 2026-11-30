"""한 핸드의 화면 재생 타임라인(v2) — 서버가 시각을 만들고 화면은 재생만 한다.

설계: docs/design/TIMER_MOTION_REDESIGN_20261201.md §4

왜 필요한가
-----------
예전에는 "이전 봇 액션이 화면에 나타나는 시각"을 다음 봇 시계의 시작으로 썼다.
액션이 나타난 **뒤에** 진행되는 모션(칩 이동 350ms, 폴드 550ms, 보드 공개 900ms)은
어디에도 들어 있지 않아서, 그 모션이 아직 도는 동안 다음 좌석의 타이머 링이 켜졌다.
화면은 그 구멍을 550ms 대기·추측 링·늦은 링으로 덮으려 했고, 그 보정들이 서로
어긋나 타이머가 꼬였다.

이 모듈의 규칙 하나
-------------------
    다음 이벤트의 시작 >= 이전 이벤트의 시작 + 이전 이벤트의 모션 길이 + GAP

모션 길이는 액션 종류별 상수(`ACTION_MOTION_MS`)이고, CSS 애니메이션 길이와
같아야 한다(`ui/tools/verify_motion_constants.py` 가 둘을 비교한다). 그래서
"모션 완료 → 다음 시계 시작"이 화면의 눈금이 아니라 산술로 보장된다.

두 가지 생산자가 같은 프레임 형식을 쓴다.
  - `HandClock.stamp`  : 진행 중인 핸드(사람 테이블)의 봇 이벤트에 절대 시각을 찍는다.
  - `spectate_frames`  : 이미 끝난 봇 테이블 한 핸드를 1배속 관전용 프레임으로 만든다.
"""
import timing as TMG

SCHEMA = 2

# ---------- 모션 상수 (style.css 와 같아야 한다) ----------
CHIP_MOVE_MS = 350        # style.css .chips transition (left/top .35s)
FOLD_MS = 550             # --fold-anim
DEAL_MS = 500             # --deal-anim (카드가 좌석에 닿는 시간)
FLIP_MS = 520             # --flip-anim (쇼다운 공개)
STREET_MOTION_MS = 900    # 보드 공개 + 칩 수거 (FLIP_MS + CHIP_MOVE_MS 여유)
RESULT_MOTION_MS = 2000   # 결과 표시(카드 수거 전)
# 액션 하나가 화면에서 끝나는 시간. 다음 차례 시계는 이 시간 뒤에 켜진다.
ACTION_MOTION_MS = {
    'fold': FOLD_MS,
    'check': CHIP_MOVE_MS,
    'call': CHIP_MOVE_MS,
    'bet': CHIP_MOVE_MS,
    'raise': CHIP_MOVE_MS,
    'allin': CHIP_MOVE_MS,
}
DEFAULT_ACTION_MOTION_MS = CHIP_MOVE_MS
# 액션과 다음 시계 사이의 호흡. 0 이면 모션이 끝나는 순간 다음 링이 켜져 딱 붙어 보인다.
GAP_MS = 200

DEAL_TOTAL_MS = int(round(TMG.DEAL_SECONDS * 1000))
# 한 핸드의 프레임 상한(방어). 비정상 로그가 와도 상태 파일이 커지지 않는다.
MAX_FRAMES = 600


def action_motion_ms(action):
    return ACTION_MOTION_MS.get(action, DEFAULT_ACTION_MOTION_MS)


def _frame(kind, at, ms, **extra):
    f = {'kind': kind, 'at': int(round(at)), 'ms': int(round(ms))}
    f['end'] = f['at'] + f['ms']
    f.update(extra)
    return f


class HandClock:
    """핸드 하나의 재생 커서. 모든 시각은 이 커서에서만 파생한다.

    cursor 는 "다음 이벤트가 시작할 수 있는 가장 이른 시각"이다. 이벤트를 찍을 때
    cursor 를 그 이벤트의 '끝(모션까지)' + GAP 으로 옮기므로, 다음 이벤트는
    이전 모션이 끝난 뒤에만 시작한다. 이 불변식이 이 클래스의 계약이다.
    """

    def __init__(self, start, hand_no=None, deal=False):
        self.start = self.cursor = float(start)
        self.hand_no = hand_no
        self.frames = []
        if deal:
            # 딜·블라인드 기계 시간 동안은 아무도 고민하지 않는다.
            self._add(_frame('deal', 0, DEAL_TOTAL_MS, at_ms=int(round(self.start * 1000))))
            self.cursor = self.start + DEAL_TOTAL_MS / 1000.0

    # ---------- 프레임 추가 ----------
    def _add(self, frame):
        frame['i'] = len(self.frames) + 1
        if len(self.frames) < MAX_FRAMES:
            self.frames.append(frame)
        return frame

    def _at_ms(self, at_sec):
        return int(round(at_sec * 1000))

    def stamp(self, event):
        """세션의 봇 이벤트에 절대 시각과 프레임을 찍는다(전략과 무관, 관측만).

        봇 이벤트의 `timing` 은 그 결정의 실제 흐른 시간(elapsed)과 시계 값이다.
        """
        if event.get('kind') == 'bot_turn':
            # 판단 계산 전에 보내는 '시계 시작' 알림. 커서는 그대로다.
            t = event.get('timing')
            if t:
                started = self.cursor
                base = float(t['base'])
                bank = float(t.get('bank_before') or 0.0)
                event['clock_started_ms'] = self._at_ms(started)
                event['base_deadline_ms'] = self._at_ms(started + base)
                event['bank_deadline_ms'] = self._at_ms(started + base + bank)
                self._add(_frame('clock', (started - self.start) * 1000.0, 0,
                                 seat=event.get('seat'), street=event.get('street'),
                                 base_ms=int(round(base * 1000)),
                                 bank_ms=int(round(bank * 1000)),
                                 at_ms=self._at_ms(started),
                                 base_deadline_ms=event['base_deadline_ms'],
                                 bank_deadline_ms=event['bank_deadline_ms']))
            return event

        if event.get('kind') == 'street':
            at = self.cursor
            event['at_ms'] = self._at_ms(at)
            event['motion_ms'] = STREET_MOTION_MS
            event['ends_ms'] = self._at_ms(at + STREET_MOTION_MS / 1000.0)
            # 다음 시계는 보드 공개 모션이 끝난 뒤에 켜진다.
            self.cursor = at + (STREET_MOTION_MS + GAP_MS) / 1000.0
            self._add(_frame('street', (at - self.start) * 1000.0, STREET_MOTION_MS,
                             street=event.get('street'), board=list(event.get('board') or []),
                             at_ms=event['at_ms']))
            return event

        t = event.get('timing')
        if t:
            started = self.cursor
            elapsed = float(t['elapsed'])
            act = started + elapsed
            base = float(t['base'])
            bank = float(t.get('bank_before') or 0.0)
            motion = action_motion_ms(event.get('action'))
            event['clock_started_ms'] = self._at_ms(started)
            event['act_at_ms'] = self._at_ms(act)
            event['base_deadline_ms'] = self._at_ms(started + base)
            event['bank_deadline_ms'] = self._at_ms(started + base + bank)
            event['motion_ms'] = motion
            event['ends_ms'] = self._at_ms(act + motion / 1000.0)
            self._add(_frame('action', (act - self.start) * 1000.0, motion,
                             seat=event.get('seat'), street=event.get('street'),
                             action=event.get('action'), amount=int(event.get('amount') or 0),
                             board=list(event.get('board') or []),
                             elapsed_ms=int(round(elapsed * 1000)),
                             clock_started_ms=event['clock_started_ms'],
                             act_at_ms=event['act_at_ms'],
                             base_deadline_ms=event['base_deadline_ms'],
                             bank_deadline_ms=event['bank_deadline_ms']))
            # 다음 차례의 시계는 이 액션의 모션까지 끝난 뒤에 켜진다.
            self.cursor = act + (motion + GAP_MS) / 1000.0
        return event

    def hero(self, base, bank, now):
        """HERO 차례 프레임. 버튼이 뜨는 순간이 곧 시계 0 이다."""
        at = max(float(now), self.cursor)
        started = at
        frame = _frame('hero', (at - self.start) * 1000.0, 0,
                       base_ms=int(round(float(base) * 1000)),
                       bank_ms=int(round(float(bank) * 1000)),
                       at_ms=self._at_ms(started),
                       base_deadline_ms=self._at_ms(started + float(base)),
                       bank_deadline_ms=self._at_ms(started + float(base) + float(bank)))
        self._add(frame)
        self.cursor = at
        return frame

    def payload(self, now=None):
        """응답에 싣는 타임라인. 절대 ms 와 t0 기준 상대 at 을 함께 준다."""
        return {'schema': SCHEMA, 'hand_no': self.hand_no,
                't0': self._at_ms(self.start),
                'server_now_ms': None if now is None else self._at_ms(now),
                'frames': [dict(f) for f in self.frames]}


# ---------- 관전(대기)용: 이미 끝난 봇 테이블 핸드 ----------
_STREET_BOARD_N = {'preflop': 0, 'flop': 3, 'turn': 4, 'river': 5}
_STREET_ORDER = ('preflop', 'flop', 'turn', 'river')


def spectate_frames(hand, start_seconds):
    """기록된 봇 테이블 한 핸드를 1배속 관전 타임라인으로 바꾼다.

    `hand['timing']` 은 그 결정의 (seat, street, elapsed, base, bank_before) 목록이다.
    기록이 없으면 최소 고민 시간(1.5초)으로 둔다 — 시간을 지어내지 않고, 엔진이 실제로
    쓴 값이 있으면 그것을 그대로 쓴다.
    """
    clock = HandClock(start_seconds, hand_no=hand.get('hand_no'), deal=True)
    log = hand.get('full_log') or []
    timing = list(hand.get('timing') or [])
    ti = 0
    street = 'preflop'
    board = list(hand.get('board') or [])
    for row in log:
        try:
            st_name, seat, action, amount = row[0], int(row[1]), row[2], int(row[3] or 0)
        except (TypeError, ValueError, IndexError):
            continue
        if st_name != street and st_name in _STREET_BOARD_N:
            # 보드 공개는 액션과 독립된 모션이다(칩 수거 포함).
            street = st_name
            reveal = _STREET_BOARD_N[street]
            clock.stamp({'kind': 'street', 'street': street, 'board': board[:reveal]})
        elapsed, base, bank = 1.5, float(TMG.action_seconds('standard')), 0.0
        while ti < len(timing):
            t = timing[ti]
            ti += 1
            if int(t.get('seat', -1)) == seat and str(t.get('street')) == street:
                elapsed = max(0.0, float(t.get('elapsed') or 0.0))
                base = float(t.get('base') or base)
                bank = float(t.get('bank_before') or 0.0)
                break
        clock.stamp({'kind': 'bot_action', 'street': street, 'seat': seat,
                     'action': action, 'amount': amount,
                     'timing': {'elapsed': elapsed, 'base': base, 'bank_before': bank}})
    clock._add(_frame('result', (clock.cursor - clock.start) * 1000.0, RESULT_MOTION_MS,
                      at_ms=int(round(clock.cursor * 1000)),
                      winners=list(hand.get('winners') or []),
                      showdown=bool(hand.get('showdown')),
                      shown_hole={int(k): list(v) for k, v in (hand.get('shown_hole') or {}).items()}))
    return clock


def spectate_duration_ms(hand):
    """그 핸드의 관전 재생 길이(ms). t0 없이 길이만 필요할 때."""
    return spectate_frames(hand, 0.0).cursor * 1000.0


# ---------- 불변식 검사(서버·검사기 공용) ----------
def violations(frames):
    """프레임 목록이 이 모듈의 계약을 지키는지 검사해 위반 문장 목록을 돌려준다.

    계약:
      1. `at` 은 음수가 아니고 단조 증가한다.
      2. 다음 프레임은 이전 프레임의 모션(`end`) 뒤에 시작한다. (GAP 은 `at` 에 이미 포함)
      3. clock 프레임은 base_end/bank_end 를 갖고, 같은 좌석의 action 은 그 시계 안에서 일어난다.
      4. clock 프레임의 시작은 직전 액션의 모션 완료 이후다 — 링은 앞 모션과 겹치지 않는다.
    """
    bad = []
    prev = None
    clock_for = {}          # seat -> 그 좌석의 마지막 시계 프레임
    for f in frames or []:
        kind = f.get('kind')
        at = float(f.get('at') or 0)
        if at < 0:
            bad.append('frame %s: 음수 at' % f.get('i'))
        if prev is not None:
            if at + 1e-6 < float(prev.get('at') or 0):
                bad.append('frame %s: at 이 역행(%s < %s)'
                           % (f.get('i'), at, prev.get('at')))
            # 이 한 줄이 '이전 모션 완료 → 다음 타이머'의 보장이다.
            if at + 1e-6 < float(prev.get('end') or 0):
                bad.append('frame %s(%s): 이전 모션 종료 %s 전에 시작(at=%s)'
                           % (f.get('i'), kind, prev.get('end'), at))
        if kind in ('clock', 'hero'):
            if float(f.get('base_ms') or 0) <= 0:
                bad.append('frame %s: 기본 시간이 없음' % f.get('i'))
            if float(f.get('bank_ms') or 0) < 0:
                bad.append('frame %s: 음수 타임뱅크' % f.get('i'))
            if kind == 'clock':
                clock_for[int(f.get('seat', -1))] = f
        if kind == 'action':
            start = f.get('clock_started_ms')
            act = f.get('act_at_ms')
            if start is not None and act is not None:
                if act + 1 < start:
                    bad.append('frame %s: 행동이 시계 시작 전' % f.get('i'))
                if abs((start + float(f.get('elapsed_ms') or 0)) - act) > 2:
                    bad.append('frame %s: act_at != clock_start + elapsed' % f.get('i'))
                bank_end = f.get('bank_deadline_ms')
                if bank_end is not None and act > bank_end + 1:
                    bad.append('frame %s: 행동이 타임뱅크 종료 뒤' % f.get('i'))
                cf = clock_for.pop(int(f.get('seat', -1)), None)
                if cf is not None and abs(float(cf.get('at_ms') or 0) - start) > 1:
                    bad.append('frame %s: 행동의 시계 시작이 clock 프레임과 다름'
                               % f.get('i'))
        prev = f
    return bad
