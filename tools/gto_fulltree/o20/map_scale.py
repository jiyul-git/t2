"""덤프 없이 줄 옮기기: SB 오픈·림프 갈래는 그대로, 나머지는 크기 숫자 × 0.8(2.0/2.5), 올인은 그대로. t2_ft_export 로 검증.
사용: map_scale.py <manifest_2.5.json> <out.json>"""
import json, re, sys
def fmt(x):
    s = ('%.1f' % x).rstrip('0').rstrip('.')
    return s
man = json.load(open(sys.argv[1])); out = []
for t in man['tables']:
    parts = t['line'].split('|')
    first = [p for p in parts if not p.endswith(':Fold')][0]
    if first.startswith('SB:'):
        l20 = t['line']
    else:
        new = []
        for p in parts:
            a, act = p.split(':', 1)
            m = re.match(r'^([A-Za-z0-9-]+) ([0-9.]+)$', act)
            if m and not act.startswith('All-in'):
                act = '%s %s' % (m.group(1), fmt(float(m.group(2)) * 0.8))
            new.append(a + ':' + act)
        l20 = '|'.join(new)
    out.append({'file': t['file'], 'line25': t['line'], 'line20': l20})
json.dump(out, open(sys.argv[2], 'w'), indent=1); print(len(out))
