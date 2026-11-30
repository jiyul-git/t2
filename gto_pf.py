"""GTO 계산기 프리플랍 기준(4~100bb) — 프리플랍 판단의 **기준(reference)** 층.

데이터: data/gto_pf/pushfold_v1.json (tools/gto_pf_build.py 가 GTO 브랜치의
pf4/6/8(2026-10-31)/10/15/20/25 와 s30/s40/s60/s100 기록에서 만든다). 9맥스, 안테 합계 1bb, 전원 같은 스택, 칩 EV,
등급 quick(빠른 값). 사용자 결정 2026-10-19: 계산한 레인지를 T2 기준으로 쓴다.

이 모듈은 '레귤러가 공부한 답'만 돌려준다. 사람이 그 답을 얼마나 따르는가
(차트 지식), ICM/버블 체감, 성향 이탈은 preflop.py 가 정한다.

조회 규칙
  - 스택: 유효 스택(bb, 핸드 시작 기준). 가장 얕은 버킷 4bb(-0.25) 미만이면 None(기존 경로).
    4·6·8bb(2026-10-31)는 올인/폴드 트리라 첫 진입·단독 올인 콜만 있다(오픈·3벳 표는 10~15bb 부터).
    가장 깊은 버킷(100bb)보다 깊으면 그 버킷 값을 쓴다(사용자 결정 2026-10-26:
    standard 시작 150bb 는 100bb 로 대체 — 평균이 100bb 를 넘는 것은 L1 뿐이다).
    버킷 사이는 선형 보간(40~60 사이는 두 버킷의 직선 보간). 한쪽 버킷에 노드가 없으면 None.
  - 좌석: 6~9인 테이블은 '뒤에 남은 인원'이 같은 9맥스 자리로 옮긴다.
    SB/BB 는 그대로. 5인 이하는 None. dead button 이름표(산 사람+1/+2)도 같은 규칙(pos9).
  - 노안테: 안테 표로 근사한다(사용자 결정 2026-10-31, covered 참고).
"""
import json, os

_D = os.path.dirname(os.path.abspath(__file__))
_PATH = os.path.join(_D, 'gto_pf_data.json')   # 실행 폴더에 pf_rank.json 처럼 평평하게 복사된다
_DATA = None
_IDX = None

PRE9 = ['UTG', 'UTG+1', 'UTG+2', 'LJ', 'HJ', 'CO', 'BTN', 'SB', 'BB']
SEATS_OK = (6, 7, 8, 9)
RV = {r: i + 2 for i, r in enumerate('23456789TJQKA')}


def _load():
    global _DATA, _IDX
    if _DATA is None:
        _DATA = json.load(open(_PATH, encoding='utf-8'))
        _IDX = {c: i for i, c in enumerate(_DATA['classes'])}
    return _DATA


def hand_class(c):
    """홀카드 2장 → 'AKs' / 'AKo' / 'AA'. preflop.cls 와 같은 표기."""
    v = sorted([c[0][0], c[1][0]], key=lambda x: -RV[x])
    if c[0][0] == c[1][0]:
        return v[0] + v[1]
    return v[0] + v[1] + ('s' if c[0][1] == c[1][1] else 'o')


def pos9(pos, seats):
    """좌석 수가 다른 테이블의 자리를 뒤 인원이 같은 9맥스 자리로.

    seats 는 산 사람 수다(session: len(h.seats)). 토너먼트 경로(fieldsim.hand_layout,
    TDA dead button)는 BTN·SB 마커가 빈 자리면 그 빈 자리까지 센 좌석 수(산 사람 +1/+2)의
    이름표에서 BTN/SB 만 뺀 이름을 붙인다. 그래서 8명에 'UTG+2', 7명에 'UTG+1', 6명에 'LJ'
    처럼 orders(seats) 에 없는 이름이 온다(2026-10-31 발견, 1000핸드당 ~220 결정에서 조회가 꺼졌다).
    그 이름은 그 이름이 나온 이름표(seats+1, seats+2)에서 같은 규칙(뒤 인원 → 9맥스 자리)으로 옮긴다.
    orders(seats) 에 있는 이름은 예전과 똑같이 옮긴다. 5인 이하는 그대로 범위 밖.
    """
    if pos in ('SB', 'BB'):
        return pos
    if int(seats) not in SEATS_OK:
        return None
    import table as _TB
    pre = None
    for n in (int(seats), int(seats) + 1, int(seats) + 2):   # 산 사람 수 → dead 마커 1·2개
        if n > len(PRE9):
            break
        cand = _TB.orders(n)[1]
        if pos in cand:
            pre = cand
            break
    if pre is None:
        return None
    behind = len(pre) - 1 - pre.index(pos)          # 뒤에 남은 인원(블라인드 포함)
    i = len(PRE9) - 1 - behind
    return PRE9[i] if 0 <= i < len(PRE9) - 2 else None


EDGE_BB = 0.25      # 경계 허용폭: 10bb/25bb 시작 스택이 안테·소수점으로 살짝 벗어나는 것


def covered(eff_bb, seats, ante):
    """기준 범위 안인가. ante 는 보지 않는다(근사).

    노안테 근사(사용자 결정 2026-10-31): 표는 안테 합계 1bb 로 풀었다. 노안테 레벨은 토너먼트
    초반 몇 핸드뿐이라 따로 풀지 않고 안테 표를 그대로 쓴다. 팟이 1bb 작아 실제 GTO 보다
    조금 넓게(특히 첫 진입·스틸) 친다 — 정확한 값이 아니라 근사다. 스택 버킷·인원 조건은 그대로.
    ante 인자는 호출 쪽 호환으로 남긴다.
    """
    d = _load()
    b = d['buckets']
    return (int(seats) in SEATS_OK and eff_bb is not None
            and b[0] - EDGE_BB <= float(eff_bb))


NEAREST_FROM_BB = 30   # 이 스택 이상에서는 한쪽 버킷만 있어도 가장 가까운 기록 버킷을 그대로 쓴다(근사)
# 근사를 허용하는 표. vs_3bet(4벳=올인만)·vs_3bjam·vs_jam 은 위쪽 끝을 일부러 막아 둔 표라 넣지 않는다
# (60bb 초과 3벳 받은 4벳은 100bb 트리에 작은 4벳이 있어 올인만 표를 쓰면 틀린다 — 10-20 결정).
# vs_3bet_full(3벳 받은 오프너)도 넣지 않는다: 옆 버킷 대용 오차가 폴드 4.5~22.7%p(10bb 차이에서도)로 커서.
NEAREST_TABLES = ('first_in', 'vs_open', 'vs_open_full', 'vs_open_full_o25', 'vs_limp_full')


def _nearest(table, key, eff_bb):
    """보간할 양쪽 버킷 중 한쪽 기록이 없을 때 쓸 버킷. 없으면 None(공개 차트 gto.py 로).

    - 30bb 이상(2026-11-30 사용자 결정 "지금은 근사로 쓰고 계산 끝날 때마다 채운다"):
      그 키가 있는 버킷 중 가장 가까운 것(30bb 이상 버킷만). 근거 — 같은 방법(quick) 표끼리
      옆 버킷을 그대로 쓴 오차(BB 수비, 콤보 가중 패별 빈도차)가 0.3~5.2%p(30→40, 40→60,
      60→100bb)인데 공개 차트는 수비 폭만으로도 15~24%p 벗어났다. docs/STATUS.md 4-0.
    - 30bb 미만: 예전 규칙(10-24) 그대로 그 버킷 ±EDGE_BB(0.25bb) 안에서만. 짧은 스택은
      올인 위주라 성질이 달라서 측정하지 않았다."""
    d = _load()
    x = float(eff_bb)
    have = [bv for bv in d['buckets'] if key in (d.get(table, {}).get(str(bv)) or {})]
    for bv in have:
        if abs(x - bv) <= EDGE_BB:
            return bv
    far = [bv for bv in have if bv >= NEAREST_FROM_BB]
    if table in NEAREST_TABLES and x >= NEAREST_FROM_BB - EDGE_BB and far:
        return min(far, key=lambda bv: (abs(x - bv), bv))
    return None


def _interp(table, key, eff_bb, pick):
    """버킷 사이 선형 보간. pick(entry) → 169 리스트 또는 None."""
    d = _load()
    b = d['buckets']
    if table not in d:
        return None
    x = max(b[0], min(b[-1], float(eff_bb)))
    hi = next(i for i, v in enumerate(b) if v >= x)
    lo = max(0, hi - 1) if b[hi] > x else hi
    ea = (d[table].get(str(b[lo])) or {}).get(key)
    eb = (d[table].get(str(b[hi])) or {}).get(key)
    if ea is None or eb is None:
        nb = _nearest(table, key, eff_bb)
        if nb is None:
            return None
        ea = eb = d[table][str(nb)][key]
        lo = hi
    va, vb = pick(ea), pick(eb)
    if va is None and vb is None:
        return None
    va = va or [0.0] * len(d['classes'])
    vb = vb or [0.0] * len(d['classes'])
    t = 0.0 if hi == lo else (x - b[lo]) / (b[hi] - b[lo])
    return va, vb, t


def _at(trip, hand):
    if trip is None:
        return None
    va, vb, t = trip
    i = _IDX[hand_class(hand)]
    return max(0.0, min(1.0, va[i] + t * (vb[i] - va[i])))


def first_in(pos, seats, eff_bb, hand, ante=True):
    """첫 진입 {'jam','open','limp','fold'} 확률. 범위 밖이면 None."""
    if not covered(eff_bb, seats, ante):
        return None
    p = pos9(pos, seats)
    if p is None or p == 'BB':
        return None
    trips = {k: _interp('first_in', p, eff_bb, lambda e, k=k: e.get(k))
             for k in ('jam', 'open', 'limp')}
    if all(v is None for v in trips.values()):
        return None
    g = {k: (_at(v, hand) or 0.0) for k, v in trips.items()}
    s = sum(g.values())
    if s > 1.0:
        g = {k: v / s for k, v in g.items()}
    g['fold'] = max(0.0, 1.0 - sum(g.values()))
    return g


def call_vs_jam(jammer_pos, def_pos, seats, eff_bb, hand, ante=True):
    """앞 전원 폴드 뒤 단독 올인에 콜할 확률. 범위 밖이면 None."""
    if not covered(eff_bb, seats, ante):
        return None
    a, b = pos9(jammer_pos, seats), pos9(def_pos, seats)
    if a is None or b is None:
        return None
    return _at(_interp('vs_jam', a + '>' + b, eff_bb, lambda e: e), hand)


def call_vs_3bet_jam(opener_pos, jammer_pos, seats, eff_bb, hand, ante=True):
    """오픈 후 3벳 올인을 받은 오프너가 콜할 확률. 범위 밖이면 None."""
    if not covered(eff_bb, seats, ante):
        return None
    a, b = pos9(opener_pos, seats), pos9(jammer_pos, seats)
    if a is None or b is None:
        return None
    return _at(_interp('vs_3bjam', a + '>' + b, eff_bb, lambda e: e), hand)


def aggr_vs_open(opener_pos, def_pos, seats, eff_bb, hand, ante=True):
    """단독 오픈을 받은 자리의 공격 확률 {'jam','r3'}(3벳 올인, 일반 3벳).

    콜/폴드는 돌려주지 않는다 — 플랍 팟을 간이 모델로 매긴 값이라 교정 전까지
    기존 판단이 맡는다. 범위 밖이면 None.
    """
    if not covered(eff_bb, seats, ante):
        return None
    a, b = pos9(opener_pos, seats), pos9(def_pos, seats)
    if a is None or b is None:
        return None
    key = a + '>' + b
    jam = _at(_interp('vs_open', key, eff_bb, lambda e: e.get('jam')), hand)
    r3 = _at(_interp('vs_open', key, eff_bb, lambda e: e.get('r3')), hand)
    if jam is None and r3 is None:
        return None
    return {'jam': jam or 0.0, 'r3': r3 or 0.0}


# 플랫콜 루프는 기록마다 정해진 오픈 크기(BTN·CO·HJ 2.0bb, SB 3.0bb)로 풀었다. 실제 오픈이
# 그 크기의 0.9~1.25배(2.0bb → 1.8~2.5bb, 3.0bb → 2.7~3.75bb) 안일 때만 쓴다. 밖이면 기존 경로.
FULL_OPEN_RATIO = (0.9, 1.25)


def _full_open(table, key, eff_bb, hand, open_bb):
    """한 오픈 크기 표에서 {'fold','call','r3','jam'}(합 1) 과 그 표의 오픈 크기. 없거나 창 밖이면 None.
    open_bb=None 이면 창을 보지 않는다(두 크기 사이 보간용)."""
    d = _load()
    if not d.get(table):
        return None
    sizes = [e[key].get('open_bb', 2.0) for e in d[table].values() if key in e]
    if not sizes or (open_bb is not None and not all(
            FULL_OPEN_RATIO[0] * s <= float(open_bb) <= FULL_OPEN_RATIO[1] * s for s in sizes)):
        return None
    g = {k: _at(_interp(table, key, eff_bb, lambda e, k=k: e.get(k)), hand)
         for k in ('fold', 'call', 'r3', 'jam')}
    if any(v is None for v in g.values()):
        return None
    s = sum(g.values())
    return ({k: v / s for k, v in g.items()}, sizes[0]) if s > 0 else None


def defend_vs_open(opener_pos, def_pos, seats, eff_bb, hand, open_bb, ante=True):
    """단독 오픈을 받은 수비자의 전체 응답 {'fold','call','r3','jam'}.

    플랫콜 루프로 보정된 자리(vs_open_full)만. 양쪽 버킷(예: 30·40)에 모두 있어야
    하고(한쪽만 있으면 None), 오픈 크기가 기록의 오픈 크기 × FULL_OPEN_RATIO 안이어야 한다.
    오픈 2.5bb 기록(vs_open_full_o25, 2026-10-25)이 있으면 실제 오픈 크기로 두 크기 사이를
    직선 보간한다(2.0 이하는 2.0 기록, 2.5 이상은 2.5 기록). 한쪽만 쓸 수 있으면 그쪽만.
    """
    if not covered(eff_bb, seats, ante) or open_bb is None:
        return None
    a, b = pos9(opener_pos, seats), pos9(def_pos, seats)
    if a is None or b is None:
        return None
    key = a + '>' + b
    o = float(open_bb)
    lo = _full_open('vs_open_full', key, eff_bb, hand, None)
    hi = _full_open('vs_open_full_o25', key, eff_bb, hand, None)
    if lo and hi and lo[1] < hi[1] and lo[1] <= o <= hi[1]:
        (gl, sl), (gh, sh) = lo, hi
        t = (o - sl) / (sh - sl)
        return {k: (1 - t) * gl[k] + t * gh[k] for k in gl}
    for tbl in ('vs_open_full', 'vs_open_full_o25'):        # 두 크기 밖: 창 안의 가까운 한쪽
        g = _full_open(tbl, key, eff_bb, hand, o)
        if g:
            return g[0]
    return None


def jam_vs_3bet(opener_pos, threebettor_pos, seats, eff_bb, hand, ante=True):
    """오픈 후 일반 3벳을 받은 오프너의 4벳(올인) 확률. 범위 밖이면 None.

    s30~s60 트리의 4벳은 올인뿐이다. 60bb 에서도 작은 4벳은 없다(사용자 승인 2026-10-20:
    60bb 도 올인·3벳·4벳 판단만 같은 방식으로 연결). 100bb 트리는 작은 4벳이 있어 이 표에
    넣지 않는다 — 60bb 초과에서는 None(기존 판단)."""
    if not covered(eff_bb, seats, ante):
        return None
    a, b = pos9(opener_pos, seats), pos9(threebettor_pos, seats)
    if a is None or b is None:
        return None
    return _at(_interp('vs_3bet', a + '>' + b, eff_bb, lambda e: e.get('jam')), hand)


# 3벳 받은 오프너의 전체 응답(서브게임 기록, 2026-10-24 연결). 기록마다 3벳 크기가 정해져 있다
# (블라인드 3벳 4.0x = 8bb, BTN 3벳 3.0x = 6bb). 실제 3벳이 그 크기의 0.9~1.25배 안일 때만 쓴다.
FULL_3BET_RATIO = (0.9, 1.25)


def _at_masked(trip, hand):
    """_at 과 같지만, 기록에 그 클래스가 없으면(null — 그 자리에 도착하지 않는 패) None."""
    if trip is None:
        return None
    va, vb, t = trip
    i = _IDX[hand_class(hand)]
    if va[i] is None or vb[i] is None:
        return None
    return max(0.0, min(1.0, va[i] + t * (vb[i] - va[i])))


def defend_vs_3bet(opener_pos, threebettor_pos, seats, eff_bb, hand, threebet_bb, ante=True):
    """오픈 후 일반 3벳을 받은 오프너의 전체 응답 {'fold','call','r4','jam'}.

    vs_3bet_full 에 있는 짝만. 버킷 사이는 양쪽 기록이 모두 있어야 하고, 3벳 크기가 기록의
    크기 × FULL_3BET_RATIO 안이어야 하며, 그 패가 기록에 있어야 한다(없으면 None = 기존 판단).
    """
    if not covered(eff_bb, seats, ante) or threebet_bb is None:
        return None
    a, b = pos9(opener_pos, seats), pos9(threebettor_pos, seats)
    if a is None or b is None:
        return None
    d = _load()
    full = d.get('vs_3bet_full') or {}
    key = a + '>' + b
    # 크기 검사는 보간에 실제로 쓰는 두 버킷 기록만 본다(2026-10-28). 60bb 기록은 오픈 2.5 기준이라
    # 3벳이 10bb 로 30·40bb(8bb)와 다르다 — 모든 버킷을 보면 30·40bb 조회까지 꺼진다.
    bk = d['buckets']
    x = max(bk[0], min(bk[-1], float(eff_bb)))
    hi = next(i for i, v in enumerate(bk) if v >= x)
    lo = max(0, hi - 1) if bk[hi] > x else hi
    used = [full.get(str(bk[i])) or {} for i in {lo, hi}]
    sizes = [e[key]['threebet_bb'] for e in used if key in e]
    if len(sizes) < len({lo, hi}):                 # 한쪽이 비면 _nearest 버킷 그대로(_interp 와 같은 규칙)
        nb = _nearest('vs_3bet_full', key, eff_bb)
        sizes = [full[str(nb)][key]['threebet_bb']] if nb is not None else []
        if not sizes:
            return None
    if not all(FULL_3BET_RATIO[0] * s <= float(threebet_bb) <= FULL_3BET_RATIO[1] * s
                            for s in sizes):
        return None
    g = {k: _at_masked(_interp('vs_3bet_full', key, eff_bb, lambda e, k=k: e.get(k)), hand)
         for k in ('fold', 'call', 'r4', 'jam')}
    if any(v is None for v in g.values()):
        return None
    s = sum(g.values())
    return {k: v / s for k, v in g.items()} if s > 0 else None


def defend_vs_limp(seats, eff_bb, hand, ante=True):
    """SB 가 림프하고 BB 차례(나머지 전원 폴드)일 때 BB 의 {'check','raise'} 와 레이즈 크기.

    vs_limp_full 만(30·40bb). 버킷 사이는 양쪽 기록이 모두 있어야 한다. 범위 밖이면 None.
    """
    if not covered(eff_bb, seats, ante):
        return None
    d = _load()
    if not d.get('vs_limp_full'):
        return None
    g = {k: _at(_interp('vs_limp_full', 'SB>BB', eff_bb, lambda e, k=k: e.get(k)), hand)
         for k in ('check', 'raise')}
    if any(v is None for v in g.values()):
        return None
    s = sum(g.values())
    if s <= 0:
        return None
    sizes = [e['SB>BB']['raise_bb'] for e in d['vs_limp_full'].values() if 'SB>BB' in e]
    out = {k: v / s for k, v in g.items()}
    out['raise_bb'] = max(sizes) if sizes else 3.5
    return out
