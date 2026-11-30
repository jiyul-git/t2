"""3인 팟 보정표: 정답(전체 플랍, 연구실) − 지금 표 방식(턴·리버 8×8, disjoint_8x8) 을 자리·클래스별로.
사용: python3 build_calib.py <폴더: <board>_full.json, <board>_disjoint_8x8.json> <출력 접두사>
출력: <접두사>.json (판별 차이·질감·합친 평균·방향 불확실 '경계' 표시), <접두사>.md (요약)
- 값: final.players[i].class_gross (bb, 클래스 169개). 차이 d = full − subset.
- 합친 평균: 판들의 단순 평균(판 수 n). 방향 확실 = 모든 판에서 부호가 같고 |평균| ≥ 판 간 표준편차.
  그 밖은 '경계'(boundary): 보정 방향을 믿을 수 없으니 보정하지 않는 쪽으로 쓴다.
- 질감 키: 무늬 수(mono/two/rainbow), 페어 여부, 연결(최대-최소 간격 ≤ 4), 높은 카드(T 이상 개수)."""
import json, sys, os, glob
import numpy as np

R = '23456789TJQKA'


def texture(b):
    cards = [b[i:i + 2] for i in range(0, 6, 2)]
    ranks = sorted((R.index(c[0]) for c in cards), reverse=True)
    suits = len({c[1] for c in cards})
    return {'suits': {1: 'mono', 2: 'two', 3: 'rainbow'}[suits], 'paired': len(set(ranks)) < 3,
            'connected': (max(ranks) - min(ranks) <= 4) and len(set(ranks)) == 3, 'high_cards': sum(r >= R.index('T') for r in ranks)}


def combos(lab):
    return 6 if len(lab) == 2 else (4 if lab.endswith('s') else 12)


def main(d, out):
    boards = sorted(os.path.basename(f)[:-len('_full.json')] for f in glob.glob(os.path.join(d, '*_full.json'))
                    if os.path.exists(f.replace('_full.json', '_disjoint_8x8.json')))
    per, labels, pos = {}, None, None
    for b in boards:
        F = json.load(open(os.path.join(d, b + '_full.json'))); S = json.load(open(os.path.join(d, b + '_disjoint_8x8.json')))
        assert F['labels'] == S['labels'] and F['positions'] == S['positions'] and abs(F['final']['pot'] - S['final']['pot']) < 1e-9
        labels, pos = F['labels'], F['positions']
        dd = {}
        for pf, ps in zip(F['final']['players'], S['final']['players']):
            dd[pos[pf['player']]] = (np.array(pf['class_gross']) - np.array(ps['class_gross'])).tolist()
        per[b] = {'texture': texture(b), 'pot': F['final']['pot'], 'diff_bb': dd,
                  'expl_pct_pot': {'full': F['final']['exploitability_pct_pot'], 'subset': S['final']['exploitability_pct_pot']},
                  'root_mix': {'full': F['root_mix'][0]['mix'], 'subset': S['root_mix'][0]['mix'], 'actions': F['root_mix'][0]['actions']}}
    w = np.array([combos(l) for l in labels], float); w /= w.sum()
    pooled = {}
    for p in pos:
        A = np.array([per[b]['diff_bb'][p] for b in boards])          # 판 × 클래스
        m, sd = A.mean(0), A.std(0, ddof=1) if len(boards) > 1 else np.zeros(A.shape[1])
        same = (np.sign(A) == np.sign(m)).all(0)
        sure = same & (np.abs(m) >= sd)
        pooled[p] = {'mean_bb': m.round(4).tolist(), 'sd_bb': sd.round(4).tolist(), 'boundary': (~sure).tolist(),
                     'weighted_mean_abs_bb': float((w * np.abs(m)).sum()), 'sure_share': float(sure.mean())}
    res = {'schema': 't2_3way_calib_v1', 'boards': boards, 'positions': pos, 'labels': labels, 'per_board': per, 'pooled': pooled,
           'rule': 'd = full - disjoint_8x8 (class_gross, bb). boundary = 판마다 부호가 다르거나 |평균| < 판 간 표준편차 → 보정하지 않음'}
    json.dump(res, open(out + '.json', 'w'), indent=1)
    L = ['# 3인 팟 보정표 (정답 − 지금 표 방식 8×8), 판 %d개: %s' % (len(boards), ', '.join(boards)), '',
         '| 판 | 질감 | 자리별 평균 차이(bb, 콤보 가중, 부호 있음) | 정답 SB 선베팅 | 8×8 SB 선베팅 |', '|---|---|---|---|---|']
    for b in boards:
        t = per[b]['texture']; tx = '%s%s%s 높은%d' % (t['suits'], ' 페어' if t['paired'] else '', ' 연결' if t['connected'] else '', t['high_cards'])
        s = ', '.join('%s %+.2f' % (p, float((w * np.array(per[b]['diff_bb'][p])).sum())) for p in pos)
        L.append('| %s | %s | %s | %.0f%% | %.0f%% |' % (b, tx, s, 100 * per[b]['root_mix']['full'][1], 100 * per[b]['root_mix']['subset'][1]))
    L += ['', '| 자리 | 합친 평균 |차이| (bb) | 방향 확실한 클래스 몫 |', '|---|---|---|']
    for p in pos:
        L.append('| %s | %.3f | %.0f%% |' % (p, pooled[p]['weighted_mean_abs_bb'], 100 * pooled[p]['sure_share']))
    open(out + '.md', 'w').write('\n'.join(L) + '\n')
    print('\n'.join(L))


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
