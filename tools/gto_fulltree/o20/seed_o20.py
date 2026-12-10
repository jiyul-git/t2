"""60bb 2.0 오픈 0단계 표(사용자 12-10): 60bb 2.5 오픈 9단계 표를 같은 모양 끝점으로 옮긴다.
팟이 같은 끝점(SB 오픈·림프 갈래)은 값 그대로 복사, 나머지는 첫 추측값(값 × 새팟/옛팟)으로만 — 0→1단계 next_tables 는
FT_REPLACE=1(섞지 않고 실제 계산값으로 교체)로 돌려 추측값이 1단계 표에 남지 않게 한다.
사용: seed_o20.py <map.json> <step9 tables dir> <out tables dir> <t2_ft_export> <cfg_o20.json> <work dir>"""
import hashlib, json, os, subprocess, sys
mp, src, out, exe, cfg, work = sys.argv[1:7]
m = [x for x in json.load(open(mp)) if x['line20']]
os.makedirs(out, exist_ok=True); os.makedirs(work, exist_ok=True)
jobs = os.path.join(work, 'o20.jobs'); res = os.path.join(work, 'o20_nodes.jsonl')
open(jobs, 'w').write('\n'.join(x['line20'] for x in m) + '\n')
env = dict(os.environ, PREFLOP_EQ_SEED='202', PREFLOP_MULTIWAY_SEED='202', PREFLOP_EQ_SAMPLES='1200'); env.pop('T2_CONT_FILE', None)
subprocess.run([exe, cfg, '-', jobs, res], check=True, env=env)
info = [json.loads(l) for l in open(res)]
man = {'schema': 't2_hu_continuation_manifest_v1', 'tables': [],
       'note': 'ft60o20 step 0: from ft60 (2.5 open) step 9 tables, same-shape terminals. equal pot -> exact copy; else first guess only (x new_pot/old_pot), replaced at 0->1 (FT_REPLACE=1). user 2026-12-10'}
n_exact = 0
for x, e in zip(m, info):
    t = json.load(open(os.path.join(src, x['file'])))
    assert e['kind'] == 'pot_share' and int(e['live']) == int(t['live']), (x, e)
    r = float(e['pot_bb']) / float(t['pot_bb']); exact = abs(r - 1) < 1e-9; n_exact += exact
    for s in t['seats']:
        s['gross'] = [v * r for v in s['gross']]
        if 'matrix' in s: s['matrix'] = [v * r for v in s['matrix']]
        if 'se' in s and isinstance(s['se'], list): s['se'] = [v * r for v in s['se']]
    t['node'] = e['node']; t['pot_bb'] = float(e['pot_bb']); t['line'] = x['line20']
    t['provenance'] = {'kind': 'ft60o20 step0 seed', 'exact_copy': exact, 'pot_ratio': r, 'from_file': x['file'], 'from_line': x['line25'],
                       'from_sha256': hashlib.sha256(open(os.path.join(src, x['file']), 'rb').read()).hexdigest()}
    name = 'node%d.json' % e['node']
    json.dump(t, open(os.path.join(out, name), 'w'))
    man['tables'].append({'file': name, 'line': x['line20'], 'exact_copy': exact})
json.dump(man, open(os.path.join(out, 'manifest.json'), 'w'), indent=1)
print(json.dumps({'tables': len(man['tables']), 'exact_copy': n_exact, 'dir': out}))
