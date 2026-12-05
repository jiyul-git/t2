import random
import math
import zlib as _zlib
import bot
import preflop as pf

ALL = bot._ALLCOMBOS

_SORTED = sorted(ALL, key=lambda c: pf.legacy_preflop_order_percentile(list(c)))


# ---------- weighted-range representation / legacy boundary ----------
#
# Canonical weighted form:
#     {('As', 'Kd'): 1.0, ('Qh', 'Qs'): 0.35, ...}
#
# Weight is relative probability mass, not a normalized probability.  A common
# scale factor is irrelevant.  Legacy list/set ranges remain accepted during
# migration and are interpreted as one unit of mass per occurrence.
#
# IMPORTANT: legacy_range() refuses non-uniform weights.  That fail-closed rule
# prevents a future weighted posterior from being silently flattened by an old
# list-only consumer.

def _range_combo(combo):
    """One combo -> stable 2-card tuple without reordering the two cards."""
    if not isinstance(combo, (list, tuple)) or len(combo) != 2:
        raise ValueError('invalid range combo: %r' % (combo,))
    a, b = combo
    if not isinstance(a, str) or not isinstance(b, str):
        raise ValueError('invalid range combo cards: %r' % (combo,))
    if a == b:
        raise ValueError('duplicate card in combo: %r' % (combo,))
    return (a, b)


def weighted_range(rng):
    """Return canonical combo->mass mapping.

    - legacy iterable: every occurrence contributes mass 1.0;
      duplicates are aggregated rather than silently discarded.
    - dict: positive finite masses are copied; zero mass is omitted.
    - None/empty: {}.

    The function does not normalize mass.  Consumers divide by range_mass()
    when a probability is required.
    """
    if not rng:
        return {}

    out = {}
    items = rng.items() if isinstance(rng, dict) else ((c, 1.0) for c in rng)
    for combo, raw_w in items:
        c = _range_combo(combo)
        try:
            w = float(raw_w)
        except (TypeError, ValueError):
            raise ValueError('invalid range weight for %r: %r' % (c, raw_w))
        if not math.isfinite(w) or w < 0:
            raise ValueError('invalid range weight for %r: %r' % (c, raw_w))
        if w == 0:
            continue
        out[c] = out.get(c, 0.0) + w
    return out


def range_items(rng):
    """Stable weighted items sorted by combo; safe for signatures/iteration."""
    return sorted(weighted_range(rng).items(), key=lambda kv: kv[0])


def range_mass(rng):
    """Total probability mass (legacy list length when combos are unique)."""
    return sum(w for _c, w in range_items(rng))


def range_mass_live(rng, dead):
    """Mass of combos that share no card with `dead` (hero hole cards + board).

    The opponent's strategy (which combos bet/call/fold) is defined on the
    full perceived range — the opponent does not know hero's cards — so slices
    are taken on the full range.  A probability *conditioned on hero's hand*
    (e.g. the fold share facing hero's raise) must divide live mass by live
    mass: combos holding hero's cards cannot be in the opponent's hand.
    """
    dead = set(dead or ())
    return sum(w for c, w in range_items(rng) if not (set(c) & dead))



def range_is_uniform(rng, tol=1e-12):
    """Whether all non-zero combos have the same mass."""
    items = range_items(rng)
    if len(items) <= 1:
        return True
    w0 = items[0][1]
    return all(abs(w - w0) <= tol for _c, w in items[1:])


def legacy_range(rng):
    """List-only adapter for old consumers.

    Non-uniform weighted input is rejected.  Silently dropping unequal weights
    would recreate the exact representation bug this migration is meant to
    remove.  Equal weights may be flattened because their distribution is
    exactly the legacy uniform-combo distribution.

    Dict insertion order is preserved here so a round-trip of a legacy list is
    exact.  Callers that sample must still perform their existing deterministic
    sort at the sampling boundary.
    """
    if not rng:
        return []
    if not isinstance(rng, dict):
        return list(rng)
    wr = weighted_range(rng)
    if not range_is_uniform(wr):
        raise ValueError('cannot flatten non-uniform weighted range')
    return list(wr.keys())



def range_support(rng):
    """Combo support without flattening weighted mass.

    Legacy lists preserve their exact order/duplicates. Weighted dicts preserve
    insertion order; transforms use this only to select support, never to sample.
    """
    if not rng:
        return []
    return list(rng.keys()) if isinstance(rng, dict) else list(rng)


def range_copy(rng):
    """Copy a range without changing representation."""
    if isinstance(rng, dict):
        return dict(weighted_range(rng))
    return list(rng or [])


def range_select(rng, combos, new_mass=None):
    """Select/reorder support while preserving incoming weights.

    Legacy input returns a legacy list. Weighted input returns a weighted dict.
    Existing combos keep their exact incoming mass. If a transform explicitly
    expands support, `new_mass` supplies neutral mass for genuinely new combos.
    """
    selected = list(combos or [])
    if not isinstance(rng, dict):
        return selected

    wr = weighted_range(rng)
    out = {}
    for c in selected:
        if c in wr:
            out[c] = wr[c]
        elif new_mass is not None:
            out[c] = float(new_mass)
    return out


def range_mean_mass(rng):
    """Scale-preserving neutral mass for support expansion."""
    wr = weighted_range(rng)
    return (sum(wr.values()) / len(wr)) if wr else 1.0


def range_signature(rng):
    """Stable distribution signature payload.

    Uniform weighted input intentionally shares the legacy support signature.
    Non-uniform input includes normalized mass, so equal support with different
    posterior probability cannot collide in caches/seeds.
    """
    if not rng:
        return ()
    if not isinstance(rng, dict):
        return tuple(sorted(rng))
    wr = weighted_range(rng)
    if range_is_uniform(wr):
        return tuple(sorted(wr))
    total = sum(wr.values()) or 1.0
    return ('weighted', tuple(
        (c, float(w) / total) for c, w in range_items(wr)
    ))


def range_unique_sorted(rng):
    """Legacy sorted(set(range)) semantics without flattening weighted mass."""
    support = sorted(set(range_support(rng)))
    return range_select(rng, support)


def range_union(*ranges_in):
    """Union ranges without discarding probability mass.

    All-legacy input returns the exact historical sorted(set(...)) list.
    If any input is weighted, output is canonical weighted form and overlapping
    support adds mass from each source range.
    """
    vals = [r for r in ranges_in if r]
    if not vals:
        return []
    if not any(isinstance(r, dict) for r in vals):
        return sorted(set(
            c for r in vals for c in r
        ))

    out = {}
    for r in vals:
        for c, w in range_items(r):
            out[c] = out.get(c, 0.0) + float(w)
    return {c: out[c] for c in sorted(out)}

def _def_thresholds(prof_type, def_pos, opener_pos, bb, open_bb=2.5, n_callers=0,
                    raise_level=1, seats=8, ante=True):
    """역치 계산은 preflop.defend_thresholds 하나뿐이다. 여기서 복제하지 않는다.

    이렇게 해야 '봇이 실제로 어떻게 방어하는가'와
    '상대 레인지를 어떻게 추정하는가'가 영원히 같은 값을 본다.
    """
    return pf.defend_thresholds(prof_type, def_pos, opener_pos, bb, open_bb,
                                n_callers, raise_level, seats, ante)

import persona as PS

# 오픈 폭·성향 조회도 preflop 의 것을 그대로 쓴다 (사본 금지).
_base_open = pf._open
_traits    = pf._tr

def support_rank_quantiles(ranked):
    """정렬된 support 의 콤보 개수 기준 분위 (i+0.5)/n.

    질량(가중치) 누적 분위가 아니다(ledger L083). 가중치가 고르지 않은
    prior 에서는 두 값이 다르다 — 현재 4bet posterior 는 개수 기준을 쓴다.
    """
    n = float(len(ranked))
    return [(i + 0.5) / n for i in range(len(ranked))]


def preflop_reraise_posterior(prior_range, observed_rate, polar=0.0):
    """Posterior after observing a 4bet+ from an existing PF prior.

    A 4bet is conditional on the actor's earlier action; it is not another
    RFI or an ordinary 3bet from the same seat.  The prior therefore stays
    the actor's already-established range (for example LJ RFI), and the
    observed re-raise only reweights that support.

    observed_rate is the observer's estimated conditional 4bet frequency.
    The exponential likelihood uses that rate as its rank-quantile scale, so
    no new hard percentile cutoff is invented.  Every prior combo keeps
    positive mass, preventing an unsupported position pair from collapsing
    to an empty range and then triggering neutral all-combos fallback.
    """
    wr = weighted_range(prior_range)
    if not wr:
        return {}
    rate = max(0.005, min(0.50, float(observed_rate or 0.0)))
    pol = max(0.0, min(1.0, float(polar or 0.0)))
    ranked = sorted(wr, key=lambda c: (pf.legacy_preflop_order_percentile(list(c)), c))
    out = {}
    for c, q in zip(ranked, support_rank_quantiles(ranked)):
        like = math.exp(-q / rate)

        # Evidence-gated blocker-bluff channel; support never widens beyond
        # the actor's original range.
        a, b = c
        suited = a[1] == b[1]
        rs = {a[0], b[0]}
        wheel_ace = suited and 'A' in rs and any(x in rs for x in '2345')
        if wheel_ace and pol > 0.0:
            like = max(like, 0.20 * pol)

        out[c] = wr[c] * max(1e-9, like)
    return out

# 관찰한 액션의 확률이 이 값 미만인 콤보는 support 에서 뺀다(질량 0 근사).
_LIK_MIN = 0.01
_LIK_CACHE = {}


def _prof_key(prof):
    """캐시용 안정 키. id() 는 dict 가 해제·재사용되면 다른 프로필과 충돌한다."""
    if not isinstance(prof, dict):
        return ('label', prof)
    return (prof.get('type'),
            tuple(sorted((prof.get('concepts') or {}).items())),
            tuple(sorted((prof.get('temper') or {}).items())))


def _defend_likelihood_range(prof, pos, action, bb, ok, n_callers, opener_pos,
                             open_bb, seats, ante, raise_level):
    """오픈(또는 리레이즈)을 맞고 call/3bet 한 사람의 **가중** 레인지.

    예전에는 (tp, tot] 구간 슬라이스였다. 그런데 실제 판단
    (preflop.defend_action_likelihoods)은 혼합 정책이라 TT·99 를 절반쯤
    플랫하고, tot 바로 밖의 22·ATo 도 절반쯤 콜한다. 슬라이스는 이 콤보를
    콜 레인지에서 통째로 지워, 상대가 플랍 셋을 가질 수 없다고 믿게 만들었다
    (audit9 HAND 15: CO 체크레이즈 레인지 셋 0% → BTN A-T 를 rel 1.00 으로
    보고 100bb 스택오프). 같은 함수로 P(관찰 액션 | 핸드)를 가중치로 쓴다.
    """
    try:
        key = (_prof_key(prof), pos, action, round(float(bb or 0), 2), n_callers,
               opener_pos, round(float(open_bb or 0), 3), seats, ante,
               raise_level)
        cls_w = _LIK_CACHE.get(key)
        if cls_w is None:
            cls_w = {}
            seen = set()
            for c in _SORTED:
                k = pf.cls(list(c))
                if k in seen:
                    continue
                seen.add(k)
                lk = pf.defend_action_likelihoods(
                    prof, pos, opener_pos, list(c), bb, open_bb, n_callers,
                    raise_level=raise_level, stack_bb=bb, seats=seats,
                    ante=ante)
                cls_w[k] = float(lk['call'] if action == 'call'
                                 else lk['attack'])
            if len(_LIK_CACHE) > 4096:
                _LIK_CACHE.clear()
            _LIK_CACHE[key] = cls_w
    except Exception:
        return None
    out = {}
    for c in _SORTED:
        if not ok(c):
            continue
        w = cls_w.get(pf.cls(list(c)), 0.0)
        if w >= _LIK_MIN:
            out[tuple(c)] = w
    return out or None


# ---------- GTO 기준으로 행동한 좌석의 프리플랍 레인지 (2026-10-30) ----------
#
# 봇은 기준 범위 안에서 gto_pf 빈도로 행동한다(preflop.gto_pf_*_choice). 그 행동을 본 상대가
# 옛 경로(gto.rfi × 성향, defend_thresholds)로 레인지를 만들면 실제 레인지와 어긋난다.
# 행동을 정한 훅이 남긴 spot(pf_seed['pf_gto_spot'], 공개 정보: 자리·스택·크기)으로
# 같은 함수(preflop.gto_pf_spot_freqs)를 169 클래스에 불러, 콤보 질량 = 그 행동의 클래스 빈도로 둔다.
# 빈도는 개인 층을 거친 값이다(2026-10-31): 관찰자 모델의 그 사람 프로필(range_profile)로 부른다.
# 앞 행동도 기준이 정했으면(pf_line 의 gto_spot) 그 빈도를 곱한다(오픈 → 3벳 받고 콜 = 오픈 × 콜).
# partial(공격 빈도만 기준, 콜/폴드는 기존 판단) 의 콜 = 'pass' 빈도 × 관찰자 모델의 기존 계속 확률.
# 기록에 없는 클래스(그 패는 기존 경로로 행동)는 기존 경로 레인지의 그 클래스 질량을 쓴다.
GTO_ACT_KEY = {
    'first_in': {'shove': 'jam', 'raise': 'open', 'limp': 'limp'},
    'vs_jam': {'call': 'call'},
    'vs_3bjam': {'call': 'call'},
    'vs_open': {'shove': 'jam', '3bet': 'r3', 'raise': 'r3', 'call': 'call'},
    'vs_3bet': {'shove': 'jam', '3bet': 'r4', 'raise': 'r4', 'call': 'call'},
    'vs_limp': {'check': 'check', 'raise': 'raise'},
}
_CLS_COMBOS = {}
_GTO_CLS_CACHE = {}
_GTO_CONT_CACHE = {}


def _cls_combos():
    if not _CLS_COMBOS:
        for c in _SORTED:
            _CLS_COMBOS.setdefault(pf.cls(list(c)), []).append(tuple(c))
    return _CLS_COMBOS


def gto_pf_steps(pfo):
    """pf_seed → [(spot, act), ...] (앞 행동부터). 마지막 행동에 spot 이 없으면 []."""
    pfo = dict(pfo or {})
    if not pfo.get('pf_gto_spot') or pfo.get('pf_execution_error'):
        return []
    line = list(pfo.get('pf_line') or [])
    prev = [(x.get('gto_spot'), x.get('act')) for x in line[:-1]]
    return prev + [(pfo['pf_gto_spot'], pfo.get('pf_act'))]


def gto_pf_class_weights(steps, prof=None):
    """클래스 → (기준 질량, 'gto'|'old_continue'|'fallback'). 마지막 행동을 기준이 설명 못 하면 None.

    'old_continue': partial 콜 — 질량에 관찰자 모델의 기존 계속 확률을 더 곱해야 한다.
    'fallback'    : 그 클래스는 마지막 행동에서 기준 기록이 없다(기존 경로가 그 패를 정했다).
    """
    import json as _json
    # 개인 층(2026-10-31): 관찰자가 아는 그 사람의 프로필로 같은 개인 빈도를 읽는다.
    pps = tuple(pf.gto_pf_personal(prof, s['fn']) if s and prof is not None else None
                for s, _a in steps)
    key = _json.dumps([steps, pps], sort_keys=True, default=str)
    hit = _GTO_CLS_CACHE.get(key)
    if hit is not None:
        return hit
    spot_l, act_l = steps[-1]
    if act_l not in GTO_ACT_KEY.get(spot_l['fn'], {}):
        return None
    out = {}
    for k, combos in _cls_combos().items():
        rep = list(combos[0])
        w, mode = 1.0, 'gto'
        for i, (spot, act) in enumerate(steps):
            last = i == len(steps) - 1
            if not spot:
                continue                     # 그 앞 행동은 기준 밖: 옛 모델처럼 곱하지 않는다
            r = pf.gto_pf_spot_freqs(spot, rep, prof)
            if r is None:
                if last:
                    mode = 'fallback'
                continue
            f, src = r
            ak = GTO_ACT_KEY.get(spot['fn'], {}).get(act)
            if src == 'partial':
                if act == 'call':
                    w *= f['pass']
                    if last:
                        mode = 'old_continue'
                    continue
                ak = 'r3' if ak in ('r3', 'r4') else ak
            w *= float(f.get(ak, 0.0)) if ak else 0.0
        out[k] = (w, mode)
    if len(_GTO_CLS_CACHE) > 2048:
        _GTO_CLS_CACHE.clear()
    _GTO_CLS_CACHE[key] = out
    return out


def gto_pf_story_range(pfo, dead, prof_type, pos, bb, seats=8, ante=True,
                       old_range=None):
    """기준이 정한 행동의 가중 레인지와 메타. 기준 밖이면 (None, None)."""
    steps = gto_pf_steps(pfo)
    if not steps:
        return None, None
    cw = gto_pf_class_weights(steps, prof_type)
    if cw is None:
        return None, None
    dead = set(dead or ())
    pfo = dict(pfo)
    old_cls = None
    if any(m == 'fallback' for _w, m in cw.values()):
        old = weighted_range(old_range() if old_range else {})
        old_cls = {}
        for c, w in old.items():
            k = pf.cls(list(c))
            old_cls[k] = max(old_cls.get(k, 0.0), w)
    out = {}
    n_fb = n_old = 0
    ckey = (_prof_key(prof_type), pos, pfo.get('pf_vs'), round(float(bb or 0), 2),
            round(float(pfo.get('pf_open_bb') or 2.5), 3), int(pfo.get('pf_n_callers') or 0),
            int(pfo.get('pf_level') or 1), seats, ante)
    for k, (w, mode) in cw.items():
        if mode == 'fallback':
            w = old_cls.get(k, 0.0); n_fb += 1
        elif mode == 'old_continue' and w > 0:
            ck = ckey + (k,)
            cont = _GTO_CONT_CACHE.get(ck)
            if cont is None:
                lk = pf.defend_action_likelihoods(
                    prof_type, pos, pfo.get('pf_vs'), list(_cls_combos()[k][0]), bb,
                    float(pfo.get('pf_open_bb') or 2.5), int(pfo.get('pf_n_callers') or 0),
                    raise_level=int(pfo.get('pf_level') or 1), stack_bb=bb, seats=seats, ante=ante)
                cont = max(0.0, min(1.0, float(lk['call']) + float(lk['attack'])))
                if len(_GTO_CONT_CACHE) > 200000:
                    _GTO_CONT_CACHE.clear()
                _GTO_CONT_CACHE[ck] = cont
            w *= cont
            n_old += 1
        if w <= 0:
            continue
        for c in _cls_combos()[k]:
            if c[0] not in dead and c[1] not in dead:
                out[c] = w
    spot = steps[-1][0]
    return out, {
        'source': 'gto_pf_spot_range',
        'action': pfo.get('pf_act'),
        'gto_fn': spot['fn'],
        'gto_args': dict(spot['args']),
        'chain': [s['fn'] if s else None for s, _a in steps],
        'fallback_classes': n_fb,
        'old_continue_classes': n_old,
        'raise_level': int(pfo.get('pf_level') or 1),
        'opener_pos': pfo.get('pf_vs'),
        'open_bb': float(pfo.get('pf_open_bb') or 0.0),
    }


def preflop_range(prof_type, pos, action, bb, dead, n_callers=0,
                  opener_pos=None, open_bb=2.5, seats=8, ante=True, polar=0.0,
                  raise_level=1):
    """액션 경로로부터 그 플레이어의 프리플랍 레인지.
       call/3bet은 실제 디펜스 역치와 동일한 구간을 쓴다 (중첩 없음)."""
    base = _base_open(prof_type, pos, seats, bb, ante)
    t = _traits(prof_type)
    lo, hi = 0.0, 0.35
    if action == 'open':
        hi = base            # 깊이는 _open 안에서 이미 반영됨
    elif action == 'check':
        # BB가 림프 팟에서 무료 체크한 경우. 자발적 참가 레인지가 아니라
        # 강제 블라인드로 이미 들어와 있어 사실상 any two다.
        hi = 1.0
    elif action == 'limp':
        hi = min(0.85, base * 2.6)
    elif action in ('call','3bet'):
        if opener_pos:
            tp, tot = _def_thresholds(prof_type, pos, opener_pos, bb, open_bb,
                                      n_callers, raise_level=raise_level,
                                      seats=seats, ante=ante)
            lo, hi = (0.0, tp) if action == '3bet' else (tp, tot)
        else:
            hi = t['threebet']*3.0 if action == '3bet' else min(0.85, t['call']*2.4)

    ok = lambda c: c[0] not in dead and c[1] not in dead
    if action in ('call', '3bet') and opener_pos and not (
            action == '3bet' and polar > 0.02):
        lk = _defend_likelihood_range(
            prof_type, pos, action, bb, ok, n_callers, opener_pos,
            open_bb, seats, ante, raise_level)
        if lk:
            return lk
    if action == '3bet' and polar > 0.02:
        # **폴라라이즈된 3벳 레인지는 상위 N% 슬라이스가 아니다.**
        # 밸류 덩어리(위)와 블러프 덩어리(아래)가 따로 있고 가운데가 비어 있다.
        # 슬라이스로 만들면 로우 오프숏이 아예 안 들어가서,
        # 상대가 그걸로 3벳한다는 것을 플랍 계획이 가정하지 못한다.
        val_hi = hi * (1.0 - 0.55*polar)                  # 밸류 몫은 줄고
        blf_lo = min(0.90, hi + 0.10 + 0.25*polar)        # 아래쪽에서 블러프를 뽑는다
        blf_hi = min(0.95, blf_lo + (hi - val_hi) * 2.2)
        out = []
        for c in _SORTED:
            if not ok(c):
                continue
            v = pf.legacy_preflop_order_percentile(list(c))
            if v <= val_hi or (blf_lo < v <= blf_hi):
                out.append(c)
        return out
    return [c for c in _SORTED
            if lo < pf.legacy_preflop_order_percentile(list(c)) <= hi and ok(c)]

def narrow(r, board, keep_frac, mode='top'):
    if not board or not r:
        return range_copy(r)
    ranked = sorted(
        range_support(r),
        key=lambda c: bot.eval7(list(c)+board),
        reverse=True)
    k = max(1, int(len(ranked)*keep_frac))
    chosen = ranked[:k] if mode == 'top' else ranked[-k:]
    return range_select(r, chosen)

# betting_range 는 bot.betting_range 하나만 쓴다.
# (여기 있던 사본은 호출부가 없었고 시그니처·로직이 갈라져 있어 제거)
def range_advantage(r_a, r_b, board, sims=180, seed=None):
    """전체 에쿼티 우위. −1~1.

    nut_advantage 와 다른 것을 잰다.
      range_advantage — 레인지 **전체**가 이 보드에서 유리한가 -> 얼마나 자주 칠까
      nut_advantage   — **최상단** 구간을 누가 더 갖고 있나 -> 얼마나 크게 칠까
    둘 다 있어야 '자주 작게'와 '드물게 크게'가 구분된다.
    """
    rng = random.Random(seed)
    if not r_a or not r_b: return 0.0
    w = 0.0; run = 0
    p_a, p_b = bot.prepare_pool(r_a), bot.prepare_pool(r_b)
    for _ in range(sims):
        a = list(bot._sample_pool_combo(rng, p_a))
        b = list(bot._sample_pool_combo(rng, p_b))
        if set(a) & set(b) or set(a+b) & set(board): continue
        run += 1
        ea, eb = bot.eval7(a+board), bot.eval7(b+board)
        w += 1 if ea > eb else (0.5 if ea == eb else 0)
    return 0.0 if run == 0 else (w/run - 0.5)*2

def joint_range_advantage(r_a, opp_ranges, board, n_opp=None,
                          sims=600, seed=None):
    """멀티웨이 전체 레인지 우위. -1~1.

    hero range 에서 한 콤보, 각 상대의 seat-keyed perceived range 에서 한 콤보씩
    호환되게 뽑아 **현재 보드** showdown pot share 를 계산한다.

    fair = 1/(N+1) 을 0 으로 놓고, 항상 지면 -1 / 항상 이기면 +1 로 정규화한다.
    상대가 한 명이면 기존 range_advantage 와 정확히 같은 함수를 호출한다.

    한 seat 라도 range 가 없으면 None 이다. 다른 상대 range 를 복제하지 않는다.
    """
    if not board or not r_a:
        return None

    pools = []
    if isinstance(opp_ranges, dict):
        items = sorted(opp_ranges.items(), key=lambda kv: str(kv[0]))
        if n_opp is not None and len(items) != int(n_opp):
            return None
        for _, r in items:
            if not r:
                return None
            pools.append(dict(r) if isinstance(r, dict) else list(r))
    elif isinstance(opp_ranges, (list, tuple)):
        if n_opp is not None and len(opp_ranges) != int(n_opp):
            return None
        for r in opp_ranges:
            if not r:
                return None
            pools.append(dict(r) if isinstance(r, dict) else list(r))
    else:
        return None

    if not pools:
        return None
    if len(pools) == 1:
        return range_advantage(r_a, pools[0], board, sims=sims, seed=seed)

    dead = set(board)
    mine = bot._filter_pool(r_a, dead, sort_legacy=True)
    clean = []
    for r in pools:
        rr = bot._filter_pool(r, dead, sort_legacy=True)
        if not rr:
            return None
        clean.append(rr)
    if not mine:
        return None

    rng = random.Random(seed)
    share = 0.0
    run = 0
    p_mine = bot.prepare_pool(mine)
    p_clean = [bot.prepare_pool(p) for p in clean]
    for _ in range(int(sims)):
        used = set(dead)
        for _try in range(60):
            h = bot._sample_pool_combo(rng, p_mine)
            if h[0] not in used and h[1] not in used:
                used.add(h[0]); used.add(h[1])
                break
        else:
            continue

        hs = bot.eval7(list(h) + board)
        scores = []
        ok = True
        for pool in p_clean:
            for _try in range(60):
                c = bot._sample_pool_combo(rng, pool)
                if c[0] not in used and c[1] not in used:
                    used.add(c[0]); used.add(c[1])
                    scores.append(bot.eval7(list(c) + board))
                    break
            else:
                ok = False
                break
        if not ok:
            continue
        run += 1
        share += bot._showdown_share(hs, scores)

    if not run:
        return None
    eq = share / run
    fair = 1.0 / (len(clean) + 1.0)
    if eq >= fair:
        out = (eq - fair) / max(1e-12, 1.0 - fair)
    else:
        out = (eq - fair) / max(1e-12, fair)
    return max(-1.0, min(1.0, out))


def _strong_share(r, board, cutoff=2):
    if not r:
        return 0.0
    total = strong = 0.0
    dead = set(board)
    for c, w in range_items(r):
        if set(c) & dead:
            continue
        total += w
        if bot.eval7(list(c)+board)[0] >= cutoff:
            strong += w
    return strong / total if total > 0 else 0.0

def nut_advantage(r_a, r_b, board):
    """강한 구간 점유율 차이. -1~1.

    이름과 달리 문자 그대로의 넛이 아니다(L102, stage9 B5 판정: 이름 유지 +
    정의 명시). 보드 기준 상위 두 강도 구간(_strong_share cutoff 2 와 3)에서
    두 레인지가 차지하는 질량 몫의 차를 평균해 6배로 늘리고 [-1, 1] 로 자른다.
    hero 패와 무관한 레인지 대 레인지 양이다.
    """
    if not board or not r_a or not r_b: return 0.0
    t_a, t_b = _strong_share(r_a, board, 2), _strong_share(r_b, board, 2)
    s_a, s_b = _strong_share(r_a, board, 3), _strong_share(r_b, board, 3)
    return max(-1.0, min(1.0, (0.5*(t_a-t_b) + 0.5*(s_a-s_b))*6))


def joint_nut_advantage(r_a, opp_ranges, board, n_opp=None, sims=1600, seed=None):
    """Seat-keyed multiway nut-advantage semantics.

    Heads-up is EXACT nut_advantage().  In multiway, the opponent side is not a
    union range: it is the probability that at least one compatible opponent
    configuration contains a 2-pair+ / trips+ hand.  This preserves opponent
    identity and naturally makes a field more likely than one villain to cover
    a nut region.

    Returns None when seat pools are incomplete; callers must keep unknown
    distinct from measured zero.
    """
    if not board or not r_a or not isinstance(opp_ranges, dict):
        return None
    items=sorted(opp_ranges.items(),key=lambda kv:str(kv[0]))
    want=int(n_opp if n_opp is not None else len(items))
    if want<=0 or len(items)!=want or any(not r for _,r in items):
        return None
    if want==1:
        return nut_advantage(r_a,items[0][1],board)

    dead=set(board)
    pools=[]
    for _seat,pool in items:
        clean=bot._filter_pool(pool,dead,sort_legacy=True)
        if not clean:
            return None
        pools.append(clean)

    if seed is None:
        seed=_zlib.crc32(repr((
            tuple(board),
            tuple((str(seat),range_signature(pool)) for seat,pool in items),
            int(sims),'joint_nut_advantage')).encode())
    rng=random.Random(seed)
    n=0; field2=0; field3=0
    prepped=[bot.prepare_pool(p) for p in pools]
    for _ in range(max(1,int(sims))):
        used=set(dead); scores=[]; ok=True
        for pool in prepped:
            pick=None
            for _try in range(80):
                c=bot._sample_pool_combo(rng,pool)
                if c[0] not in used and c[1] not in used:
                    pick=c; used.add(c[0]); used.add(c[1]); break
            if pick is None:
                ok=False; break
            scores.append(bot.eval7(list(pick)+board)[0])
        if not ok:
            continue
        n+=1
        if any(x>=2 for x in scores): field2+=1
        if any(x>=3 for x in scores): field3+=1
    if not n:
        return None

    t_a=_strong_share(r_a,board,2)
    s_a=_strong_share(r_a,board,3)
    t_b=field2/float(n); s_b=field3/float(n)
    return max(-1.0,min(1.0,(0.5*(t_a-t_b)+0.5*(s_a-s_b))*6))

# strong_shares 는 _strong_share 를 감싼 표시용 래퍼였고 호출부가 없었다.
# nut_advantage 가 같은 재료를 쓰므로 제거한다.

def strong_support_region(opp_range, board):
    """상대 레인지의 '강한 구간' = 현재 보드 강도 순 support 상위 1/5 (최소 4콤보).

    support 개수 기준 분위다 — 가중치(질량) 분위가 아니다(ledger L103).
    """
    support = sorted(
        range_support(opp_range),
        key=lambda c: bot.eval7(list(c)+board),
        reverse=True)
    return support[:max(4, len(support)//5)]


def blocked_mass_share(hero, weights, region):
    """region 의 posterior 질량 중 hero 카드가 지운 몫. 질량 가중(가중치 의미 보존)."""
    total = sum(weights.get(c, 0.0) for c in region)
    if total <= 0:
        return 0.0
    blocked = sum(
        weights.get(c, 0.0) for c in region
        if c[0] in hero or c[1] in hero)
    return blocked / total


def blocker_score(hero, opp_range, board):
    """내 카드가 상대의 강한 콤보를 얼마나 지우는가. 0~1.

    **근사값이다.** 정확히는 blocker_effect 를 쓸 것 —
    강한 콤보를 지우는 것과 '콜할 콤보'를 지우는 것은 다르다.
    이 함수는 상대 벳 사이즈를 모를 때의 폴백으로 남긴다.

    Strong-support selection stays legacy-compatible; the aggregate itself is
    probability-mass weighted when a weighted posterior is supplied.
    """
    if not opp_range or not board:
        return 0.0
    strong = strong_support_region(opp_range, board)
    if not strong:
        return 0.0
    return blocked_mass_share(hero, weighted_range(opp_range), strong)


def blocker_effect(hero, opp_range, board, street, size_frac, for_value=False):
    """블로커의 **순 효과**. -1 ~ +1.

    핵심은 '강한 콤보를 지웠나'가 아니라
    **'내 벳을 마주하면 콜할 콤보를 지웠나'** 이다.

      블로커   — 상대의 콜 몫을 지운다  -> 블러프가 잘 통한다
      언블로커 — 상대의 폴드 몫을 지운다 -> 남은 레인지가 더 강해져 손해다

    예: K9 4 2 7 (스페이드 셋) 리버에서 J♠T 로 블러프.
    J♠ 는 상대의 **약한 플러시**를 지운다. 그건 큰 벳에 접었을 패다.
    접을 패를 지웠으니 상대의 남은 레인지가 더 강해지고 블러프가 덜 먹힌다.
    강한 콤보만 세는 방식으로는 이 손해가 보이지 않는다.

    밸류로 칠 때는 부호가 뒤집힌다. 상대가 콜해줘야 벌 수 있으므로
    콜 몫을 지우는 것이 손해다.
    """
    if not opp_range or not board:
        return 0.0
    call_range = _call_range(opp_range, board, street, size_frac)
    calls = set(range_support(call_range))
    support = range_support(opp_range)
    folds = [c for c in support if c not in calls]
    if not calls or not folds:
        return 0.0

    wr = weighted_range(opp_range)
    hit = lambda c: (c[0] in hero or c[1] in hero)
    call_mass = sum(wr.get(c, 0.0) for c in calls)
    fold_mass = sum(wr.get(c, 0.0) for c in folds)
    if call_mass <= 0 or fold_mass <= 0:
        return 0.0
    blocked_call = sum(
        wr.get(c, 0.0) for c in calls if hit(c)) / call_mass
    blocked_fold = sum(
        wr.get(c, 0.0) for c in folds if hit(c)) / fold_mass
    net = blocked_call - blocked_fold
    return max(-1.0, min(1.0, -net if for_value else net))


def joint_blocker_effect(hero, opp_ranges, board, street, size_frac,
                         n_opp=None, sims=1200, seed=None, for_value=False):
    """Seat-keyed multiway generalization of blocker_effect.

    Heads-up is EXACT legacy blocker_effect.

    Multiway uses the same semantic unit as the legacy function, but the
    elementary outcome is now a compatible joint opponent configuration:

      continue configuration = at least one opponent is in that seat's call range
      fold configuration     = every opponent is in that seat's fold range

    We sample the counterfactual world where board cards are dead but hero's
    hole cards are still allowed in opponent pools.  A configuration is
    "blocked" when any opponent combo overlaps hero.

    net =
        P(configuration blocked | field continues)
      - P(configuration blocked | field folds)

    Positive therefore means hero removes continuing field configurations more
    often than all-fold configurations, exactly matching blocker_effect's
    single-opponent interpretation and [-1, +1] scale.

    Returns None when the seat-keyed pools are incomplete.  Callers must keep
    that unknown distinct from a measured zero.
    """
    if not hero or not board or not isinstance(opp_ranges, dict):
        return None
    items = sorted(opp_ranges.items(), key=lambda kv: str(kv[0]))
    want = int(n_opp if n_opp is not None else len(items))
    if want <= 0 or len(items) != want or any(not r for _, r in items):
        return None

    if want == 1:
        return blocker_effect(
            hero, items[0][1], board, street, size_frac, for_value)

    board_dead = set(board)
    prepared = []
    for seat, pool in items:
        # Board collisions are impossible in both worlds. Hero collisions are
        # intentionally preserved: they ARE the blocker counterfactual.
        clean = bot._filter_pool(pool, board_dead, sort_legacy=True)
        if not clean:
            return None
        calls = set(range_support(
            _call_range(clean, board, street, size_frac)))
        prepared.append((seat, clean, calls))

    if seed is None:
        seed = _zlib.crc32(repr((
            tuple(sorted(hero)), tuple(board), street, float(size_frac),
            tuple((str(s), range_signature(pool))
                  for s, pool, _ in prepared),
            int(sims), 'joint_blocker_effect')).encode())
    rng = random.Random(seed)

    hero_cards = set(hero)
    continue_n = fold_n = blocked_continue = blocked_fold = 0
    sampled = [(_seat, bot.prepare_pool(pool), calls) for _seat, pool, calls in prepared]
    for _ in range(max(1, int(sims))):
        used = set(board_dead)
        picks = []
        ok = True
        for _seat, pool, calls in sampled:
            pick = None
            for _try in range(80):
                c = bot._sample_pool_combo(rng, pool)
                if c[0] not in used and c[1] not in used:
                    pick = c
                    used.add(c[0]); used.add(c[1])
                    break
            if pick is None:
                ok = False
                break
            picks.append((pick, calls))
        if not ok:
            continue

        field_continues = any(c in calls for c, calls in picks)
        is_blocked = any(c[0] in hero_cards or c[1] in hero_cards
                         for c, _calls in picks)
        if field_continues:
            continue_n += 1
            if is_blocked:
                blocked_continue += 1
        else:
            fold_n += 1
            if is_blocked:
                blocked_fold += 1

    # Same convention as legacy blocker_effect: if one side of the response
    # partition does not exist, there is no meaningful call-vs-fold contrast.
    if not continue_n or not fold_n:
        return 0.0

    net = (blocked_continue / float(continue_n)
           - blocked_fold / float(fold_n))
    net = max(-1.0, min(1.0, net))
    return -net if for_value else net


# ---------- 액션 경로에 따른 레인지 축소 ----------
# 프리플랍 레인지를 매 스트리트 그대로 쓰면 "상대가 왜 이 액션을 했는가"가
# 전혀 반영되지 않는다. 아래는 관측된 액션마다 남을 수 있는 콤보만 남긴다.
# 강도 기준은 bot._sd_strength (완성 강도 + 드로우 지분) 하나만 쓴다.

_MIN_KEEP = 12          # 이 밑으로는 줄이지 않는다 (표본이 죽으면 추정이 무의미)
_MIN_FRAC = 0.10        # 원본 레인지의 이 비율 밑으로도 줄이지 않는다
_DECAY    = 0.75        # 연속 액션의 정보량 감쇠

def _ranked(r, board):
    """Strength-ranked support view without flattening weighted input."""
    return sorted(
        range_support(r),
        key=lambda c: bot._sd_strength(c, board),
        reverse=True)


def _damp(frac, d):
    """축소 강도를 완화한다. d=1 이면 그대로, d 가 작을수록 덜 자른다.

    같은 상대가 연속으로 공격하면 두 번째·세 번째 액션의 추가 정보량은 줄어든다.
    이미 강함을 대표하고 있기 때문이다. 매번 '남은 것의 상위 X%'를 다시 취하면
    원본의 3% 같은 값이 나오고, 그러면 상대가 항상 넛인 것처럼 보여 과잉 폴드한다.
    """
    return 1.0 - (1.0 - frac)*d


def line_bluff_share(board, street, size_frac, bluff_axis=5.0, n_barrels=1):
    """이 베팅 라인의 bluff share. 콤보 구성과 라인 판별이 같이 쓰는 단일식.

    이것은 call threshold가 아니다. 상대가 bet했을 때 남길 betting range 안에서
    value/merge와 bluff가 어느 비율인지 정하는 모델이다.
    """
    sh = bot.bluff_share(size_frac, street, bluff_axis)
    # 연속 배럴일수록 자연스럽게 value 쪽으로 수렴한다.
    sh *= {1: 1.00, 2: 0.78, 3: 0.58}.get(int(n_barrels or 1), 0.50)
    # 동적 보드에서는 합리적 bluff 후보가 조금 더 존재한다.
    sh *= 1.0 + 0.20 * bot.board_danger(board)
    return max(0.03, min(0.55, sh))


def bet_value_support_fraction(street, size_frac, damp=1.0, barrel=0.0):
    """벳/레이즈를 낸 레인지에서 밸류로 남기는 support 비율(질량 아님).

    벳 레인지 분할의 '밸류 폭' 질문이다. 블러프 몫(line_bluff_share)과
    블러프 콤보 선택(bot.pick_bluffs)은 별도 질문이다(ledger L089).
    """
    # **고정 상수였다.** 닛이 턴에 배럴하든 매니악이 하든 같은 상위 30% 로
    # 좁혀졌다. 실제로는 닛의 턴 배럴이 상위 15%, 매니악이 55% 다.
    # barrel_gap 은 그 사람의 배럴 빈도가 기준보다 얼마나 넓은가(−1~+1).
    vfrac = {'flop': 0.42, 'turn': 0.30, 'river': 0.22}.get(street, 0.32)
    vfrac = max(0.08, min(0.85, vfrac * (1.0 + 1.15*barrel)))
    if size_frac >= 1.0:   vfrac *= 0.60
    elif size_frac >= 0.7: vfrac *= 0.78
    elif size_frac <= 0.35: vfrac *= 1.45
    return _damp(vfrac, damp)


def _bet_range(r, board, street, bluff_axis, size_frac, damp=1.0, barrel=0.0,
               n_barrels=1):
    """벳/레이즈: 양극화. 선택된 support의 기존 mass를 그대로 보존한다."""
    ranked = _ranked(r, board)
    n = len(ranked)
    vfrac = bet_value_support_fraction(street, size_frac, damp, barrel)
    nv = max(1, int(n*min(0.95, vfrac)))
    value = ranked[:nv]
    _sh = line_bluff_share(
        board, street, size_frac, bluff_axis, n_barrels=n_barrels)
    nb = int(round(nv * _sh / max(1e-9, 1.0 - _sh)))
    chosen = value + bot.pick_bluffs(ranked, board, street, nb)
    return range_select(r, chosen)


def continuation_support_fraction(street, size_frac, damp=1.0):
    """Shared width of continuing support before call/raise partitioning.

    Return normalized size and width. Call-only top flats remain in _call_range;
    inability to raise still routes to _continue_range. Support is not mass.
    """
    s = max(0.0, float(size_frac or 0.0))
    keep = {'flop': 0.62, 'turn': 0.48, 'river': 0.38}.get(street, 0.50)
    keep = _damp(keep * (1.25 - 0.45*min(1.5, s)), damp)
    mdf = 1.0 / (1.0 + s) if s > 0 else 0.95
    keep = max(keep, min(0.95, mdf))
    return s, keep


def _continue_range(r, board, street, size_frac, damp=1.0):
    """벳을 맞고 fold하지 않은 전체 continue range; mass 보존.

    기존 street 상수만 쓰면 이미 큰 레이즈를 넣은 뒤 아주 싼 추가 가격을
    받아도 절반 가까이 폴드하는 모순이 생겼다. 실제 call price가 s*pot이면
    최소방어빈도(MDF) 1/(1+s)를 가격 기반 하한으로 사용한다.
    """
    ranked = _ranked(r, board)
    n = len(ranked)
    s, keep = continuation_support_fraction(street, size_frac, damp)
    k = max(1, int(n*min(0.95, keep)))
    out = ranked[:k]
    chosen = out if len(out) >= _MIN_KEEP else (ranked[:_MIN_KEEP] or ranked)
    return range_select(r, chosen)


def _call_range(r, board, street, size_frac, damp=1.0):
    """콜 range. 전체 continue 폭은 실제 가격의 MDF 하한을 지킨다.

    이후 상단 raise 구간을 일부 빼고 trap 일부만 남겨 flat-call 구성을 만든다.
    """
    ranked = _ranked(r, board)
    n = len(ranked)
    s, keep = continuation_support_fraction(street, size_frac, damp)
    cut = max(1, int(n*0.18))

    # Observing a flat call does NOT mean "remove almost all strong hands".
    # The old constant kept only 25% of the top raise-capable region, so a
    # player who called a large bet was inferred to have shed 75% of their
    # strongest hands.  In actual play this made repeated calls look *weaker*
    # and let medium one-pair hands keep value-barrelling.
    #
    # Strong hands flat more often versus larger bets and on later streets,
    # when ranges are already polarized and raising is less mandatory.  Keep
    # that top region in the perceived call range; raising remains represented
    # separately by _raise_range when a raise is actually observed.
    _top_flat = {'flop': 0.55, 'turn': 0.65, 'river': 0.72}.get(street, 0.60)
    _top_flat += 0.18 * min(1.0, s)
    _top_flat = max(0.45, min(0.90, _top_flat))
    top_keep = max(1, int(cut*_top_flat))
    lo = ranked[:top_keep]
    mid = ranked[cut:max(cut+1, int(n*min(0.95, keep)))]
    out = lo + mid
    chosen = out if len(out) >= _MIN_KEEP else (
        ranked[:max(_MIN_KEEP, top_keep)] or ranked)
    return range_select(r, chosen)


def _check_range(r, board, street, cbet_axis, damp=1.0):
    """체크: 최상단 구간을 **지우지 않고 가중치를 낮춘다.**

    예전에는 상위 구간(최대 10%)을 support 에서 통째로 뺐다. 그러면 체크한
    사람은 셋·투페어를 가질 수 없게 되고, 이어지는 체크레이즈도 그 콤보를
    되살리지 못한다(audit9 HAND 15: CO 체크레이즈 인식 레인지의 셋 0% →
    BTN 의 A-T 가 최상위로 평가됨). 실제로 강한 핸드도 체크한다.

    얼마나 낮출지는 기존 읽기 축 그대로다 — '자주 치는 사람의 체크는 강한 신호,
    안 치는 사람의 체크는 정보가 없다'(narrow_by_actions 의 cbet 축, 1~10).
    """
    ranked = _ranked(r, board)
    n = len(ranked)
    top = int(n*0.10*min(1.0, cbet_axis/6.0)*damp)
    if top <= 0:
        return range_select(r, ranked)
    keep_w = max(0.0, 1.0 - min(1.0, cbet_axis/10.0)*damp)
    wr = weighted_range(r)
    out = {}
    for i, c in enumerate(ranked):
        w = wr.get(_range_combo(c), 0.0)
        if i < top:
            w *= keep_w
        if w > 0:
            out[_range_combo(c)] = w
    if len(out) < _MIN_KEEP:
        return range_select(r, ranked)
    return out


def reconstruct_range_with_accuracy(base, full, reconstruction_skill):
    """Perceived posterior: retain ordered prior support at incomplete grasp.

    Callers own the low-skill early exit and posterior construction timing.
    Keeping that timing preserves legacy behavior and random consumption.
    """
    grasp = min(1.0, (reconstruction_skill - 1.5) / 6.0)
    if grasp >= 0.98 or not full:
        return full
    keep = set(range_support(full))
    rest = [c for c in range_support(base) if c not in keep]
    n_extra = int(len(rest) * (1.0 - grasp))
    chosen = range_support(full) + rest[:n_extra]
    return range_select(base, chosen)



def perceived_facing_bet_response(base, board, street, size_frac,
                                  profile=None, raise_possible=True):
    """현재 base range에서 '내 벳을 맞은 뒤 계속한 상대'의 체감 레인지.

    raise_possible=True  -> 실제 call branch: 기존 _call_range 사용.
    raise_possible=False -> call이 곧 all-in continuation이라 최상단도 남기는
                            _continue_range 사용.

    observer의 range_read 한계는 perceived_range와 같은 방식으로 적용한다.
    """
    if not base or not board:
        return range_copy(base)
    full = (_call_range(base, board, street, size_frac)
            if raise_possible else
            _continue_range(base, board, street, size_frac))
    if not profile or not profile.get('concepts'):
        return full
    rr = PS.sk(profile, 'range_reconstruction')   # range_read fallback
    if rr < 1.5:
        return range_copy(base)
    return reconstruct_range_with_accuracy(base, full, rr)


def perceived_continue_range(base, board, street, size_frac, profile=None):
    """상대가 새 wager를 맞고 fold하지 않는 전체 perceived range.

    call/raise를 구분하지 않는다. 밸류 레이즈 자격을 볼 때는 '콜만 하는
    범위'가 아니라 **계속하는 전체 범위**가 필요하므로 _continue_range를 쓴다.
    observer의 range_read 한계는 perceived_range와 같은 방식으로 적용한다.
    """
    if not base or not board:
        return range_copy(base)
    full = _continue_range(base, board, street, size_frac)
    if not profile or not profile.get('concepts'):
        return full
    rr = PS.sk(profile, 'range_reconstruction')   # range_read fallback
    if rr < 1.5:
        return range_copy(base)
    return reconstruct_range_with_accuracy(base, full, rr)


def perceived_range(base, board, acts, profile=None, actor_read=None):
    """이 사람이 **실제로 인식하는** 상대 레인지.

    개념을 아는 것과 그 정보가 판단에 들어오는 것은 다르다.
    range_read 가 낮은 사람은 '상대가 어떤 액션을 밟아왔는가'를
    레인지에 반영하지 못한다. 그런 사람에게는 상대가 3배럴을 하든
    체크만 하든 레인지가 거의 그대로다.

    예전에는 이 축소가 range_read 와 무관하게 항상 완전히 적용돼서,
    피시도 레귤러와 똑같이 정밀한 상대 레인지를 얻었다.
    """
    if not profile or not profile.get('concepts'):
        return narrow_by_actions(base, board, acts, actor_read, profile)
    rr = PS.sk(profile, 'range_reconstruction')   # range_read fallback
    if rr < 1.5:
        return range_copy(base)               # 액션을 아예 반영 못 한다
    full = narrow_by_actions(base, board, acts, actor_read, profile)
    return reconstruct_range_with_accuracy(base, full, rr)


def _action_event_fields(row):
    """Rich canonical event + legacy tuple compatibility."""
    if isinstance(row, dict):
        return {
            'street': row.get('street'),
            'action': row.get('action_kind') or row.get('action'),
            'size_frac': float(row.get('size_frac', 0.0) or 0.0),
            'facing_kind': row.get('facing_kind'),
            'facing_size_frac': (
                float(row.get('facing_size_frac'))
                if row.get('facing_size_frac') is not None else None),
            'facing_price_frac': (
                float(row.get('facing_price_frac'))
                if row.get('facing_price_frac') is not None else None),
            'allin': bool(row.get('allin')),
            'allin_call': bool(row.get('allin_call')),
            'allin_raise': bool(row.get('allin_raise')),
            'full_raise': bool(row.get('full_raise')),
            'incomplete_raise': bool(row.get('incomplete_raise')),
            'can_raise_before': row.get('can_raise_before'),
            'raise_depth_full': int(
                row.get('raise_depth_full_after', 0) or 0),
            'raise_depth_any': int(
                row.get('raise_depth_any_after', 0) or 0),
        }
    stt, a, sz = row
    return {
        'street': stt, 'action': a, 'size_frac': float(sz or 0.0),
        'facing_kind': None, 'facing_size_frac': None,
        'facing_price_frac': None,
        'allin': (a == 'allin'), 'allin_call': False,
        'allin_raise': False, 'full_raise': False,
        'incomplete_raise': False, 'can_raise_before': None,
        'raise_depth_full': 0, 'raise_depth_any': 0,
    }


def _raise_range(r, board, street, bluff_axis, raise_size_frac,
                 facing_size_frac, damp=1.0, barrel=0.0, n_barrels=1):
    """Range after facing a wager *and choosing raise*.

    A raise is not a first bet. It is the intersection of:
      1) hands that can continue versus the wager faced, and
      2) hands selected to attack from that continuing range.

    Re-raise / re-re-raise therefore need no depth-specific magic constants:
    every additional raise event repeats the same conditional update.
    """
    if facing_size_frac is None:
        # Legacy event lacks the price that was faced; do not invent it.
        return _bet_range(
            r, board, street, bluff_axis, raise_size_frac,
            damp, barrel, n_barrels=n_barrels)
    cont = _continue_range(
        r, board, street, float(facing_size_frac), damp)
    return _bet_range(
        cont, board, street, bluff_axis, raise_size_frac,
        damp, barrel, n_barrels=n_barrels)


def narrow_by_actions(base, board, acts, actor_read=None, observer=None):
    """관측된 포스트플랍 액션 사건으로 레인지를 순차 축소.

    새 canonical event는 action뿐 아니라 facing bet/raise, 실제 action size,
    all-in/full/incomplete, raise depth를 보존한다. legacy tuple도 지원한다.

    핵심 의미:
      bet   -> 처음 공격한 betting range
      raise -> 먼저 facing wager를 계속할 수 있어야 하고, 그 중 raise range
      call  -> raise 권리가 있으면 flat range; all-in/권리 없음이면 continue range
      check -> checking range

    배럴 수는 공격한 **스트리트 수**이지 같은 스트리트의 재레이즈 횟수가 아니다.
    """
    if not board or not base:
        return range_copy(base)
    state = narrow_begin(base, actor_read)
    narrow_continue(state, board, acts)
    return narrow_result(state, base)


def narrow_begin(base, actor_read=None):
    """narrow_by_actions 의 시작 상태. 이어서 좁히려면 이 상태를 들고 간다(봇 레인지 carry).

    상대 읽기(actor_read)는 여기서 한 번 정해진다 — 레인지를 처음 만들 때와 다시 돌아볼 때만.
    """
    bluff = 5.0
    cbet = 5.0
    barrel = 0.0
    if actor_read and actor_read.get('w', 0) > 0:
        w = actor_read['w']
        bluff = max(
            1.0, min(10.0,
                     5.0 + 5.0*actor_read.get('bluff_gap', 0.0)*w))
        cbet = max(
            1.0, min(10.0,
                     5.0 - 5.0*actor_read.get('passive', 0.0)*w))
        barrel = max(
            -1.0, min(1.0, actor_read.get('barrel_gap', 0.0) * w))
    return {'r': range_copy(base),
            'floor': max(_MIN_KEEP, int(len(range_support(base))*_MIN_FRAC)),
            'step': 0, 'aggressive_streets': [], 'stopped': False,
            'bluff': bluff, 'cbet': cbet, 'barrel': barrel, 'n_acts': 0}


def narrow_result(state, base):
    r = state['r']
    return r if r else range_copy(base)


def narrow_continue(state, board, acts, measure=False):
    """state 에 acts 를 순서대로 반영한다(이미 반영한 행동은 넘기지 않는다).

    행동마다 (행동 전 질량, 행동 후 질량) 을 돌려준다 — '예상 밖' 판단(그 행동을 하는 콤보가
    적었나)에 쓴다. 하한에 닿아 멈춘 뒤의 행동은 반영하지 않는다(narrow_by_actions 와 같음).
    """
    bluff, cbet, barrel = state['bluff'], state['cbet'], state['barrel']
    floor = state['floor']
    r = state['r']
    step = state['step']
    aggressive_streets = state['aggressive_streets']
    out = []
    for row in acts:
        state['n_acts'] += 1
        if state['stopped']:
            out.append(None)
            continue
        ev = _action_event_fields(row)
        stt = ev['street']
        a = ev['action']
        sz = ev['size_frac']

        if len(r) <= floor:
            state['stopped'] = True
            out.append(None)
            continue
        _before = range_mass(r) if measure else None
        # 과거 액션은 당시 공개돼 있던 보드만 사용한다.
        if stt == 'flop':
            action_board = list(board[:3])
        elif stt == 'turn':
            action_board = list(board[:4])
        elif stt == 'river':
            action_board = list(board[:5])
        else:
            action_board = list(board)

        d = _DECAY ** step

        if a in ('bet', 'raise', 'allin'):
            # 이 액션 '시점까지' 공격한 street 수(재생 중 누적). 결정 시점의
            # 전체 수를 세는 action_events.aggressive_street_count 와는 시간 기준이
            # 다른 질문이라 합치지 않는다(ledger L047, 9단계 B2 KEEP).
            if stt not in aggressive_streets:
                aggressive_streets.append(stt)
            n_barrels = len(aggressive_streets)

            # canonical raise는 first-bet과 의미가 다르다.
            if a == 'raise' or ev.get('facing_kind') in ('bet', 'raise'):
                r = _raise_range(
                    r, action_board, stt, bluff, sz,
                    (ev.get('facing_price_frac')
                     if ev.get('facing_price_frac') is not None
                     else ev.get('facing_size_frac')), d, barrel,
                    n_barrels=n_barrels)
            else:
                r = _bet_range(
                    r, action_board, stt, bluff, sz, d, barrel,
                    n_barrels=n_barrels)

        elif a == 'call':
            # 올인 콜 또는 규칙상 raise가 닫힌 콜은 top value도 call에 남는다.
            # ordinary flat만 _call_range의 trap-removal 의미를 사용한다.
            faced = (ev.get('facing_price_frac')
                     if ev.get('facing_price_frac') is not None
                     else ev.get('facing_size_frac'))
            use_sz = sz if faced is None else faced
            if ev.get('allin_call') or ev.get('can_raise_before') is False:
                r = _continue_range(r, action_board, stt, use_sz, d)
            else:
                r = _call_range(r, action_board, stt, use_sz, d)

        elif a == 'check':
            r = _check_range(r, action_board, stt, cbet, d)
        else:
            out.append(None)
            continue
        # 감쇠는 '이미 강함을 대표한 뒤의 추가 공격'의 정보량을 줄이는 장치다
        # (_damp docstring). check/call 뒤에도 step 을 올리면 체크레이즈·
        # 콜 후 레이즈처럼 정보량이 가장 큰 공격이 오히려 덜 좁혀진다
        # (audit9 HAND 15: CO 체크레이즈 인식 레인지 90콤보 vs 무감쇠 42콤보).
        if a in ('bet', 'raise', 'allin'):
            step += 1
        out.append((_before, range_mass(r)) if measure else None)
    state['r'] = r
    state['step'] = step
    return out

