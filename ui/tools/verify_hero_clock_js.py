#!/usr/bin/env python3
"""HERO 이중 타이머(기본 → 타임뱅크)를 quickjs 가짜 DOM 으로 검사한다.

사용자 지시: "기본 타이머가 끝나면 지연·리셋 깜빡임 없이 즉시 타임뱅크로 전환되고,
숫자와 링이 서로 어긋나지 않아야 한다(기본 중엔 기본 잔여 초, 타임뱅크에서는 뱅크 잔여 초,
링은 연속 전환)."

검사:
  1. 시작 전에는 시계가 보이지 않는다(서버가 정한 시작 시각).
  2. 기본 구간 숫자 = 기본 잔여 초.
  3. 기본이 끝나는 순간 라벨이 TIME BANK 로 바뀌고 숫자 = 뱅크 잔여 초.
  4. 호(ring)의 비율은 그 경계에서 **점프하지 않는다**(0%로 리셋되거나 100%로 다시 차지 않는다).
  5. 마감 시각에 자동 액션이 한 번만 나간다.
  6. 서버가 준 hero_clock 한 덩어리만으로 그린다(부분 필드가 늦게 와도 흔들리지 않는다).
"""
import json
import pathlib
import sys

import quickjs

ROOT = pathlib.Path(__file__).resolve().parents[2]
SRC = (ROOT / 'ui/web/app.js').read_text(encoding='utf-8')
start = SRC.index('function heroTimeoutAction(')
end = SRC.index('function noteTiming(')
BLOCK = SRC[start:end]
assert 'function heroClockState(' in BLOCK and 'function paintActionClock(' in BLOCK

HARNESS = r"""
var now = 0;
function serverNow() { return now; }
var sent = [];
function send(action) { sent.push(action); }
function closeRaise() {}
var classes = {};
var styleVars = {};
var clock = {
  hidden: false, textContent: '',
  classList: {
    add: function (c) { classes[c] = true; },
    remove: function (c) { delete classes[c]; },
    toggle: function (c, on) { if (on) { classes[c] = true; } else { delete classes[c]; } }
  },
  style: {setProperty: function (k, v) { styleVars[k] = v; }}
};
function $(sel) { return sel === '#turnclock' ? clock : null; }
var S = {token: 'h1', actionToken: 'h1', timingOn: true,
         view: {type: 'decision', legal: {fold: true}}};
"""

CHECKS = r"""
var out = [];
function pct() { return parseFloat(styleVars['--p']); }

// 서버가 결정 응답에 실어 보낸 시계 한 덩어리(기본 18초 + 뱅크 60초).
S.heroClock = {started_ms: 10000, base_deadline_ms: 28000, deadline_ms: 88000, token: 'h1'};
S.actionStartMs = 10000; S.actionBaseMs = 28000; S.actionDeadlineMs = 88000;

now = 9000; paintActionClock();
out.push(clock.hidden === true);                       // 아직 시작 전

now = 10000; clock.hidden = false; paintActionClock();
out.push(clock.textContent === '18초');
out.push(classes.bank !== true);
var p0 = pct();
out.push(p0 > 99);                                     // 가득 찬 호

now = 27000; paintActionClock();
out.push(clock.textContent === '1초');

now = 27990; paintActionClock();
var pBefore = pct();

now = 28000; paintActionClock();
out.push(clock.textContent === 'TIME BANK 60초');      // 즉시 전환(지연 없음)
out.push(classes.bank === true);
var pAfter = pct();
// 4: 경계에서 호가 리셋되지 않는다 — 10ms 차이의 변화만 있어야 한다.
out.push(Math.abs(pBefore - pAfter) < 0.1);
out.push(pAfter > 60 && pAfter < 85);

now = 50000; paintActionClock();
out.push(clock.textContent === 'TIME BANK 38초');
out.push(pct() < pAfter);

now = 88001; paintActionClock(); paintActionClock();
out.push(sent.length === 1 && sent[0] === 'fold');     // 자동 액션 한 번

// 옛 응답(부분 필드)만 있어도 같은 규칙(기본 잔여 → 뱅크 잔여)으로 그린다.
sent.length = 0;
S.heroClock = null; S.actionSubmitted = false; S.timeoutSubmitting = false;
S.actionStartMs = 100000; S.actionBaseMs = 118000; S.actionDeadlineMs = 178000;
now = 100000; paintActionClock();
out.push(clock.textContent === '18초' && classes.bank !== true);
now = 118000; paintActionClock();
out.push(clock.textContent === 'TIME BANK 60초' && classes.bank === true);

JSON.stringify({ok: out.every(function (x) { return x; }), out: out, n: out.length});
"""

ctx = quickjs.Context()
ctx.eval(HARNESS + BLOCK)
res = ctx.eval(CHECKS)
data = json.loads(res)
if not data['ok']:
    print('FAIL: %s' % data['out'])
    sys.exit(1)
print('PASS hero dual clock: %d개 검사 — 기본 잔여 → TIME BANK 즉시 전환, 호 연속, 자동 액션 1회'
      % data['n'])
