#!/usr/bin/env python3
"""quickjs 로 app.js(와 다른 UI 스크립트)의 **구문**만 검사한다(실행하지 않는다).

node 가 없는 환경(폰 Termux)에서도 JS 문법 오류를 배포 전에 잡기 위한 검사다.
`new Function(src)` 은 본문을 컴파일만 하고 실행하지 않으므로 DOM 스텁이 필요 없다.
"""
import json
import pathlib
import sys

import quickjs

ROOT = pathlib.Path(__file__).resolve().parents[2]
FILES = [
    'ui/web/app.js',
    # 주의: 아래 파일들은 아직 ES 모듈이 아니므로 new Function 으로 검사할 수 있다.
    'ui/web/lobby.js',
    'ui/web/visuals.js',
]


def main():
    ctx = quickjs.Context()
    bad = 0
    for rel in FILES:
        path = ROOT / rel
        if not path.exists():
            continue
        src = path.read_text(encoding='utf-8')
        res = ctx.eval('(function(){ try { new Function(%s); return "ok"; } '
                       'catch (e) { return String(e); } })()' % json.dumps(src))
        if res != 'ok':
            print('FAIL %s: %s' % (rel, res))
            bad += 1
        else:
            print('ok   %s (%d lines)' % (rel, src.count('\n') + 1))
    if bad:
        sys.exit(1)
    print('PASS: JS 구문 검사')


if __name__ == '__main__':
    main()
