#!/usr/bin/env python3
"""가짜 시계로 화면 재생기를 돌려 '클라이언트는 시간을 더하지 않는다'를 검사한다 (§7-1-2).

검사 대상은 app.js 안의 두 순수 함수다.
  playbackPlan(now, frame) — 이 프레임을 지금 그릴지, 몇 ms 뒤에 그릴지
  seatRingWindow(event)    — 이 이벤트가 자기 좌석의 링을 켜는 구간

시나리오: 1배속 정상 재생 / 탭 복귀(10초 점프) / 응답 1.2초 지연 / 타임라인이 전부 지난 경우.
각 경우에서
  (a) 그리는 순서가 프레임 순서와 같다,
  (b) 어떤 좌석의 링도 그 좌석의 이전 모션이 끝나기 전에 켜지지 않는다,
  (c) 늦은 프레임은 추가 지연 없이 즉시 그린다,
  (d) 전체 재생 시간 = (마지막 프레임 시각 - 시작 시각) — 더한 시간이 0.
"""
import json
import pathlib
import sys

import quickjs

ROOT = pathlib.Path(__file__).resolve().parents[2]
SRC = (ROOT / 'ui/web/app.js').read_text(encoding='utf-8')

start = SRC.index('function playbackPlan(')
end = SRC.index('const seatRings = new Map();')
BLOCK = SRC[start:end]
assert 'function seatRingWindow(' in BLOCK, BLOCK[:200]

HARNESS = """
var S = {};
var seatRings = new Map();
function setSeatRing(w) { seatRings.set(String(w.seat), w); }
function paintSeatRing() {}
function ensureSeatRingTicker() {}
"""

CHECKS = r"""
var T0 = 1000000;              // 서버 절대 ms 기준점

/* 서버(playback_timeline.HandClock)가 만드는 것과 같은 모양의 프레임 목록.
   계약: 다음 프레임 at >= 이전 프레임 end, 모션 사이 GAP 200ms. */
function makeFrames() {
  var fs = [];
  function add(kind, at, ms, extra) {
    var f = {kind: kind, at: at, ms: ms, end: at + ms};
    if (extra) { for (var k in extra) { f[k] = extra[k]; } }
    fs.push(f);
    return f;
  }
  add('deal', 0, 7500, {at_ms: T0});
  var cursor = 7700;                       // 딜 7500 + GAP 200
  var plan = [
    [4, 1500, 350, 'call'],
    [6, 6200, 350, 'fold'],
    [8, 900, 350, 'check']
  ];
  for (var i = 0; i < plan.length; i++) {
    var seat = plan[i][0], elapsed = plan[i][1], motion = plan[i][2], action = plan[i][3];
    add('clock', cursor, 0, {seat: seat, base_ms: 18000, bank_ms: 0,
      at_ms: T0 + cursor, base_deadline_ms: T0 + cursor + 18000,
      bank_deadline_ms: T0 + cursor + 18000});
    var actAt = cursor + elapsed;
    add('action', actAt, motion, {seat: seat, elapsed_ms: elapsed, street: 'preflop',
      action: action, clock_started_ms: T0 + cursor, act_at_ms: T0 + actAt,
      base_deadline_ms: T0 + cursor + 18000, bank_deadline_ms: T0 + cursor + 18000});
    cursor = actAt + motion + 200;
  }
  add('street', cursor, 900, {street: 'flop', board: ['Ah', '7d', '2c'], at_ms: T0 + cursor});
  cursor = cursor + 900 + 200;
  add('clock', cursor, 0, {seat: 2, base_ms: 18000, bank_ms: 60000,
    at_ms: T0 + cursor, base_deadline_ms: T0 + cursor + 18000,
    bank_deadline_ms: T0 + cursor + 78000});
  add('action', cursor + 21000, 350, {seat: 2, elapsed_ms: 21000, street: 'flop',
    action: 'raise', clock_started_ms: T0 + cursor, act_at_ms: T0 + cursor + 21000,
    base_deadline_ms: T0 + cursor + 18000, bank_deadline_ms: T0 + cursor + 78000});
  return fs;
}

/* 재생기 시뮬레이션: playbackPlan 만 써서 프레임을 순서대로 그린다. */
function run(startOffsetMs) {
  var fs = makeFrames();
  var now = T0 + startOffsetMs;
  var order = [], waits = [], rings = [];
  var prevEnd = -1;
  var lastAt = 0;
  for (var i = 0; i < fs.length; i++) {
    var plan = playbackPlan(now, fs[i]);
    now += plan.waitMs;
    waits.push(plan.waitMs);
    order.push(fs[i].kind + '@' + (plan.atMs - T0));
    lastAt = plan.atMs - T0;
    /* 봇 시계 프레임 = 그 좌석의 링이 켜지는 시각. 이전 모션이 끝난 뒤여야 한다. */
    if (fs[i].kind === 'clock') {
      if (fs[i].at < prevEnd) {
        throw new Error('ring before previous motion end: ' + JSON.stringify(fs[i]));
      }
      rings.push({seat: fs[i].seat, start: fs[i].at, prevEnd: prevEnd});
    }
    if (fs[i].kind === 'action') {
      var w = seatRingWindow({
        seat: fs[i].seat, clock_started_ms: fs[i].clock_started_ms,
        base_deadline_ms: fs[i].base_deadline_ms,
        bank_deadline_ms: fs[i].bank_deadline_ms, act_at_ms: fs[i].act_at_ms});
      if (w.startMs !== fs[i].clock_started_ms) { throw new Error('ring start != clock'); }
      if (w.untilMs !== fs[i].act_at_ms) { throw new Error('ring end != action time'); }
    }
    if (fs[i].kind !== 'deal') { prevEnd = fs[i].end; }
  }
  return {order: order, waits: waits, total: lastAt, frames: fs, rings: rings};
}

var out = [];
var a = run(0);
var lastAt = a.frames[a.frames.length - 1].at;

// (a) 순서 보존 + (d) 더한 시간 0
out.push(a.order.join(',') === a.frames.map(function (f) { return f.kind + '@' + f.at; }).join(','));
out.push(a.total === lastAt);
out.push(a.waits[0] === 0);

// 탭 복귀 10초: 지난 프레임은 즉시(추가 지연 없음), 남은 프레임만 기다린다.
var b = run(10000);
var waitedB = b.waits.reduce(function (x, y) { return x + y; }, 0);
out.push(waitedB === lastAt - 10000);
out.push(b.waits[0] === 0 && b.waits[1] === 0);

// 응답 1.2초 지연
var c = run(1200);
out.push(c.waits.reduce(function (x, y) { return x + y; }, 0) === lastAt - 1200);

// 타임라인이 전부 지나 있으면 하나도 기다리지 않는다.
var d = run(lastAt + 5000);
out.push(d.waits.every(function (x) { return x === 0; }));
out.push(d.order.length === d.frames.length);

// (b) 링은 이전 모션 종료 전에 켜지지 않는다(run 안에서 예외로 잡힌다).
out.push(a.rings.length === 4);
out.push(a.rings.every(function (r) { return r.start >= r.prevEnd; }));

JSON.stringify({ok: out.every(function (x) { return x; }), out: out, n: out.length, rings: a.rings});
"""

ctx = quickjs.Context()
ctx.eval(HARNESS + BLOCK)
res = ctx.eval(CHECKS)
data = json.loads(res)
if not data['ok']:
    print('FAIL: %s / rings=%s' % (data['out'], data.get('rings')))
    sys.exit(1)
print('PASS timeline player (가짜 시계): %d개 검사 — 순서 보존, 모션 종료 후 링, 늦은 프레임 즉시, '
      '재생 시간 = 마지막 프레임' % data['n'])
