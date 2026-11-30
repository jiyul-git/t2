"""GTO 프리플랍 기준(4~100bb; 4·6·8bb 는 2026-10-31) 연결 검사.

  python3 tools/verify_gto_pf.py

1) 데이터 조회: 버킷 값 그대로, 버킷 사이 보간, 범위 밖 None.
2) 좌석 변환: 8/6맥스 → 뒤 인원이 같은 9맥스 자리.
3) 첫 진입: 범위 안이면 GTO 행동, ICM 압력·노안테·범위 밖이면 None(RNG 미사용).
4) 올인 콜: 단독 올인/오픈 후 3벳 올인만, 콜러가 낀 팟과 행동 여부 불명은 None.
"""
import os, random, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
import gto_pf as G
import preflop as P

ok = 0
def check(name, cond):
    global ok
    assert cond, name
    ok += 1
    print('PASS', name)

d = G._load()
check('buckets 4..100', d['buckets'] == [4, 6, 8, 10, 15, 20, 25, 30, 40, 60, 100])
i = d['classes'].index('A2o')
check('SB 10bb A2o jam = record', abs(G.first_in('SB', 9, 10, ['Ah', '2c'])['jam']
                                       - d['first_in']['10']['SB']['jam'][i]) < 1e-9)
a = G.first_in('UTG', 9, 15, ['Kd', 'Qs'])['jam']
b = G.first_in('UTG', 9, 20, ['Kd', 'Qs'])['jam']
m = G.first_in('UTG', 9, 17.5, ['Kd', 'Qs'])['jam']
check('interpolation midpoint', abs(m - (a + b) / 2) < 1e-9)
check('out of range low -> None, deeper than 100bb -> 100bb values',
      G.first_in('UTG', 9, 3.5, ['Ah', 'Ah'.replace('h', 'd')]) is None
      and G.first_in('UTG', 9, 150.0, ['Kh', '9c']) == G.first_in('UTG', 9, 100.0, ['Kh', '9c'])
      and G.first_in('UTG', 9, 150.0, ['Kh', '9c']) is not None)
# --- 10bb 미만 푸시/폴드(pf4·pf6·pf8, 2026-10-31): 첫 진입·단독 올인 콜만, 3.75bb 미만은 기존 판단 ---
iq = d['classes'].index('Q7o')
check('pf4/pf6/pf8 first-in = record (SB Q7o jam)',
      all(abs(G.first_in('SB', 9, S, ['Qh', '7c'])['jam'] - d['first_in'][str(S)]['SB']['jam'][iq]) < 1e-9 for S in (4, 6, 8)))
j6 = G.first_in('HJ', 9, 6, ['Th', '8c'])['jam']; j8 = G.first_in('HJ', 9, 8, ['Th', '8c'])['jam']
check('7bb = midpoint of 6 and 8; 9bb between 8 and 10',
      abs(G.first_in('HJ', 9, 7, ['Th', '8c'])['jam'] - (j6 + j8) / 2) < 1e-9
      and G.first_in('HJ', 9, 9.0, ['Th', '8c']) is not None)
check('3.75bb edge covered, 3.7bb not', G.first_in('BTN', 9, 3.75, ['9h', '4c']) is not None
      and G.first_in('BTN', 9, 3.7, ['9h', '4c']) is None and not G.covered(3.7, 9, True))
check('vs_jam below 10bb = record (BB vs SB jam K5o, 6bb)',
      abs(G.call_vs_jam('SB', 'BB', 9, 6, ['Kh', '5c']) - d['vs_jam']['6']['SB>BB'][d['classes'].index('K5o')]) < 1e-9)
cls = d['classes']; cmb = [6 if len(c) == 2 else 4 if c[2] == 's' else 12 for c in cls]
rng_sb = {S: sum(c * x for c, x in zip(cmb, d['first_in'][str(S)]['SB']['jam'])) / 1326 for S in (4, 6, 8, 10)}
check('SB jam range widens as stacks shrink (4 > 6 > 8 > 10)', rng_sb[4] > rng_sb[6] > rng_sb[8] > rng_sb[10])
check('below 10bb: no open / 3-bet tables (vs_open, vs_3bjam, vs_open_full stay None)',
      G.aggr_vs_open('BTN', 'BB', 9, 8, ['Ah', 'Kc']) is None
      and G.call_vs_3bet_jam('BTN', 'BB', 9, 8, ['Ah', 'Kc']) is None
      and G.defend_vs_open('BTN', 'BB', 9, 8, ['Ah', 'Kc'], 2.0) is None)
i60 = d['classes'].index('AKo')
check('60bb BB vs BTN open AKo 3-bet = record',
      abs(G.aggr_vs_open('BTN', 'BB', 9, 60, ['Ah', 'Kc'])['r3'] - d['vs_open']['60']['BTN>BB']['r3'][i60]) < 1e-9)
a40 = G.first_in('CO', 9, 40, ['Kd', 'Ts'])['open']; a60 = G.first_in('CO', 9, 60, ['Kd', 'Ts'])['open']
check('50bb = midpoint of 40 and 60', abs(G.first_in('CO', 9, 50, ['Kd', 'Ts'])['open'] - (a40 + a60) / 2) < 1e-9)
_sb60 = G.first_in('SB', 9, 60, ['Kh', '7c'])
check('60bb SB first-in = full-tree record (ft60_step7, 2026-11-30; SB 림프도 보드 계산 값)',
      _sb60 is not None and abs(_sb60['limp'] - d['first_in']['60']['SB']['limp'][d['classes'].index('K7o')]) < 1e-9)
check('full tree 60bb used 45~75bb when the other bucket is empty (BB vs SB limp at 65bb)',
      G.defend_vs_limp(9, 65, ['5s', '4s']) is not None and G.defend_vs_limp(9, 76, ['5s', '4s']) is None)
# --- 100bb 부모(s100, 2026-10-24): 첫 진입·오픈 받은 자리의 공격만. 4벳 표는 작은 4벳이 있어 비운다 ---
a100 = G.first_in('CO', 9, 100, ['Kd', 'Ts'])['open']
check('100bb CO KTo open = record', abs(a100 - d['first_in']['100']['CO']['open'][d['classes'].index('KTo')]) < 1e-9)
check('80bb = midpoint of 60 and 100', abs(G.first_in('CO', 9, 80, ['Kd', 'Ts'])['open'] - (a60 + a100) / 2) < 1e-9)
check('100bb BB vs BTN open AKo 3-bet = record',
      abs(G.aggr_vs_open('BTN', 'BB', 9, 100, ['Ah', 'Kc'])['r3'] - d['vs_open']['100']['BTN>BB']['r3'][i60]) < 1e-9)
check('opener vs 3-bet jam table: 60bb from record, above 60bb None (100bb tree has a small 4-bet)',
      '100' not in d['vs_3bet'] and G.jam_vs_3bet('CO', 'BTN', 9, 60, ['Ah', 'Kc']) is not None
      and G.jam_vs_3bet('CO', 'BTN', 9, 61, ['Ah', 'Kc']) is None
      and G.jam_vs_3bet('CO', 'BTN', 9, 100, ['Ah', 'Kc']) is None)
check('100bb SB first-in left to existing path', G.first_in('SB', 9, 100, ['Kh', '7c']) is None)
check('50bb 3-bet-jam call: 60 bucket too thin -> None unless both sides exist',
      all(G.call_vs_3bet_jam(o, j, 9, 50, ['Ah', 'Qc']) is None
          for o, j in (('UTG', 'BB'),) if 'UTG>BB' not in d['vs_3bjam']['60']))
check('30bb SB first-in left to existing path (limp is flop-model dependent)',
      G.first_in('SB', 9, 30, ['Kh', '7c']) is None and G.first_in('SB', 9, 25, ['Kh', '7c']) is not None)
check('30bb BTN first-in has no jam', G.first_in('BTN', 9, 30, ['Kh', '7c'])['jam'] == 0.0)
v = G.aggr_vs_open('BTN', 'BB', 9, 30, ['Ah', 'Kc'])
check('BB vs BTN open 30bb: AKo aggression from record',
      abs(v['jam'] - d['vs_open']['30']['BTN>BB']['jam'][d['classes'].index('AKo')]) < 1e-9)
check('vs_open below 15bb not covered', G.aggr_vs_open('BTN', 'BB', 9, 12, ['Ah', 'Kc']) is None)
# 노안테 = 안테 표 근사(사용자 결정 2026-10-31): 같은 값이 나와야 한다.
_na = G.first_in('UTG', 9, 15, ['Ah', 'Ad'], ante=False)
check('no ante -> ante table (approx)', _na is not None and _na == G.first_in('UTG', 9, 15, ['Ah', 'Ad'], ante=True))
check('8-max UTG = 9-max UTG+1', G.pos9('UTG', 8) == 'UTG+1')
check('6-max UTG = 9-max LJ', G.pos9('UTG', 6) == 'LJ')
check('5-handed not covered', G.pos9('UTG', 5) is None)
# dead button 이름표(산 사람 +1/+2 좌석의 이름, fieldsim.hand_layout): 2026-10-31
check('8 live dead-BTN UTG+2 = 9-max UTG+2', G.pos9('UTG+2', 8) == 'UTG+2')
check('7 live dead-BTN UTG+1 = 9-max UTG+2', G.pos9('UTG+1', 7) == 'UTG+2')
check('6 live dead-BTN LJ = 9-max LJ', G.pos9('LJ', 6) == 'LJ')
check('6 live dead-BTN+SB UTG+1 = 9-max UTG+2', G.pos9('UTG+1', 6) == 'UTG+2')
check('names in orders(seats) unchanged', G.pos9('UTG', 7) == 'UTG+2' and G.pos9('CO', 7) == 'CO')
check('5 live dead-BTN still not covered', G.pos9('UTG', 5) is None and G.pos9('HJ', 5) is None)

prof = {}
class Spy(random.Random):
    n = 0
    def random(self):
        Spy.n += 1
        return super().random()
r = Spy(1)
check('first-in SB 10bb A2o jams', P.gto_pf_first_in_choice(prof, 'SB', 9.39, ['Ah', '2c'], r,
                                                             [8.89], 1.0, 9, True) == 'jam')
Spy.n = 0
check('ICM pressure -> None, no RNG',
      P.gto_pf_first_in_choice(prof, 'SB', 9.39, ['Ah', '2c'], r, [8.89], 1.3, 9, True) is None
      and Spy.n == 0)
# 2026-10-31: 머니점프 값이 있으면 막지 않고 기준 빈도에 진입 폭 배수를 합성한다(verify_money_compose).
P.take_gto_spot()
check('money pressure -> GTO composed with range_factor',
      P.gto_pf_first_in_choice(prof, 'SB', 9.39, ['Ah', '2c'], r, [8.89], 1.0, 9, True,
                               {'pressure': 0.2, 'range_factor': 0.9}) is not None
      and P.take_gto_spot()['args'].get('rf') == 0.9)
check('money drive only -> covered',
      P.gto_pf_first_in_choice(prof, 'SB', 9.39, ['Ah', '2c'], r, [8.89], 1.0, 9, True,
                               {'pressure': 0.0, 'range_factor': 1.29}) == 'jam')
check('150bb CO AA -> 100bb values (2026-10-26)',
      P.gto_pf_first_in_choice(prof, 'CO', 150, ['Ah', 'Ad'], r, [150], 1.0, 9, True) == 'open')
check('GTO open size: 2.0bb below 60bb, 2.5bb from 60bb, SB 3.0 (2026-10-26)',
      P.open_decision(prof, 'CO', 40, ['Ah', 'Ad'], r, [40])[1] == 2.0
      and P.open_decision(prof, 'CO', 75, ['Ah', 'Ad'], r, [75])[1] == 2.5
      and P.open_decision(prof, 'CO', 150, ['Ah', 'Ad'], r, [150])[1] == 2.5
      and P.open_decision(prof, 'CO', 150, ['Ah', 'Ad'], r, [40])[1] == 2.0)
check('75bb CO AA -> covered since 100bb bucket (2026-10-24)',
      P.gto_pf_first_in_choice(prof, 'CO', 75, ['Ah', 'Ad'], r, [75], 1.0, 9, True) == 'open')
# BB vs SB jam 10bb: K5o always calls in the record
check('BB calls SB jam K5o 10bb',
      P.gto_pf_call_choice(prof, 'SB', 'BB', ['Kh', '5c'], r, 8.89, 9.89, 8.89, 1,
                           other_live_actors=0, actor_acted=False) == 'call')
check('caller in pot -> None',
      P.gto_pf_call_choice(prof, 'SB', 'BB', ['Kh', '5c'], r, 8.89, 9.89, 8.89, 1,
                           other_live_actors=1, actor_acted=False) is None)
check('unknown context -> None',
      P.gto_pf_call_choice(prof, 'SB', 'BB', ['Kh', '5c'], r, 8.89, 9.89, 8.89, 1) is None)
# UTG opened, BB 3-bet jams 25bb: KJo folds in the record (opener facing 3-bet jam)
check('UTG folds KJo vs BB 3-bet jam 25bb',
      P.gto_pf_call_choice(prof, 'BB', 'UTG', ['Kh', 'Jc'], r, 22.9, 24.9, 22.9, 2,
                           other_live_actors=0, actor_acted=True) == 'fold')
check('raise level 2 without own action -> None',
      P.gto_pf_call_choice(prof, 'BB', 'UTG', ['Kh', 'Jc'], r, 22.9, 24.9, 22.9, 2,
                           other_live_actors=0, actor_acted=False) is None)
check('aggr: caller in pot -> None',
      P.gto_pf_aggr_choice(prof, 'BTN', 'BB', ['Ah', 'Kc'], r, 29.0, 2.0, 1.0, 1,
                           other_live_actors=1, actor_acted=False) is None)
check('aggr: unknown own action -> None',
      P.gto_pf_aggr_choice(prof, 'BTN', 'BB', ['Ah', 'Kc'], r, 29.0, 2.0, 1.0, 1,
                           other_live_actors=0) is None)
# 2026-10-24: HJ 오픈 vs BB 는 30·40bb 모두 플랫콜 보정이 들어왔다. 보정 안 된 자리(BB 아닌 수비자)로 바꾼다.
check('aggr: 72o CO vs HJ open passes (only BB defence is loop-corrected)',
      P.gto_pf_aggr_choice(prof, 'HJ', 'CO', ['7h', '2c'], r, 29.0, 2.0, 2.0, 1,
                           other_live_actors=0, actor_acted=False,
                           aggressor_total_bb=30.0) == 'pass')
# --- 플랫콜 루프로 보정된 BTN 오픈 vs BB (30~40bb): 콜·폴드까지 기준대로 ---
f = G.defend_vs_open('BTN', 'BB', 9, 35, ['Kh', '9h'], 2.0)
check('flat: 35bb BB K9s vs BTN 2.0 open calls', f is not None and f['call'] > 0.99)
check('flat: 72o folds', G.defend_vs_open('BTN', 'BB', 9, 35, ['7h', '2c'], 2.0)['fold'] > 0.99)
# 2026-10-24: 40bb UTG+2 기록이 들어와 30~40bb 플랫콜 수비는 UTG~SB 전부 양쪽 버킷이 있다.
# 2026-10-27: 30bb 2.5 오픈 기록이 들어와 35bb 의 3.0 오픈은 2.5 기록 창(2.25~3.125) 안이라 연결된다. 3.2 는 두 창 밖.
check('flat: 25bb / 45bb 2.0 / 3.2x open -> None; UTG+2 opener between buckets now covered',
      G.defend_vs_open('BTN', 'BB', 9, 25, ['Kh', '9h'], 2.0) is None
      and G.defend_vs_open('BTN', 'BB', 9, 45, ['Kh', '9h'], 2.0) is None
      and G.defend_vs_open('BTN', 'BB', 9, 35, ['Kh', '9h'], 3.2) is None
      and G.defend_vs_open('UTG+2', 'BB', 9, 35, ['Kh', '9h'], 2.0) is not None)
check('flat: CO open vs BB 35bb — K9s calls, 72o folds (loop-corrected 2026-10-20)',
      G.defend_vs_open('CO', 'BB', 9, 35, ['Kh', '9h'], 2.0)['call'] > 0.99
      and G.defend_vs_open('CO', 'BB', 9, 35, ['7h', '2c'], 2.0)['fold'] > 0.99)
check('flat hook: BB K9s vs BTN 2.0 open at 35bb -> call',
      P.gto_pf_aggr_choice(prof, 'BTN', 'BB', ['Kh', '9h'], r, 34.0, 2.0, 1.0, 1,
                           other_live_actors=0, actor_acted=False, aggressor_total_bb=35.0) == 'call')
check('flat hook: 72o -> fold',
      P.gto_pf_aggr_choice(prof, 'BTN', 'BB', ['7h', '2c'], r, 34.0, 2.0, 1.0, 1,
                           other_live_actors=0, actor_acted=False, aggressor_total_bb=35.0) == 'fold')
check('flat hook: 3.2x open (outside both record windows) -> back to aggression-only (pass)',
      P.gto_pf_aggr_choice(prof, 'BTN', 'BB', ['7h', '2c'], r, 34.0, 3.2, 2.2, 1,
                           other_live_actors=0, actor_acted=False, aggressor_total_bb=35.0) == 'pass')
check('flat: SB 3.0 open vs BB 35bb uses the SB record; a 2.0 SB open does not',
      G.defend_vs_open('SB', 'BB', 9, 35, ['Kh', '9h'], 3.0) is not None
      and G.defend_vs_open('SB', 'BB', 9, 35, ['Kh', '9h'], 2.0) is None)
check('flat: UTG+2 at 30 and 40bb (2.0 only), BTN open size 1.8~3.125 (2.0 and 2.5 records)',
      G.defend_vs_open('UTG+2', 'BB', 9, 30, ['Kh', '9h'], 2.0) is not None
      and G.defend_vs_open('UTG+2', 'BB', 9, 40, ['Kh', '9h'], 2.0) is not None
      and G.defend_vs_open('UTG+2', 'BB', 9, 35, ['Kh', '9h'], 2.6) is None
      and G.defend_vs_open('BTN', 'BB', 9, 35, ['Kh', '9h'], 2.6) is not None
      and G.defend_vs_open('BTN', 'BB', 9, 35, ['Kh', '9h'], 3.2) is None)
# --- 오픈 2.5bb 기록(vs_open_full_o25, 2026-10-25): 실제 오픈 크기로 2.0·2.5 사이 보간 ---
if (d.get('vs_open_full_o25') or {}).get('40', {}).get('BTN>BB'):
    i42 = d['classes'].index('42o')
    f20, f25 = d['vs_open_full']['40']['BTN>BB']['fold'][i42], d['vs_open_full_o25']['40']['BTN>BB']['fold'][i42]
    fz = lambda o: G.defend_vs_open('BTN', 'BB', 9, 40, ['4h', '2d'], o)['fold']
    check('o25: 40bb BB vs BTN 2.5 open = 2.5 record, 2.0 open = 2.0 record',
          abs(fz(2.5) - f25) < 2e-3 and abs(fz(2.0) - f20) < 2e-3)
    check('o25: 2.25 open = midpoint of the two records (continuous, no jump)',
          abs(fz(2.25) - (f20 + f25) / 2) < 2e-3 and min(fz(2.0), fz(2.5)) - 1e-9 <= fz(2.1) <= max(fz(2.0), fz(2.5)) + 1e-9)
    check('o25: 3.0 open uses the 2.5 record (window 2.25~3.125), 3.2 -> None',
          abs(fz(3.0) - f25) < 2e-3 and G.defend_vs_open('BTN', 'BB', 9, 40, ['4h', '2d'], 3.2) is None)
    if not (d['vs_open_full_o25'].get('30') or {}).get('BTN>BB'):
        check('o25: 35bb without a 30bb 2.5 record -> 2.0 record path as before',
              G.defend_vs_open('BTN', 'BB', 9, 35, ['4h', '2d'], 2.3) == G.defend_vs_open('BTN', 'BB', 9, 35, ['4h', '2d'], 2.0))
# --- 60bb 전체 트리(nearest_bucket, 2026-11-30): 45~75bb 는 60bb 버킷 하나를 그대로 쓴다 ---
# 경계를 선언하고 검사한다. 데이터가 없는 표(2.0bb 오픈 수비 vs_open_full, 일반 3벳 vs_3bet 의
# 60bb 버킷)는 지어내지 않고 기존 판단으로 남긴다 — 이 사실을 이 검사가 고정한다.
nb = (d.get('nearest_bucket') or {}).get('60') or {}
check('nearest_bucket 60: declared at the 60 bucket with a positive ratio',
      bool(nb) and float(nb.get('ratio') or 0) > 0)
for t in (nb.get('tables') or []):
    entry = (d.get(t) or {}).get('60') or {}
    key = next(iter(entry), None)
    check('nearest_bucket 60: %s has a 60 bucket entry' % t,
          key is not None and G._nearest(t, key, 60.0) == 60)
if (d.get('vs_limp_full') or {}).get('60', {}).get('SB>BB'):
    h = ['Kh', '9c']
    f60 = G.defend_vs_limp(9, 60, h)
    # 40→60 사이는 두 버킷이 모두 있어 보간된다. 60 위쪽은 100bb 기록이 없어
    # 60bb 버킷을 그대로 쓰고, ±25% 밖(76bb)은 기존 판단(None)이다.
    check('nearest_bucket 60: SB limp BB uses the 60 table at 60..75bb, None at 76bb',
          f60 is not None
          and all(G.defend_vs_limp(9, bb, h) == f60 for bb in (60.0, 65.0, 70.0, 75.0))
          and G.defend_vs_limp(9, 76.0, h) is None)
# 선언된 경계: 45~75bb 에서 2.0bb 오픈 수비와 일반 3벳 응답의 60bb 표는 없다.
check('coverage boundary: 60bb vs a 2.0bb open -> no 2.5bb record is reused (None/legacy)',
      G.defend_vs_open('BTN', 'BB', 9, 60, ['Kh', '9h'], 2.0) is None)
check('coverage boundary: 60bb vs a 2.5bb open -> covered',
      G.defend_vs_open('BTN', 'BB', 9, 60, ['Kh', '9h'], 2.5) is not None)
# --- packaging: the run folder (gateway / installer) must carry the module and its data ---
import subprocess, tempfile
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
for kind, exe in (('sh', 'sh'), ('py', sys.executable)):
    with tempfile.TemporaryDirectory(prefix='t2_gtopf_') as td:
        subprocess.run([exe, os.path.join(ROOT, 'ui/tools/setup_run_dir.' + kind), td], check=True,
                       stdout=subprocess.DEVNULL, env=dict(os.environ, T2_TELEMETRY='0'))
        check('run dir (%s) has gto_pf.py + data' % kind,
              os.path.isfile(os.path.join(td, 'gto_pf.py')) and os.path.isfile(os.path.join(td, 'gto_pf_data.json')))
        probe = ("import preflop as P, gto_pf as G; m = P._gto_pf_mod(); "
                 "assert m is not None and G.first_in('UTG', 9, 15, ['Ah','Ad']) is not None; print('ok')")
        r = subprocess.run([sys.executable, '-c', probe], cwd=td, capture_output=True, text=True)
        check('run dir (%s) loads the reference' % kind, r.returncode == 0 and 'ok' in r.stdout)
# --- a missing module / data must never break a hand ---
with tempfile.TemporaryDirectory(prefix='t2_gtopf_missing_') as td:
    subprocess.run(['sh', os.path.join(ROOT, 'ui/tools/setup_run_dir.sh'), td], check=True,
                   stdout=subprocess.DEVNULL, env=dict(os.environ, T2_TELEMETRY='0'))
    os.remove(os.path.join(td, 'gto_pf.py'))
    probe = ("import random, preflop as P; r = random.Random(1); "
             "assert P.gto_pf_first_in_choice({}, 'SB', 9.39, ['Ah','2c'], r, [8.89], 1.0, 9, True) is None; "
             "assert P.gto_pf_call_choice({}, 'SB', 'BB', ['Kh','5c'], r, 8.89, 9.89, 8.89, 1, other_live_actors=0, actor_acted=False) is None; "
             "assert P.gto_pf_aggr_choice({}, 'BTN', 'BB', ['Ah','Kc'], r, 29.0, 2.0, 1.0, 1, other_live_actors=0, actor_acted=False) is None; print('ok')")
    r = subprocess.run([sys.executable, '-c', probe], cwd=td, capture_output=True, text=True)
    check('missing gto_pf.py -> existing path, no exception', r.returncode == 0 and 'ok' in r.stdout)
print('%d gto_pf checks passed' % ok)
