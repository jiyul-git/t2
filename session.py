"""제너레이터 기반 재개형 핸드 진행 + 쇼다운/사이드팟 정산 + 토너 세션."""
import random, os, itertools, zlib as _zlib
import bot, ranges as R, plan as PL, icm, runner as RU, reads as RD, gto as _GTO, persona as PS, money_pressure as MP, action_events as AE
import timing as TM
import range_posterior_v1 as RP

D = os.path.dirname(os.path.abspath(__file__))
# Current test rule: every player reaching showdown exposes their hand.
# Restore normal losing-hand mucking only when explicitly enabled.
SHOWDOWN_MUCK_ENABLED = os.environ.get('T2_SHOWDOWN_MUCK', '0') == '1'

def best5(cards): return bot.eval7(cards)


def oop_field(order, seat, folded=(), allin=()):
    """그 스트리트 액션 순서에서 **내 뒤에 아직 액션할 상대가 남아 있는가.**

    = last to act 가 아닌가. 포지션 라벨 목록이든 좌석 번호 목록이든 같다.
    폴드·올인은 더 이상 액션하지 않으므로 뒤에 있어도 세지 않는다.

    예전에는 h.POST 의 **절대** 인덱스 < 3 이었다. 그러면 CO 가 BTN 만
    상대해도 IP 로 세고, 헤즈업 포스트플랍에서는 BB·SB 가 **둘 다** OOP 가
    된다(POST 가 [BB, SB] 인데 길이가 2 라 둘 다 3 미만이다).
    """
    if seat not in order:
        return False
    i = order.index(seat)
    return any(x not in folded and x not in allin for x in order[i+1:])


def oop_vs(order, seat, other):
    """order 상에서 seat 이 other 보다 **먼저** 액션하는가."""
    if seat not in order or other not in order:
        return False
    return order.index(seat) < order.index(other)

def _cache_key(street, seat, n):
    return '%s|%s|%d' % (street, seat, n)


def _record_preflop_observer_range(pools, provenance, seat, pool, story):
    """Keep failed posterior evidence even when no combos can be sampled.

    A missing range must not be invented. Its error record must reach the
    decision seed regardless of whether a calloff equity can be computed.
    """
    provenance[seat] = dict(story or {})
    if pool:
        pools[seat] = pool


def _attach_p8_observer_evidence(seed, provenance):
    """Carry the complete source/missing/fallback contract into final logs.

    Called only when the optional conditional observer flag is enabled.
    No change to the numeric actor strategy or default-OFF fingerprints.
    """
    meta = {str(o): dict(m) for o, m in provenance.items()}
    seed['pf_opp_range_meta'] = meta
    if seed.get('pf_calloff_consumer') is not None:
        consumer = dict(seed['pf_calloff_consumer'])
        consumer['opponent_range_evidence'] = {
            key: dict(value) for key, value in meta.items()}
        consumer['range_estimate_status'] = 'unvalidated_conditional_or_legacy_estimate'
        consumer['mathematically_justified'] = False
        seed['pf_calloff_consumer'] = consumer
    return seed


def _merge_pf_seed(prev, new):
    """한 좌석의 프리플랍 판단/액션 스토리를 덮어쓰지 않고 이어 붙인다."""
    prev = dict(prev or {})
    out = dict(new or {})
    line = list(prev.get('pf_line') or [])
    line.append({
        'role': out.get('pf_role'),
        'act': out.get('pf_act'),
        'kind': out.get('pf_decision_kind'),
        'vs': out.get('pf_vs'),
        'level': out.get('pf_level'),
        'open_bb': out.get('pf_open_bb'),
        'n_callers': out.get('pf_n_callers'),
        'n_limpers': out.get('pf_n_limpers'),
        'can_raise': out.get('pf_can_raise'),
        'facing_allin': out.get('pf_facing_allin'),
        'pot_bb': out.get('pf_pot_bb'),
        'to_call_bb': out.get('pf_to_call_bb'),
        'pot_layers': [dict(x) for x in (out.get('pf_pot_layers') or [])],
        'opp_ranges_n': dict(out.get('pf_opp_ranges_n') or {}),
        'opp_ranges_mass': dict(out.get('pf_opp_ranges_mass') or {}),
        'opp_ranges_sig': dict(out.get('pf_opp_ranges_sig') or {}),
        'opp_range_meta': dict(out.get('pf_opp_range_meta') or {}),
        'call_ev_shadow': dict(out.get('pf_call_ev_shadow') or {})
                          if out.get('pf_call_ev_shadow') is not None else None,
        'calloff_compare': dict(out.get('pf_calloff_compare') or {})
                           if out.get('pf_calloff_compare') is not None else None,
        'calloff_consumer': dict(out.get('pf_calloff_consumer') or {})
                            if out.get('pf_calloff_consumer') is not None else None,
        'cold_context': dict(out.get('pf_cold_context') or {})
                        if out.get('pf_cold_context') is not None else None,
        'cold_audit': dict(out.get('pf_cold_audit') or {})
                      if out.get('pf_cold_audit') is not None else None,
        'stack_bb': out.get('pf_stack_bb'),
        'gto_spot': out.get('pf_gto_spot'),
    })
    out['pf_line'] = line
    out['pf_origin_role'] = prev.get(
        'pf_origin_role', prev.get('pf_role', out.get('pf_role')))
    out['pf_origin_act'] = prev.get(
        'pf_origin_act', prev.get('pf_act', out.get('pf_act')))
    return out

def _update_pf_state_after_apply(rnd, seat, aggressor, callers, limpers):
    """방금 적용된 실제 규칙 사건으로 preflop 상태를 갱신한다.

    문자열 'allin'만 보고 aggressor로 만들면 all-in call도 raise로 오인된다.
    """
    m = rnd.action_meta[-1]
    if m.get('raised'):
        return seat, 0, limpers
    a = m.get('action')
    if a == 'call' or m.get('allin_call'):
        if aggressor is not None:
            callers += 1
        elif seat not in limpers:
            limpers.append(seat)
    return aggressor, callers, limpers


def _pf_observation_flags(action_meta, seat):
    """공개 프리플랍 사건을 역할별 관측으로 분해한다.

    opener의 fold-to-3bet/4bet과 caller의 squeeze 대응을 섞지 않는다.
    """
    full_before = 0
    first_raiser = None
    second_raiser = None
    prior = []
    called_first_raise = False
    out = {
        'threebet_chance': False, 'did_threebet': False,
        'faced_threebet_as_opener': False, 'folded_to_threebet_as_opener': False,
        'fourbet_chance_as_opener': False, 'did_fourbet_as_opener': False,
        'faced_fourbet_as_threebettor': False, 'folded_to_fourbet_as_threebettor': False,
        'backraise_chance_as_caller': False, 'did_backraise': False,
        'folded_to_squeeze_after_call': False,
        'cold_reraise_chance': False,
        'cold_reraise_call': False,
        'cold_reraise_raise': False,
        'cold_reraise_fold': False,
    }

    for m in action_meta:
        x = m.get('seat')
        if x == seat:
            a = m.get('action')
            # 아직 자발적 액션이 없고 첫 full raise를 맞은 자리 = 3bet 기회.
            if full_before == 1 and not prior:
                out['threebet_chance'] = True
                out['did_threebet'] = bool(m.get('full_raise'))

            # P7: 자발적 액션 전 open + re-raise(2+ full raises)를 처음
            # 맞은 cold response. opener/3bettor/caller 역할과 별도다.
            if full_before >= 2 and not prior:
                out['cold_reraise_chance'] = True
                out['cold_reraise_raise'] = bool(m.get('raised'))
                out['cold_reraise_call'] = bool(
                    not m.get('raised')
                    and (m.get('allin_call') or a == 'call'))
                out['cold_reraise_fold'] = (a == 'fold')

            # 첫 raiser가 두 번째 full raise를 맞으면 opener vs 3bet.
            if seat == first_raiser and full_before == 2:
                out['faced_threebet_as_opener'] = True
                out['folded_to_threebet_as_opener'] = (a == 'fold')
                out['fourbet_chance_as_opener'] = True
                out['did_fourbet_as_opener'] = bool(m.get('full_raise'))

            # 두 번째 raiser가 세 번째 full raise를 맞으면 3bettor vs 4bet.
            if seat == second_raiser and full_before == 3:
                out['faced_fourbet_as_threebettor'] = True
                out['folded_to_fourbet_as_threebettor'] = (a == 'fold')

            # 첫 raise를 콜한 뒤 두 번째 full raise(squeeze)가 돌아온 상태.
            if called_first_raise and full_before == 2:
                out['backraise_chance_as_caller'] = True
                out['did_backraise'] = bool(m.get('full_raise'))
                out['folded_to_squeeze_after_call'] = (a == 'fold')

            if full_before == 1 and a == 'call' and not m.get('raised'):
                called_first_raise = True
            prior.append(m)

        if m.get('full_raise'):
            full_before += 1
            if full_before == 1:
                first_raiser = x
            elif full_before == 2:
                second_raiser = x

    return out


def _preflop_public_action_context(action_meta, target, bb):
    """F8-D6-B: pf_seed가 없는 좌석의 공개 preflop 행동을 range 역할로 복원.

    실제 persona는 보지 않는다. action_meta의 규칙 사건만 사용한다.
    """
    metas = list(action_meta or [])
    idxs = [i for i, m in enumerate(metas) if m.get('seat') == target]
    if not idxs:
        return {
            'action': 'unacted', 'opener_seat': None,
            'open_bb': 2.5, 'n_callers': 0, 'raise_level': 1,
        }

    i = idxs[-1]
    m = metas[i]
    before = metas[:i]
    full_before = [x for x in before if x.get('full_raise')]
    last_raiser = full_before[-1].get('seat') if full_before else None

    if m.get('raised'):
        action = 'open' if not full_before else '3bet'
        # 앞의 full raise 가 전부 이미 올인한 좌석의 것이면(숏스택 올인 위 레이즈)
        # 이건 그 사람에 대한 3벳이 아니라 **아이솔레이트**다. 3벳 레인지(최상위
        # 몇 %)로 읽으면 뒤 사람이 자기 에쿼티를 크게 과소평가한다
        # (audit9 HAND 67: 2.9bb 올인 위 BTN 레이즈를 UTG 3벳으로 읽어 SB 88 eq 0.20).
        if full_before and all(x.get('actor_allin_after') for x in full_before):
            action = 'open'
    elif m.get('allin_call') or m.get('action') == 'call':
        action = 'call' if full_before else 'limp'
    elif m.get('action') == 'check':
        action = 'check'
    else:
        action = m.get('action') or 'unacted'

    # 현재 response가 마주한 가격은 action 직전 current target.
    open_bb = (
        float(m.get('pre_current', 0) or 0) / max(1.0, float(bb or 1))
        if full_before else 2.5)

    # 마지막 raise 뒤 target보다 먼저 콜한 좌석 수.
    n_callers = 0
    if full_before:
        last_raise_idx = max(
            j for j, x in enumerate(before) if x.get('full_raise'))
        for x in before[last_raise_idx+1:]:
            if x.get('allin_call') or (
                    x.get('action') == 'call' and not x.get('raised')):
                n_callers += 1

    return {
        'action': action,
        'opener_seat': last_raiser,
        'open_bb': float(open_bb),
        'n_callers': int(n_callers),
        'raise_level': max(1, len(full_before)),
    }


def _preflop_story_range(range_profile, pos, stack_bb, dead, seats, ante,
                         action, pfo=None, public=None, polar=0.0,
                         fourbet_rate=None):
    """Rebuild a public preflop range without forgetting earlier actions.

    A 4bet by the original opener is conditional on that player's RFI range.
    Treating it as a fresh 3bet can query an impossible position pair
    (e.g. LJ '3betting' BB), yield an empty range, and trigger the neutral
    all-combos fallback.  For opener_backaction we therefore keep the RFI
    support as the prior and reweight it by the observed 4bet event.
    """
    pfo = dict(pfo or {})
    public = dict(public or {})
    opener_pos = pfo.get('pf_vs') if pfo else public.get('opener_pos')
    open_bb = (float(pfo.get('pf_open_bb', 2.5) or 2.5)
               if pfo else float(public.get('open_bb', 2.5) or 2.5))
    n_callers = (int(pfo.get('pf_n_callers', 0) or 0)
                 if pfo else int(public.get('n_callers', 0) or 0))
    level = (int(pfo.get('pf_level', 1) or 1)
             if pfo else int(public.get('raise_level', 1) or 1))

    # 이 행동을 GTO 기준이 정했으면 상대 레인지도 같은 빈도로(2026-10-30). 기준 밖이면 아래 옛 경로.
    if pfo.get('pf_gto_spot'):
        rr, meta = R.gto_pf_story_range(
            pfo, dead, range_profile, pos, float(stack_bb or 0.0), seats=seats, ante=ante,
            old_range=lambda: _preflop_story_range(
                range_profile, pos, stack_bb, dead, seats, ante, action,
                pfo=dict(pfo, pf_gto_spot=None), public=public, polar=polar,
                fourbet_rate=fourbet_rate)[0])
        if rr is not None:
            return rr, meta

    if (pfo and action == '3bet' and level >= 2
            and pfo.get('pf_decision_kind') == 'opener_backaction'):
        line = list(pfo.get('pf_line') or [])
        origin = next((x for x in line if x.get('role') == 'open'), None)
        origin_stack = (float(origin.get('stack_bb'))
                        if origin and origin.get('stack_bb') is not None
                        else float(stack_bb or 0.0))
        prior = R.preflop_range(
            range_profile, pos, 'open', origin_stack, dead,
            seats=seats, ante=ante)
        rate = (float(fourbet_rate)
                if fourbet_rate is not None else float(RD.PRIOR['pf_4bet']))
        rr = R.preflop_reraise_posterior(prior, rate, polar=polar)
        return rr, {
            'source': 'opener_rfi_to_4bet_posterior',
            'action': '4bet',
            'raise_level': level,
            'fourbet_rate': rate,
            'prior_n': len(prior),
            'prior_mass': R.range_mass(prior),
            'posterior_n': len(rr),
            'posterior_mass': R.range_mass(rr),
        }

    rr = R.preflop_range(
        range_profile, pos, action, float(stack_bb or 0.0), dead,
        n_callers=n_callers, opener_pos=opener_pos, open_bb=open_bb,
        seats=seats, ante=ante, polar=polar, raise_level=level)
    return rr, {
        'source': 'standard_preflop_range',
        'action': action,
        'raise_level': level,
        'opener_pos': opener_pos,
        'open_bb': open_bb,
    }


def line_spot_kind(seat, street_aggr, aggr_live, acted_once, checked_now, bet_seen):
    """이 첫 액션이 리드/프로브 '기회'인가. 'lead' / 'probe' / None.

    리드(동크): 이번 스트리트 첫 벳이 아직 없고, 직전 스트리트 공격자가 아닌
      사람이, 살아서 대응할 수 있는 공격자보다 **먼저** 액션한다.
    프로브(스탭): 첫 벳이 아직 없고, 공격자가 이미 체크했거나 대응할 공격자가
      없다(공격자 없음·폴드·올인).
    공격자 자신의 첫 액션은 c벳/배럴/지연 c벳 기회이고 여기서 다루지 않는다.
    """
    if bet_seen or seat in acted_once or seat == street_aggr:
        return None
    if aggr_live and street_aggr not in acted_once:
        return 'lead'
    if street_aggr is None or not aggr_live or street_aggr in checked_now:
        return 'probe'
    return None

def _cold_reraise_context(action_meta, actor, order, folded=(), allin=()):
    """두 번 이상 full raise가 누적된 현재 프리플랍 문맥.

    이름은 P7 호환을 위해 유지하지만 cold 전용이 아니다.
    이미 open/call/3bet으로 행동했던 플레이어가 다시 액션을 맞는 경우에도
    현재 raise story와 아직 뒤에서 행동할 좌석을 보존한다.

    hidden persona는 읽지 않고 공개 action_meta만 사용한다.
    """
    metas = list(action_meta or [])
    raisers = [m.get('seat') for m in metas if m.get('full_raise')]
    if len(raisers) < 2:
        return None
    order = list(order or [])
    behind = []
    if actor in order:
        i = order.index(actor)
        dead = set(folded or ()) | set(allin or ())
        behind = [
            x for x in order[i+1:]
            if x != actor and x not in dead
        ]
    return {
        'original_opener_seat': raisers[0],
        'reraiser_seat': raisers[-1],
        'raise_seats': list(raisers),
        'raise_count': len(raisers),
        'actor_previously_acted': any(m.get('seat') == actor for m in metas),
        'players_behind': behind,
    }


# Canonical postflop semantics live in action_events.py.
# Keep these names as compatibility aliases because audit/verifier code imports them.
_facing_wager_context = AE.facing_wager_context
_postflop_response_context = AE.response_context
_postflop_street_outcome = AE.street_outcome

def _decision_pot_layers(prior_contrib, street_contrib, folded, stacks,
                         hero=None, dead=0):
    """판단 시점 누적 기여를 main/side-pot contribution layer로 보존한다.

    기록/감사용 read-only provenance다. 전략 함수에는 넘기지 않는다.

    - prior_contrib: 완료된 이전 street까지의 누적 기여
    - street_contrib: 현재 street에서 지금까지의 기여
    - folded: 이미 폴드한 좌석. 칩은 pot amount에 남지만 eligibility에서는 빠진다.
    - stacks: 현재 남은 스택. eligible seat 중 0이면 locked all-in,
      양수면 아직 행동 가능한 active seat로 분류한다.
    - dead: ante 등 개인 contribution이 아닌 dead money. 첫/main layer에만 더한다.

    아직 콜되지 않은 현재 wager도 contribution level로 보존한다. 그 upper layer에서
    hero_eligible=False일 수 있으며, 이후 F8 EV 단계가 '콜하면 새로 contest하게 되는
    금액'을 계산할 때 이 차이를 사용한다.
    """
    prior = dict(prior_contrib or {})
    street = dict(street_contrib or {})
    folded = set(folded or ())
    stacks = dict(stacks or {})

    seats = sorted(
        set(prior) | set(street) | set(stacks),
        key=lambda x: str(x))
    total = {
        s: float(prior.get(s, 0) or 0) + float(street.get(s, 0) or 0)
        for s in seats
    }
    levels = sorted(set(v for v in total.values() if v > 0))

    # 일반 게임에서는 blind/contribution level이 항상 있으나, dead-only 상태도
    # provenance 합계가 보존되도록 명시적으로 다룬다.
    if not levels:
        if float(dead or 0) <= 0:
            return []
        elig = [s for s in seats if s not in folded]
        locked = [s for s in elig if float(stacks.get(s, 0) or 0) <= 0]
        active = [s for s in elig if float(stacks.get(s, 0) or 0) > 0]
        return [{
            'level': 0.0,
            'amount': float(dead),
            'contributors': [],
            'eligible_seats': elig,
            'hero_eligible': (hero in elig) if hero is not None else None,
            'locked_allin_seats': locked,
            'active_seats': active,
            'locked_allin_opponents': [s for s in locked if s != hero],
            'active_opponents': [s for s in active if s != hero],
        }]

    out = []
    prev = 0.0
    first = True
    for lv in levels:
        contributors = [s for s in seats if total.get(s, 0) >= lv]
        amount = (lv - prev) * len(contributors)
        if first:
            amount += float(dead or 0)
            first = False
        eligible = [s for s in contributors if s not in folded]
        locked = [
            s for s in eligible if float(stacks.get(s, 0) or 0) <= 0]
        active = [
            s for s in eligible if float(stacks.get(s, 0) or 0) > 0]
        out.append({
            'level': float(lv),
            'amount': float(amount),
            'contributors': contributors,
            'eligible_seats': eligible,
            'hero_eligible': (hero in eligible) if hero is not None else None,
            'locked_allin_seats': locked,
            'active_seats': active,
            'locked_allin_opponents': [s for s in locked if s != hero],
            'active_opponents': [s for s in active if s != hero],
        })
        prev = lv
    return out


def layer_equities_by_pot_layer(hero_seat, hero_cards, board, pot_layers,
                                  active_ranges, locked_ranges, sims=600,
                                  seed=None, capture_sampling=False,
                                  range_metadata=None):
    """F8-D3: 현재 참가 가능한 pot layer별 showdown equity.

    소비처(stage9 B5 확인, L189): 프리플랍 순수 콜오프와 포스트플랍 콜 판단에서
    `_layer_call_summary` 를 거쳐 `act_with_plan(call_value=...)` 의 layer-call EV
    로 **판단에 쓰인다**(완전한 layer 요약 + 뒤 좌석 없음일 때). 이름의
    'diagnostic' 과 '기록 전용' 문구는 이 소비를 빠뜨려 고쳤다. 블러프 레이즈의
    fold/call 가상 상태 계산(D4)은 기록용이다.

    range가 하나라도 없으면 임의 fallback을 만들지 않고 complete=False,
    equity=None 으로 남긴다. hero_eligible=False인 pending wager layer도
    현재 상태의 equity로 해석하지 않는다. D4가 fold/call 가상 상태를
    따로 구성할 때 처리한다.
    """
    active_ranges = dict(active_ranges or {})
    locked_ranges = dict(locked_ranges or {})
    range_metadata = dict(range_metadata or {})
    out = []

    for idx, layer in enumerate(pot_layers or []):
        eligible = list(layer.get('eligible_seats') or [])
        opps = sorted((x for x in eligible if x != hero_seat), key=lambda x: str(x))
        missing = []
        pools = []
        sources = {}
        missing_details = {}

        for o in opps:
            _rm = range_metadata.get(o) or {}
            if _rm.get('complete') is False:
                missing.append(o)
                missing_details[str(o)] = dict(_rm)
            elif o in active_ranges and active_ranges.get(o):
                # list() 로 감싸면 weighted posterior 가 균등 support 로 평탄화된다
                # (audit9 HAND 17: 콜드 4벳 올인 레인지 KQs eq 0.323 → 0.442 로 부풀어
                # KQs 가 92bb 콜오프). equity_vs_combos 는 weighted pool 을 그대로 받는다.
                pools.append(active_ranges[o])
                sources[str(o)] = 'active'
            elif o in locked_ranges and locked_ranges.get(o):
                pools.append(locked_ranges[o])
                sources[str(o)] = 'locked_allin'
            else:
                missing.append(o)
                missing_details[str(o)] = dict(_rm)

        row = {
            'idx': idx,
            'level': layer.get('level'),
            'amount': layer.get('amount'),
            'hero_eligible': bool(layer.get('hero_eligible')),
            'opponents': opps,
            'range_sources': sources,
            'missing_ranges': missing,
            'missing_range_details': missing_details,
            'complete': False,
            'equity': None,
            'sims': int(sims),
        }

        # Evidence must survive successful *and* incomplete pot layers.
        # Keep the PR24 epoch fields untouched; they refer to the actor BF
        # at observer reconstruction time, not necessarily action time.
        _actor_evidence = {
            str(o): dict(range_metadata[o])
            for o in opps
            if o in range_metadata
            and 'actor_bf_provenance' in (range_metadata.get(o) or {})
        }
        if _actor_evidence:
            row['range_provenance'] = _actor_evidence

        if not row['hero_eligible']:
            row['reason'] = 'hero_not_currently_eligible'
        elif missing:
            unavailable = any(
                any('unsupported' in str(v) or 'not_supported' in str(v)
                    for v in (meta.get('missing') or []))
                for meta in missing_details.values())
            row['reason'] = ('unsupported_opponent_model' if unavailable
                             else 'missing_opponent_range')
        elif not opps:
            row['complete'] = True
            row['equity'] = 1.0
            row['reason'] = 'sole_eligible'
        else:
            _eq_seed = None
            if seed is not None:
                _eq_seed = _zlib.crc32(
                    ('%s|%s|%s' % (
                        int(seed), idx,
                        ','.join(str(x) for x in opps))).encode())
            row['seed'] = _eq_seed
            # Always collect status; verbose replay capture is optional.
            _mc_audit = {}
            _equity = bot.equity_vs_combos(
                hero_cards, board, pools, sims=int(sims),
                seed=_eq_seed, audit=_mc_audit)
            row['requested_samples'] = _mc_audit['requested']
            row['valid_samples'] = _mc_audit['accepted']
            row['rejected_samples'] = _mc_audit['rejected']
            row['sample_variance'] = _mc_audit['sample_variance']
            row['split_pot_draws'] = _mc_audit['split_pot_draws']
            row['reason'] = _mc_audit['reason']
            row['complete'] = bool(_mc_audit['complete'])
            if row['complete'] and _equity is not None:
                row['equity'] = round(float(_equity), 6)
            if not row['complete']:
                row['observed_sample_mean'] = _mc_audit['mean_share']
            if capture_sampling:
                row['sampling'] = _mc_audit

        out.append(row)

    return out


def _project_call_layers(prior_contrib, street_contrib, folded, stacks,
                         hero, tocall, dead=0):
    """F8-D4 shadow: hero가 현재 가격을 콜한 직후의 pot geometry.

    전략에는 사용하지 않는다. 현재 street hero contribution에 실제 incremental
    call만 더하고, hero remaining stack도 같은 금액만 줄인 뒤 D1 layer builder를
    다시 호출한다.

    상대의 아직 매칭되지 않은 초과분은 별도 ineligible upper layer로 남을 수 있다.
    이후 EV summary는 hero_eligible layer만 합산하므로 uncalled excess를 이길 수 있는
    돈으로 오인하지 않는다.
    """
    street2 = dict(street_contrib or {})
    stacks2 = dict(stacks or {})
    cost = max(0.0, min(float(tocall or 0), float(stacks2.get(hero, 0) or 0)))
    street2[hero] = float(street2.get(hero, 0) or 0) + cost
    stacks2[hero] = max(0.0, float(stacks2.get(hero, 0) or 0) - cost)
    layers = _decision_pot_layers(
        prior_contrib, street2, folded, stacks2, hero=hero, dead=dead)
    return layers, cost


def _layer_investment_summary(incremental_cost, projected_layers, projected_equities):
    """Pot-layer 결과의 incremental chip-EV 공통 계산.

    hero가 현재 시점부터 새로 넣는 cost만 비용으로 센다. 이전 기여분은 sunk cost다.
    hero-eligible layer의 showdown return만 합산하며, 필요한 equity가 하나라도 없으면
    incomplete로 남긴다.
    """
    rows = {int(r.get('idx')): r for r in (projected_equities or [])}
    contestable = 0.0
    gross = 0.0
    missing = []
    incomplete_reasons = {}

    for idx, layer in enumerate(projected_layers or []):
        if not layer.get('hero_eligible'):
            continue
        amount = float(layer.get('amount', 0) or 0)
        contestable += amount
        row = rows.get(idx)
        if not row or not row.get('complete') or row.get('equity') is None:
            missing.append(idx)
            incomplete_reasons[idx] = {
                'reason': row.get('reason', 'missing_equity_layer') if row else 'missing_equity_layer',
                'requested_samples': row.get('requested_samples') if row else None,
                'valid_samples': row.get('valid_samples') if row else None,
                'missing_ranges': row.get('missing_ranges', []) if row else [],
                'missing_range_details': row.get('missing_range_details', {}) if row else {},
            }
            if row and row.get('range_provenance'):
                incomplete_reasons[idx]['range_provenance'] = dict(
                    row['range_provenance'])
            continue
        gross += amount * float(row['equity'])

    cost = max(0.0, float(incremental_cost or 0))
    complete = (not missing and contestable > 0)
    if not complete:
        return {
            'complete': False,
            'incremental_cost': cost,
            'contestable_after_action': contestable,
            'gross_return': None,
            'chip_ev': None,
            'effective_equity': None,
            'breakeven_equity': (
                round(cost / contestable, 6) if contestable > 0 else None),
            'missing_equity_layers': missing,
            'incomplete_reasons': incomplete_reasons,
        }

    return {
        'complete': True,
        'incremental_cost': cost,
        'contestable_after_action': contestable,
        'gross_return': round(gross, 6),
        'chip_ev': round(gross - cost, 6),
        'effective_equity': round(gross / contestable, 6),
        'breakeven_equity': round(cost / contestable, 6),
        'missing_equity_layers': [],
        'incomplete_reasons': {},
    }


def _layer_call_summary(call_cost, projected_layers, projected_equities):
    """F8-D4 shadow: layer별 showdown return을 incremental call chip-EV로 합친다.

    fold의 미래 현금흐름을 0으로 두고 이미 넣은 칩은 sunk cost로 취급한다.

      gross_return = Σ equity(layer) * amount(layer), hero-eligible layers only
      call_chip_ev = gross_return - incremental_call_cost
      effective_equity = gross_return / contestable_after_call
      breakeven_equity = call_cost / contestable_after_call

    하나라도 필요한 layer equity가 unknown이면 숫자를 발명하지 않고 incomplete로
    반환한다. 이 summary 역시 아직 행동에 연결하지 않는다.
    """
    base = _layer_investment_summary(
        call_cost, projected_layers, projected_equities)
    return {
        'complete': base['complete'],
        'call_cost': base['incremental_cost'],
        'contestable_after_call': base['contestable_after_action'],
        'gross_return': base['gross_return'],
        'call_chip_ev': base['chip_ev'],
        'effective_equity': base['effective_equity'],
        'breakeven_equity': base['breakeven_equity'],
        'missing_equity_layers': base['missing_equity_layers'],
        'incomplete_reasons': base['incomplete_reasons'],
    }


def _terminal_hu_call_icm(stacks, contrib, folded, table_seats, hero,
                          opponent, cost, dead, call_layers, payouts,
                          remaining, effective_equity, unit=1,
                          odd_order=None):
    """Exact payout-ICM win/lose/tie states for a terminal heads-up call.

    Only when the complete remaining field is at this table (<=9 players)
    and exactly hero + one all-in opponent still hold cards. This calculation
    uses the ACTUAL incremental call loss and contested prize, unlike a global
    bubble factor evaluated at an unrelated stack-risk amount.

    With showdown equity e = P(win) + P(tie)/2, the tie probability is not
    known from e alone. We report the exact ICM-EV bounds over all feasible
    tie frequencies; no invented tie frequency is used.
    """
    seats = list(table_seats or [])
    if (not payouts or not seats or len(seats) > icm.EXACT_MAX
            or int(remaining or 0) != len(seats)
            or set(seats) != set(stacks or {})
            or set(seats) - set(folded or ()) != {hero, opponent}
            or float((stacks or {}).get(opponent, 0) or 0) != 0
            or not call_layers or effective_equity is None):
        return None
    cost = float(cost)
    e = float(effective_equity)
    if cost <= 0 or e < 0 or e > 1:
        return None

    # The pending call is not part of the current pot or the hero stack yet.
    before = {x: float(stacks[x]) for x in seats}
    if before[hero] < cost:
        return None
    pot = sum(float(v) for v in (contrib or {}).values()) + float(dead or 0)
    fold = dict(before)
    fold[opponent] += pot

    base = dict(before)
    base[hero] -= cost
    win, lose, tie = dict(base), dict(base), dict(base)
    contestable_after_call = 0.0
    for layer in call_layers:
        amount = float(layer.get('amount') or 0)
        if amount < 0 or abs(amount - round(amount)) > 1e-9:
            # Tournament chip units must be represented exactly here.
            return None
        eligible = set(layer.get('eligible_seats') or [])
        if hero in eligible:
            contestable_after_call += amount
        if eligible == {hero, opponent}:
            win[hero] += amount
            lose[opponent] += amount
            # The LIVE settlement does not always split chips 50/50:
            # SB-unit rounding and BTN-left remainder apply per layer.
            winnings = _split_pot_winnings(
                int(amount), [hero, opponent], unit=unit, odd_order=odd_order)
            tie[hero] += winnings[hero]
            tie[opponent] += winnings[opponent]
        elif eligible == {hero} or eligible == {opponent}:
            only = next(iter(eligible))
            for state in (win, lose, tie):
                state[only] += amount
        else:
            return None

    # For covering opponent overbets, full pre-call contributions include an
    # opponent-only upper layer. It never belongs in the hero's call price.
    contestable_before_call = contestable_after_call - cost
    if contestable_before_call <= 0 or contestable_after_call > pot + cost + 1e-6:
        return None

    chips = sum(before.values()) + pot
    if any(abs(sum(state.values()) - chips) > 1e-6
           for state in (fold, win, lose, tie)):
        return None

    order = sorted(seats)
    hidx = order.index(hero)
    pays = list(payouts)
    def prize(state):
        return icm.icm_equity([state[k] for k in order], pays)[hidx]
    f, w, l, t = prize(fold), prize(win), prize(lose), prize(tie)
    gain, loss = w-f, f-l
    if gain <= 0 or loss < 0:
        return None
    # ICM break-even for win/lose outcomes, allowing unequal win/loss chips.
    required_no_tie = loss / (gain + loss)
    # The planner calls required_equity(contestable_before_call, cost, bf).
    # Inverting THAT SAME equation requires the contestable pot, not the
    # total contribution pot (which may contain uncalled opponent excess).
    # An equivalent BF is a derived algebraic conversion, NOT a fitted prior.
    bf_at_price = (loss / gain) * (contestable_before_call / cost)
    tie_max = 2.0 * min(e, 1.0-e)
    ev_no_tie = l + e * (w-l) - f
    ev_max_tie = ev_no_tie + tie_max * (t - (w+l)/2.0)
    lo, hi = min(ev_no_tie, ev_max_tie), max(ev_no_tie, ev_max_tie)
    verdict = ('call' if lo > 0 else 'fold' if hi < 0 else 'uncertain')
    return {
        'source': 'exact_terminal_hu_payout_icm',
        'fold_prize': f,
        'win_prize': w,
        'lose_prize': l,
        'tie_prize': t,
        'no_tie_breakeven_equity': required_no_tie,
        'equivalent_bubble_factor': bf_at_price,
        'full_pre_call_pot': pot,
        'contestable_before_call': contestable_before_call,
        'contestable_after_call': contestable_after_call,
        'uncalled_opponent_excess_after_call': (
            pot + cost - contestable_after_call),
        'fold_stacks': fold, 'win_stacks': win,
        'lose_stacks': lose, 'tie_stacks': tie,
        'equity_input': e,
        'payout_ev_lower': lo,
        'payout_ev_upper': hi,
        'tie_probability_not_inferred': True,
        'sampling_error_not_included': True,
        'opponent_range_error_not_included': True,
        'objective_action_with_fixed_equity': verdict,
    }


def _perceived_fold_to_bet_probability(profile, opp_est, street):
    """F8-D5-B shadow: 기존 read 체계로부터 target fold-to-bet 확률을 복원.

    새 prior/계수를 만들지 않는다.
      baseline = reads.PRIOR['fold_to_bet']
      exploit = baseline + street_gap(read_opponent(...), street)
      final    = blend(baseline, exploit, read_weight)

    read_opponent 내부의 attention/range_read/adaptability/data 게이트를 그대로 쓴다.
    """
    base = float(RD.PRIOR.get('fold_to_bet', 0.52))
    if not opp_est:
        return round(base, 6), {
            'baseline': base, 'read_weight': 0.0, 'street_gap': 0.0}
    rd = PS.read_opponent(profile, opp_est)
    w = float(rd.get('w', 0.0) or 0.0)
    gap = float(PS.street_gap(rd, street) or 0.0)
    seen = max(0.0, min(1.0, base + gap))
    p = PS.blend(base, seen, w) if w > 0 else base
    return round(max(0.0, min(1.0, p)), 6), {
        'baseline': base,
        'read_weight': round(w, 6),
        'street_gap': round(gap, 6),
        'seen_probability': round(seen, 6),
    }


def _combine_fold_call_ev(p_fold, fold_summary, call_summary, raise_possible):
    """F8-D5-B shadow expected EV.

    fold/call가 exhaustive일 때만 합친다. raise가 가능한 스팟은 incomplete로
    남긴다 — 현재 코드에는 'bet을 맞고 raise하는 빈도' 전용 관측이 없으므로
    aggression/fold-to-raise 등 다른 사건으로 대체하지 않는다.
    """
    pf = max(0.0, min(1.0, float(p_fold or 0)))
    if raise_possible:
        return {
            'complete': False,
            'reason': 'raise_branch_unmodeled',
            'p_fold': round(pf, 6),
            'p_call': None,
            'expected_chip_ev': None,
        }
    if not (fold_summary and call_summary
            and fold_summary.get('complete') and call_summary.get('complete')):
        return {
            'complete': False,
            'reason': 'conditional_ev_incomplete',
            'p_fold': round(pf, 6),
            'p_call': round(1.0 - pf, 6),
            'expected_chip_ev': None,
        }
    ev = (pf * float(fold_summary['chip_ev'])
          + (1.0 - pf) * float(call_summary['chip_ev']))
    return {
        'complete': True,
        'reason': 'fold_call_exhaustive',
        'p_fold': round(pf, 6),
        'p_call': round(1.0 - pf, 6),
        'expected_chip_ev': round(ev, 6),
    }


def _project_bet_outcome_layers(prior_contrib, street_contrib, folded, stacks,
                                hero, target, bet_increment, target_action,
                                dead=0):
    """F8-D5-A shadow: hero bet 뒤 target fold/call의 pot geometry.

    첫 단계는 단일 active target의 두 조건부 결과만 모델링한다.
    raise는 별도 분기라 여기서 섞지 않는다.

    target_action:
      fold -> target은 모든 layer eligibility를 잃는다.
      call -> target이 hero의 현재-street target까지 가능한 만큼 매칭한다.

    hero/target의 unmatched excess는 contribution layer로 남고, sole-eligible layer는
    equity=1로 계산되어 사실상 uncalled return으로 상쇄된다.
    """
    if target_action not in ('fold', 'call'):
        raise ValueError('target_action must be fold/call')

    street2 = dict(street_contrib or {})
    stacks2 = dict(stacks or {})
    folded2 = set(folded or ())

    hero_cost = max(
        0.0, min(float(bet_increment or 0), float(stacks2.get(hero, 0) or 0)))
    street2[hero] = float(street2.get(hero, 0) or 0) + hero_cost
    stacks2[hero] = max(0.0, float(stacks2.get(hero, 0) or 0) - hero_cost)

    target_cost = 0.0
    if target_action == 'fold':
        folded2.add(target)
    else:
        need = max(
            0.0,
            float(street2.get(hero, 0) or 0)
            - float(street2.get(target, 0) or 0))
        target_cost = min(need, float(stacks2.get(target, 0) or 0))
        street2[target] = float(street2.get(target, 0) or 0) + target_cost
        stacks2[target] = max(
            0.0, float(stacks2.get(target, 0) or 0) - target_cost)

    layers = _decision_pot_layers(
        prior_contrib, street2, folded2, stacks2, hero=hero, dead=dead)
    return layers, hero_cost, target_cost


def _barrel_count(full_meta, current_meta, seat, current_street):
    """상대가 공격한 postflop street 수. canonical event 해석을 재사용."""
    return AE.aggressive_street_count(
        full_meta, current_meta, seat, current_street)


def _money_jump_observe(h, seat, rnd, street, profile, to_call=0, pot=0,
                        facing_seat=None, decision_context=None,
                        facing_read=None):
    """행동을 바꾸지 않고 머니점프/스택/자리의 공개 상태만 기록한다."""
    bb = max(1, getattr(h, 'bb', 1) or 1)
    mj = dict(getattr(h, 'money_jump', None) or {})
    field = [float(x) for x in (getattr(h, 'field_stacks', ()) or ()) if x > 0]
    start = float((getattr(h, '_start_stacks', {}) or {}).get(
        seat, rnd.stacks.get(seat, 0) + rnd.contrib.get(seat, 0)))
    behind = float(rnd.stacks.get(seat, 0))

    shorter = sorted(x for x in field if x < start)
    n_others = max(0, len(field) - 1)
    nearest_shorter = max(shorter) if shorter else None
    shortest = min(shorter) if shorter else None
    median_shorter = (shorter[len(shorter)//2] if shorter else None)

    order = list(rnd.order)
    decision_context = dict(decision_context or {})
    pos = (getattr(h, 'pos', {}) or {}).get(seat)
    pre_order = list(getattr(h, 'PRE', []) or [])
    n_seats = len(getattr(h, 'seats', []) or pre_order)
    if pos in pre_order and 'BB' in pre_order:
        if pos == 'BB':
            hands_to_next_bb = n_seats
        else:
            hands_to_next_bb = pre_order.index('BB') - pre_order.index(pos)
            if hands_to_next_bb <= 0:
                hands_to_next_bb += n_seats
    else:
        hands_to_next_bb = None

    ante_on = (getattr(h, 'ante', 0) or 0) > 0
    orbit_cost_bb = 1.5 + (1.0 if ante_on else 0.0)
    # 현재 SB/BB의 강제 납부는 rnd.stacks에 이미 반영됐다. 지금부터 다음 BB까지
    # 추가로 버틸 비용을 본다. SB만 다음 핸드 BB라 이미 낸 SB 0.5BB를 제외한다.
    forced_to_next_bb = ((1.0 + (1.0 if ante_on else 0.0))
                         if pos == 'SB' else orbit_cost_bb)

    pending = []
    if seat in order:
        i = order.index(seat)
        cyc = order[i+1:] + order[:i]
        for x in cyc:
            if x == seat or x in rnd.folded or x in rnd.allin:
                continue
            if x not in rnd.acted or rnd.to_call(x) > 0:
                pending.append(x)

    start_stacks = getattr(h, '_start_stacks', {}) or {}
    targets = []
    for x in pending:
        xs = float(start_stacks.get(
            x, rnd.stacks.get(x, 0) + rnd.contrib.get(x, 0)))
        xb = float(rnd.stacks.get(x, 0))
        _ts = sorted(v for v in field if v < xs)
        _tm = (_ts[len(_ts)//2] if _ts else None)
        _tpos = (getattr(h, 'pos', {}) or {}).get(x)
        _tforced = ((1.0 + (1.0 if ante_on else 0.0))
                    if _tpos == 'SB' else orbit_cost_bb)
        _tbb = xs / bb
        targets.append({
            'seat': x,
            'pid': (getattr(h, 'seat_pid', {}) or {}).get(x),
            'pos': _tpos,
            'stack_bb': round(_tbb, 3),
            'stack_behind_bb': round(xb / bb, 3),
            'stack_ratio_to_me': round(xs / max(1.0, start), 4),
            'i_cover': bool(start > xs),
            'covers_me': bool(xs > start),
            'n_shorter': len(_ts),
            'median_shorter_ratio': (
                round(_tm / max(1.0, xs), 4) if _tm is not None else None),
            'forced_cost_to_next_bb': round(_tforced, 3),
            'stack_after_next_bb_if_fold_all': round(
                max(0.0, xb / bb - _tforced), 3),
            'forced_cost_share_of_stack': round(
                _tforced / max(0.001, xb / bb), 4),
            'bf': round(h.bf(x), 4) if hasattr(h, 'bf') else 1.0,
        })

    live_opp = [x for x in rnd.live() if x != seat]
    live_stacks = [float(start_stacks.get(
        x, rnd.stacks.get(x, 0) + rnd.contrib.get(x, 0))) for x in live_opp]

    facing = None
    if facing_seat is not None and facing_seat != seat:
        facing = next((dict(t) for t in targets if t['seat'] == facing_seat), None)
        if facing is None:
            xs = float(start_stacks.get(
                facing_seat,
                rnd.stacks.get(facing_seat, 0) + rnd.contrib.get(facing_seat, 0)))
            xb = float(rnd.stacks.get(facing_seat, 0))
            _ts = sorted(v for v in field if v < xs)
            _tm = (_ts[len(_ts)//2] if _ts else None)
            _tpos = (getattr(h, 'pos', {}) or {}).get(facing_seat)
            _tforced = ((1.0 + (1.0 if ante_on else 0.0))
                        if _tpos == 'SB' else orbit_cost_bb)
            _tbb = xs / bb
            facing = {
                'seat': facing_seat,
                'pid': (getattr(h, 'seat_pid', {}) or {}).get(facing_seat),
                'pos': _tpos,
                'stack_bb': round(_tbb, 3),
                'stack_behind_bb': round(xb / bb, 3),
                'stack_ratio_to_me': round(xs / max(1.0, start), 4),
                'i_cover': bool(start > xs),
                'covers_me': bool(xs > start),
                'n_shorter': len(_ts),
                'median_shorter_ratio': (
                    round(_tm / max(1.0, xs), 4) if _tm is not None else None),
                'forced_cost_to_next_bb': round(_tforced, 3),
                'stack_after_next_bb_if_fold_all': round(
                    max(0.0, xb / bb - _tforced), 3),
                'forced_cost_share_of_stack': round(
                    _tforced / max(0.001, xb / bb), 4),
                'bf': round(h.bf(facing_seat), 4) if hasattr(h, 'bf') else 1.0,
            }

    obs = {
        'street': street,
        'seat': seat,
        'pid': (getattr(h, 'seat_pid', {}) or {}).get(seat),
        'pos': pos,
        'decision_kind': decision_context.get('kind'),
        'n_limpers': decision_context.get('n_limpers'),
        'n_callers': decision_context.get('n_callers'),
        'remaining': getattr(h, 'field_remaining', None),
        'itm': getattr(h, 'field_itm', None),
        'current_prize': mj.get('current_prize', 0.0),
        'next_prize': mj.get('next_prize', 0.0),
        'next_jump': mj.get('next_jump', 0.0),
        'players_to_jump': mj.get('players_to_jump', 0),
        'min_cash': mj.get('min_cash', 0.0),
        'jump_vs_mincash': mj.get('jump_vs_mincash', 0.0),
        'jump_frac_next': mj.get('jump_frac_next', 0.0),
        'distance_frac_itm': mj.get('distance_frac_itm', 0.0),
        'distance_frac_remaining': mj.get('distance_frac_remaining', 0.0),
        'money_jump_skill': PS.sk(profile, 'money_jump', 3.0),
        'icm_skill': PS.sk(profile, 'icm', 3.0),
        'stack_decay_skill': PS.sk(profile, 'stack_decay', 3.0),
        'pf_range_skill': PS.sk(profile, 'pf_range', 3.0),
        'open_size_skill': PS.sk(profile, 'open_size', 3.0),
        'positional_skill': PS.sk(profile, 'positional', 3.0),
        'bf': round(h.bf(seat), 4) if hasattr(h, 'bf') else 1.0,
        'stack_start_bb': round(start / bb, 3),
        'stack_behind_bb': round(behind / bb, 3),
        'field_avg_bb': round(float(getattr(h, 'field_avg_stack', 0) or 0) / bb, 3),
        'table_n': n_seats,
        'hands_to_next_bb': hands_to_next_bb,
        'orbit_cost_bb': round(orbit_cost_bb, 3),
        'forced_cost_to_next_bb': round(forced_to_next_bb, 3),
        'stack_after_next_bb_if_fold_all': round(
            max(0.0, behind / bb - forced_to_next_bb), 3),
        'forced_cost_share_of_stack': round(
            forced_to_next_bb / max(0.001, behind / bb), 4),
        'n_shorter': len(shorter),
        'shorter_frac': round(len(shorter) / max(1, n_others), 4),
        'nearest_shorter_ratio': (round(nearest_shorter / max(1.0, start), 4)
                                  if nearest_shorter is not None else None),
        'median_shorter_ratio': (round(median_shorter / max(1.0, start), 4)
                                 if median_shorter is not None else None),
        'shortest_ratio': (round(shortest / max(1.0, start), 4)
                           if shortest is not None else None),
        'shorter_minus_needed': (
            len(shorter) - int(mj.get('players_to_jump') or 0)
            if (mj.get('players_to_jump') or 0) > 0 else None),
        'shorter_to_needed_ratio': (
            round(len(shorter) / float(mj.get('players_to_jump')), 4)
            if (mj.get('players_to_jump') or 0) > 0 else None),
        'table_cover_count': sum(1 for x in live_stacks if start > x),
        'table_covered_by_count': sum(1 for x in live_stacks if x > start),
        'players_yet_to_act': len(pending),
        'players_yet_to_act_frac': round(
            len(pending) / max(1, len(live_opp)), 4),
        'covers_yet_to_act': sum(1 for t in targets if t['i_cover']),
        'covered_by_yet_to_act': sum(1 for t in targets if t['covers_me']),
        'blind_targets_yet_to_act': sum(
            1 for t in targets if t['pos'] in ('SB', 'BB')),
        'targets_yet_to_act': targets,
        'facing_target': facing,
        'to_call_bb': round(float(to_call or 0) / bb, 3),
        'pot_bb': round(float(pot or 0) / bb, 3),
    }

    _actor = MP.actor_from_profile(profile, PS.sk, PS.temper)
    obs['money_signals'] = MP.signals(obs, _actor)
    # 첫 진입: 자리 기준 BF(아직 행동하지 않은 사람이 가져갈 수 있는 칩 기준, 2026-10-31).
    # 예전 '덮는 뒤 사람 몫'(danger_fraction)을 BF 안으로 옮긴 값으로 보존 압력을 다시 잰다.
    # 브레이크(unopened_modifiers)가 이것을 쓴다. 위험 몫을 못 재면 넣지 않는다(예전 식).
    if decision_context.get('kind') == 'unopened' and hasattr(h, 'bf_details'):
        _bp = h.bf_details(seat, risk_seats=pending)
        if _bp.get('risk_frac') is not None:
            obs['bf_pos'] = round(float(_bp['value']), 4)
            obs['bf_risk_frac'] = round(float(_bp['risk_frac']), 4)
            obs['money_signals']['self_preservation_pos'] = round(
                MP.perceived_self_preservation(
                    dict(obs, bf=obs['bf_pos'], risk_frac=obs['bf_risk_frac']), _actor), 6)

    def _target_state(t):
        if not t:
            return None
        d = dict(obs)
        d.update({
            'stack_start_bb': t.get('stack_bb', 0.0),
            'stack_behind_bb': t.get('stack_behind_bb', t.get('stack_bb', 0.0)),
            'n_shorter': t.get('n_shorter', 0),
            'median_shorter_ratio': t.get('median_shorter_ratio'),
            'forced_cost_to_next_bb': t.get('forced_cost_to_next_bb', 0.0),
            'stack_after_next_bb_if_fold_all': t.get(
                'stack_after_next_bb_if_fold_all', 0.0),
            'forced_cost_share_of_stack': t.get(
                'forced_cost_share_of_stack', 0.0),
            'bf': t.get('bf', 1.0),
        })
        return d

    _target_signals = []
    for _t in targets:
        _ts = _target_state(_t)
        _pr = MP.pressure_opportunity(obs, _ts, _actor, read=None)
        _u = dict(_t)
        _u['pressure'] = _pr
        _target_signals.append(_u)
    obs['target_signals'] = _target_signals

    _fstate = _target_state(facing)
    if _fstate is not None:
        _fread = PS.read_opponent(profile, facing_read) if facing_read else None
        _rch = ('preflop_3bet'
                if decision_context.get('kind') == 'vs_raise' else 'generic')
        obs['facing_pressure'] = MP.pressure_opportunity(
            obs, _fstate, _actor, read=_fread, read_channel=_rch)
        _pressure = obs['facing_pressure']['pressure_opportunity']
    else:
        obs['facing_pressure'] = None
        _pressure = max(
            (x['pressure']['pressure_opportunity'] for x in _target_signals),
            default=0.0)
    obs['low_commit_pressure'] = round(
        MP.low_commit_pressure(_pressure, obs, _actor), 6)
    obs['unopened_modifiers'] = (
        MP.unopened_modifiers(obs)
        if decision_context.get('kind') == 'unopened' else None)

    h.money_jump_obs = getattr(h, 'money_jump_obs', [])
    h.money_jump_obs.append(obs)
    return obs


def _money_jump_attach_action(obs, rnd):
    if obs is None or not rnd.log:
        return
    _s, _a, _amt = rnd.log[-1]
    obs['action'] = _a
    obs['amount'] = _amt

    # 미오픈 raise의 실제 적용 금액은 open_size_bb 뒤에 shape_size와
    # 최소레이즈 규칙을 모두 통과한 값이다. sizing shadow는 이 최종값을
    # 기준으로 계산해야 한다. 행동 자체는 아직 바꾸지 않는다.
    _m = obs.get('unopened_modifiers') or {}
    if (obs.get('street') == 'preflop'
            and obs.get('decision_kind') == 'unopened'
            and _a == 'raise' and _s not in rnd.allin and _m):
        _base_bb = float(_amt) / max(1.0, float(rnd.bb))
        _sf = max(0.0, min(1.0, float(_m.get('size_factor_shadow', 1.0))))
        _m['applied_open_size_bb'] = round(_base_bb, 3)
        # unopened NLH에서 BB가 1BB 게시된 상태의 최소 raise-to는 2BB.
        _m['applied_money_size_bb_shadow'] = round(
            max(2.0, _base_bb * _sf), 3)


def _split_pot_winnings(amount, winners, unit=1, odd_order=None):
    """The one chip-splitting rule shared by live awards and ICM scenarios.

    Round each equal share DOWN to the SB chip denomination. Distribute
    remaining units from the first winning seat left of the button; give
    non-unit remainder to that same first winner (legacy saved-stack rule).
    Keep this identical to award_pots, not a continuous half-pot model.
    """
    if not winners:
        raise ValueError('pot without winners')
    u = max(1, int(unit))
    share = (amount // len(winners) // u) * u
    rem = amount - share * len(winners)
    order = [s for s in (odd_order or []) if s in winners]
    for s in winners:
        if s not in order:
            order.append(s)
    won = {s: share for s in winners}
    i = 0
    while rem >= u and order:
        won[order[i % len(order)]] += u
        rem -= u
        i += 1
    if rem and order:
        won[order[0]] += rem
    return won


def award_pots(contrib, hole, board, folded, stacks, dead=0, unit=1,
               odd_order=None):
    """사이드팟별로 승자에게 분배. 반환: {seat: 획득액}, 팟 내역

    dead(안테 등 데드머니)는 **메인팟에만** 얹는다.
    예전에는 각자 기여분(contrib)에 균등 분배했는데,
    100 단위 게임에서 안테를 인원수로 나누면 나눠떨어지지 않아
    스택에 51,370 같은 끝자리가 생겼다. 안테는 개인 기여가 아니라
    팟 전체에 들어가는 돈이므로 기여분을 건드리면 안 된다.
    """
    levels = sorted(set(v for v in contrib.values() if v > 0))
    won = {s: 0 for s in contrib}
    detail = []; prev = 0
    first_pot = True
    for lv in levels:
        elig_all = [s for s, v in contrib.items() if v >= lv]
        amount = (lv - prev) * len(elig_all); prev = lv
        if first_pot:
            amount += int(dead)          # 데드머니는 메인팟에만
            first_pot = False
        elig = [s for s in elig_all if s not in folded]
        if not elig:
            elig = elig_all
        if len(elig) == 1:
            winners = elig
        else:
            ranks = {s: best5(hole[s]+board) for s in elig}
            top = max(ranks.values())
            winners = [s for s in elig if ranks[s] == top]
        # Reuse exactly the same chip-unit and BTN-left odd-chip rule
        # as the terminal HU ICM scenario calculation.
        for w, share in _split_pot_winnings(
                amount, winners, unit=unit, odd_order=odd_order).items():
            won[w] += share

        detail.append({'amount': amount, 'eligible': elig, 'winners': winners})
    for s, v in won.items(): stacks[s] += v
    return won, detail


class HandRun:
    """히어로 차례에 yield하고 send()로 재개하는 핸드 진행기.
       REPLAY: 이미 확정된 봇 결정은 재계산하지 않고 그대로 재생한다."""
    def __init__(self, hand, decisions=None, on_bot_action=None, timing_ctx=None):
        self.h = hand
        self.REPLAY = list(decisions or [])
        self.recorded = []
        self._didx = 0
        self.on_bot_action = on_bot_action
        # 시간 규칙(timing.py). None 이면 지금과 완전히 같다.
        #   tour_seed, fmt_key, banks{pid: 초}(이 dict 를 직접 정산), enforce(타임아웃 적용 여부)
        self.timing = timing_ctx
        self.timing_log = []
        # 봇 레인지 carry(T2_RANGE_CARRY=1): {(관찰자, 상대): 상태}. 핸드마다 새로 시작한다.
        self._range_carry = {}
        self._range_rethink = set()   # 이번 판단에서 '다시 돌아본' 관찰자(계획 재계산 신호)
        self.range_carry_log = []     # 다시 돌아본 사건 기록(검증·분석용)
        self.preflop_errors = []  # replay/engine errors that must never become a paid call
        self.gen = self._run()
        self.result = None
        self._pot_at = {}          # street -> 스트리트 시작 시점 팟

    def _preflop_error_fallback(self, rnd, seat, exc, proposed=None, replay=False):
        """A failed preflop decision must not silently become a paid call.

        Strict verification surfaces the original exception. Normal play takes
        the only risk-free legal action and records provenance for hand review.
        """
        if os.environ.get('T2_STRICT', '').strip().lower() in ('1', 'true', 'yes'):
            raise exc
        action = 'check' if rnd.to_call(seat) <= 0 else 'fold'
        rec = {
            'seat': seat, 'pos': self.h.pos.get(seat),
            'hole': list(self.h.hole.get(seat, [])),
            'to_call': rnd.to_call(seat),
            'proposed': proposed, 'fallback': action,
            'replay': bool(replay), 'error': str(exc),
        }
        self.preflop_errors.append(rec)
        if not replay:
            pf_seed = (getattr(self.h, 'pf_seed', {}) or {}).get(seat)
            if isinstance(pf_seed, dict):
                pf_seed['pf_execution_error'] = dict(rec)
                pf_seed['pf_act'] = action
                line = pf_seed.get('pf_line')
                if isinstance(line, list) and line:
                    line[-1]['act'] = action
        rnd.apply(seat, action)

    def _timing_clock(self, seat):
        """이 좌석 결정의 시계 값(기본 초, 결정 직전 타임뱅크). 읽기만 한다 — 상태·난수를 바꾸지 않는다.

        _timing_decide 와 _emit_bot_turn 이 같은 값을 쓰도록 한 곳에 둔다
        (판단 전에 보낸 시계와 판단 뒤 이벤트의 시계가 어긋나 링이 튀지 않게).
        """
        T = self.timing
        base = float(T.get('base_override') or TM.action_seconds(T.get('fmt_key', 'standard')))
        bank = TM.bank_get(T['banks'], self._pid(seat), T.get('clock'))
        return base, bank

    def _timing_decide(self, seat, street, ax, c, s_struct, m, commit, trivial, n_log,
                       concepts, boundary_known=True, decision=None):
        """봇 결정 하나의 시간 규칙(사람과 같은 규칙). 전략 RNG 를 쓰지 않는다.

        반환 기록의 timed_out 이 참이고 enforce 면 호출부가 타임아웃 행동으로 바꾼다.
        """
        T = self.timing
        pid = self._pid(seat)
        base, bank = self._timing_clock(seat)
        banks = T['banks']
        K = TM.knowledge(ax, concepts)
        if K is None:
            K = 0.5
        traits = TM.timing_traits(pid, T['tour_seed'])
        jit = TM.jitter(TM._seed('timing_jitter', T['tour_seed'],
                                 getattr(self.h, 'hash', ''), seat, street, n_log))
        familiar = TM.contextual_familiarity(
            ax, concepts, c, s_struct, m, boundary_known=boundary_known)
        effort = (TM.preflop_calloff_effort(ax, decision) if street == 'preflop'
                  else {'weight': 1.0, 'source': 'existing', 'impulse': 0.0})
        # Keep the factual decision boundary for provenance/familiarity. Only
        # its contribution to deliberate comparison and commitment amplification
        # is reduced; pacing, masking and clock habits retain their old behavior.
        timing_c = c * effort['weight']
        v = TM.visible_seconds(traits, timing_c, s_struct, m, K, trivial, commit, jit,
                               base, familiarity=familiar)
        st = TM.settle(v['visible'], base, bank)
        TM.bank_put(banks, pid, st['bank_left'], T.get('clock'))
        rec = {'pid': pid, 'seat': seat, 'street': street, 'c': c, 's': s_struct, 'm': m,
               'commit': commit, 'K': K, 'n_concepts': len(concepts or ()),
               'timing_c': timing_c, 'decision_effort': effort,
               'concepts_used': sorted(set(concepts or ())),
               'familiarity': familiar, 'boundary_known': bool(boundary_known),
               'familiarity_class': (
                   'familiar' if boundary_known and familiar is not None
                   and familiar >= 0.55 and c <= 0.30 and s_struct <= 0.60 else
                   'familiar_proxy' if not boundary_known and familiar is not None
                   and familiar >= 0.55 and s_struct <= 0.60 else
                   'uncertain' if boundary_known and c >= 0.60 else
                   'unclassified' if familiar is None else 'other'),
               'visible': v['visible'], 'elapsed': st['elapsed'], 'base': base,
               'bank_before': bank, 'bank_used': st['bank_used'],
               'timed_out': st['timed_out']}
        if T.get('fingerprint'):
            # 검증 전용: 이 결정 시점의 핸드 RNG 상태와 스택(타임아웃 전 동일성 확인용).
            rec['rng_fp'] = _zlib.crc32(repr(self.h.rng.getstate()).encode())
        self.timing_log.append(rec)
        return rec

    def _emit_bot_action(self, street, seat, action, amount, board=None):
        """UI 진행 콜백. 전략/난수에는 관여하지 않고 관측만 전달한다."""
        if self.on_bot_action is None:
            return
        event = {
            'kind': 'bot_action',
            'street': street,
            'seat': int(seat),
            'action': action,
            'amount': int(amount or 0),
            'board': list(board or []),
        }
        if self.timing and self.timing_log and self.timing_log[-1].get('seat') == seat:
            t = self.timing_log[-1]
            # 화면 재생용 시간(전략과 무관). 서버가 절대 시각으로 바꿔 보낸다.
            event['timing'] = {'elapsed': round(float(t['elapsed']), 3),
                               'base': float(t['base']),
                               'bank_before': round(float(t['bank_before']), 3),
                               'timed_out': bool(t['timed_out'])}
        try:
            self.on_bot_action(event)
        except Exception:
            # 화면 연결이 끊겨도 핸드 계산과 저장은 끝까지 진행한다.
            pass

    def _emit_bot_turn(self, street, seat):
        """봇 차례가 시작됐다는 사실을 판단을 계산하기 *전에* UI에 알린다(관측만, 전략·난수 무관).

        화면은 이 시점부터 그 좌석의 시계 링을 돌린다. 판단 계산은 링과 동시에 진행되고,
        행동 이벤트(_emit_bot_action)는 예정 시각(시계 시작 + 사람 같은 고민 시간)에 재생된다.
        시계 값은 _timing_clock 으로 판단 전에 읽어, 뒤따르는 행동 이벤트와 같은 값이다.
        """
        if self.on_bot_action is None or not self.timing:
            return
        try:
            base, bank = self._timing_clock(seat)
            self.on_bot_action({
                'kind': 'bot_turn',
                'street': street,
                'seat': int(seat),
                'timing': {'base': base, 'bank_before': round(float(bank), 3)},
            })
        except Exception:
            pass

    def _emit_street(self, street, board):
        """새 스트리트 보드는 첫 봇 판단 전에 UI에 먼저 알린다."""
        if self.on_bot_action is None:
            return
        try:
            self.on_bot_action({
                'kind': 'street',
                'street': street,
                'board': list(board or []),
            })
        except Exception:
            pass

    def start(self):
        try: return next(self.gen)
        except StopIteration as e: return {'done': True, 'result': self.result}

    def send(self, action, amount=0):
        try: return self.gen.send((action, amount))
        except StopIteration: return {'done': True, 'result': self.result}

    # ---------- 내부 ----------
    def _pid(self, seat):
        """관찰 장부와 틸트의 키. 좌석이 아니라 사람이어야 테이블 간 오염이 없다.

        _run 안의 지역 람다로 두면 _finish 에서 NameError 가 나고,
        그게 except: pass 에 삼켜져 쇼다운 관찰이 통째로 유실된다. (실제로 그랬다)

        변환 규칙은 play.Hand.pid_of 하나뿐이다. 여기에 사본을 두지 않는다.
        """
        return self.h.pid_of(seat)

    def _dseed(self, seat, street, tag, extra=0):
        """결정 하나에 쓸 시드. 공유 rng 에서 뽑지 않고 상황에서 유도한다.

        h.rng 를 모든 결정이 공유하면, 어느 한 곳에서 소비 횟수가 한 번만 어긋나도
        이후 모든 결정의 난수가 밀려 같은 시드가 재현되지 않는다.
        (조건부로만 난수를 쓰는 함수가 하나만 있어도 그렇게 된다.)
        상황에서 유도하면 '같은 핸드·같은 좌석·같은 스트리트·같은 시점 = 같은 난수'가
        보장되고, 다른 결정의 소비량과 무관해진다.
        """
        h = self.h
        key = '%s|%s|%s|%s|%s' % (getattr(h, 'hash', ''), seat, street, tag, extra)
        return _zlib.crc32(key.encode())

    def _fresh_opp_range(self, s, o, ax, board, street, r2, aggressor, _seats, _ante,
                         opp_ests, opp_stack_bbs, base_only=False):
        """관찰자 s 가 보는 상대 o 의 레인지를 프리플랍부터 새로 만든다(기존 방식).

        반환: (좁힌 레인지, 상대 읽기, 프리플랍 역할, 프리플랍 이야기, pf_seed).
        쇼다운 이력 보정·빈 레인지 처리는 호출부가 공통으로 한다.
        """
        h = self.h
        _pfo = (getattr(h, 'pf_seed', {}) or {}).get(o) or {}
        _public_pf = _preflop_public_action_context(
            getattr(self, 'preflop_action_meta', []), o, h.bb)
        _act_o = (self._pf_range_action(o, aggressor)
                  if _pfo else _public_pf['action'])
        _pol = 0.0
        _oe = RD.perceived_profile(
            h.book, self._pid(s), self._pid(o), ax,
            random.Random(self._dseed(s, street, 'polar', o)))
        if _oe:
            opp_ests[o] = _oe
        opp_stack_bbs[o] = float(r2.stacks.get(o, 0) or 0) / max(1.0, float(h.bb))
        _opp_view = RD.range_profile(_oe)
        if _oe:
            _rdp = PS.read_opponent(ax, _oe)
            _pol = (float(_rdp.get('tb_polar', 0.0) or 0.0)
                    * float(_rdp.get('w', 0.0) or 0.0))
            if (_pfo and _rdp.get('w', 0) > 0
                    and self._was_3bettor(o)):
                _act_o = '3bet'
        _pub_story_o = dict(_public_pf)
        _pub_story_o['opener_pos'] = h.pos.get(
            _public_pf.get('opener_seat'))
        orange, _pf_story_o = _preflop_story_range(
            _opp_view, h.pos[o], h.bbs(o), set(board),
            _seats, _ante, _act_o, pfo=_pfo,
            public=_pub_story_o, polar=_pol,
            fourbet_rate=((_oe or {}).get('pf_4bet')))
        if base_only:
            return orange, _oe, (_rdp if _oe else None), _act_o, _pf_story_o, _pfo
        # 관측된 포스트플랍 액션으로 레인지를 좁힌다.
        # 이걸 빼면 상대가 무슨 행동을 했든 매 스트리트 프리플랍 레인지가 된다.
        # 상대 레인지는 '이 사람이 인식하는 만큼'만 좁혀진다 (range_read).
        # 인자가 둘이다. ax 는 **관찰자(나)**, _rdp 는 **행위자(상대)** 읽기.
        # 예전에는 ax 하나만 넘겨서 자기 블러프 성향으로
        # 상대 레인지를 좁혔다 — 자기 투사였다.
        orange = R.perceived_range(
            orange, board,
            self._acts_of(
                o, current_street=street, current_log=r2.log,
                current_meta=r2.action_meta),
            ax, actor_read=_rdp if _oe else None)
        return orange, _oe, _act_o, _pf_story_o, _pfo

    def _carried_opp_range(self, s, o, ax, board, street, r2, aggressor, _seats, _ante):
        """들고 가는 상대 레인지(T2_RANGE_CARRY=1). docs/DECISION_DEPENDENCIES.md §1 C·F, §3.

        - 처음 볼 때(또는 다시 돌아볼 때) 프리플랍 결과 레인지를 만들고, 그때의 상대 읽기를 고정한다.
        - 이후에는 새로 나온 상대 액션만 반영한다(보드 카드가 나오면 그 카드가 든 콤보만 뺀다).
        - 예상 밖 액션이면 그 시점 읽기로 처음부터 다시 만들고, 관찰자에게 계획 재계산 신호를 준다.
        반환은 _fresh_opp_range 와 같다.
        """
        h = self.h
        acts = self._acts_of(o, current_street=street, current_log=r2.log,
                             current_meta=r2.action_meta)
        sig = [_range_event_sig(x) for x in acts]
        key = (s, o)
        c = self._range_carry.get(key)
        why = None
        if c is not None and sig[:len(c['sig'])] != c['sig']:
            # 이미 반영한 행동 이력이 달라졌다(있어선 안 된다). 안전하게 새로 만든다.
            why = 'history_mismatch'
            c = None
        if c is not None:
            if len(board) > c['board_len']:
                newc = set(board[c['board_len']:])
                c['base'] = _drop_cards(c['base'], newc)
                c['state']['r'] = _drop_cards(c['state']['r'], newc)
                c['board_len'] = len(board)
            new = acts[len(c['sig']):]
            if new:
                res = R.narrow_continue(c['state'], board, new, measure=True)
                n_live = len(r2.live())
                for ev, m in zip(new, res):
                    why = _unexpected_event(ev, m, n_live)
                    if why:
                        break
                c['sig'] = sig
            if why:
                c = None
        if c is None:
            base, _oe, _ar, _act_o, _story, _pfo = self._fresh_opp_range(
                s, o, ax, board, street, r2, aggressor, _seats, _ante, {}, {},
                base_only=True)
            st = R.narrow_begin(base, _ar)
            R.narrow_continue(st, board, acts)
            c = {'base': base, 'state': st, 'board_len': len(board), 'sig': sig,
                 'oe': _oe, 'act_o': _act_o, 'story': _story, 'pfo': _pfo, 'built': street}
            self._range_carry[key] = c
            if why:
                self._range_rethink.add(s)
                self.range_carry_log.append({'street': street, 'observer': s, 'target': o,
                                             'why': why, 'n_acts': len(acts)})
        return (_carry_view(c, ax), c['oe'], c['act_o'], c['story'], c['pfo'])

    def _acts_of(self, seat, upto_street=None, current_street=None,
                     current_log=None, current_meta=None):
        """그 좌석의 canonical postflop event 이력.

        새 경로는 dict event를 반환해 facing/raise depth/all-in 정보를 보존한다.
        meta가 없는 구형 외부 호출만 legacy tuple로 물러난다.
        """
        out = []
        _ord = {'flop': 0, 'turn': 1, 'river': 2}

        full_meta = list(getattr(self, 'full_action_meta', []) or [])
        if full_meta:
            for stt in ('flop', 'turn', 'river'):
                if (upto_street is not None and upto_street in _ord
                        and _ord[stt] > _ord[upto_street]):
                    continue
                rows = [m for m in full_meta if m.get('street') == stt]
                if not rows:
                    continue
                events = AE.postflop_events(
                    rows, street=stt,
                    pot_start=float((self._pot_at or {}).get(stt, 0) or 0))
                out.extend(e for e in events if e.get('seat') == seat)
        else:
            # 구형/외부 기록 폴백. 정보가 없는 것은 발명하지 않는다.
            for (stt, x, a, amt) in (getattr(self, 'full_log', []) or []):
                if stt == 'preflop' or x != seat:
                    continue
                if (upto_street is not None and stt in _ord
                        and upto_street in _ord
                        and _ord[stt] > _ord[upto_street]):
                    continue
                pot = (self._pot_at or {}).get(stt, 0)
                sz = (amt/pot) if (pot and amt) else 0.0
                out.append((stt, a, sz))

        if current_street:
            if current_meta:
                events = AE.postflop_events(
                    current_meta, street=current_street,
                    pot_start=float(
                        (self._pot_at or {}).get(current_street, 0) or 0))
                out.extend(e for e in events if e.get('seat') == seat)
            elif current_log:
                # meta 없는 외부 호출용 legacy 폴백.
                contrib = {}
                pot0 = float(
                    (self._pot_at or {}).get(current_street, 0) or 0)
                for x, a, amt in current_log:
                    before = pot0 + sum(contrib.values())
                    prev = contrib.get(x, 0.0)
                    target = prev
                    if a in ('bet', 'raise', 'allin', 'call'):
                        target = max(prev, float(amt or 0))
                    inc = max(0.0, target - prev)
                    if x == seat:
                        sz = (inc / max(1.0, before)) if inc > 0 else 0.0
                        out.append((current_street, a, sz))
                    contrib[x] = target
        return out

    def _pf_range_action(self, seat, aggressor=None):
        """pf_seed 의 실제 액션을 포스트플랍 레인지 역할로 바꾼다.

        역할(open/iso/defend)만 보면 iso 뒤 체크/오버림프도 open 으로
        오인된다. 실제 공개 액션을 우선한다.
        """
        h = self.h
        st = (getattr(h, 'pf_seed', {}) or {}).get(seat) or {}
        act = st.get('pf_act')
        role = st.get('pf_role')

        if act == 'check':
            return 'check'
        if act == 'limp':
            return 'limp'
        if act == 'call':
            return 'call'
        # 숏스택 올인 하나만 마주하고 올린 것은 아이솔레이트(오픈 성격)다.
        # pf_level 은 그 판단 시점까지의 full raise 수다.
        _iso_over_allin = bool(
            st.get('pf_facing_allin')
            and int(st.get('pf_level', 1) or 1) <= 1)
        if act == '3bet':
            return 'open' if _iso_over_allin else '3bet'
        if act in ('raise', 'shove'):
            if role == 'defend':
                return 'open' if _iso_over_allin else '3bet'
            # BB의 iso raise는 RFI가 아니어서 open 모델이 0이 된다.
            # 전용 iso-range 모델을 만들기 전까지 기존 call 근사를 유지한다.
            if h.pos.get(seat) == 'BB' and role == 'iso':
                return 'call'
            return 'open'

        # seed가 없는 구형/외부 경로만 기존 추정으로 물러난다.
        return 'open' if seat == aggressor else 'call'

    def _preflop_perceived_range(self, observer, target, observer_profile,
                                 rnd, aggressor, seats, ante):
        """F8-D6-B: 현재 preflop 공개정보로 target의 seat-keyed range를 복원.

        실제 target persona/tilt는 읽지 않는다. observer의 Book에서 만든
        perceived_profile만 range_profile로 변환해 사용한다.
        """
        h = self.h
        pfo = (getattr(h, 'pf_seed', {}) or {}).get(target) or {}
        public = _preflop_public_action_context(
            getattr(rnd, 'action_meta', None), target, h.bb)

        # Bot seed가 있으면 실제 judgment 경로가 더 정확하다.
        act = self._pf_range_action(target, aggressor) if pfo else public['action']
        if act == 'unacted':
            dead = set(h.hole[observer])
            rr = sorted(c for c in R.ALL
                        if c[0] not in dead and c[1] not in dead)
            return rr, {
                'source': 'public_unacted',
                'action': 'unacted',
                'stack_bb': (
                    float((getattr(h, '_start_stacks', {}) or {}).get(target, 0))
                    / max(1.0, float(h.bb))),
            }

        oe = RD.perceived_profile(
            h.book, self._pid(observer), self._pid(target), observer_profile,
            random.Random(self._dseed(
                observer, 'preflop', 'pf_range', target)))
        opp_view = RD.range_profile(oe)
        rd = PS.read_opponent(observer_profile, oe) if oe else {}
        pol = (float(rd.get('tb_polar', 0.0) or 0.0)
               * float(rd.get('w', 0.0) or 0.0))

        stack_bb = pfo.get('pf_stack_bb')
        if stack_bb is None:
            stack_bb = (
                float((getattr(h, '_start_stacks', {}) or {}).get(target, 0))
                / max(1.0, float(h.bb)))

        _pub_story = dict(public)
        _pub_story['opener_pos'] = h.pos.get(public.get('opener_seat'))
        # GTO 기준이 정한 행동은 그 빈도가 레인지의 기준값이다(조건부 v1 보다 먼저).
        if pfo.get('pf_gto_spot') and not pfo.get('pf_execution_error'):
            rr, _story = _preflop_story_range(
                opp_view, h.pos[target], float(stack_bb or 0.0),
                set(h.hole[observer]), seats, ante, act,
                pfo=pfo, public=_pub_story, polar=pol,
                fourbet_rate=((oe or {}).get('pf_4bet')))
            if _story.get('source') == 'gto_pf_spot_range':
                _story.update({'source_base': 'pf_seed',
                               'stack_bb': float(stack_bb or 0.0)})
                return R.range_unique_sorted(rr), _story
        # P8 test-only conditional posterior: observer-model profile, public
        # action history, no private target cards/persona.
        if os.environ.get('T2_RANGE_CONDITIONAL_V1') == '1':
            # P8 must retain the *observed actor* BF evidence, not confuse
            # it with pf_bf_provenance for the deciding observer seat.
            if hasattr(h, 'bf_details'):
                _actor_bf = h.bf_details(target)
            else:
                # Legacy/external or test-only Hand adapters expose only BF.
                # Never promote that scalar to attested exact-field ICM.
                _actor_bf = {
                    'value': h.bf(target),
                    'method': 'legacy_scalar_without_epoch_evidence',
                    'is_exact': False, 'price_specific': False,
                    'reason': 'bf_details_unavailable',
                    'field_epoch_status': 'unverified',
                    'snapshot_current': False,
                    'field_snapshot_id': None,
                }
            _event = RP.classify_public_action(
                getattr(rnd, 'action_meta', None), target, h.bb,
                h.pos[target], stack_bb=stack_bb, seats=seats, ante=ante,
                effective_stack_bb=min(
                    float(stack_bb or 0.0),
                    float((getattr(h, '_start_stacks', {}) or {}).get(observer, 0))
                    / max(1.0, float(h.bb))))
            _ctx = {'opener_pos': h.pos.get(_event.get('opener_seat')),
                    'field_q': getattr(h, 'field_q', 0.6),
                    'bubble_factor': _actor_bf['value'],
                    'erosion': getattr(h, 'erosion_per_hand', 0.0),
                    'field_avg_bb': ((getattr(h, 'field_avg_stack', None) or 0)
                                     / max(1, h.bb)) or None,
                    # No access to the actor's private tilt/read signal.
                    'tilt': 0.0,
                    'payout_flat': getattr(h, 'payout_flat', 0.0),
                    'reentry': getattr(h, 'reentry', False),
                    'progress': getattr(h, 'progress', 0.0)}
            if _event.get('kind') in ('first_in_shove', 'open_raise'):
                _behind_hist, _behind_meta = RP.public_behind_stacks(
                    getattr(rnd, 'action_meta', None), rnd.order,
                    target, rnd.stacks, h.bb)
                _ctx['behind_stacks_bb'] = _behind_hist
                _ctx['behind_stack_provenance'] = _behind_meta
            rr_new, _new_meta = RP.conditioned_preflop_range(
                opp_view, _event, dead=h.hole[observer],
                observer_context=_ctx)
            _new_meta = dict(_new_meta or {})
            _new_meta['actor_bf_provenance'] = dict(_actor_bf)
            _new_meta['actor_bf_evidence_source'] = 'Hand.bf_details(target)' if hasattr(
                h, 'bf_details') else 'legacy_scalar_without_epoch_evidence'
            _new_meta['actor_bf_evaluation_phase'] = 'observer_reconstruction'
            _new_meta['actor_action_epoch_bf_verified'] = False
            _new_meta['actor_bf_likelihood_direct_input'] = (
                _event.get('kind') in ('first_in_shove', 'open_raise'))
            # The posterior's declared completeness is authoritative.
            # A non-empty but incomplete candidate is *not* usable EV input.
            if not _new_meta.get('complete'):
                rr_new = None
            if _event.get('kind') in (
                    'first_in_shove', 'open_raise',
                    'threebet_shove', 'threebet_raise'):
                _new_meta.update({
                    'source_base': 'public_action_meta',
                    'stack_bb': _event.get('stack_bb'),
                    'action_history': _event.get('action_history'),
                    'observed_total_bb': _event.get('observed_total_bb'),
                    'observer_model_inputs': {
                        'opener_pos': _ctx.get('opener_pos'),
                        'field_q': _ctx.get('field_q'),
                        'bubble_factor': _ctx.get('bubble_factor'),
                        'actor_bf_provenance': dict(_actor_bf),
                        'tilt_known': False,
                        'opener_read_available': False,
                        'behind_stacks_available': _ctx.get('behind_stacks_bb') is not None,
                        'behind_stack_provenance': _ctx.get('behind_stack_provenance')}})
                _new_meta.update({
                    'status': ('conditioned' if _new_meta.get('complete') and rr_new
                               else 'missing_evidence'),
                    'failure_kind': (None if _new_meta.get('complete') and rr_new
                                     else 'missing_evidence'),
                    'failure_reason': (
                        None if _new_meta.get('complete') and rr_new else
                        ','.join(str(x) for x in _new_meta.get('missing', []))
                        or 'conditional_posterior_unavailable'),
                    'range_available': bool(rr_new),
                    'model_calibrated': False,
                })
                return rr_new or {}, _new_meta
            # Unsupported action forms may still use the explicitly labeled
            # legacy estimator. This does NOT mean v1 has reconstructed them.
            _conditional_unavailable = {
                'source': RP.MODEL,
                'kind': _event.get('kind'),
                'complete': False,
                'missing': list(_new_meta.get('missing') or
                                ['action_class_not_supported']),
                'failure_kind': 'model_unavailable',
                'failure_reason': 'unsupported_conditional_action',
                'actor_bf_provenance': dict(_actor_bf),
                'actor_bf_evidence_source': _new_meta['actor_bf_evidence_source'],
                'actor_bf_evaluation_phase': 'observer_reconstruction',
                'actor_action_epoch_bf_verified': False,
                'actor_bf_likelihood_direct_input': False,
            }
        else:
            _conditional_unavailable = None
        rr, _story = _preflop_story_range(
            opp_view, h.pos[target], float(stack_bb or 0.0),
            set(h.hole[observer]), seats, ante, act,
            pfo=pfo, public=_pub_story, polar=pol,
            fourbet_rate=((oe or {}).get('pf_4bet')))
        _story.update({
            'source_base': 'pf_seed' if pfo else 'public_action_meta',
            'stack_bb': float(stack_bb or 0.0),
            # 기록 전용(R2 S4): 첫 진입 올인은 현재 'open'(RFI 슬라이스)으로
            # 복원된다. 쇼브 레인지 prior 와 다른 질문이라는 것을 남긴다.
            'first_in_allin_read_as_open': bool(
                act == 'open' and pfo.get('pf_act') == 'shove'
                and pfo.get('pf_role') == 'open'),
        })
        if _conditional_unavailable is not None:
            _story = dict(_story)
            _story.update({
                'source': 'legacy_fallback',
                'legacy_source': _story.get('source'),
                'conditional_source': _conditional_unavailable['source'],
                'conditional_kind': _conditional_unavailable['kind'],
                'conditional_complete': False,
                'complete': False,
                'status': 'legacy_fallback',
                'failure_kind': 'model_unavailable',
                'failure_reason': _conditional_unavailable['failure_reason'],
                'missing': list(_conditional_unavailable['missing']),
                'range_available': bool(rr),
                'model_calibrated': False,
                'equity_model_status': 'unvalidated_legacy_proxy',
                'actor_bf_provenance': dict(_actor_bf),
                'actor_bf_evidence_source': _conditional_unavailable[
                    'actor_bf_evidence_source'],
                'actor_bf_evaluation_phase': 'observer_reconstruction',
                'actor_action_epoch_bf_verified': False,
                'actor_bf_likelihood_direct_input': False,
            })
        return R.range_unique_sorted(rr), _story


    def _locked_postflop_range(self, observer, target, observer_profile,
                               board, street, rnd, aggressor, seats, ante):
        """이전 street에서 이미 올인한 상대의 공개 range를 재구성한다.

        target은 현재 Round.order/rnd.live()에는 없지만 main-pot eligibility는
        남아 있다. 전략에는 아직 사용하지 않고 F8-D2 provenance로만 보존한다.

        현재 stack은 0이므로 preflop range stack input으로 쓰면 안 된다.
        마지막 preflop 판단 당시 pf_stack_bb를 우선하고, 구형/REPLAY seed에는
        hand-start stack depth로 물러난다.
        """
        h = self.h
        pfo = (getattr(h, 'pf_seed', {}) or {}).get(target) or {}
        act_o = self._pf_range_action(target, aggressor)
        oe = RD.perceived_profile(
            h.book, self._pid(observer), self._pid(target), observer_profile,
            random.Random(self._dseed(observer, street, 'polar', target)))
        opp_view = RD.range_profile(oe)
        rdp = None
        pol = 0.0
        if oe:
            rdp = PS.read_opponent(observer_profile, oe)
            pol = (float(rdp.get('tb_polar', 0.0) or 0.0)
                   * float(rdp.get('w', 0.0) or 0.0))
            if rdp.get('w', 0) > 0 and self._was_3bettor(target):
                act_o = '3bet'

        stack_bb = pfo.get('pf_stack_bb')
        if stack_bb is None:
            stack_bb = (
                float((getattr(h, '_start_stacks', {}) or {}).get(target, 0))
                / max(1.0, float(h.bb)))
        orange, _story_meta = _preflop_story_range(
            opp_view, h.pos[target], float(stack_bb or 0.0), set(board),
            seats, ante, act_o, pfo=pfo, polar=pol,
            fourbet_rate=((oe or {}).get('pf_4bet')))

        acts = self._acts_of(
            target, current_street=street, current_log=rnd.log,
            current_meta=rnd.action_meta)
        orange = R.perceived_range(
            orange, board, acts, observer_profile,
            actor_read=rdp if oe else None)
        orange, _note = RU.adjust_range_by_history(
            orange, h.dyn, self._pid(target), board,
            dead=set(h.hole[observer]) | set(board))
        return R.range_unique_sorted(orange), {
            'stack_bb': float(stack_bb or 0.0),
            'acts': list(acts),
            'preflop_story': dict(_story_meta or {}),
        }


    def _run(self):
        h = self.h
        self._before = dict(h.stacks)
        rnd = RU.Round(None, [h.seat_of[p] for p in h.PRE if p in h.seat_of], h.stacks, h.bb)
        sb_s, bb_s = h.seat_of.get('SB'), h.seat_of.get('BB')
        # 안테는 포맷이 정한 레벨부터 걷는다.
        # 예전에는 ante_from 이 저장만 되고 무조건 1레벨부터 걷혔다.
        _ante = getattr(h, 'ante', None)
        if _ante is None: _ante = h.bb
        # 강제 베팅: 안테 1bb 를 참가 인원 전원이 균등 분담(예전 BB 안테 대체)
        # → SB → BB. 순서와 규칙은 runner.post_forced_bets 한 곳에만 있다.
        _blinds, _ante_paid, ante_pot, _allin0 = RU.post_forced_bets(
            rnd.stacks, rnd.order, sb_s, bb_s, h.sb, h.bb, _ante)
        rnd.contrib.update(_blinds)
        rnd.allin.update(_allin0)
        rnd.current = h.bb; rnd.min_raise = h.bb
        aggressor = None; limpers = []; callers = 0

        while True:
            # 살아있는 사람이 하나뿐이면 끝난 핸드다. BB 에게 액션을 물으면 안 된다.
            # (needs_action 은 '아직 액션 안 한 좌석'을 그대로 돌려주므로
            #  전원 폴드된 워크 상황에서도 BB 를 반환한다.)
            if len(rnd.live()) <= 1: break
            s = rnd.needs_action()
            if s is None: break
            pos = h.pos[s]; tc = rnd.to_call(s)
            # F8-D6-A: preflop도 postflop과 같은 contribution-layer schema를 쓴다.
            # 안테는 dead money로 first/main layer에만 들어간다.
            _pf_pot_layers = _decision_pot_layers(
                {}, rnd.contrib, set(rnd.folded), rnd.stacks,
                hero=s, dead=ante_pot)
            if s == h.hero:
                act = yield {'stage': 'preflop', 'pos': pos, 'hole': h.hole[s],
                             'stacks': dict(rnd.stacks), 'contrib': dict(rnd.contrib),
                             'pot': rnd.contestable_contrib(s)+ante_pot,
                             'pot_total': sum(rnd.contrib.values()) + ante_pot,
                             'tocall': tc,
                             'stack': rnd.stacks[s], 'min_raise': rnd.current+rnd.min_raise,
                             'can_raise': rnd.can_raise(s), 'log': list(rnd.log),
                             'live': list(rnd.live()),
                             'allin': list(rnd.allin),
                             'pot_layers': _pf_pot_layers,
                             # 좌석별 실제 안테(균등 분담). UI 가 안테 칩을 그린다.
                             'ante_paid': dict(_ante_paid),
                             'hash': h.hash}
                a, amt = act
                try: rnd.apply(s, a, amt)
                except ValueError as e:
                    act = yield {'stage': 'preflop', 'error': str(e), 'pos': pos,
                                 'hole': h.hole[s],
                                 'pot': rnd.contestable_contrib(s)+ante_pot,
                                 'pot_total': sum(rnd.contrib.values()) + ante_pot,
                                 'tocall': tc, 'stack': rnd.stacks[s],
                                 'min_raise': rnd.current+rnd.min_raise,
                                 'can_raise': rnd.can_raise(s), 'log': list(rnd.log),
                                 'ante_paid': dict(_ante_paid),
                                 'hash': h.hash}
                    rnd.apply(s, act[0], act[1])
                aggressor, callers, limpers = _update_pf_state_after_apply(
                    rnd, s, aggressor, callers, limpers)
                continue
            ax, _ = h.axes(s); hand = h.hole[s]; bbs = rnd.stacks[s]/h.bb
            # 이번에 새로 계산하는 봇 차례(캐시 재생이 아님)는 무거운 계산 전에 UI 시계부터 시작시킨다.
            _pf_key = _cache_key('pre', s, len(rnd.log))
            if not any(d[0] == _pf_key for d in self.REPLAY):
                self._emit_bot_turn('preflop', s)

            # F8-D6-B: only opponents currently eligible for contributed pot layers.
            _pf_range_seats = sorted({
                x
                for layer in _pf_pot_layers
                for x in (layer.get('eligible_seats') or [])
                if x != s
            }, key=lambda x: str(x))
            _pf_opp_ranges = {}
            _pf_opp_range_meta = {}
            for _o in _pf_range_seats:
                _rr, _rm = self._preflop_perceived_range(
                    s, _o, ax, rnd, aggressor, len(h.seats),
                    (getattr(h, 'ante', h.bb) > 0))
                # A missing/failing conditional posterior has NO combo pool,
                # but its diagnostic source and missing inputs are mandatory
                # in final pf_seed / calloff records as well.
                _record_preflop_observer_range(
                    _pf_opp_ranges, _pf_opp_range_meta, _o, _rr, _rm)

            # F8-D6-C: objective call-EV shadow only for the same pure short-shove
            # population that P6 already routes to calloff_decision:
            # aggressor all-in + no legal raise responder + positive call price.
            _pf_call_ev_shadow = None
            _pf_pure_calloff = bool(
                aggressor is not None
                and rnd.stacks.get(aggressor, 1) <= 0
                and not rnd.can_raise(s)
                and tc > 0)
            if _pf_pure_calloff:
                _pf_call_layers, _pf_call_cost = _project_call_layers(
                    {}, rnd.contrib, set(rnd.folded), rnd.stacks,
                    s, tc, dead=ante_pot)
                _pf_locked_ranges = {
                    o: rr for o, rr in _pf_opp_ranges.items()
                    if float(rnd.stacks.get(o, 0) or 0) <= 0}
                _pf_active_ranges = {
                    o: rr for o, rr in _pf_opp_ranges.items()
                    if float(rnd.stacks.get(o, 0) or 0) > 0}
                _pf_call_layer_eq = layer_equities_by_pot_layer(
                    s, h.hole[s], [], _pf_call_layers,
                    _pf_active_ranges, _pf_locked_ranges, sims=800,
                    seed=self._dseed(
                        s, 'preflop', 'f8_d6c', len(rnd.log)),
                    capture_sampling=(os.environ.get('T2_RANGE_REPLAY_CAPTURE') == '1'),
                    range_metadata=_pf_opp_range_meta)
                _pf_call_sum = _layer_call_summary(
                    _pf_call_cost, _pf_call_layers, _pf_call_layer_eq)
                _pf_call_ev_shadow = {
                    'pure_calloff': True,
                    'complete': bool(_pf_call_sum.get('complete')),
                    'call_cost': _pf_call_sum.get('call_cost'),
                    'contestable_after_call': _pf_call_sum.get(
                        'contestable_after_call'),
                    'gross_return': _pf_call_sum.get('gross_return'),
                    'call_chip_ev': _pf_call_sum.get('call_chip_ev'),
                    'effective_equity': _pf_call_sum.get('effective_equity'),
                    'breakeven_equity': _pf_call_sum.get('breakeven_equity'),
                    'missing_equity_layers': list(
                        _pf_call_sum.get('missing_equity_layers') or []),
                    'incomplete_reasons': dict(
                        _pf_call_sum.get('incomplete_reasons') or {}),
                    'layers': _pf_call_layers,
                    'layer_equities': _pf_call_layer_eq,
                    'strategy_consumer': False,
                }
                if os.environ.get('T2_RANGE_CONDITIONAL_V1') == '1':
                    _pf_call_ev_shadow['range_model_evidence'] = {
                        str(o): dict(m) for o, m in _pf_opp_range_meta.items()}
                    _pf_call_ev_shadow['range_equity_confidence'] = (
                        'unvalidated_conditional_or_legacy_estimate')
                # Terminal heads-up only: precise prize ICM at this CALL price.
                # Other pots/remaining seats stay on their prior price/BF path
                # rather than receiving a guessed exact-ICM surrogate.
                _pf_call_ev_shadow['exact_hu_icm'] = _terminal_hu_call_icm(
                    rnd.stacks, rnd.contrib, set(rnd.folded),
                    h.seats, s, aggressor, _pf_call_cost, ante_pot,
                    _pf_call_layers, h.payouts,
                    getattr(h, 'field_remaining', None),
                    _pf_call_ev_shadow.get('effective_equity'),
                    unit=getattr(h, 'sb', 0) or 1,
                    odd_order=getattr(h, 'post_seats', None))

            _tm_concepts = PS.concept_tap() if self.timing else None
            _opp_est_pf = (RD.perceived_profile(
                h.book, self._pid(s), self._pid(aggressor), ax,
                random.Random(self._dseed(s, 'preflop', 'pfest', aggressor)))
                if aggressor is not None and aggressor != s else None)
            _mj_obs = _money_jump_observe(
                h, s, rnd, 'preflop', ax, tc,
                rnd.contestable_contrib(s) + ante_pot,
                facing_seat=aggressor,
                decision_context={
                    'kind': ('vs_raise' if aggressor is not None else
                             'vs_limp' if limpers else 'unopened'),
                    'n_limpers': len(limpers),
                    'n_callers': callers,
                },
                facing_read=_opp_est_pf)
            _ck = _cache_key('pre', s, len(rnd.log))
            _cached = next((d for d in self.REPLAY if d[0] == _ck), None)
            if _cached:
                try: rnd.apply(s, _cached[1], _cached[2])
                except ValueError as exc:
                    self._preflop_error_fallback(
                        rnd, s, exc, proposed=_cached[1], replay=True)
                aggressor, callers, limpers = _update_pf_state_after_apply(
                    rnd, s, aggressor, callers, limpers)
                _money_jump_attach_action(_mj_obs, rnd)
                continue
            _pre_len = len(rnd.log)
            a = None  # no stale proposal from a previous seat if planning fails
            try:
                # 프리플랍도 판단 층을 거친다. 액션만 내고 끝내면
                # '왜 이렇게 쳤는가'가 플랍 계획에 이어지지 않는다.
                _behind = [rnd.stacks[x]/h.bb for x in rnd.order
                           if x != s and x not in rnd.folded
                           and rnd.order.index(x) > rnd.order.index(s)] \
                    if aggressor is None else None
                _obb = (rnd.current/h.bb) if aggressor is not None else 0.0
                _ordr = list(rnd.order)
                _behind_seats = ([x for x in _ordr[_ordr.index(s)+1:] if x in rnd.live()]
                                 if s in _ordr else [])
                _rlevel = max(1, int(getattr(rnd, 'full_raise_count', 0) or 0))
                _cold_ctx = _cold_reraise_context(
                    getattr(rnd, 'action_meta', None), s, rnd.order,
                    folded=rnd.folded, allin=rnd.allin)
                _bf_provenance = h.bf_details(s)
                a, sz, _seed = PL.preflop_plan(
                    ax, pos, hand, bbs, h.rng,
                    aggressor_pos=(h.pos[aggressor] if aggressor is not None else None),
                    open_bb=_obb, n_callers=callers, n_limpers=len(limpers),
                    raise_level=_rlevel, behind_stacks=_behind,
                    tilt=h.axes(s)[1], field_q=getattr(h, 'field_q', 0.6),
                    bf=_bf_provenance['value'],
                    seats=len(h.seats), ante=(getattr(h, 'ante', h.bb) > 0),
                    field_avg_bb=((getattr(h, 'field_avg_stack', None) or 0)
                                  / max(1, h.bb)) or None,
                    erosion=getattr(h, 'erosion_per_hand', 0.0),
                    bb_chips=h.bb,
                    # 어그레서가 이미 올인이면 리레이즈 대상이 없다.
                    # 이 정보가 없어서 올인 금액을 '큰 오픈'으로 보고 그 위에
                    # 3벳 배수를 곱했고, 100bb 가 22bb 상대로 통째로 올인했다.
                    opener_allin=(aggressor is not None
                                  and rnd.stacks.get(aggressor, 1) <= 0),
                    # 뒤에 남은 사람 / 림퍼의 추정치. 예전에는 오픈·아이소가
                    # 상대 정보를 전혀 안 받았다 — 뒤 스택은 넘어가는데
                    # 뒤 사람의 성향은 안 넘어갔다.
                    behind_est=(self._reads_for(s, _behind_seats, ax)
                                if aggressor is None else None),
                    limper_est=(self._reads_for(s, limpers, ax)
                                if aggressor is None and limpers else None),
                    payout_flat=getattr(h, 'payout_flat', 0.0),
                    reentry=getattr(h, 'reentry', False),
                    progress=getattr(h, 'progress', 0.0),
                    opp_est=_opp_est_pf,
                    money_open=(_mj_obs.get('unopened_modifiers')
                                if _mj_obs else None),
                    can_check=(tc <= 0),
                    can_raise=rnd.can_raise(s),
                    pot_bb=((rnd.contestable_contrib(s) + ante_pot) / max(1, h.bb)),
                    to_call_bb=(tc / max(1, h.bb)),
                    prior_pf=((getattr(h, 'pf_seed', {}) or {}).get(s)),
                    pot_layers=_pf_pot_layers,
                    opp_ranges=_pf_opp_ranges,
                    opp_range_meta=_pf_opp_range_meta,
                    call_ev_shadow=_pf_call_ev_shadow,
                    calloff_decision_seed=self._dseed(
                        s, 'preflop', 'f8_d6d2', len(rnd.log)),
                    cold_context=_cold_ctx,
                    cold_decision_seed=self._dseed(
                        s, 'preflop', 'p7_cold', len(rnd.log)),
                    # 나와 어그레서 말고 이미 돈을 넣고 살아 있는 사람 수.
                    # GTO 푸시/폴드 기준은 '단독 올인'에만 쓴다(gto_pf_call_choice).
                    pf_other_live_actors=len({
                        m.get('seat') for m in (getattr(rnd, 'action_meta', None) or [])
                        if m.get('seat') not in (s, aggressor)
                        and m.get('seat') not in rnd.folded
                        and m.get('action') in ('call', 'raise', 'allin', 'bet')}),
                    pf_aggressor_total_bb=(
                        (rnd.stacks.get(aggressor, 0) + rnd.contrib.get(aggressor, 0))
                        / max(1, h.bb) if aggressor is not None else None),
                    # 림퍼가 한 명일 때 그 자리와 핸드 시작 스택(BB vs SB 림프 기준용).
                    pf_limper_pos=(h.pos.get(limpers[0])
                                   if aggressor is None and len(limpers) == 1 else None),
                    pf_limper_total_bb=(
                        (rnd.stacks.get(limpers[0], 0) + rnd.contrib.get(limpers[0], 0))
                        / max(1, h.bb) if aggressor is None and len(limpers) == 1 else None),
                    pf_actor_acted=any(
                        m.get('seat') == s
                        and m.get('action') in ('call', 'raise', 'allin', 'bet')
                        for m in (getattr(rnd, 'action_meta', None) or [])))
                # P9 MC incomplete status and P8 range metadata are untouched.
                # Generic field BF is NOT price-specific outcome ICM EV.
                _seed['pf_bf_provenance'] = dict(_bf_provenance)
                if os.environ.get('T2_RANGE_REPLAY_CAPTURE') == '1':
                    _seed['pf_opp_range_replay'] = RP.replay_record(
                        _pf_opp_ranges, _pf_opp_range_meta,
                        layers=(_pf_call_layer_eq if _pf_call_ev_shadow is not None
                                else []),
                        event_tag='%s|%s|preflop|%s' % (
                            h.hash, s, len(rnd.log)))
                if os.environ.get('T2_RANGE_CONDITIONAL_V1') == '1':
                    _attach_p8_observer_evidence(_seed, _pf_opp_range_meta)
                h.pf_seed = getattr(h, 'pf_seed', {})
                h.pf_seed[s] = _merge_pf_seed(h.pf_seed.get(s), _seed)
                _seed = h.pf_seed[s]
                if self.timing:
                    PS.concept_untap()
                    _tm_c = TM.closeness_preflop((_seed or {}).get('pf_timing'))
                    _tm = self._timing_decide(
                        s, 'preflop', ax, _tm_c, TM.structure_preflop(_rlevel), 0.0,
                        TM.commit_facing(tc, rnd.stacks[s]),
                        (a == 'fold' and _tm_c < 0.05), len(rnd.log), _tm_concepts,
                        boundary_known=bool((_seed or {}).get('pf_timing')),
                        decision=_seed)
                    if _tm['timed_out'] and self.timing.get('enforce', True):
                        # 사람과 같은 타임아웃 규칙: 체크 가능하면 체크, 아니면 폴드.
                        _tm['engine_act'] = a
                        a = TM.timeout_action(tc <= 0)
                    _tm['can_check'] = tc <= 0
                    _tm['exec_act'] = a
                if a == 'fold':
                    rnd.apply(s, 'fold' if tc > 0 else 'check')
                elif a == 'check':
                    rnd.apply(s, 'check')
                elif a == 'limp':
                    rnd.apply(s, 'call')
                elif a == 'call':
                    rnd.apply(s, 'call')
                elif a == 'shove':
                    rnd.apply(s, 'allin')
                else:
                    # Human sizing habit is already applied inside preflop_plan.
                    # Execution owns only the legal minimum/cap semantics.
                    _pf_target = int(round(float(h.bb) * float(sz)))
                    rnd.apply(s, 'raise',
                              max(_pf_target, rnd.current + rnd.min_raise))
            except ValueError as exc:
                self._preflop_error_fallback(
                    rnd, s, exc, proposed=a)
            aggressor, callers, limpers = _update_pf_state_after_apply(
                rnd, s, aggressor, callers, limpers)
            _money_jump_attach_action(_mj_obs, rnd)
            # 이번 진행에서 새로 계산된 봇 액션만 UI로 보낸다.
            # preflop REPLAY 캐시의 의미는 별도 검증 없이 바꾸지 않는다.
            if len(rnd.log) > _pre_len:
                _row = rnd.log[-1]
                self._emit_bot_action(
                    'preflop', _row[0], _row[1], _row[2], [])

        _pf_uncalled = rnd.settle_uncalled()
        if _pf_uncalled:
            h.uncalled_returns = getattr(h, 'uncalled_returns', [])
            h.uncalled_returns.append(dict(_pf_uncalled, street='preflop'))

        self.full_log = [('preflop', x, a, amt) for (x, a, amt) in rnd.log]
        self.preflop_action_meta = [dict(m, street='preflop') for m in rnd.action_meta]
        # 프리플랍 관찰 기록
        _pid = self._pid
        seats_all = [x for x in rnd.order]
        acted = {}
        for (x, a_, _) in rnd.log:
            acted.setdefault(x, []).append(a_)
        obs_ids = [_pid(x) for x in seats_all]
        # 림프 판정: 로그를 순서대로 훑어 '아직 레이즈가 없던 시점'을 표시한다.
        # 기회를 따로 세지 않으면 얼리에서 늘 폴드하는 사람이
        # '림프 안 하는 사람'으로 잡힌다 — 그건 성향이 아니라 좁은 레인지다.
        _limped, _limp_chance = set(), set()
        _limp_idx = {}
        _seen_raise = False
        for _idx, m in enumerate(rnd.action_meta):
            x, a_ = m.get('seat'), m.get('action')
            if not _seen_raise and x not in _limp_chance:
                _limp_chance.add(x)
                if a_ == 'call' and not m.get('raised'):
                    _limped.add(x)
                    _limp_idx.setdefault(x, _idx)
            # all-in call은 unopened 상태를 끝내지 않는다. 실제 가격 상승만 본다.
            if m.get('raised'):
                _seen_raise = True
        for x in seats_all:
            acts = acted.get(x, [])
            _mx = [m for m in rnd.action_meta if m.get('seat') == x]
            vpip = any((m.get('action') == 'call') or m.get('raised')
                       or m.get('allin_call') for m in _mx)
            pfr = any(m.get('raised') for m in _mx)
            # 림프 = 무저항 상태에서 콜. 기회(무저항으로 돌아온 자리)도 같이 센다.
            _limp = (x in _limped)
            _lchance = (x in _limp_chance)
            # 그 자리의 기준 오픈 폭도 같이 넘긴다. 관찰을 기준 대비로 만든다.
            _rexp = _GTO.rfi(h.pos.get(x, 'HJ'), len(h.seats), h.bbs(x),
                             getattr(h, 'ante', h.bb) > 0) if _lchance else None
            h.book.observe_preflop(obs_ids, _pid(x), vpip, pfr, _limp, _lchance, _rexp)

            # 림프 후 **첫 레이즈 하나만** 돌아온 경우의 반응.
            # 두 번째 레이즈까지 들어오면 이미 squeeze/3bet 대응이라
            # 아이소 폴드 성향 표본에 섞지 않는다.
            _faced_lr = _folded_lr = False
            _li = _limp_idx.get(x)
            if _li is not None:
                _rb_lr = 0
                for m in rnd.action_meta[_li+1:]:
                    if m.get('seat') == x:
                        if _rb_lr == 1:
                            _faced_lr = True
                            _folded_lr = (m.get('action') == 'fold')
                        break
                    if m.get('full_raise'):
                        _rb_lr += 1
            h.book.observe_limp_raise(obs_ids, _pid(x), _faced_lr, _folded_lr)

            # 역할을 섞지 않는다:
            # opener의 fold-to-3bet / 4bet과 caller의 squeeze 대응은 별개다.
            _pfobs = _pf_observation_flags(rnd.action_meta, x)
            h.book.observe_3bet(
                obs_ids, _pid(x),
                _pfobs['threebet_chance'], _pfobs['did_threebet'],
                _pfobs['faced_threebet_as_opener'],
                _pfobs['folded_to_threebet_as_opener'])
            h.book.observe_4bet(
                obs_ids, _pid(x),
                _pfobs['fourbet_chance_as_opener'],
                _pfobs['did_fourbet_as_opener'],
                _pfobs['faced_fourbet_as_threebettor'],
                _pfobs['folded_to_fourbet_as_threebettor'])
            h.book.observe_backraise(
                obs_ids, _pid(x),
                _pfobs['backraise_chance_as_caller'],
                _pfobs['did_backraise'],
                _pfobs['folded_to_squeeze_after_call'])
            h.book.observe_cold_reraise(
                obs_ids, _pid(x),
                _pfobs['cold_reraise_chance'],
                called=_pfobs['cold_reraise_call'],
                raised=_pfobs['cold_reraise_raise'],
                folded=_pfobs['cold_reraise_fold'])
        contrib = dict(rnd.contrib)
        if bb_s: contrib[bb_s] = contrib.get(bb_s, 0)          # 안테는 별도
        for k in rnd.stacks: h.stacks[k] = rnd.stacks[k]
        folded = set(rnd.folded)
        live = [x for x in rnd.order if x not in folded]
        dead = ante_pot

        if len(live) <= 1:
            self.result = self._finish(contrib, dead, folded, live, [], 'preflop')
            return

        prev = []
        for street, nc in [('flop', 3), ('turn', 4), ('river', 5)]:
            board = h.board[:nc]
            active = [x for x in live if h.stacks[x] > 0]
            if len(active) < 2: break
            # 스트리트가 열렸다는 사실은 첫 봇 계산보다 먼저 UI에 전달한다.
            # 그래야 HERO가 직전 스트리트 마지막 액션이었을 때 보드가
            # 다음 봇의 판단시간만큼 늦게 까지지 않는다.
            self._emit_street(street, board)
            order = [h.seat_of[p] for p in h.POST if p in h.seat_of and h.seat_of[p] in active]
            r2 = RU.Round(None, order, h.stacks, h.bb)
            street_aggr = aggressor          # 이 스트리트에 들어올 때의 공격자(루프 중 갱신되므로 스냅샷)
            pot_now = sum(contrib.values()) + dead
            self._pot_at[street] = pot_now      # 사이즈 비율 계산 기준
            while True:
                if len(r2.live()) <= 1: break     # 한 명만 남으면 그 스트리트는 끝
                s = r2.needs_action()
                if s is None: break
                tc = r2.to_call(s)
                # F8-D1: 판단 시점 pot geometry를 전략과 분리해 기록한다.
                # 이전 street 누적 + 현재 street 기여를 합치므로, 이전 street
                # all-in의 main-pot eligibility와 현재 side-pot 상태가 동시에 보인다.
                _pot_layers = _decision_pot_layers(
                    contrib, r2.contrib, folded | set(r2.folded), r2.stacks,
                    hero=s, dead=dead)
                if s == h.hero:
                    act = yield {'stage': street, 'board': board, 'hole': h.hole[s],
                                 'stacks': dict(r2.stacks), 'contrib': dict(r2.contrib),
                                 'pot': pot_now + r2.contestable_contrib(s),
                                 'pot_total': pot_now + sum(r2.contrib.values()),
                                 'tocall': tc,
                                 'stack': r2.stacks[s], 'min_raise': r2.current+r2.min_raise,
                                 'can_raise': r2.can_raise(s), 'log': list(r2.log),
                                 'prior_log': list(getattr(self, 'full_log', [])),
                                 'live': r2.live(),
                                 'allin': list(r2.allin),
                                 'pot_layers': _pot_layers, 'hash': h.hash}
                    try: r2.apply(s, act[0], act[1])
                    except ValueError as e:
                        act = yield {'stage': street, 'error': str(e), 'board': board,
                                     'hole': h.hole[s],
                                     'pot': pot_now+r2.contestable_contrib(s),
                                     'pot_total': pot_now + sum(r2.contrib.values()),
                                     'tocall': tc, 'stack': r2.stacks[s],
                                     'min_raise': r2.current+r2.min_raise,
                                     'can_raise': r2.can_raise(s), 'log': list(r2.log),
                                     'live': r2.live(), 'hash': h.hash}
                        r2.apply(s, act[0], act[1])
                    # allin 문자열은 call일 수도 있다. 실제 가격을 올린 사건만
                    # 새 aggressor가 된다.
                    if r2.action_meta and r2.action_meta[-1].get('raised'):
                        aggressor = s
                    continue
                ax, _ = h.axes(s)
                # 판단 계산 전에 UI 시계부터 시작시킨다(행동 이벤트는 계산 뒤, 예정 시각에).
                self._emit_bot_turn(street, s)
                _tm_concepts = PS.concept_tap() if self.timing else None
                _ck = _cache_key(street, s, len(r2.log))
                _forced = next((d for d in self.REPLAY if d[0] == _ck), None)
                # 예전에는 여기서 바로 apply 하고 continue 했다. 그러면 계획 수립을
                # 통째로 건너뛰어서 **액션은 실행되는데 그 근거가 없었다.**
                # plan=None 기록이 그래서 나왔고, 계획-집행 일치 검사의
                # 사각지대가 됐다(포스트플랍 기록의 13%).
                # 이제는 계획을 정상적으로 계산하고, 확정된 액션만 캐시 값으로
                # 덮어쓴다. 재현성은 그대로고 기록은 완전해진다.
                behind = len([x for x in order if x not in r2.acted and x != s and x not in r2.folded])
                n_opp = len(r2.live())-1
                # 포지션은 '이 스트리트 액션 순서에서 누구 뒤인가'다.
                # 소비처마다 기준이 다르다:
                #   cbet_freq(plan.py:1194,1197) 는 필드 전체(= last to act 인가)
                #   blockbet(442) / donk(904) 는 **어그레서 한 명** 기준
                _oop_f = oop_field(order, s, r2.folded, r2.allin)
                _oop_a = (oop_vs(order, s, aggressor)
                          if (aggressor is not None and aggressor != s
                              and aggressor in order
                              and aggressor not in r2.folded
                              and aggressor not in r2.allin)
                          else None)
                # 어그레서가 없으면 442/904 의 의미가 정해지지 않는다.
                # 그 경우에만 쓰는 legacy 절대식 — _oop_a 에는 넣지 않는다.
                _oop_legacy = (h.POST.index(h.pos[s]) < 3)
                _seats, _ante = len(h.seats), (getattr(h, 'ante', h.bb) > 0)
                # **프리플랍 역할과 포스트플랍 공격자는 다른 개념이다.**
                # 예전에는 'open' if s == aggressor 로 포스트플랍 공격자에게
                # 프리플랍 오픈 레인지를 매겼다. BB 가 플랍에서 베팅하면
                # role='open' 이 되는데, BB 는 프리플랍에 오픈한 적이 없다.
                # 그 결과 BB/open 호출 70회가 **전부 빈 레인지**를 반환했고,
                # nut_adv/range_adv 가 0 으로 죽고 opp_r 폴백까지 오염됐다.
                # 프리플랍 역할은 이미 pf_seed 에 저장돼 있다 — 추정하지 않는다.
                _pfr = (getattr(h, 'pf_seed', {}) or {}).get(s) or {}
                _role = self._pf_range_action(s, aggressor)
                my_r, _my_pf_story = _preflop_story_range(
                    ax, h.pos[s], h.bbs(s), set(board), _seats, _ante,
                    _role, pfo=_pfr, fourbet_rate=RD.PRIOR.get('pf_4bet'))
                my_r = R.range_unique_sorted(my_r)  # legacy 순서 유지 + weighted mass 보존
                opp_r = None
                opp_ranges = {}
                opp_ests = {}
                opp_stack_bbs = {}
                _carry_on = _range_carry_enabled()
                if _carry_on:
                    self._range_rethink.discard(s)
                for o in r2.live():
                    if o == s: continue
                    if _carry_on:
                        # 들고 가는 레인지: 새 액션만 반영, 예상 밖이면 처음부터 다시 만든다.
                        orange, _oe, _act_o, _pf_story_o, _pfo = self._carried_opp_range(
                            s, o, ax, board, street, r2, aggressor, _seats, _ante)
                        if _oe:
                            opp_ests[o] = _oe
                        opp_stack_bbs[o] = float(r2.stacks.get(o, 0) or 0) / max(1.0, float(h.bb))
                    else:
                        orange, _oe, _act_o, _pf_story_o, _pfo = self._fresh_opp_range(
                            s, o, ax, board, street, r2, aggressor, _seats, _ante,
                            opp_ests, opp_stack_bbs)
                    # 쇼다운 이력이 예상보다 넓/좁았다면 추가 보정
                    orange, _note = RU.adjust_range_by_history(
                        orange, h.dyn, self._pid(o), board,
                        dead=set(h.hole[s])|set(board))
                    orange = R.range_unique_sorted(orange)
                    if not orange:
                        # 빈 상대 레인지를 자기 레인지로 대체하면 equity가
                        # '상대 추정'이 아니라 자기 투사로 바뀐다. 공개정보 기반
                        # 복원이 실패한 경우에는 모든 합법 콤보라는 중립 prior로
                        # 물러나고, 반드시 audit를 남긴다.
                        _dead_o = set(h.hole[s]) | set(board)
                        orange = sorted(
                            c for c in R.ALL
                            if c[0] not in _dead_o and c[1] not in _dead_o)
                        h.range_fallback_audit = getattr(
                            h, 'range_fallback_audit', [])
                        h.range_fallback_audit.append({
                            'street': street, 'observer': s, 'target': o,
                            'reason': 'empty_perceived_opponent_range',
                            'pf_source': ('pf_seed' if _pfo else 'public_action_meta'),
                            'pf_action': _act_o,
                            'pf_story': dict(_pf_story_o or {}),
                        })
                    opp_ranges[o] = orange

                # F8-D2: 이전 street에서 이미 올인해 현재 Round에서 빠진 상대도
                # pot layer에는 남아 있다. 그 공개 range를 별도 map으로 복원한다.
                # 아직 opp_r/opp_ranges에는 합치지 않는다 — D3까지 전략 무영향.
                locked_opp_ranges = {}
                locked_opp_range_meta = {}
                _locked_opps = sorted({
                    o
                    for layer in (_pot_layers or [])
                    for o in (layer.get('locked_allin_opponents') or [])
                    if o != s
                }, key=lambda x: str(x))
                for o in _locked_opps:
                    _lr, _lm = self._locked_postflop_range(
                        s, o, ax, board, street, r2, aggressor, _seats, _ante)
                    locked_opp_ranges[o] = _lr
                    locked_opp_range_meta[o] = _lm

                # F8-D3: main/side layer별 equity를 진단값으로만 계산한다.
                # locked opponent가 없는 일반 팟에서는 비용조차 추가하지 않는다.
                # 이 결과는 아래 intent에만 기록되고 전략 함수에는 전달되지 않는다.
                layer_equities = (
                    layer_equities_by_pot_layer(
                        s, h.hole[s], board, _pot_layers,
                        opp_ranges, locked_opp_ranges, sims=600,
                        seed=self._dseed(
                            s, street, 'f8_d3', len(r2.log)))
                    if locked_opp_ranges else [])

                # F8-D4 prereg shadow: 실제 콜을 했다고 가정한 pot geometry와
                # layer별 gross return/chip-EV. 아직 response 판단에는 사용하지 않는다.
                call_ev_shadow = None
                if locked_opp_ranges and tc > 0:
                    _call_layers, _call_cost = _project_call_layers(
                        contrib, r2.contrib, folded | set(r2.folded), r2.stacks,
                        s, tc, dead=dead)
                    _call_layer_eq = layer_equities_by_pot_layer(
                        s, h.hole[s], board, _call_layers,
                        opp_ranges, locked_opp_ranges, sims=600,
                        seed=self._dseed(
                            s, street, 'f8_d4_call', len(r2.log)))
                    call_ev_shadow = _layer_call_summary(
                        _call_cost, _call_layers, _call_layer_eq)
                    call_ev_shadow['layers'] = _call_layers
                    call_ev_shadow['layer_equities'] = _call_layer_eq
                    call_ev_shadow['to_act_behind'] = behind

                # D4 first activation population is preregistered:
                # locked-allin + complete layer summary + no active player behind.
                _layer_call_value = None
                if (call_ev_shadow and call_ev_shadow.get('complete')
                        and not call_ev_shadow.get('to_act_behind')):
                    _layer_call_value = {
                        'effective_equity': call_ev_shadow.get('effective_equity'),
                        'breakeven_equity': call_ev_shadow.get('breakeven_equity'),
                        'call_chip_ev': call_ev_shadow.get('call_chip_ev'),
                    }

                # 레인지는 집합이지 수열이 아니다. 상류(축소·이력보정)에서 순서가
                # 흔들려도 판단이 바뀌면 안 되므로 여기서 순서를 확정한다.
                # 이걸 빼면 같은 시드가 재현되지 않는다 (rng.choice 가 순서에 의존).
                opp_r = R.range_union(*[
                    opp_ranges[o]
                    for o in sorted(opp_ranges, key=lambda x: str(x))
                ])
                if not opp_r:
                    # opp_ranges가 비는 것은 정상 전략 사건이 아니다.
                    # 자기 레인지로 폴백하면 오류를 숨기고 equity를 자기 투사한다.
                    _dead_union = set(h.hole[s]) | set(board)
                    opp_r = sorted(
                        c for c in R.ALL
                        if c[0] not in _dead_union and c[1] not in _dead_union)
                    h.range_fallback_audit = getattr(
                        h, 'range_fallback_audit', [])
                    h.range_fallback_audit.append({
                        'street': street, 'observer': s, 'target': None,
                        'reason': 'empty_union_opponent_range',
                    })
                key = s
                if key in h.plans and street != h.plans[key].get('street_made'):
                    h.plans[key].setdefault('streets', []).append(street)
                # 주 상대를 정한다: 공격자가 있으면 그 사람, 없으면 스택이 가장 깊은 상대.
                # 계획 수립·갱신·실행이 모두 같은 상대를 봐야 하므로 분기 밖에서 만든다.
                _others = [x for x in r2.live() if x != s]
                _main = aggressor if (aggressor is not None and aggressor != s
                                      and aggressor in _others) else (
                        max(_others, key=lambda x: r2.stacks.get(x, 0)) if _others else None)
                _est = (
                    opp_ests.get(_main)
                    if _main is not None and opp_ests.get(_main) is not None
                    else (RD.perceived_profile(
                        h.book, _pid(s), _pid(_main), ax,
                        random.Random(self._dseed(s, street, 'est', _main)))
                        if _main is not None else None))
                _ostk = (r2.stacks.get(_main, 0)/h.bb) if _main is not None else None

                # F2/probe context. 이전 스트리트의 알려진 공격자가 실제로
                # 체크했고 그 스트리트가 베팅 없이 끝났는지를 **현재 intent를
                # 만들기 전에** 계산한다.
                _prev_street = {'turn': 'flop', 'river': 'turn'}.get(street)
                _opp_checked_prev = None
                if (_prev_street and aggressor is not None and aggressor != s):
                    _pr = [x for x in (getattr(self, 'full_log', []) or [])
                           if x[0] == _prev_street]
                    _pm = [m for m in (getattr(self, 'full_action_meta', []) or [])
                           if m.get('street') == _prev_street]
                    _prev_any_bet = (any(m.get('raised') for m in _pm)
                                     if _pm else
                                     any(x[2] in ('bet', 'raise') for x in _pr))
                    _aggr_checked = any(
                        x[1] == aggressor and x[2] == 'check' for x in _pr)
                    _opp_checked_prev = bool(_pr) and _aggr_checked and not _prev_any_bet

                # 계획 갱신은 update_plan 하나로 들어간다.
                # (예전에는 make/revise/refresh/river_fix/_allowed/attach 를
                #  여기서 직접 순서대로 불렀고, 그 순서 의존이 이력 유실을 만들었다)
                h.plans[key] = PL.update_plan(
                    h.plans.get(key), h.hole[s], board, my_r, opp_r, ax,
                    pot_now, r2.stacks[s], street,
                    self._dseed(s, street, 'plan', len(r2.log)),
                    n_opp, behind, prev,
                    _oop_f, s == aggressor,
                    opp_est=_est, opp_stack_bb=_ostk, tilt=h.axes(s)[1],
                    oop_vs_aggr=_oop_a, oop_legacy_abs=_oop_legacy,
                    first=(key not in h.plans or street == 'flop'),
                    pf_seed=getattr(h, 'pf_seed', {}).get(s),
                    bb_chips=h.bb, opp_ranges=opp_ranges,
                    opp_checked_prev=_opp_checked_prev,
                    opp_ests=opp_ests, opp_stack_bbs=opp_stack_bbs,
                    # carry 를 쓰면 계획 재계산은 새 스트리트·예상 밖 액션(다시 돌아봄)일 때만.
                    refresh_on=((s in self._range_rethink) if _carry_on else None))
                # 실제 팟은 스트리트 시작 팟 + 이번 스트리트에 들어온 칩이다.
                # pot_now 만 넘기면 봇이 팟을 실제보다 작게 보고 팟오즈를 과대 요구한다
                # (= 모든 스트리트에서 체계적 과잉 폴드). 히어로 화면(208행)은 이미 이 값을 쓴다.
                pot_live = pot_now + r2.contestable_contrib(s)
                _resp_ctx = _postflop_response_context(r2, s, pot_start=pot_now)
                _mj_obs = _money_jump_observe(
                    h, s, r2, street, ax, tc, pot_live,
                    facing_seat=(aggressor if tc > 0 else None),
                    decision_context={'kind': _resp_ctx['kind']},
                    facing_read=(_est if tc > 0 and aggressor == _main else None))
                _pl = h.plans[key]

                # F8-D5-A shadow: locked main + exactly one active opponent에서,
                # 실제 전략 intent가 bet이면 target fold/call 조건부 EV를 분리해 기록한다.
                # fold probability/raise branch를 아직 합치지 않으므로 전략 소비 금지.
                bet_ev_shadow = None
                _planned = PL.intent_of(_pl, street)
                if (locked_opp_ranges and tc <= 0 and len(_others) == 1
                        and _planned and _planned.get('act') == 'bet'
                        and float(_planned.get('size', 0) or 0) > 0):
                    _target = _others[0]
                    _bet_cost = min(
                        float(r2.stacks.get(s, 0) or 0),
                        float(int(round(
                            pot_live * float(_planned.get('size', 0) or 0) / 100
                        )) * 100))
                    if _bet_cost > 0:
                        _fold_layers, _hero_bet_cost, _ = _project_bet_outcome_layers(
                            contrib, r2.contrib, folded | set(r2.folded), r2.stacks,
                            s, _target, _bet_cost, 'fold', dead=dead)
                        _call_layers_b, _hero_bet_cost2, _target_call_cost = (
                            _project_bet_outcome_layers(
                                contrib, r2.contrib, folded | set(r2.folded), r2.stacks,
                                s, _target, _bet_cost, 'call', dead=dead))
                        _fold_eq = layer_equities_by_pot_layer(
                            s, h.hole[s], board, _fold_layers,
                            opp_ranges, locked_opp_ranges, sims=600,
                            seed=self._dseed(
                                s, street, 'f8_d5_fold', len(r2.log)))
                        # target가 call price를 낸 뒤 칩이 남으면 raise branch가 존재한다.
                        _target_stack_before = float(r2.stacks.get(_target, 0) or 0)
                        _raise_possible = (_target_stack_before - _target_call_cost) > 0

                        # D5-C1: hypothetical call must condition target range on the
                        # response.  If call exhausts the stack, strong hands that would
                        # normally raise remain in the continue range.
                        _base_target_range = R.range_copy(
                            opp_ranges.get(_target) or [])
                        # target가 실제로 부담 가능한 incremental call / action-time pot.
                        # Hero의 nominal intent가 target stack을 초과하면 nominal size로
                        # continue range를 과도하게 좁히면 안 된다.
                        _response_size_frac = (
                            float(_target_call_cost) / max(1.0, float(pot_live)))
                        _call_target_range = R.perceived_facing_bet_response(
                            _base_target_range, board, street,
                            _response_size_frac,
                            profile=ax, raise_possible=_raise_possible)
                        _call_opp_ranges = dict(opp_ranges)
                        _call_opp_ranges[_target] = _call_target_range

                        _call_eq_b = layer_equities_by_pot_layer(
                            s, h.hole[s], board, _call_layers_b,
                            _call_opp_ranges, locked_opp_ranges, sims=600,
                            seed=self._dseed(
                                s, street, 'f8_d5_call', len(r2.log)))
                        _fold_sum = _layer_investment_summary(
                            _hero_bet_cost, _fold_layers, _fold_eq)
                        _call_sum_b = _layer_investment_summary(
                            _hero_bet_cost2, _call_layers_b, _call_eq_b)
                        _pfold, _pfold_meta = _perceived_fold_to_bet_probability(
                            ax, _est, street)
                        _bet_expected = _combine_fold_call_ev(
                            _pfold, _fold_sum, _call_sum_b, _raise_possible)

                        # A check is a terminal alternative only on the river when this
                        # actor closes action.  Else future betting/streets make simple
                        # showdown equity an invalid check EV.
                        _check_terminal = bool(street == 'river' and behind == 0)
                        _check_sum = (
                            _layer_investment_summary(
                                0.0, _pot_layers, layer_equities)
                            if _check_terminal else None)
                        _bet_vs_check = None
                        if (_check_sum and _check_sum.get('complete')
                                and _bet_expected.get('complete')):
                            _bet_vs_check = round(
                                float(_bet_expected['expected_chip_ev'])
                                - float(_check_sum['chip_ev']), 6)
                        bet_ev_shadow = {
                            'target': _target,
                            'bet_cost': _hero_bet_cost,
                            'target_call_cost': _target_call_cost,
                            'fold': {
                                'layers': _fold_layers,
                                'layer_equities': _fold_eq,
                                'summary': _fold_sum,
                            },
                            'call': {
                                'layers': _call_layers_b,
                                'layer_equities': _call_eq_b,
                                'summary': _call_sum_b,
                            },
                            'fold_probability': _pfold,
                            'fold_probability_meta': _pfold_meta,
                            'raise_possible': bool(_raise_possible),
                            'call_range_before_n': len(_base_target_range),
                            'call_range_before_mass': R.range_mass(_base_target_range),
                            'call_range_after_n': len(_call_target_range),
                            'call_range_after_mass': R.range_mass(_call_target_range),
                            'call_range_after_sig': PL._range_sig(_call_target_range),
                            'response_size_frac': round(_response_size_frac, 6),
                            'expected': _bet_expected,
                            'check_terminal': _check_terminal,
                            'check_summary': _check_sum,
                            'bet_minus_check_ev': _bet_vs_check,
                            'raise_branch_modeled': False,
                            'fold_probability_modeled': True,
                            'response_range_conditioned': True,
                            'strategy_consumer': False,
                        }

                        # F8-D5-C2 first consumer scope:
                        # river + action closes + fold/call exhaustive + all EV complete.
                        # Judgment layer revises the intent; execution remains pure conversion.
                        _c2_eligible = bool(
                            street == 'river'
                            and behind == 0
                            and not _raise_possible
                            and _bet_expected.get('complete')
                            and _check_sum
                            and _check_sum.get('complete')
                            and _bet_vs_check is not None)
                        _c2_veto = False
                        if _c2_eligible:
                            h.plans[key], _c2_veto = PL.apply_layer_bet_ev_judgment(
                                h.plans[key], street, _bet_vs_check)
                            _pl = h.plans[key]
                        bet_ev_shadow['strategy_consumer'] = bool(_c2_eligible)
                        bet_ev_shadow['consumer_eligible'] = bool(_c2_eligible)
                        bet_ev_shadow['bet_vetoed_to_check'] = bool(_c2_veto)

                h.intents = getattr(h, 'intents', [])
                # 액션 전 관측. 순번을 붙여 매 액션마다 남긴다 —
                # 한 스트리트에서 여러 번 액션하면 그 사이 판단도 각각 달라진다.
                _oidx = sum(1 for i in h.intents
                            if i['street'] == street and i['seat'] == s)
                if True:
                    # 리뷰가 코드를 고칠 수 있으려면 '무엇을 했나'가 아니라
                    # **'그 시점에 무엇을 봤나'**가 남아야 한다.
                    # 오늘 디버깅에서 매번 없어서 막혔던 값들이다.
                    h.intents.append({
                        'street': street, 'seat': s, 'idx': _oidx,
                        'type': ax.get('type'),
                        'plan': _pl.get('plan'), 'why': _pl.get('why'),
                        'rel': _pl.get('rel'),
                        'rel_true': _pl.get('rel_true'),
                        'rel_union': _pl.get('rel_union'),
                        'rel_joint': _pl.get('rel_joint'),
                        'rel_source': _pl.get('rel_source'),
                        'range_adv': _pl.get('range_adv'),
                        'range_adv_union': _pl.get('range_adv_union'),
                        'range_adv_joint': _pl.get('range_adv_joint'),
                        'range_adv_source': _pl.get('range_adv_source'),
                        'nut_adv': _pl.get('nut_adv'),
                        'nut_adv_raw': _pl.get('nut_adv_raw'),
                        'eq': _pl.get('eq'),
                        'outs': _pl.get('outs'), 'made': _pl.get('made'),
                        # 기록 전용 provenance. 판단에는 안 쓰인다.
                        # eq 가 현재 강도인지 미래 개선분인지 사후 복원용.
                        'eq_current': _pl.get('eq_current'),
                        'eq_delta': _pl.get('eq_delta'),
                        'eq_sims': _pl.get('eq_sims'), 'eq_seed': _pl.get('eq_seed'),
                        'outs_true': _pl.get('outs_true'),
                        'my_range_n': _pl.get('my_range_n'),
                        'my_range_mass': _pl.get('my_range_mass'),
                        'my_range_sig': _pl.get('my_range_sig'),
                        'opp_range_n': _pl.get('opp_range_n'),
                        'opp_range_mass': _pl.get('opp_range_mass'),
                        'opp_range_sig': _pl.get('opp_range_sig'),
                        'opp_ranges_n': _pl.get('opp_ranges_n'),
                        'opp_ranges_mass': _pl.get('opp_ranges_mass'),
                        'opp_ranges_sig': _pl.get('opp_ranges_sig'),
                        'field_fold_seat': _pl.get('field_fold_seat'),
                        'field_bettor_seat': _pl.get('field_bettor_seat'),
                        'opp_read_seats': sorted(str(k) for k in opp_ests),
                        'opp_stack_bbs': {
                            str(k): round(float(v), 3)
                            for k, v in opp_stack_bbs.items()},
                        # F8-D2 provenance only; active strategy pools remain unchanged.
                        'locked_opp_ranges_n': {
                            str(k): len(v) for k, v in locked_opp_ranges.items()},
                        'locked_opp_ranges_mass': {
                            str(k): R.range_mass(v)
                            for k, v in locked_opp_ranges.items()},
                        'locked_opp_ranges_sig': {
                            str(k): PL._range_sig(v)
                            for k, v in locked_opp_ranges.items()},
                        'locked_opp_range_stack_bb': {
                            str(k): locked_opp_range_meta[k].get('stack_bb')
                            for k in locked_opp_ranges},
                        # F8-D3 provenance only. Layer equity is not a strategy input.
                        'layer_equities': layer_equities,
                        # F8-D4 objective layer call value + activation provenance.
                        'call_ev_shadow': call_ev_shadow,
                        'layer_call_active': bool(_layer_call_value),
                        # F8-D5-A conditional fold/call outcome shadow only.
                        'bet_ev_shadow': bet_ev_shadow,
                        'layer_bet_ev_judgments': list(
                            _pl.get('layer_bet_ev_judgments') or []),
                        'blocker': _pl.get('blocker'),
                        'blocker_net': _pl.get('blocker_net'),
                        'spr': _pl.get('spr'), 'danger': _pl.get('danger'),
                        # 계획이 언제 세워졌고 어느 스트리트에서 갱신됐나.
                        # 'refresh 가 안 돌아서 낡은 rel 로 판단'을 잡으려면 필요하다.
                        'street_made': _pl.get('street_made'),
                        'refreshed': list(_pl.get('refreshed') or []),
                        'deviations': list(_pl.get('deviations') or []),
                        # 상황 문맥. 같은 판단이 버블에서 달라지는지 본다.
                        'bf': round(h.bf(s), 3), 'tilt': h.axes(s)[1],
                        # 소비처별로 기준이 달라 하나로 못 적는다.
                        # oop_vs_aggr 은 어그레서가 없으면 None 이다.
                        'oop_field': _oop_f,
                        'oop_vs_aggr': _oop_a,
                        'oop_legacy_abs': _oop_legacy,
                        'init': RU.has_initiative(s, aggressor),
                        'n_opp': n_opp, 'behind': behind,
                        'response_kind': _resp_ctx.get('kind'),
                        'facing_kind': _resp_ctx.get('facing_kind'),
                        'prior_action': _resp_ctx.get('prior_action'),
                        'prior_facing_kind': _resp_ctx.get('prior_facing_kind'),
                        'raise_depth_full': _resp_ctx.get('raise_depth_full'),
                        'facing_full_raise': _resp_ctx.get('facing_full_raise'),
                        'facing_incomplete_raise': _resp_ctx.get('facing_incomplete_raise'),
                        'hero_contrib': _resp_ctx.get('hero_contrib'),
                        # F8-D1 provenance only. update_plan/act_with_plan에는 넘기지 않는다.
                        'pot_layers': _pot_layers,
                    })
                # --- 배팅라인 리딩: 진짜 프로필이 아니라 '내가 관찰한 추정치'로 ---
                read_val = None
                est = None
                _facing_ctx = (_facing_wager_context(r2, aggressor, pot_now)
                               if tc > 0 else None)
                if tc > 0 and aggressor is not None and aggressor != s:
                    est = RD.perceived_profile(h.book, _pid(s), _pid(aggressor), ax,
                                               random.Random(self._dseed(s, street, 'est2', aggressor)))
                    # 배럴 수는 액션 문자열 개수가 아니라 **공격한 스트리트 수**다.
                    # 현재 스트리트 액션도 full_log 에 아직 안 들어갔으므로 포함한다.
                    n_barrels = _barrel_count(
                        getattr(self, 'full_action_meta', []),
                        r2.action_meta, aggressor, street)
                    sz_frac = ((_facing_ctx or {}).get('size_frac')
                               if _facing_ctx else None)
                    if sz_frac is None:
                        sz_frac = tc/max(1, pot_live)
                    # '어그레서가 **나보다 먼저** 액션하는 자리에서 리드했는가'다.
                    # 절대 인덱스로 재면 상대가 누구든 같은 값이 나온다.
                    _line_read = PS.read_opponent(ax, est)
                    read_val = PL.line_bluff_prior(
                        est, street, n_barrels, sz_frac, board,
                        oop_vs(order, aggressor, s), opp_read=_line_read)
                    h.reads_log = getattr(h, 'reads_log', [])
                    h.reads_log.append({
                        'street': street, 'observer': s, 'target': aggressor,
                        'est_bluff': round(est['bluff'],1),
                        'confidence': est['confidence'], 'n': est['n'],
                        'read_weight': _line_read.get('w', 0.0),
                        'bluff_gap': round(_line_read.get('bluff_gap', 0.0), 3),
                        'barrels': n_barrels, 'read': round(read_val,2)})
                # 체크레이즈 라우팅 감사용: 판단에는 쓰지 않는 provenance.
                # generic facing-bet response가 checkraise 전용 gate보다 먼저 raise를
                # 만들어내는지 확인하려면 act_with_plan 호출 전에 체크 이력이 필요하다.
                # 체크레이즈 provenance 기록용(판단은 response_kind 로 한다).
                _already_checked = bool(
                    tc > 0 and any(x == s and act == 'check' for (x, act, _) in r2.log))
                a2, eq, need = PL.act_with_plan(
                    h.hole[s], board, ax, h.plans[key], pot_live, tc,
                    r2.stacks[s], street,
                    initiative=RU.has_initiative(s, aggressor),
                    opp_range=opp_r, opp_ranges=opp_ranges, facing_seat=aggressor,
                    bf=h.bf(s), seed=self._dseed(s, street, 'act', len(r2.log)),
                    n_opp=n_opp, to_act_behind=behind, read=read_val,
                    opp_est=(est if tc > 0 and aggressor is not None
                             and aggressor != s else None),
                    can_raise=r2.can_raise(s),
                    checkraise_seed=self._dseed(s, street, 'ckr', len(r2.log)),
                    checkraise_size_seed=self._dseed(
                        s, street, 'ckrsz', len(r2.log)),
                    facing_size_frac=(
                        (_facing_ctx or {}).get('size_frac')
                        if _facing_ctx else None),
                    hero_contrib=r2.contrib.get(s, 0),
                    response_kind=_resp_ctx.get('kind'),
                    response_context=_resp_ctx,
                    call_value=_layer_call_value,
                    size_shape_seed=self._dseed(
                        s, street, 'size', len(r2.log)))
                _tr = (h.plans.get(key) or {}).get('trace')
                if _tr:
                    for _i in h.intents:
                        if _i['street'] == street and _i['seat'] == s and 'trace' not in _i:
                            _i['trace'] = [x for x in _tr if x.get('street') == street]
                            break
                a, amt = a2
                if _forced:
                    # 이미 확정된 결정은 그대로 재생한다. 계획은 위에서 정상적으로
                    # 계산됐으므로 기록에는 근거가 남고, 실행만 고정된다.
                    a, amt = _forced[1], _forced[2]
                if self.timing:
                    # 재생(_forced) 결정도 시간을 다시 계산한다 — 사람 테이블은 요청마다 핸드를
                    # 처음부터 재생하고 필드(뱅크)는 핸드 시작값에서 다시 읽으므로, 같은 계산을
                    # 반복해야 뱅크가 맞는다. 재생 행동은 이미 실행 결과(타임아웃 반영)라 바꾸지 않는다.
                    PS.concept_untap()
                    _tm_bd = (h.plans.get(key) or {}).get('_last_response_boundary') if tc > 0 else None
                    _tm_opp = [r2.stacks[x] for x in r2.live() if x != s]
                    _tm = self._timing_decide(
                        s, street, ax, TM.closeness_postflop(_tm_bd),
                        TM.structure_postflop(street, tc > 0), TM.money_pressure(h.bf(s)),
                        (TM.commit_facing(tc, r2.stacks[s]) if tc > 0 else
                         TM.commit_choice(amt if a in ('bet', 'raise', 'allin') else 0,
                                          r2.stacks[s], max(_tm_opp) if _tm_opp else None)),
                        False, len(r2.log), _tm_concepts,
                        boundary_known=bool(_tm_bd))
                    if _tm['timed_out'] and self.timing.get('enforce', True) and not _forced:
                        _tm['engine_act'] = a
                        h.plans[key].setdefault('deviations', []).append(
                            {'street': street, 'planned': a,
                             'executed': TM.timeout_action(tc <= 0), 'why': '시간 초과'})
                        a, amt = TM.timeout_action(tc <= 0), 0
                    _tm['can_check'] = tc <= 0
                    _tm['exec_act'] = a
                # 어느 스트리트에서 실제로 공격했는지 기록한다 (지연 씨벳 판단에 필요).
                if a in ('bet', 'raise', 'allin'):
                    h.plans[key].setdefault('bet_streets', [])
                    if street not in h.plans[key]['bet_streets']:
                        h.plans[key]['bet_streets'].append(street)
                # 체크레이즈는 act_with_plan 내부의 response-plan 단계에서만
                # 결정된다. session 은 더 이상 액션을 사후에 덮어쓰지 않고
                # provenance 만 기록한다.
                if _already_checked:
                    _ckr_source = ('forced_replay' if _forced else
                                   (h.plans.get(key) or {}).get(
                                       '_last_response_source', 'unknown'))
                    h.checkraise_audit = getattr(h, 'checkraise_audit', [])
                    h.checkraise_audit.append({
                        'street': street,
                        'seat': s,
                        'plan': (h.plans.get(key) or {}).get('plan'),
                        'source': _ckr_source,
                        'response_act': a2[0],
                        'final_act': a,
                        'gate_called': (not _forced),
                        'gate_taken': (_ckr_source == 'checkraise_gate'),
                        'checkraise_skill': PS.sk(
                            ax, PS.street_concept('checkraise', street))
                            if ax.get('concepts') else None,
                        'reraise_skill': PS.sk(ax, 'reraise') if ax.get('concepts') else None,
                        'bluff_skill': PS.sk(ax, 'bluff') if ax.get('concepts') else None,
                        'semibluff_skill': PS.sk(ax, 'semibluff') if ax.get('concepts') else None,
                        'rel': (h.plans.get(key) or {}).get('rel'),
                        'outs': (h.plans.get(key) or {}).get('outs'),
                    })
                # F7-D explicit PLAN -> execution boundary provenance.
                # PLAN owns both strategic target and human sizing habit.
                # A replay may replace that target with a prior applied target;
                # otherwise session is legality/execution only.
                _calculated_act = a2[0]
                _shape_meta0 = dict(
                    (h.plans.get(key) or {}).get('_last_size_shape') or {})
                _calculated_target = (
                    _shape_meta0.get('before')
                    if _shape_meta0.get('called') else a2[1])
                _execution_input_act = a
                _execution_input_target = amt
                _execution_input_source = (
                    'forced_replay' if _forced else 'plan')
                _shape_called = (
                    bool(_shape_meta0.get('called')) if not _forced else False)
                _shape_changed = (
                    bool(_shape_meta0.get('changed')) if not _forced else False)
                _shaped_target = (
                    (_shape_meta0.get('after')
                     if _shape_meta0.get('called') else amt)
                    if a in ('bet', 'raise') else None)
                _min_raise_floor = None
                _min_raise_clamped = False
                _legal_target = None
                _final_target = None
                _applied_target = None

                try:
                    # 이 액션에 **적용된** 제약을 apply 이전에 잡는다.
                    # apply 는 self.min_raise/current 를 갱신하므로, 사후에 읽으면
                    # 다음 사람에게 적용될 값을 보게 된다(무저항 벳 X → 기록 2X).
                    _cur0 = r2.current
                    _mr0 = r2.min_raise
                    # near-all-in 분석용 provenance. 판단에는 쓰지 않는다.
                    # target은 이번 street 총 기여액 좌표이므로 actor/opp 모두
                    # (remaining stack + current contribution)으로 맞춘다.
                    _contrib_before = r2.contrib.get(s, 0)
                    _actor_cap = r2.stacks[s] + _contrib_before
                    _opp_caps = [
                        r2.stacks[x] + r2.contrib.get(x, 0)
                        for x in r2.live() if x != s
                    ]
                    # multiway에는 상대별 effective stack이 따로 있지만,
                    # 여기서는 "적어도 한 명이 끝까지 contest할 수 있는 최대치"를
                    # diagnostic scalar로 쓴다.
                    _opp_cap_max = max(_opp_caps) if _opp_caps else _actor_cap
                    _effective_cap = min(_actor_cap, _opp_cap_max)
                    # Human sizing habit has already been consumed by PLAN
                    # (act_with_plan -> shape_planned_target).  From this point on
                    # execution may only replay or enforce poker legality.
                    _replayed = bool(_forced) and a == _forced[1] and amt == _forced[2]
                    _plan_shape = dict(
                        (h.plans.get(key) or {}).get('_last_size_shape') or {})
                    if not _replayed and a in ('bet', 'raise'):
                        _shape_called = bool(_plan_shape.get('called'))
                        _shape_changed = bool(_plan_shape.get('changed'))
                        _shaped_target = (
                            _plan_shape.get('after')
                            if _shape_called else amt)
                    elif _replayed:
                        _shape_called = False
                        _shape_changed = False
                        _shaped_target = amt if a in ('bet', 'raise') else None
                    if a in ('bet', 'raise'):
                        # 클램프 이후의 final legal target을 먼저 만든다.
                        _min_raise_floor = (
                            r2.current + r2.min_raise if r2.current else None)
                        _sent = max(amt, _min_raise_floor) if r2.current else amt
                        _min_raise_clamped = (_sent != amt)
                        _legal_target = _sent
                        _pre_effective_target = _sent
                        _ea = RU.effective_allin_v1(
                            _sent, _actor_cap, _opp_cap_max,
                            _contrib_before, pot_live)
                        _ea_applied = bool(_ea['effective'] and not _replayed)
                        _allin_execution_mode = (
                            'shove' if _ea_applied else
                            'replay' if _replayed else
                            'none')
                        # v1 실행 모드는 shove 하나뿐이다. 미래의 intentional
                        # leave-behind는 이 **분류 이후** 별도 실행 모드로 들어온다.
                        if _ea_applied:
                            _sent = _actor_cap

                        _final_target = _sent
                        _target_capped = min(_actor_cap, _sent)
                        _increment = max(0, _target_capped - _contrib_before)
                        _pot_after = pot_live + _increment
                        _own_residual_post = max(0, _actor_cap - _target_capped)
                        _effective_gap = max(
                            0, _effective_cap - min(_effective_cap, _sent))
                        _post_spr_own = (
                            _own_residual_post / max(1.0, _pot_after))
                        _post_spr_effective = (
                            _effective_gap / max(1.0, _pot_after))
                        r2.apply(s, a, _sent)
                        _exec_amt = _sent
                    else:
                        r2.apply(s, a, amt)
                        _exec_amt = amt
                except ValueError as _ve:
                    # 사이즈가 규칙에 안 맞아 거부됐다. 폴백하되 그 사실을 남긴다.
                    # 기록이 없으면 '의도는 벳인데 체크가 실행됨'이 원인 불명으로 남는다.
                    _fb = 'call' if tc > 0 else 'check'
                    h.plans[key].setdefault('deviations', []).append(
                        {'street': street, 'planned': a, 'executed': _fb,
                         'why': '사이즈 거부(%s)' % _ve})
                    a = _fb
                    r2.apply(s, a)
                    _exec_amt = 0
                if r2.action_meta and r2.action_meta[-1].get('raised'):
                    aggressor = s
                if r2.log:
                    _row = r2.log[-1]
                    _applied_target = (
                        _row[2] if _row[1] in ('bet', 'raise', 'allin') else None)
                    self.recorded.append((_ck, _row[1], _row[2]))
                    self._emit_bot_action(
                        street, _row[0], _row[1], _row[2], board)

                # 실제 실행 이력. delayed-cbet/probe 같은 다음 스트리트 판단은
                # 계획했던 행동이 아니라 테이블에서 실제로 일어난 행동을 봐야 한다.
                _ea_hist = h.plans[key].setdefault('executed_actions', {})
                _ea_hist.setdefault(street, []).append(a)

                _money_jump_attach_action(_mj_obs, r2)
                # 액션이 끝난 뒤 계획을 다시 손대지 않는다.
                # _allowed(개념 보유 검사)는 update_plan 안에서 이미 적용됐고,
                # 여기서 또 돌리면 '실행 후 계획 변경' = 사후 수정이 된다.
                _pl2 = h.plans[key]
                # 대응 사유는 계획의 trace 에 kind='response' 로 남아 있다.
                _rsrc = None
                for _t in reversed(_pl2.get('trace') or []):
                    if _t.get('kind') == 'response' and _t.get('street') == street:
                        _rsrc = _t.get('why')
                        break
                # 의도와 실행을 **나란히** 남긴다. 예전에는 실행된 action 만 남아서
                # '계획대로 집행됐는가'를 사후에 검증할 방법이 아예 없었다
                # (계획이 옳은지와 별개로, 배선이 끊겨도 알 수가 없었다).
                _it = (_pl2.get('intents') or {}).get(street) or {}
                _dev = [d for d in (_pl2.get('deviations') or []) if d.get('street') == street]
                h.intents = getattr(h, 'intents', [])
                # **한 스트리트에 한 좌석이 여러 번 액션한다.** 벳 → 3벳 → 재대응이
                # 그렇다. 예전에는 (스트리트, 좌석) 하나로 덮어써서 마지막 것만
                # 남았고, 그 사이의 판단이 통째로 사라졌다.
                # 액션 전 관측 기록(위에서 append)에 실행 결과를 **합친다**.
                # 따로 append 하면 한 액션이 두 줄이 되어 리뷰가 꼬인다.
                _slot = None
                for _i in reversed(h.intents):
                    if (_i['street'] == street and _i['seat'] == s
                            and 'action' not in _i):
                        _slot = _i
                        break
                if _slot is None:
                    _slot = {'street': street, 'seat': s,
                             'idx': sum(1 for i in h.intents
                                        if i['street'] == street and i['seat'] == s)}
                    h.intents.append(_slot)
                _slot.update({'type': ax.get('type'),
                              'action': a, 'amt': _exec_amt, 'pre_clamp': amt,
                                  # F7-D explicit judgment -> execution boundary.
                                  # Existing fields stay for archive compatibility;
                                  # these names make every target transition auditable.
                                  'calculated_act': _calculated_act,
                                  'calculated_target': _calculated_target,
                                  'execution_input_act': _execution_input_act,
                                  'execution_input_target': _execution_input_target,
                                  'execution_input_source': _execution_input_source,
                                  'shape_called': _shape_called,
                                  'shape_changed': _shape_changed,
                                  'shaped_target': _shaped_target,
                                  'min_raise_floor': _min_raise_floor,
                                  'min_raise_clamped': _min_raise_clamped,
                                  'legal_target': _legal_target,
                                  'final_target': _final_target,
                                  'applied_target': _applied_target,
                                  'plan': _pl2.get('plan'), 'why': _pl2.get('why'),
                                  'intent_act': _it.get('act'), 'intent_size': _it.get('size'),
                                  'intent_src': _it.get('src'), 'dev': _dev,
                                  # 저항이 있으면 decide_response 가 별도로
                                  # 판단한다. **intent_act 를 덮어쓰지 않고**
                                  # 대응 행동을 따로 남긴다 — 그래야 로그에서
                                  # '원래 계획은 check 였고, 상대가 쳐서 call 로
                                  # 대응했다'가 보존된다. 덮어쓰면 최초 의도가
                                  # 사라지고, 그대로 두면 의도와 실행이 어긋나
                                  # 보인다(실측 32건).
                                  'plan_goal': _pl2.get('plan_goal'),
                                  'plan_mode': _pl2.get('plan_mode'),
                                  'response_act': (a if tc > 0 else None),
                                  'response_src': (_rsrc if tc > 0 else None),
                                  'response_kind': (_resp_ctx.get('kind')
                                                    if tc > 0 else None),
                                  'facing_kind': (_resp_ctx.get('facing_kind')
                                                  if tc > 0 else None),
                                  # 기록 전용: near-all-in / effective-stack 분석.
                                  'contrib_before': (_contrib_before
                                                     if a in ('bet', 'raise') else None),
                                  'actor_cap': (_actor_cap
                                                if a in ('bet', 'raise') else None),
                                  'opp_cap_max': (_opp_cap_max
                                                  if a in ('bet', 'raise') else None),
                                  'effective_cap': (_effective_cap
                                                    if a in ('bet', 'raise') else None),
                                  'increment': (_increment
                                                if a in ('bet', 'raise') else None),
                                  'pot_after': (_pot_after
                                                if a in ('bet', 'raise') else None),
                                  'own_residual_post': (_own_residual_post
                                                        if a in ('bet', 'raise') else None),
                                  'effective_gap': (_effective_gap
                                                    if a in ('bet', 'raise') else None),
                                  'post_spr_own': (_post_spr_own
                                                   if a in ('bet', 'raise') else None),
                                  'post_spr_effective': (_post_spr_effective
                                                         if a in ('bet', 'raise') else None),
                                  # effective-all-in v1 provenance.
                                  'pre_effective_target': (_pre_effective_target
                                                           if a in ('bet', 'raise') else None),
                                  'effective_allin_candidate': (
                                      _ea.get('effective')
                                      if a in ('bet', 'raise') else None),
                                  'effective_allin_actor': (
                                      _ea.get('actor_effective')
                                      if a in ('bet', 'raise') else None),
                                  'effective_allin_commit': (
                                      _ea.get('commit_frac')
                                      if a in ('bet', 'raise') else None),
                                  'effective_allin_post_spr': (
                                      _ea.get('post_spr')
                                      if a in ('bet', 'raise') else None),
                                  'effective_allin_applied': (
                                      _ea_applied if a in ('bet', 'raise') else None),
                                  'allin_execution_mode': (
                                      _allin_execution_mode
                                      if a in ('bet', 'raise') else None),
                                  'why_by_street': (_pl2.get('why_by_street') or {}
                                                    ).get(street),
                                  'tocall': tc, 'pot': pot_live,
                                  'stack': r2.stacks[s] + r2.contrib.get(s, 0),
                                  'min_raise': (_cur0 + _mr0) if _cur0 else max(h.bb, _mr0),
                                  'rel': _pl2.get('rel'), 'eq': _pl2.get('eq'),
                                  'outs': _pl2.get('outs'), 'blocker': _pl2.get('blocker')})
            _st_uncalled = r2.settle_uncalled()
            if _st_uncalled:
                h.uncalled_returns = getattr(h, 'uncalled_returns', [])
                h.uncalled_returns.append(dict(_st_uncalled, street=street))

            # POST-F: no-raise closure / caller composition을 명시적으로 보존한다.
            # 다음 스트리트 전략은 여전히 원본 공개 액션에서 재판단하며,
            # 이 요약은 상황 클래스가 소실되지 않았는지 검증하는 provenance다.
            h.street_outcomes = getattr(h, 'street_outcomes', {})
            h.street_outcomes[street] = _postflop_street_outcome(r2.action_meta)

            _any_bet = any(m.get('raised') for m in r2.action_meta)
            if not _any_bet:
                for k, v in list(h.plans.items()):
                    if v.get('plan') == 'trap':
                        h.plans[k] = PL.mark_no_bite(v)
            # 포스트플랍 관찰 기록.
            # 씨벳/배럴 '기회'는 직전 스트리트의 공격자가 이번 스트리트에서
            # 처음 액션하는 시점이고, 그때까지 아무도 베팅하지 않았어야 한다.
            # (예전엔 로그의 첫 항목인지로 판정했는데, 공격자는 보통 포지션이 있어
            #  마지막에 액션하므로 기회가 거의 잡히지 않았다 — 60핸드에 0.3회.)
            # 관찰자는 '그 핸드에 참여한 사람'이 아니라 '테이블에 앉아 있는 사람' 전원이다.
            # 폴드했어도 상대 플레이는 다 보고 있다. 생존자만 관찰자로 세면
            # 표본이 몇 배로 줄어 리딩이 성립하지 않는다.
            _ord = [_pid(x) for x in h.seats]
            _acted_once = set()
            _bet_seen = False
            _prev_st = {'turn': 'flop', 'river': 'turn'}.get(street)
            _prev_rows = [z for z in (getattr(self, 'full_log', []) or [])
                          if _prev_st and z[0] == _prev_st]
            _prev_meta = [m for m in (getattr(self, 'full_action_meta', []) or [])
                          if _prev_st and m.get('street') == _prev_st]
            _prev_aggr_bet = (
                street_aggr is not None and (
                    any(m.get('seat') == street_aggr and m.get('raised')
                        for m in _prev_meta)
                    if _prev_meta else
                    any(z[1] == street_aggr and z[2] in ('bet', 'raise')
                        for z in _prev_rows)))
            _prev_checked_through = bool(_prev_rows) and not (
                any(m.get('raised') for m in _prev_meta)
                if _prev_meta else
                any(z[2] in ('bet', 'raise') for z in _prev_rows))

            _events = AE.postflop_events(
                r2.action_meta, street=street,
                pot_start=float(self._pot_at.get(street, 0) or 0))
            # 리드/프로브 분류용(L161 이후 익스플로잇 관측). 이번 스트리트 시작 시점에
            # 직전 스트리트 공격자가 살아서 대응할 수 있었는가.
            _aggr_live = (street_aggr is not None and street_aggr not in folded
                          and h.stacks.get(street_aggr, 1) > 0)
            _checked_now = set()
            # 멀티웨이(이번 스트리트 시작 시 팟에 남은 사람 3명 이상)에서는 사람이
            # 동크벳 외의 포스트플랍 액션을 상대 성향으로 기억하지 않는다(사용자
            # 판단 2026-10-03): 멀티웨이 c벳/배럴은 대부분 진짜 패이고 멀티웨이
            # 블러프는 드물어서, 헤즈업 성향 통계에 섞으면 오독한다. 멀티웨이는
            # 동크(리드)만 따로 센다. 쇼다운에서 본 패는 그대로 기록한다.
            _mw_obs = sum(1 for _x in h.seats if _x not in folded) >= 3
            _line_kind = getattr(self, '_line_kind', None)
            if _line_kind is None:
                _line_kind = self._line_kind = {}
            _line_marks = getattr(self, '_line_marks', None)
            if _line_marks is None:
                _line_marks = self._line_marks = {}
            for e in _events:
                x = e.get('seat')
                _ak = e.get('action_kind')
                # 리드/프로브 기회: 이번 스트리트 첫 벳이 아직 없고, 직전 공격자가
                # 아닌 사람의 첫 액션. 공격자가 아직 액션 전이면 리드, 공격자가
                # 체크했거나 대응할 공격자가 없으면 프로브.
                _lk = line_spot_kind(x, street_aggr, _aggr_live, _acted_once,
                                     _checked_now, _bet_seen)
                if _lk and _mw_obs:
                    if _lk == 'lead':
                        h.book.observe_line(_ord, _pid(x), 'lead', street,
                                            _ak in ('bet', 'raise'), multiway=True)
                elif _lk:
                    _did = _ak in ('bet', 'raise')
                    h.book.observe_line(_ord, _pid(x), _lk, street, _did)
                    if _did:
                        _line_kind[(street, x)] = _lk
                        _line_marks.setdefault(x, set()).add(_lk)
                # 그 벳이 레이즈를 맞았을 때의 반응.
                if (not _mw_obs and e.get('facing_kind') == 'raise'
                        and (street, x) in _line_kind):
                    h.book.observe_line_raise(
                        _ord, _pid(x), _line_kind[(street, x)], _ak == 'fold')
                if _ak == 'check':
                    _checked_now.add(x)
                opp_spot = (x == street_aggr and x not in _acted_once and not _bet_seen)
                is_cbet = (street == 'flop' and opp_spot)
                # barrel = 직전 스트리트에도 공격했던 사람이 다시 치는 것.
                is_barrel = (street in ('turn', 'river') and opp_spot and _prev_aggr_bet)
                # delayed cbet = 플랍이 체크스루된 뒤 프리플랍 공격자가 턴에 다시
                # 첫 베팅 기회를 얻는 것. barrel 표본과 섞지 않는다.
                is_delayed = (street == 'turn' and opp_spot and _prev_checked_through
                              and not _prev_aggr_bet)
                if not _mw_obs:
                    h.book.observe_postflop(
                        _ord, _pid(x), e.get('action_kind'), is_cbet, is_barrel,
                        facing_bet=(e.get('facing_kind') == 'bet'),
                        facing_raise=(e.get('facing_kind') == 'raise'),
                        street=street,
                        is_delayed_cbet_spot=is_delayed)
                    # 사이즈/상황 의미도 canonical event에서 같은 값을 쓴다.
                    if e.get('action_kind') in ('bet', 'raise'):
                        h.book.observe_size(
                            _ord, _pid(x), e.get('size_frac', 0.0), street)
                _acted_once.add(x)
                if e.get('action_kind') in ('bet', 'raise'):
                    _bet_seen = True

            self.full_log.extend(('%s' % street, x, a, amt) for (x, a, amt) in r2.log)
            self.full_action_meta = getattr(self, 'full_action_meta', [])
            self.full_action_meta.extend(
                dict(m, street=street) for m in r2.action_meta)
            for k, v in r2.contrib.items():
                contrib[k] = contrib.get(k, 0)+v
            for k in r2.stacks: h.stacks[k] = r2.stacks[k]
            folded |= set(r2.folded)
            # 이전 스트리트에서 올인한 사람도 쇼다운 자격이 있다
            allin_prev = [x for x in h.seats
                          if x not in folded and h.stacks.get(x, 0) <= 0]
            live = sorted(set(r2.live()) | set(allin_prev))
            prev = board
            if len(live) <= 1:
                # 폴드로 끝났다. **여기서 보드를 더 깔면 레빗헌트다.**
                # 예전에는 h.board(5장 전부)를 넘겨서, 턴에서 끝난 판에도
                # 리버 카드가 결과에 찍혔다.
                _r = self._finish(contrib, dead, folded, live, board, 'showdown')
                # 화면에는 그 시점 보드까지만(레빗헌트 금지).
                # 남은 카드는 리뷰용으로 별도 키에 담는다 —
                # '리버가 뭐였으면 이겼나'는 사후 분석에 필요하다.
                if len(h.board) > len(board):
                    _r['runout'] = list(h.board)
                self.result = _r
                return

        # 전원이 올인이든 리버까지 왔든, 여기까지 오면 보드가 다 깔린다.
        self.result = self._finish(contrib, dead, folded, live, h.board, 'showdown')
        return

    def _was_3bettor(self, seat):
        """이 좌석이 프리플랍에서 리레이즈(3벳 이상)를 쳤나.

        규칙 사건(full raise)으로 센다. 예전에는 원시 로그의 'raise'/'allin'
        문자열을 세어 올인 콜과 full raise 가 아닌 짧은 올인도 리레이즈로
        쳤다(ledger L049). 3벳 이상 = 이미 full raise 가 하나 이상 있는 상태에서
        이 좌석이 full raise 를 했다. full_log 와 같은 시점에 기록된다.
        """
        n = 0
        for m in (getattr(self, 'preflop_action_meta', []) or []):
            if not m.get('full_raise'):
                continue
            if n >= 1 and m.get('seat') == seat:
                return True
            n += 1
        return False

    def _reads_for(self, me, seats, ax):
        """여러 좌석에 대한 추정치 목록. 관찰이 없으면 중립값이 나온다."""
        h = self.h
        out = []
        for x in (seats or []):
            if x == me:
                continue
            out.append(RD.perceived_profile(
                h.book, self._pid(me), self._pid(x), ax,
                random.Random(self._dseed(me, 'preflop', 'behind', x))))
        return out or None

    def _tilt_update(self, contrib, folded, live):
        """핸드 결과를 틸트에 반영. try/except 로 감싸지 않는다 —
        예전에는 감싸져 있어서 h.dyn 이 없어도 조용히 실패했다."""
        h = self.h
        t = getattr(h, 'dyn', None)
        if t is None or not hasattr(t, 'on_pot'):
            return
        bb = max(1, h.bb)
        # 자발적 참가(VPIP)를 따로 센다. contrib 만 보면 블라인드를 낸 것도
        # '참가'가 되어, 폴드만 하는 좌석의 연속패가 무한히 늘어난다
        # (실제로 66연패까지 갔다). 폴드는 지는 것이 아니다.
        vpip = set()
        for row in (getattr(self, 'full_log', []) or []):
            if row[0] == 'preflop' and row[2] in ('call', 'raise', 'allin'):
                vpip.add(row[1])
        # 틸트 상태의 키는 좌석이 아니라 사람이다. 좌석 번호는 테이블마다
        # 겹쳐서, 그대로 쓰면 다른 테이블의 다른 사람과 상태를 공유하게 된다.
        #
        # decay_all 은 상태에 있는 **모든** pid 를 훑는다. 이 핸드가 아는
        # 프로필은 테이블 8명분뿐이라 나머지는 기본 temper 로 감쇠했다.
        # 대회 전체 맵(context.pid_prof)을 바닥에 깔고, 그게 없는 단일 테이블
        # 드라이버에서는 이 테이블 것만 남아 예전과 똑같이 돈다.
        # 문맥의 맵은 읽기 전용이라 복사해서 쓴다.
        _pp = dict(getattr(h, 'pid_prof', None) or {})
        for k in h.seats:
            prof = h.prof.get(str(k)) or {}
            pid = self._pid(k)
            _pp.setdefault(str(pid), prof)
            before = self._before.get(k, h.stacks.get(k, 0))
            d = (h.stacks.get(k, 0) - before) / bb
            st0 = before / bb
            if abs(d) >= 0.5:
                t.on_pot(pid, prof, d, st0)
            # 넣고 접은 팟은 별도로 센다. 같은 크기라도 자책이 붙는다.
            if k in folded and contrib.get(k, 0) > 0:
                t.on_fold_after_investing(pid, prof, contrib[k]/bb, st0)
            t.on_result(pid, prof, won=(d > 0), played=(k in vpip),
                        contested=(k in vpip), showdown=(k in live))
        # 감쇠는 이 핸드에 앉아 있던 사람만(dynamics.Tilt.decay_seated).
        t.decay_seated([self._pid(k) for k in h.seats], _pp)

    def _finish(self, contrib, dead, folded, live, board, how):
        h = self.h
        # 장부 저장은 소유자(드라이버)의 책임. 여기서 전역 파일에 쓰지 않는다.
        self._before = getattr(self, '_before', dict(h.stacks))
        pot_total = sum(contrib.values())+dead
        if not any(v > 0 for v in contrib.values()) and dead == 0:
            return {'how': 'void', 'winners': [], 'pot': 0, 'showdown': False,
                    'board': board, 'stacks': dict(h.stacks), 'hash': h.hash,
                    'note': '유효 참가자 부족으로 무효'}
        if len(live) <= 1:
            w = live[0] if live else max(contrib, key=contrib.get)
            h.stacks[w] += pot_total
            self._tilt_update(contrib, folded, live)
            return {'how': 'fold', 'winners': [w], 'pot': pot_total, 'showdown': False,
                    'board': board, 'stacks': dict(h.stacks), 'hash': h.hash,
                    'hero_hole': list(h.hole.get(h.hero, [])) if h.hero is not None else [],
                    'full_log': getattr(self, 'full_log', []),
                    'pos': {k: v for k, v in h.pos.items()}}
        c2 = dict(contrib)          # 기여분은 그대로 둔다 (안테는 award_pots 에서 처리)
        # 정산 전 0스택은 올인 쇼다운이므로 공개 의무가 있다.
        allin_show = {s for s in live if h.stacks.get(s, 0) <= 0}
        won, detail = award_pots(
            c2, h.hole, h.board, folded, h.stacks, dead,
            unit=getattr(h, 'sb', 0) or 1,
            odd_order=getattr(h, 'post_seats', None))
        if not detail:
            return {'how': 'void', 'winners': [], 'pot': 0, 'showdown': False,
                    'board': board, 'stacks': dict(h.stacks), 'hash': h.hash}
        # dead 는 award_pots 가 메인팟에 얹어 이미 분배했다.
        # 여기서 또 주면 안테가 두 번 지급되어 칩이 늘어난다.
        self._tilt_update(contrib, folded, live)
        all_w = sorted({w for d in detail for w in d['winners']})

        # UI에 공개할 패와 공개 순서를 결정한다.
        #
        # 일반 쇼다운:
        #   마지막 betting street의 공격자(콜 받은 사람)는 반드시 먼저 SHOW.
        #   뒤 플레이어는 현재 공개된 최고 패보다 지고, 어떤 팟의 승자도 아니면 MUCK.
        #
        # 마지막 street에 bet/raise가 없으면 버튼 왼쪽부터 공개한다.
        #
        # 올인 쇼다운:
        #   생존자 전원 SHOW. MUCK 없음.
        full_log = list(getattr(self, 'full_log', []) or [])
        live_set = set(live)

        def _left_of_button_order():
            # TDA dead button에서는 h.button이 빈 물리 좌석일 수 있다.
            # Hand가 이미 계산해 둔 실제 포스트플랍 액션 순서가
            # '버튼 왼쪽 첫 생존자부터'의 단일 출처다.
            ordered = [
                s for s in (getattr(h, 'post_seats', None) or [])
                if s in live_set
            ]
            if ordered:
                return ordered

            # legacy 단일테이블 폴백.
            ring = list(h.seats or [])
            if not ring:
                return list(live)
            btn = getattr(h, 'button', None)
            if btn in ring:
                i = ring.index(btn)
                ring = ring[i + 1:] + ring[:i + 1]
            return [s for s in ring if s in live_set]

        def _rotate_to(seats_, first_):
            seats_ = list(seats_)
            if first_ not in seats_:
                return seats_

            i = seats_.index(first_)
            return seats_[i:] + seats_[:i]

        base_order = _left_of_button_order()

        last_street = (
            full_log[-1][0]
            if full_log
            else None
        )

        _last_meta = [
            m for m in (getattr(self, 'full_action_meta', []) or [])
            if m.get('street') == last_street
        ]
        if _last_meta:
            last_aggr = next(
                (m.get('seat') for m in reversed(_last_meta)
                 if m.get('seat') in live_set and m.get('raised')),
                None)
        else:
            # 구형/프리플랍-only 폴백. postflop은 action_meta가 정본이다.
            last_aggr = next(
                (
                    x
                    for (stt, x, a_, _) in reversed(full_log)
                    if stt == last_street
                    and x in live_set
                    and a_ in ('bet', 'raise', 'allin')
                ),
                None
            )

        if last_aggr is not None:
            show_order = _rotate_to(
                base_order,
                last_aggr
            )
        else:
            show_order = base_order

        # 혹시 ring 정보가 빠졌어도 생존자를 누락하지 않는다.
        for s in live:
            if s not in show_order:
                show_order.append(s)

        if allin_show or not SHOWDOWN_MUCK_ENABLED:
            shown_seats = set(live)
            mucked = []

        else:
            ranks = {}

            for s in live:
                ranks[s] = max(
                    (
                        best5(list(cs))
                        for cs in itertools.combinations(
                            h.hole[s] + h.board,
                            5
                        )
                    )
                )

            shown_seats = set()
            mucked = []
            best_seen = None

            for s in show_order:
                rnk = ranks[s]

                # 첫 공개자는 무조건 SHOW.
                # 이후에는 팟 승자이거나 현재 공개 최고패 이상이면 SHOW.
                must_show = (
                    not shown_seats
                    or s in all_w
                    or best_seen is None
                    or rnk >= best_seen
                )

                if must_show:
                    shown_seats.add(s)

                    if best_seen is None or rnk > best_seen:
                        best_seen = rnk
                else:
                    mucked.append(s)

        # 쇼다운 관찰: **공개된** 패의 강도와 공격 여부.
        # 머크한 패는 아무도 보지 못한다. 예전에는 공개/머크 결정 전에 생존자
        # 전원을 기록해 관찰자 장부와 틸트 기록(→ adjust_range_by_history)이
        # 보지 못한 패로 학습했다(ledger L163/L194, 정보 누출).
        try:
            import preflop as _pf
            # postflop 공격성은 raw action 문자열이 아니라 규칙 사건으로 본다.
            # all-in raise는 공격이고 all-in call은 공격이 아니다.
            aggr_seats = AE.aggressive_seats(
                getattr(self, 'full_action_meta', []) or [])
            # preflop meta는 아직 별도 보존하지 않으므로 기존 공개 raise만 합친다.
            aggr_seats |= {
                x for (stt, x, a_, _) in (getattr(self, 'full_log', []) or [])
                if stt == 'preflop' and a_ == 'raise'
            }
            _all = [self._pid(x) for x in h.seats]
            for sd in show_order:
                if sd not in shown_seats:
                    continue
                RD_pct = _pf.legacy_preflop_order_percentile(h.hole[sd])
                h.book.observe_showdown(_all, self._pid(sd), RD_pct, sd in aggr_seats)
                # 리드/프로브를 한 핸드에서 공개된 패 — 그 라인의 구성 해석용.
                _mk = (getattr(self, '_line_marks', None) or {}).get(sd)
                if _mk:
                    h.book.observe_line_showdown(_all, self._pid(sd), sorted(_mk), RD_pct)
                # 깐 패는 틸트 객체에도 남긴다. runner.adjust_range_by_history 가
                # 이걸 읽어 '이 사람이 예상보다 넓게 깠다'를 판단한다. 키는 pid 다.
                if hasattr(h, 'dyn') and hasattr(h.dyn, 'note_showdown'):
                    h.dyn.note_showdown(self._pid(sd), list(h.hole[sd]))
        except Exception as _e:
            # 관찰 실패를 조용히 삼키면 장부가 안 쌓이고 리딩이 통째로 죽는다.
            h.book_errors = getattr(h, 'book_errors', [])
            h.book_errors.append('showdown: %r' % (_e,))
        best_five = {}
        for s in all_w:
            combos = itertools.combinations(h.hole[s] + h.board, 5)
            best_five[s] = list(max(combos, key=lambda cs: best5(list(cs))))

        return {'how': 'showdown', 'winners': all_w,
                'main_winners': detail[0]['winners'], 'pot': pot_total,
                'showdown': True, 'board': h.board, 'pots': detail,
                'hole': {s: h.hole[s] for s in live},
                'shown_hole': {s: h.hole[s] for s in shown_seats},
                'show_order': list(show_order),
                'mucked': list(mucked),
                'allin_show': bool(allin_show),
                'hero_hole': list(h.hole.get(h.hero, [])) if h.hero is not None else [],
                'best_five': best_five,
                'stacks': dict(h.stacks),
                'hash': h.hash, 'full_log': getattr(self, 'full_log', []),
                'pos': {k: v for k, v in h.pos.items()}}


# showdown() 은 제거했다. award_pots 가 같은 랭킹을 내부에서 계산하고
# 사이드팟까지 처리한다. 호출부가 없었다.


# ---- 봇 레인지 carry (docs/DECISION_DEPENDENCIES.md) -------------------------------

def _range_carry_enabled():
    """상대 레인지를 들고 간다(기본 켬, 사용자 결정 12-06). T2_RANGE_CARRY=0 이면 예전처럼 판단마다 새로 만든다."""
    return os.environ.get('T2_RANGE_CARRY', '1').strip() != '0'


def _range_event_sig(row):
    if isinstance(row, dict):
        ev = R._action_event_fields(row)
        return (ev['street'], ev['action'], round(float(ev['size_frac'] or 0.0), 4),
                ev.get('facing_kind'), bool(ev.get('allin')))
    return tuple(row)


def _drop_cards(rng, cards):
    """보드에 새로 나온 카드가 든 콤보를 뺀다(그 카드는 더 이상 상대 손에 있을 수 없다)."""
    if not rng or not cards:
        return rng
    return R.range_select(rng, [c for c in R.range_support(rng)
                                if c[0] not in cards and c[1] not in cards])


# 예상 밖 기준(Claude 결정, DECISIONS 12-06). 하나라도 맞으면 그 상대 레인지를 다시 돌아본다.
UNEXPECTED_BET_POT = 1.0            # 헤즈업: 팟 이상 벳(오버벳 포함)
UNEXPECTED_BET_POT_MULTIWAY = 0.75  # 3인 이상: 팟의 3/4 이상 벳(여럿 앞의 큰 벳은 더 강하다)
UNEXPECTED_KEEP_FRAC = 0.35         # 그 행동을 하는 콤보가 레인지 질량의 35% 미만


def _unexpected_event(row, mass, n_live):
    """새 상대 액션 하나가 '예상 밖'인지. 이유 문자열 또는 None.

    - 올인 벳/레이즈
    - 레이즈(체크레이즈·벳에 레이즈 포함)
    - 큰 벳: 헤즈업 팟 이상, 3인 이상 팟의 3/4 이상
    - 3인 이상에서 레이즈에 콜(두 번 막힌 콜은 강하다)
    - 그 행동을 하는 콤보가 들고 있던 레인지의 35% 미만(레인지로 보면 드문 행동)
    """
    ev = R._action_event_fields(row)
    a = ev['action']
    aggressive = a in ('bet', 'raise', 'allin')
    if aggressive and (a == 'allin' or ev.get('allin') or ev.get('allin_raise')):
        return 'allin'
    if a == 'raise' or (a == 'bet' and ev.get('facing_kind') in ('bet', 'raise')):
        return 'raise'
    if a == 'bet':
        thr = UNEXPECTED_BET_POT_MULTIWAY if n_live >= 3 else UNEXPECTED_BET_POT
        if float(ev['size_frac'] or 0.0) >= thr:
            return 'big_bet'
    if a == 'call' and n_live >= 3 and ev.get('facing_kind') == 'raise':
        return 'multiway_call_vs_raise'
    if mass and mass[0]:
        if float(mass[1]) / float(mass[0]) < UNEXPECTED_KEEP_FRAC:
            return 'unlikely'
    return None


def _carry_view(c, profile):
    """들고 있는 레인지를 관찰자 실력만큼 보이는 레인지로(R.perceived_range 와 같은 규칙)."""
    base = c['base']
    full = R.narrow_result(c['state'], base)
    if not profile or not profile.get('concepts'):
        return full
    rr = PS.sk(profile, 'range_reconstruction')
    if rr < 1.5:
        return R.range_copy(base)
    return R.reconstruct_range_with_accuracy(base, full, rr)
