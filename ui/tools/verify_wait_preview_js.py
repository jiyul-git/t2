#!/usr/bin/env python3
"""renderWaitPreview/waitBandText 를 quickjs 로 단위 검사한다(가짜 DOM).

app.js 의 '입장 대기: 관전 미리보기' 블록만 떼어 내, 그 함수들이 부르는 렌더 함수를
카운터로 바꿔 끼운다. 실제 DOM 대신 좁은 가짜 객체를 쓰므로, 검사하는 것은
  - 함수가 예외 없이 도는지
  - 띠 문구/진행률이 응답에 맞게 바뀌는지
  - 내용이 같으면 테이블을 다시 그리지 않는지
  - 대기 시트가 열려 있으면 걷는지
이다.
"""
import json
from pathlib import Path
import sys

import quickjs

ROOT = Path(__file__).resolve().parents[2]
SRC = (ROOT / 'ui/web/app.js').read_text(encoding='utf-8')
HEAD = '/* ---------------- 입장 대기: 실제 핸드 1배속 관전 ----------------'
TAIL = '/* ---------------- 응답 반영 ---------------- */'
block = SRC[SRC.index(HEAD):SRC.index(TAIL)]
APPLY = SRC[SRC.index('function applyEntry('):SRC.index('/* 예전에는 화면이 다음 차례를 추측해')]
assert 'function applyEntry' in APPLY
assert 'function renderWaitPreview' in block and 'function waitBandText' in block

HARNESS = r"""
var calls = [];
var bandCreated = 0;
var nodes = {
  '.wbtxt': {textContent: ''},
  '.wbprog': {hidden: true, querySelector: function () { return {style: {}}; }},
  '#waitLobby': {onclick: null}
};
var progressBar = null;
var band = {
  className: '',
  innerHTML: '',
  querySelector: function (sel) {
    if (sel === '.wbprog') { return progressBar; }
    return nodes[sel] || null;
  }
};
var row = {
  hidden: true,
  innerHTML: 'x',
  querySelector: function (sel) { return sel === '.waitband' && bandCreated ? band : null; },
  appendChild: function () { bandCreated++; }
};
var overlayState = {hidden: true};
var waitingNode = null;
function $(sel) {
  if (sel === '#mainrow') return row;
  if (sel === '#overlay') return overlayState;
  if (sel === '#waitingLobby') return waitingNode;
  if (sel === '#pot') return {textContent: ''};
  if (sel === '#potsub') return {innerHTML: ''};
  return {};
}
var rendered = {};
function rend(name) { return function () { rendered[name] = (rendered[name] || 0) + 1; }; }
var renderTop = rend('top'), renderSeats = rend('seats'), renderChips = rend('chips'),
    renderBoard = rend('board'), renderHero = rend('hero'), renderPot = rend('pot');
var mockNow = 5000;
function serverNow() { return mockNow; }
var setInterval = setIntervalStub, clearInterval = clearIntervalStub;
function stopReplay() {} function closeRaise() {} function clearBubbles() {} function resetFolding() {}
function clearAllSeatClocks() {} function stopSpectate() {}
function markFold() {} function bubbleAt() {} function esc(x) { return x; }
var BOARD_AT = {preflop: 0, flop: 3, turn: 4, river: 5};
var intervals = 0;
function setIntervalStub(fn) { intervals++; return intervals; }
function clearIntervalStub(id) {}

function hideOverlay() { calls.push('hideOverlay'); }
var S = {};
var progress = {style: {}};
var fakeBandEl = {className: '', innerHTML: '', _onclick: null,
  querySelector: function (sel) {
    if (sel === '.wbprog') { return progressBar; }
    return nodes[sel] || null;
  }};
var document = {createElement: function () { return fakeBandEl; }};
progressBar = {hidden: true, querySelector: function () { return progress; }};

function mk(extra) {
  var base = {table_id: 1, n_slots: 9, button_seat: 1, sb_seat: 2, bb_seat: 3,
              level: {n: 4, sb: 100, bb: 200, ante: 0}, hand_no: 0, stage: 'preflop',
              board: [], log: [], pot_total: 0, pot_center: 0, legal: {},
              spectating: {seat: null, pid: null, stack: null},
              seats: [{seat: 1, pid: 11, pos: 'BTN', stack: 30000},
                      {seat: 2, pid: 12, pos: 'SB', stack: 28000}]};
  for (var k in (extra || {})) { base[k] = extra[k]; }
  return base;
}
"""

CHECKS = r"""
var out = [];
var v = mk();
renderWaitPreview({message: '대회 진행 동기화 중 42% (따라잡을 시간 3분 21초) — 완료 후 자동으로 입장합니다.',
                   sync_progress: 42, sync_target_seconds: 321, sync_seconds: 135}, v);
out.push(bandCreated === 1 && S.waitBand === true);
out.push(nodes['.wbtxt'].textContent === '관전 중 · 동기화 42%');
out.push(progressBar.hidden === false && progress.style.width === '42%');
out.push(rendered.seats === 1 && rendered.top === 1 && rendered.board === 1 && rendered.hero === 1);
out.push(row.hidden === false);

// 같은 내용이면 테이블을 다시 그리지 않는다.
renderWaitPreview({message: '대회 진행 동기화 중 43% (따라잡을 시간 3분 20초) — 완료 후 자동으로 입장합니다.',
                   sync_progress: 43, sync_target_seconds: 321, sync_seconds: 136}, mk());
out.push(rendered.seats === 1);
out.push(nodes['.wbtxt'].textContent === '관전 중 · 동기화 43%');
out.push(progress.style.width === '43%');

// 좌석 구성이 바뀌면 다시 그린다.
v2 = mk({seats: [{seat: 1, pid: 11, pos: 'BTN', stack: 30000},
                 {seat: 2, pid: 12, pos: 'SB', stack: 27500},
                 {seat: 3, pid: 13, pos: 'BB', stack: 29000}]});
renderWaitPreview({message: 'x'}, v2);
out.push(rendered.seats === 2);

// 문구 갈래
out.push(waitBandText({message: '진행 중인 핸드를 마치고 좌석을 준비하고 있습니다. 준비되면 자동으로 입장합니다.',
                       sync_progress: 96, sync_target_seconds: 321}).label === '관전 중 · 좌석 준비 중');
out.push(waitBandText({message: '대회 휴식 중 — 남은 시간 8분 12초. 휴식 종료 후 다음 완료 핸드에 좌석을 배정하고 자동으로 입장합니다.'}).label
         === '관전 중 · 대회 휴식 · 남은 시간 8분 12초');
out.push(waitBandText({message: '예약한 대회의 시작을 기다리고 있습니다.'}).label === '관전 중 · 대회 시작을 기다리는 중');
out.push(waitBandText({message: '참가가 접수되었습니다. 다음 완료 핸드에 자동으로 입장합니다.', sync_progress: 0}).label
         === '관전 중 · 다음 완료 핸드에 입장');
out.push(waitBandText({message: '알 수 없는 문구입니다. 두 번째 문장.'}).label === '관전 중 · 알 수 없는 문구입니다');
var p = waitBandText({message: '대회 진행 동기화 중 42% (따라잡을 시간 3분) — 완료 후 자동으로 입장합니다.', sync_progress: 42});
out.push(p.pct === 42);
out.push(waitBandText({message: '예약한 대회의 시작을 기다리고 있습니다.'}).pct === null);

// 대기 시트가 열려 있으면 걷고, 사용자가 연 다른 시트는 두고 나간다.
calls.length = 0; overlayState.hidden = false; waitingNode = {};
renderWaitPreview({message: 'x'}, mk({seats: [{seat: 1, pid: 11, pos: 'BTN', stack: 30000},
  {seat: 2, pid: 12, pos: 'SB', stack: 28000}, {seat: 3, pid: 13, pos: 'BB', stack: 1}]}));
out.push(calls.indexOf('hideOverlay') >= 0);
calls.length = 0; overlayState.hidden = false; waitingNode = null;
renderWaitPreview({message: 'x'}, mk({seats: [{seat: 1, pid: 21, pos: 'BTN', stack: 30000},
  {seat: 2, pid: 22, pos: 'SB', stack: 28000}, {seat: 3, pid: 23, pos: 'BB', stack: 1}]}));
out.push(calls.indexOf('hideOverlay') < 0);
// 진행률이 없는 응답이면 진행 막대를 숨긴다.
renderWaitPreview({message: '예약한 대회의 시작을 기다리고 있습니다.'},
  mk({seats: [{seat: 1, pid: 31, pos: 'BTN', stack: 30000},
              {seat: 2, pid: 32, pos: 'SB', stack: 28000}, {seat: 3, pid: 33, pos: 'BB', stack: 1}]}));
out.push(progressBar.hidden === true);
out.push(nodes['.wbtxt'].textContent === '관전 중 · 대회 시작을 기다리는 중');

// 대기 미리보기는 내 화면 상태(결정 화면 기준값)를 덮지 않는다.
S.view = {type: 'decision', hand_no: 77};
S.view0 = S.view; S.handNo = 77; S.stage = 'flop';
renderWaitPreview({message: 'x'}, mk({table_id: 9}));
out.push(S.view && S.view.hand_no === 77 && S.handNo === 77 && S.stage === 'flop');

// 관전 타임라인: 같은 핸드를 다시 받아도 처음부터 되감지 않는다.
var spec = {table_id: 1, hand_no: 5, t0: 1000, stack_by_seat: {'1': 1000},
            seat_pid: {'1': 11}, frames: [{kind: 'deal', at: 0, ms: 7500, end: 7500, at_ms: 1000}]};
renderWaitPreview({message: 'x'}, mk(), spec);
out.push(SPECTATE.key === '1|5');
var oldT0 = SPECTATE.t0;
renderWaitPreview({message: 'x'}, mk(), spec);
out.push(SPECTATE.key === '1|5' && SPECTATE.t0 === oldT0);
// 다른 핸드가 오면 새로 시작한다.
renderWaitPreview({message: 'x'}, mk(), {table_id: 1, hand_no: 6, t0: 9000,
  stack_by_seat: {'1': 1000}, seat_pid: {'1': 11},
  frames: [{kind: 'deal', at: 0, ms: 7500, end: 7500, at_ms: 9000}]});
out.push(SPECTATE.key === '1|6' && SPECTATE.t0 === 9000);

// 재생 위치가 시간에 따라 앞으로 간다(프레임 순서대로 반영).
mockNow = 1000;
var spec2 = {table_id: 3, hand_no: 9, t0: 1000, stack_by_seat: {'1': 1000, '2': 1000},
  seat_pid: {'1': 11, '2': 12},
  frames: [
    {kind: 'deal', at: 0, ms: 100, end: 100, at_ms: 1000},
    {kind: 'action', at: 1000, ms: 350, end: 1350, seat: 1, street: 'preflop',
     action: 'call', amount: 200, act_at_ms: 2000, clock_started_ms: 1000},
    {kind: 'action', at: 2000, ms: 550, end: 2550, seat: 2, street: 'preflop',
     action: 'fold', amount: 0, act_at_ms: 3000, clock_started_ms: 2000}
  ]};
renderWaitPreview({message: 'x'}, mk({table_id: 3, seats: [
  {seat: 1, pid: 11, pos: 'BTN', stack: 1000}, {seat: 2, pid: 12, pos: 'SB', stack: 1000}]}), spec2);
out.push(SPECTATE.cursor === 1);                       // 딜만 지났다
var seat1 = SPECTATE.ss.seats.find(function (x) { return x.seat === 1; });
out.push(seat1.bet === 0);
mockNow = 2200; spectateSeek();
out.push(SPECTATE.cursor === 2 && seat1.bet === 200);  // 콜 반영
mockNow = 3200; spectateSeek();
var seat2 = SPECTATE.ss.seats.find(function (x) { return x.seat === 2; });
out.push(SPECTATE.cursor === 3 && seat2.in_hand === false);  // 폴드 반영

var bad = [];
for (var i = 0; i < out.length; i++) { if (!out[i]) { bad.push(i); } }
JSON.stringify({ok: bad.length === 0, failed: bad, n: out.length});
"""

ctx = quickjs.Context()
ctx.eval(HARNESS + APPLY + block)
res = ctx.eval(CHECKS)
print(res)
data = json.loads(res)
if not data['ok']:
    print('FAIL: 검사 %s 실패 (총 %d)' % (data['failed'], data['n']))
    sys.exit(1)
print('PASS renderWaitPreview: %d개 검사 통과' % data['n'])
