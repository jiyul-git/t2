#!/usr/bin/env python3
"""3인 팟 끝점 값을 매 단계 다시 풀어 갱신한다(사용자 결정 12-01, docs/DECISIONS.md).

규칙
  - 갈래: 스택마다 처음 고른 3인 끝점 10개로 고정(data/ft<S>/threeway_lines.json). 새로 들어온 갈래는 섞을 이전 값이 없어서.
  - 풀이: t2_3way(M2 메뉴), 균형 패널 A 72플랍, 플랍마다 턴·리버 고르게 8×8, 목표 0.3% pot(60bb 5단계와 같은 방법).
  - 범위: 그 단계 트리 덤프에서 갈래를 따라 자기 행동 확률을 곱한 값(60bb 5단계와 같은 식, 2인 끝점으로 확인 차이 1e-7).
  - 갱신: 새 표 = (1-a)·이전 표 + a·새 값, a = 0.5, 값 방향이 두 번 연속 뒤집히면 0.25(2인과 같은 규칙). 이전 표가 없으면 새 값 그대로.
    0.6% pot 를 넘는 플랍이 있으면 그 끝점은 이전 표를 그대로 둔다(2인 끝점의 '정적 유지'와 같은 취지).

  python3 tools/gto_fulltree/ft_3way.py lines_from_export <k> <ck.gtop> <dump>   # 처음 한 번(트리 체크포인트가 있는 곳): 10개 고르고 노드 번호 받기
  python3 tools/gto_fulltree/ft_3way.py prepare <k> [<dump>]                      # 단계 k: terms3/w*.json, bundles3.tsv, assign.tsv 에 묶음 추가
  python3 tools/gto_fulltree/ft_3way.py status <k>                                # 묶음 진행
next_tables 에서 mix(k, ...) 를 부른다(ft60.py). 보드 실행은 ft_board.py 가 묶음 이름(_w)을 보고 run_bundle3 으로 한다.
"""
import csv
import glob
import gzip
import hashlib
import json
import os
import sys

REPO = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..'))
STACK = os.environ.get('FT_STACK', '60')
D = os.path.join(REPO, 'data/ft' + STACK)
LINES = os.path.join(D, 'threeway_lines.json')
N3 = 10
POS = ['UTG', 'UTG+1', 'UTG+2', 'LJ', 'HJ', 'CO', 'BTN', 'SB', 'BB']
POST = ['SB', 'BB'] + POS[:7]
RANKS = '23456789TJQKA'
NRO = 8                 # 턴·리버 카드 수
TARGET = 0.3            # % pot
ITERS = 400
ALPHA, ALPHA_CYCLE = 0.5, 0.25
ACCEPT = 0.6            # % pot


def labels():
    out = []
    for i in range(13):
        for j in range(13):
            hi, lo = max(i, j), min(i, j)
            out.append(RANKS[i] * 2 if i == j else RANKS[hi] + RANKS[lo] + ('o' if j > i else 's'))
    return out


LAB = labels()
PRIOR = [(6 if len(c) == 2 else 4 if c[2] == 's' else 12) / 1326 for c in LAB]


def lines_path():
    """고정 갈래 파일: data/ft<S>/threeway_lines.json, 없으면 가장 최근 단계 폴더의 복사본(올리는 쪽이 단계 폴더만 올려도 고정이 유지되게)."""
    if os.path.exists(LINES):
        return LINES
    cs = sorted(glob.glob(os.path.join(D, 'step*/threeway_lines.json')), key=lambda p: int(p.split('/step')[-1].split('/')[0]))
    return cs[-1] if cs else None


def sha(p):
    return hashlib.sha256(open(p, 'rb').read()).hexdigest()


def panel_file():
    return os.path.join(D, 'panels/panel_bal_A72.json')


def read_dump(dump):
    nodes = {}
    for l in (gzip.open(dump, 'rt') if dump.endswith('.gz') else open(dump)):
        d = json.loads(l)
        nodes[tuple(d['line'])] = d
    return nodes


def threeway_terminals(nodes):
    """hu_terminals(ft60.py)와 같은 규칙으로 살아 있는 사람이 3명인 플랍 끝점과 도달 확률."""
    rows = []
    for line, d in nodes.items():
        ar = d['actor_reach']
        s = sum(ar)
        if s <= 0:
            continue
        for ai, a in enumerate(d['actions']):
            ch = line + (d['actor'] + ':' + a,)
            if ch in nodes:
                continue
            w = d['reach_prob'] * sum(x * y for x, y in zip(ar, d['sigma'][ai])) / s
            folded = {x.split(':')[0] for x in ch if x.endswith(':Fold')}
            live = [q for q in POS if q not in folded]
            if len(live) != 3 or w <= 0 or any('All-in' in x for x in ch):
                continue
            rows.append((w, '|'.join(ch)))
    rows.sort(reverse=True)
    return rows


def keep_fractions(nodes, line):
    """갈래를 따라 자기 행동 확률을 곱한 값(클래스별 남는 몫)."""
    acts = line.split('|')
    keep = {}
    for i, a in enumerate(acts):
        p, ac = a.split(':', 1)
        d = nodes[tuple(acts[:i])]
        assert d['actor'] == p, (line, i)
        sig = d['sigma'][d['actions'].index(ac)]
        keep[p] = [x * y for x, y in zip(keep.get(p, [1.0] * 169), sig)]
    return keep


def term3(e, keep, stack):
    live = [p for p in POST if p in e['positions']]
    to = max(e['invested'])         # 2인 끝점(term_json)과 같은 값: 스택 - 안테 포함 투자액
    return {'schema': 'spot_terminal_3way_v1', 'line': e['line'], 'path_spec': e['line'], 'postflop_order': live, 'pot_bb': e['pot_bb'],
            'effective_behind_bb': stack - to, 'class_labels': LAB, 'node': e['node'],
            'source': 'ft%s tree dump: product of own sigma along line' % STACK,
            'players': [{'position': p, 'seat': POS.index(p), 'class_keep_fraction': [float(x) for x in keep[p]],
                         'invested_bb': e['invested'][POS.index(p)]} for p in live]}


def lines_from_export(k, ck, dump):
    """처음 한 번: 덤프에서 3인 끝점 상위 10개를 고르고 트리 체크포인트에서 노드 번호·팟·투자액을 받아 고정 파일로 남긴다."""
    if lines_path():
        raise SystemExit('%s 이미 있음(갈래는 고정)' % lines_path())
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import ft60
    nodes = read_dump(dump)
    rows = threeway_terminals(nodes)[:N3]
    info = ft60.export(ck, [l for _, l in rows], os.path.join(ft60.WORK, 'step%d_export3.jsonl' % k))
    cfg = json.load(open(ft60.CFG))
    out = []
    for (w, line), e in zip(rows, info):
        assert e['line'] == line and e['kind'] == 'pot_share', (line, e.get('kind'))
        out.append({'line': line, 'node': e['node'], 'live': e['live'], 'pot_bb': e['pot_bb'], 'invested': e['invested'],
                    'positions': [s['position'] for s in e['seats']], 'reach_at_pick': w, 'picked_step': k})
    json.dump({'stack': cfg['stack'], 'note': 'fixed 3-way terminals (user decision 12-01)', 'lines': out}, open(LINES, 'w'), indent=1)
    print(json.dumps([(round(x['reach_at_pick'], 4), x['line']) for x in out], indent=0))


def prepare(k, dump=None):
    L = json.load(open(lines_path()))
    sd = os.path.join(D, 'step%d' % k)
    os.makedirs(sd, exist_ok=True)
    json.dump(L, open(os.path.join(sd, 'threeway_lines.json'), 'w'), indent=1)
    dump = dump or os.path.join(sd, 'solve/dump.jsonl.gz')
    nodes = read_dump(dump)
    reach = {l: w for w, l in threeway_terminals(nodes)}
    os.makedirs(os.path.join(sd, 'terms3'), exist_ok=True)
    pf = panel_file()
    rows = []
    for j, e in enumerate(L['lines']):
        t = term3(e, keep_fractions(nodes, e['line']), L['stack'])
        tf = os.path.join(sd, 'terms3', 'w%02d.json' % j)
        json.dump(t, open(tf, 'w'))
        rows.append({'bundle': 's%d_w%02d_A' % (k, j), 'step': k, 'term': 'w%02d' % j, 'panel': 'A', 'matrix': False,
                     'reach': reach.get(e['line'], 0.0), 'node': e['node'], 'term_file': os.path.relpath(tf, REPO), 'term_sha256': sha(tf),
                     'panel_file': os.path.relpath(pf, REPO), 'panel_sha256': sha(pf), 'line': e['line']})
    cols = ['bundle', 'step', 'term', 'panel', 'matrix', 'reach', 'node', 'term_file', 'term_sha256', 'panel_file', 'panel_sha256', 'line']
    with open(os.path.join(sd, 'bundles3.tsv'), 'w') as f:
        f.write('\t'.join(cols) + '\n')
        for r in rows:
            f.write('\t'.join(str(r[c]) for c in cols) + '\n')
    # 작업 배분: 3인 묶음은 한 묶음 = 보드 번호 하나, 기존 번호 뒤에 붙인다(이미 붙어 있으면 그대로)
    af = os.path.join(sd, 'assign.tsv')
    lines = open(af).read().splitlines()
    have = {l.split('\t')[0] for l in lines[1:]}
    n = max(int(l.split('\t')[1]) for l in lines[1:])
    for r in rows:
        if r['bundle'] not in have:
            n += 1
            lines.append('%s\t%d' % (r['bundle'], n))
    open(af, 'w').write('\n'.join(lines) + '\n')
    print(json.dumps({'step': k, 'bundles3': len(rows), 'reach_sum': round(sum(r['reach'] for r in rows), 4),
                      'boards': [l for l in lines[1:] if '_w' in l.split('\t')[0]]}))


# ---- 보드 풀이(ft_board.py 가 부른다) ----

def runouts(board, nt=NRO, nr=NRO):
    """턴·리버 카드 고르기(60bb 5단계 tools/gto_3way_probe/runouts.py balanced 와 같은 식)."""
    S_ = 'cdhs'
    used = {board[i:i + 2] for i in range(0, len(board), 2)}

    def pick(n, used, offset):
        out = []
        si = offset % 4
        ranks = [RANKS[int(round((i + offset * 0.5) * 13 / n)) % 13] for i in range(n)]
        for r in ranks:
            for t in range(4):
                c = r + S_[(si + t) % 4]
                if c not in used and c not in out:
                    out.append(c)
                    si = (si + t + 1) % 4
                    break
        return out
    T = pick(nt, used, 0)
    Rv = pick(nr, used | set(T), 1)
    return ','.join(T), ','.join(Rv)


# ---- 표 만들기·섞기(next_tables 가 부른다) ----

def _combos(c):
    r1, r2 = c[0], c[1]
    s = 'cdhs'
    if len(c) == 2:
        return [(r1 + a, r1 + b) for i, a in enumerate(s) for b in s[i + 1:]]
    if c[2] == 's':
        return [(r1 + a, r2 + a) for a in s]
    return [(r1 + a, r2 + b) for a in s for b in s if a != b]


CB = [_combos(c) for c in LAB]


def table_from_values(vals, t, pf):
    """보드별 클래스 값 → 패널 가중·카드 겹침(남는 콤보 수) 가중 평균(60bb 5단계 ft60_add3way.py 와 같은 식)."""
    pan = {x['board']: x['weight'] for x in json.load(open(pf))['panel']}
    seats = []
    for pos in t['postflop_order']:
        num = [0.0] * 169
        den = [0.0] * 169
        for b, v in vals.items():
            bc = {b[i:i + 2] for i in (0, 2, 4)}
            g = v['players'][pos]
            for h in range(169):
                av = sum(1 for x, y in CB[h] if x not in bc and y not in bc)
                num[h] += pan[b] * av * g[h]
                den[h] += pan[b] * av
        seats.append({'seat': POS.index(pos), 'position': pos, 'gross': [n / d for n, d in zip(num, den)]})
    return seats


def _wmean(seat, t):
    p = next(q for q in t['players'] if q['position'] == seat['position'])
    w = [k * c for k, c in zip(p['class_keep_fraction'], PRIOR)]
    return sum(a * b for a, b in zip(w, seat['gross'])) / sum(w)


def mix(k, out_dir, nd, cur, man):
    """k단계 3인 결과 → k+1단계 표(nd). cur = k단계 표(노드 → 표). man 의 해당 항목을 바꾼다. 반환: 보고."""
    sd = os.path.join(D, 'step%d' % k)
    bf = os.path.join(sd, 'bundles3.tsv')
    if not os.path.exists(bf):
        return None
    hp = os.path.join(D, 'history3.json')
    hk = os.path.join(sd, 'tables/history3.json')          # 단계 폴더 복사본(올리는 쪽이 단계 폴더만 올려도 이어지게)
    hist = json.load(open(hp)) if os.path.exists(hp) else json.load(open(hk)) if os.path.exists(hk) else {}
    rep = {}
    for r in csv.DictReader(open(bf), delimiter='\t'):
        b = r['bundle']
        done = json.load(open(os.path.join(out_dir, b, 'done.json')))
        assert done['term_sha256'] == r['term_sha256'], ('stale 3-way result', b)
        vals = json.load(gzip.open(os.path.join(out_dir, b, 'values.json.gz'), 'rt'))
        t = json.load(open(os.path.join(REPO, r['term_file'])))
        node = int(r['node'])
        bad = sorted(x for x, v in vals.items() if v['pct_pot'] > ACCEPT)
        old = cur.get(node)
        fn = 'node%d.json' % node
        if bad:
            rep[b] = {'node': node, 'kept_previous': True, 'boards_over_accept': bad}
            if old is not None:
                json.dump(old, open(os.path.join(nd, fn), 'w'))
                man['tables'] = [x for x in man['tables'] if x['file'] != fn]
                man['tables'].append({'file': fn, 'line': t['line'], 'carried_over': True, 'threeway': True})
            continue
        new = table_from_values(vals, t, os.path.join(REPO, r['panel_file']))
        h = hist.setdefault(str(node), [])
        h.append(_wmean(new[0], t))
        cyc = len(h) >= 3 and (h[-3] - h[-2]) * (h[-2] - h[-1]) < 0
        a = ALPHA_CYCLE if cyc else ALPHA
        if old is not None:
            og = {s['seat']: s['gross'] for s in old['seats']}
            for s in new:
                s['gross'] = [(1 - a) * x + a * y for x, y in zip(og[s['seat']], s['gross'])]
        else:
            a = 1.0
        tab = {'schema': 't2_hu_continuation_table_v1', 'node': node, 'live': old['live'] if old else None, 'pot_bb': t['pot_bb'],
               'value_convention': 'gross_share', 'line': t['line'], 'seats': new,
               'provenance': {'kind': 'ft%s step %d -> %d 3-way (t2_3way, panel A 72, turn/river %dx%d, target %s%% pot) mix alpha %s%s'
                              % (STACK, k, k + 1, NRO, NRO, TARGET, a, '' if old is not None else ', no previous table'),
                              'cycling': cyc, 'max_pct_pot': max(v['pct_pot'] for v in vals.values())}}
        if tab['live'] is None:
            tab['live'] = next(e['live'] for e in json.load(open(lines_path()))['lines'] if e['node'] == node)
        json.dump(tab, open(os.path.join(nd, fn), 'w'))
        man['tables'] = [x for x in man['tables'] if x['file'] != fn]
        man['tables'].append({'file': fn, 'line': t['line'], 'alpha': a, 'threeway': True})
        rep[b] = {'node': node, 'alpha': a, 'cycling': cyc, 'weighted_value_first_seat': round(h[-1], 4)}
    json.dump(hist, open(hp, 'w'), indent=1)
    json.dump(hist, open(os.path.join(nd, 'history3.json'), 'w'), indent=1)
    return rep


def status(k):
    sd = os.path.join(D, 'step%d' % k)
    rows = list(csv.DictReader(open(os.path.join(sd, 'bundles3.tsv')), delimiter='\t'))
    print(json.dumps({'bundles3': [r['bundle'] for r in rows]}))


if __name__ == '__main__':
    c = sys.argv[1]
    if c == 'lines_from_export':
        lines_from_export(int(sys.argv[2]), sys.argv[3], sys.argv[4])
    elif c == 'prepare':
        prepare(int(sys.argv[2]), sys.argv[3] if len(sys.argv) > 3 else None)
    elif c == 'status':
        status(int(sys.argv[2]))
    else:
        raise SystemExit(__doc__)
