#!/usr/bin/env python3
"""사람 테이블 핸드: '요청마다 처음부터 다시 돌리기'와 '한 번에 이어서 계산'이 같은 결과인가.

서버(live2.step)는 HERO 가 행동할 때마다 핸드를 시드로 다시 만들고 저장된 결정을 재생한 뒤
새 차례만 계산한다. 이 재생이 '한 번에 이어서 계산한 핸드'와 다르면, 같은 핸드가 요청을
어떻게 나눴느냐에 따라 봇 판단이 달라진다(논리 오류).

같은 시작 상태·같은 HERO 행동으로 두 경로를 돌려 비교한다.
  - 봇 결정(행동·금액) 순서
  - 프리플랍 근거(pf_seed)가 있는 좌석
  - 핸드 끝 봇 시간 뱅크

사용: python3 verify_replay_consistency.py [seeds=3,7] [hands=6]
환경: T2_REPLAY_REPORT=1 이면 핸드별 차이를 모두 출력한다.
"""
import copy
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def worker(seeds, hands_target):
    sys.path.insert(0, str(ROOT))
    os.environ['T2_LIVE_STATE'] = os.path.join(os.getcwd(), 'st.json')
    import live2 as L
    import session as SE
    runs = []
    _init = SE.HandRun.__init__

    def init(self, *a, **k):
        _init(self, *a, **k)
        runs.append(self)
    SE.HandRun.__init__ = init

    def banks_of(run):
        # 이 테이블 선수만 비교한다(다른 테이블 뱅크는 다른 테이블 진행이 바꾼다).
        t = run.timing or {}
        mine = {str(run.h.pid_of(x)) for x in run.h.seats}
        return {str(k): json.dumps(v, sort_keys=True, default=str) for k, v in (t.get('banks') or {}).items()
                if str(k) in mine}

    report = []
    for seed in seeds:
        for p in (L.ST, L.ST + '.bak'):
            if os.path.exists(p):
                os.remove(p)
        L.new_game(entries=90, seed=seed)
        r = L.step()
        n_hands, n = 0, 0
        start, hero_acts = None, []
        while n_hands < hands_target and n < 400:
            n += 1
            st = L.load()
            if not r.get('done') and st.get('actions') == [] and start is None:
                start = copy.deepcopy(st)
            if r.get('done'):
                if start is not None and hero_acts:
                    live = runs[-1]
                    live_rec = [list(d) for d in live.recorded]
                    live_pf = sorted(str(k) for k in (getattr(live.h, 'pf_seed', {}) or {}))
                    live_banks = banks_of(live)
                    # 같은 시작 상태에서 한 번에 이어서 계산한다(재생 없음).
                    f, tb, alive, h, hero_seat = L.build_hand(copy.deepcopy(start))
                    one = SE.HandRun(h, decisions=[], timing_ctx=f._timing_ctx())
                    raw = one.start()
                    for a, amt in hero_acts:
                        if isinstance(raw, dict) and raw.get('done'):
                            break
                        raw = one.send(a, amt)
                    one_rec = [list(d) for d in one.recorded]
                    one_pf = sorted(str(k) for k in (getattr(one.h, 'pf_seed', {}) or {}))
                    one_banks = banks_of(one)
                    first = next((i for i, (x, y) in enumerate(zip(live_rec, one_rec)) if x != y),
                                 None if len(live_rec) == len(one_rec) else min(len(live_rec), len(one_rec)))
                    report.append({
                        'seed': seed, 'hand': n_hands, 'requests': len(hero_acts) + 1,
                        'actions_same': live_rec == one_rec, 'first_diff': first,
                        'live_at': live_rec[first] if first is not None and first < len(live_rec) else None,
                        'one_at': one_rec[first] if first is not None and first < len(one_rec) else None,
                        'pf_seed_same': live_pf == one_pf, 'pf_live': live_pf, 'pf_one': one_pf,
                        'banks_same': live_banks == one_banks,
                        'bank_diff': {k: (live_banks.get(k), one_banks.get(k))
                                      for k in sorted(set(live_banks) | set(one_banks))
                                      if live_banks.get(k) != one_banks.get(k)},
                    })
                n_hands += 1
                start, hero_acts = None, []
                r = L.step()
                continue
            raw = r.get('raw') or {}
            if 'tocall' not in raw or raw.get('error'):
                break
            act = 'check' if raw['tocall'] <= 0 else ('call' if (n % 3) else 'fold')
            hero_acts.append((act, 0))
            r = L.step(act, 0)
    print('RESULT' + json.dumps(report, default=str))


def main():
    seeds = [int(x) for x in (sys.argv[1] if len(sys.argv) > 1 else '3,7').split(',')]
    hands = int(sys.argv[2]) if len(sys.argv) > 2 else 6
    with tempfile.TemporaryDirectory(prefix='t2_replay_') as tmp:
        env = dict(os.environ, T2_TELEMETRY='0', PYTHONPATH=str(ROOT))
        p = subprocess.run([sys.executable, __file__, '--worker', ','.join(map(str, seeds)), str(hands)],
                           cwd=tmp, env=env, capture_output=True, text=True)
        line = next((l for l in p.stdout.splitlines() if l.startswith('RESULT')), None)
        if line is None:
            print(p.stdout[-3000:], p.stderr[-3000:])
            raise SystemExit('worker failed')
        rows = json.loads(line[6:])
    multi = [r for r in rows if r['requests'] > 1]
    bad = {k: [r for r in rows if not r[k]] for k in ('actions_same', 'pf_seed_same', 'banks_same')}
    if os.environ.get('T2_REPLAY_REPORT') == '1':
        for r in rows:
            print(json.dumps(r, ensure_ascii=False))
    print('hands %d (multi-request %d): actions differ %d, pf_seed differ %d, banks differ %d' % (
        len(rows), len(multi), len(bad['actions_same']), len(bad['pf_seed_same']),
        len(bad['banks_same'])))
    for k, rs in bad.items():
        for r in rs[:3]:
            print('  %s seed=%s hand=%s requests=%s first_diff=%s live=%s one=%s pf_live=%s pf_one=%s bank_diff=%s' % (
                k, r['seed'], r['hand'], r['requests'], r['first_diff'], r['live_at'], r['one_at'],
                r['pf_live'], r['pf_one'], r['bank_diff']))
    if any(bad.values()):
        raise SystemExit('FAIL replay consistency')
    print('PASS replay consistency')


if __name__ == '__main__':
    if len(sys.argv) > 1 and sys.argv[1] == '--worker':
        worker([int(x) for x in sys.argv[2].split(',')], int(sys.argv[3]))
    else:
        main()
