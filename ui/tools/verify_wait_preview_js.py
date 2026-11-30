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
HEAD = '/* ---------------- 입장 대기: 관전 미리보기'
TAIL = '/* ---------------- 응답 반영 ---------------- */'
block = SRC[SRC.index(HEAD):SRC.index(TAIL)]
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
    renderBoard = rend('board'), renderHero = rend('hero');
function stopReplay() {} function closeRaise() {} function clearBubbles() {} function resetFolding() {}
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

var bad = [];
for (var i = 0; i < out.length; i++) { if (!out[i]) { bad.push(i); } }
JSON.stringify({ok: bad.length === 0, failed: bad, n: out.length});
"""

ctx = quickjs.Context()
ctx.eval(HARNESS + block)
res = ctx.eval(CHECKS)
print(res)
data = json.loads(res)
if not data['ok']:
    print('FAIL: 검사 %s 실패 (총 %d)' % (data['failed'], data['n']))
    sys.exit(1)
print('PASS renderWaitPreview: %d개 검사 통과' % data['n'])
