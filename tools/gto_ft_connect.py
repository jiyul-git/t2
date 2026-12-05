"""전체 트리(9인 프리플랍 한 트리) 결과 → T2 프리플랍 기준 데이터(gto_pf_data.json)의 한 스택 버킷.

  python3 tools/gto_ft_connect.py <dump.jsonl.gz>[,<dump2>,...] <스택 bb> <출처 id> [gto_pf_data.json]
  여러 덤프 = 단계 평균(수렴 전에는 마지막 4단계, 사용자 결정 10-19)

덤프(t2_tree_dump, reach ≥ 1e-6 행동 노드)의 sigma[행동][169 클래스] 를 그대로 옮긴다(가공 없음).
채우는 표(그 스택 버킷 하나만 바꾸고 다른 버킷은 그대로):
  first_in         : 앞 전원 폴드 뒤 첫 진입 — Fold / Limp / Raise(open) / All-in(jam)
  vs_open_full_o25 : 단독 오픈(사이 전원 폴드)을 받은 자리 — Fold / Call / 3-bet(r3) / All-in(jam), open_bb = 그 오픈 크기
                     (트리의 기본 오픈이 2.0bb 면 vs_open_full 에 넣는다 — 30·40bb 트리는 2.0 오픈, 60·100bb 는 2.5)
  vs_3bet_full     : 오픈 → 단독 3벳(나머지 폴드)을 받은 오프너 — Fold / Call / 4-bet(r4) / All-in(jam)
  vs_limp_full     : SB 림프 → BB — Check / Raise
그 자리에 도착하지 않는 패(actor_reach < 1e-9)는 vs_3bet_full 에서 null(기존 판단으로 넘김).
"""
import gzip, json, sys

POS = ['UTG', 'UTG+1', 'UTG+2', 'LJ', 'HJ', 'CO', 'BTN', 'SB', 'BB']


def r3(v):
    return [round(float(x), 4) for x in v]


def kind(a):
    a = a.split()[0]
    return {'Fold': 'fold', 'Check': 'check', 'Call': 'call', 'Limp': 'limp', 'Raise': 'raise',
            '3-bet': 'r3', '4-bet': 'r4', '5-bet': 'r5', 'All-in': 'jam'}.get(a, a)


def size(a):
    p = a.split()
    return float(p[1]) if len(p) > 1 else None


def main(dump, S, src, path):
    S = str(int(S))
    # 여러 단계 덤프(쉼표로 구분)면 단계별 빈도의 단순 평균(사용자 결정 10-19: 수렴 전·진동하면 마지막 4단계 평균).
    # 노드가 일부 단계에만 있으면(그 단계에서 reach < 1e-6) 있는 단계들만 평균한다.
    dumps = dump.split(',')
    acc = {}
    for f in dumps:
        for l in gzip.open(f, 'rt'):
            r = json.loads(l)
            k = tuple(r['line'])
            a = acc.get(k)
            if a is None:
                acc[k] = dict(r, n=1)
            elif a['actions'] == r['actions']:
                a['sigma'] = [[x + y for x, y in zip(u, v)] for u, v in zip(a['sigma'], r['sigma'])]
                a['actor_reach'] = [x + y for x, y in zip(a['actor_reach'], r['actor_reach'])]
                a['n'] += 1
    nodes = {}
    for k, a in acc.items():
        n = a.pop('n')
        a['sigma'] = [[x / n for x in u] for u in a['sigma']]
        a['actor_reach'] = [x / n for x in a['actor_reach']]
        nodes[k] = a
    d = json.load(open(path, encoding='utf-8'))
    assert d['classes'] == [c for c in d['classes']] and len(d['classes']) == 169
    root = nodes.get(())
    base = [size(a) for a in root['actions'] if kind(a) == 'raise'] if root else []
    OT = 'vs_open_full' if base and base[0] < 2.25 else 'vs_open_full_o25'   # 트리 기본 오픈 크기로 표 선택
    out = {t: {} for t in ('first_in', OT, 'vs_3bet_full', 'vs_limp_full')}

    def acts(r):
        g = {}
        for a, sg in zip(r['actions'], r['sigma']):
            k = kind(a)
            g.setdefault(k, [0.0] * 169)
            g[k] = [x + y for x, y in zip(g[k], sg)]
        return g

    folds = lambda ps: tuple('%s:Fold' % p for p in ps)
    for i, p in enumerate(POS[:-1]):                              # 첫 진입
        r = nodes.get(folds(POS[:i]))
        if r is None or r['actor'] != p:
            continue
        g = acts(r)
        out['first_in'][p] = {'open': r3(g.get('raise', [0] * 169)), 'limp': r3(g.get('limp', [0] * 169)),
                              'jam': r3(g.get('jam', [0] * 169))}
    for i, op in enumerate(POS[:-1]):                             # 단독 오픈을 받은 수비자
        r0 = nodes.get(folds(POS[:i]))
        if r0 is None:
            continue
        for a in r0['actions']:
            if kind(a) not in ('raise', 'limp'):
                continue
            for j in range(i + 1, len(POS)):
                de = POS[j]
                line = folds(POS[:i]) + ('%s:%s' % (op, a),) + folds(POS[i + 1:j])
                r = nodes.get(line)
                if r is None or r['actor'] != de:
                    continue
                g = acts(r)
                if kind(a) == 'limp':
                    if op == 'SB' and de == 'BB':
                        rs = [size(x) for x in r['actions'] if kind(x) == 'raise']
                        out['vs_limp_full']['SB>BB'] = {'check': r3(g.get('check', [0] * 169)), 'raise': r3(g.get('raise', [0] * 169)),
                                                        'raise_bb': rs[0] if rs else 3.5}
                    continue
                out[OT]['%s>%s' % (op, de)] = {k: r3(g.get(k, [0] * 169)) for k in ('fold', 'call', 'r3', 'jam')}
                out[OT]['%s>%s' % (op, de)]['open_bb'] = size(a)
                for b3 in r['actions']:                           # 그 3벳을 받은 오프너(뒤 전원 폴드)
                    if kind(b3) != 'r3':
                        continue
                    back = line + ('%s:%s' % (de, b3),) + folds(POS[j + 1:])
                    # 오프너 뒤 ~ 3벳터 앞은 이미 폴드, 3벳터 뒤 사람들 폴드 후 오프너 차례
                    rr = nodes.get(back)
                    if rr is None or rr['actor'] != op:
                        continue
                    gg = acts(rr)
                    mask = [x >= 1e-9 for x in rr['actor_reach']]
                    m = lambda v: [round(float(x), 4) if ok else None for x, ok in zip(v, mask)]
                    f4 = [size(x) for x in rr['actions'] if kind(x) == 'r4']
                    out['vs_3bet_full']['%s>%s' % (op, de)] = {k: m(gg.get(k, [0] * 169)) for k in ('fold', 'call', 'r4', 'jam')}
                    out['vs_3bet_full']['%s>%s' % (op, de)].update({'threebet_bb': size(b3), 'fourbet_bb': f4[0] if f4 else None})
    for t, v in out.items():
        d.setdefault(t, {})[S] = v
    if int(S) not in d['buckets']:
        d['buckets'] = sorted(d['buckets'] + [int(S)])
    d['source'] = [s for s in d['source'] if s.get('id') != src] + [{
        'id': src, 'status': 'full_tree', 'method': 'one 9-max preflop tree, postflop values from board solves (tools/gto_fulltree)'
        + ('; mean of %d steps (user decision 10-19)' % len(dump.split(',')) if ',' in dump else ''),
        'stack_bb': int(S), 'tables': {t: sorted(v) for t, v in out.items()}}]
    d.pop('nearest_bucket', None)   # 한쪽 버킷 규칙은 gto_pf._nearest(±0.25bb, 사용자 규칙 10-24)
    json.dump(d, open(path, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
    print(json.dumps({t: len(v) for t, v in out.items()}))


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4] if len(sys.argv) > 4 else 'gto_pf_data.json')
