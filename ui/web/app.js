'use strict';
const WATCH_MODE = false;
const PLAY_KEY = '';

/* t2 포커 테이블 UI.
 *
 * 원칙: **마지막 JSON 응답이 유일한 진실이다.**
 * 프론트엔드는 규칙을 다시 계산하지 않는다. 버튼 노출은 legal 만 보고 정하고,
 * 레이즈 범위는 legal.raise.min_to / max_to 를 그대로 쓴다. 최소 레이즈를
 * 여기서 다시 구현하면 엔진과 어긋나는 순간 화면과 서버가 따로 논다.
 * 상태를 추정하지 않으므로, 409 를 받으면 GET /api/state 로 다시 맞춘다.
 */

const $ = (s) => document.querySelector(s);

function profileStorage(key, fallback) {
  try {
    const v = localStorage.getItem(key);
    return v === null ? fallback : v;
  } catch (e) { return fallback; }
}
function heroProfileNickname() {
  return String(profileStorage('t2profile_nickname', '플레이어') || '플레이어')
    .trim().slice(0, 16) || '플레이어';
}
/* 봇 이름: 'T-' + 8자리 숫자. pid 마다 늘 같은 이름이다(상대 메모도 pid 기준이라 같이 간다).
 * 2654435761 은 10^8 과 서로소라 pid 가 다르면 번호도 다르다(곱이 정확한 pid 300만 미만). */
function botName(pid) {
  if (pid === undefined || pid === null || pid === '') return '?';
  const n = Number(pid);
  if (!Number.isFinite(n)) return String(pid);
  const x = (n % 1e8) * 2654435761 % 1e8;
  return 'T-' + String((x + 31415926) % 1e8).padStart(8, '0');
}
function applyProfileDeck() {
  const allowed = ['jade', 'navy', 'burgundy', 'ivory'];
  const deck = profileStorage('t2profile_deck', 'jade');
  document.documentElement.dataset.deck =
    allowed.indexOf(deck) >= 0 ? deck : 'jade';
}
applyProfileDeck();

const SUIT = { s: '♠', h: '♥', d: '♦', c: '♣' };
const RED = { h: 1, d: 1 };
// 무늬를 글꼴 글리프에 맡기면 기기·폰트마다 모양·굵기·베이스라인이 달라진다.
// 카드 앞면은 SVG path 로 고정한다(2026-11-30 UI 수정).
const SUIT_PATH = {
  s: 'M12 2C9.2 6.6 3 8.9 3 13.7A4.6 4.6 0 0 0 10.6 17.8c-.2 1.7-.9 2.9-2.3 3.7h7.4c-1.4-.8-2.1-2-2.3-3.7A4.6 4.6 0 0 0 21 13.7C21 8.9 14.8 6.6 12 2z',
  h: 'M12 21.5C6.2 16.6 2 13 2 8.9A5.4 5.4 0 0 1 12 5.3a5.4 5.4 0 0 1 10 3.6c0 4.1-4.2 7.7-10 12.6z',
  d: 'M12 1.8l9.2 10.1L12 22.2 2.8 11.9z',
  c: 'M12 2a4.1 4.1 0 0 1 2.6 7.2A4.1 4.1 0 1 1 13 16.2h-2a4.1 4.1 0 1 1-1.6-7A4.1 4.1 0 0 1 12 2zM11 16.2h2l1.1 5.3h-4.2z'
};
const ACT = { fold: '폴드', check: '체크', call: '콜', bet: '벳',
              raise: '레이즈', allin: '올인' };
const STREET = { preflop: '프리플랍', flop: '플랍', turn: '턴', river: '리버' };

const S = {
  last: null, view: null, token: null, busy: false,
  handNo: null, stage: null, logLen: 0, boardLen: 0,
  timers: [], busyTimer: null, toastTimer: null,
  prevBets: null,          // 직전에 그린 좌석별 이번 스트리트 투입액
  replayDone: null,        // 재생 중이면 마지막 프레임을 그리는 함수
  view0: null,             // 마지막 decision 뷰. 관전 재생의 출발점
  historyHand: null,       // 화면에서 진행 중인 핸드: 서버 계산 완료와 별개
  historyHandComplete: false,
  folding: {},             // 방금 폴드해서 카드가 사라지는 중인 좌석
  autoTimer: null,         // 결과 화면 자동 진행
  spectating: false,       // 히어로가 접어서 남은 진행을 구경하는 중인가
  dealt: null,             // 딜링 모션 중이면 카드를 받은 좌석 집합. null = 전부
  foldTimers: [],          // 폴드 모션 정리 타이머. 재생 타이머와 수명이 다르다
  heroSig: null,           // 히어로 카드가 지금 무엇을 그리고 있는지
  queuedNew: null,         // 요청 처리 중에 눌러둔 새 게임
  queuedAction: null,      // 재생 중에 눌러둔 히어로 액션
  reveal: null,            // 쇼다운 공개 중이면 {좌석: 카드들}
  winners: null,           // 실제 팟 수령 좌석 집합
  awards: null,            // {seat:[{label,split,pot}]} 메인/사이드/스플릿
  bestFive: null,            // 승자의 실제 5장 조합
  won: false,              // 히어로가 대회를 우승했나
  entries: null,           // 총 엔트리 (우승 화면 표시용)
  overlayPinned: false,     // 기록/설정은 사용자가 닫기 전까지 유지
  pendingMoveNote: null,   // 엔진이 알려준 HERO 테이블 이동
  memos: {},                 // pid → 사용자 메모. 서버가 원본, localStorage는 캐시
  tournament: null,          // 공개 대회 정보 / 전체 스택 순위
  rankOpen: false,           // 전체 순위 drawer
  actionTimer: null,         // 히어로 15초 액션 카운트다운
  actionDeadlineMs: null,    // 서버가 확정한 절대 deadline
  actionToken: null,         // deadline이 속한 engine token
  actionArmPending: false,   // 중복 arm 요청 방지
  timeoutSubmitting: false,  // 시간초과 자동 액션 중복 방지
  actionSubmitted: false,     // 액션 클릭 후 응답 전 deadline 재-arm 방지
  waitBand: false,           // 액션바가 입장 대기 상태 띠(.waitband)를 들고 있다
  waitPreviewSig: null,      // 마지막으로 그린 관전 미리보기 내용(같으면 다시 그리지 않는다)
  levelRemainingSeconds: null, // 현재 레벨 종료까지 실제 초
  sessionRemainingSeconds: null, // 55분 플레이 세션 종료까지 실제 초
};

// 표시 속도. **계산과 무관하다.** 엔진과 워커에는 sleep 을 넣지 않는다 —
// 다른 테이블은 계속 최고 속도로 돈다.
//
// 주의: 핸드 '진행 중'의 텀은 다음 핸드 대기를 줄이지 못한다. 서버 워커는
// 핸드가 끝나야 시작하므로, 겹칠 수 있는 건 관전 재생과 결과 화면뿐이다.
// 표시 템포는 UI 고정값이다. 설정 메뉴에서 바꾸지 않는다.
// 엔진/다른 테이블 worker 계산 속도에는 관여하지 않는다.
const STEP_MS = 1500;
const stepMs = () => STEP_MS;
// 폴드는 정보량이 적어 일반 액션의 절반 간격으로 재생한다.
const FOLD_DIV = 2;
const paceMs = (e) => (e && e.action === 'fold'
  ? Math.round(stepMs() / FOLD_DIV) : stepMs());

/* 관전(히어로 폴드) 뒤에도 서버 예정표(act_at_ms)를 그대로 따른다.
 * 화면 속도를 따로 압축하지 않는다 — 봇 생각 시간·좌석 시계와 어긋나지 않게 한다. */

/* ---------------- 좌석 액션 시계 (링) ----------------
 * 시계는 하나다: 서버의 playback_timeline.HandClock 이 만든 절대 시각.
 *   clock_started_ms = 그 좌석의 고민이 시작한 시각(링이 켜지는 시각)
 *   act_at_ms        = 행동이 화면에 나타나는 시각(링이 꺼지는 시각)
 * 서버는 다음 좌석의 clock_started 를 '이전 액션 시각 + 그 액션의 모션 + GAP' 뒤로
 * 정한다. 그래서 링은 이전 모션(칩 이동·폴드·말풍선)이 끝난 뒤에만 켜진다.
 *
 * 화면은 시간을 더하지 않는다 — 지난 프레임은 즉시, 앞 프레임은 제 시각에.
 * 링을 켜고 끄는 주체도 이 장부(seatRings) 하나뿐이다. 예전에 다섯 곳
 * (스트림 알림·대기열 머리·다음 차례 예측·재접속 재그리기·행동 직후)이 각자
 * 링을 켜고 끄면서 서로 지웠던 경로는 모두 이 장부로 합쳤다.
 */
const serverNow = () => Date.now() + (S.clockOffset || 0);
// 시계 선이 이름표 테두리를 덮는 폭(px). 0 이면 맞닿고, 0.5 는 안티앨리어싱 틈을 막는다.
const CLOCK_OVERLAP_PX = 0.5;

/* 재생 계획: 이 프레임을 지금 그릴지, 몇 ms 뒤에 그릴지. 순수 함수다.
 * "클라이언트는 시간을 더하지 않는다"는 계약이 이 두 줄이다 — 늦은 프레임도
 * 기다리지 않고 즉시 그리고, 이른 프레임만 제 시각까지 기다린다.
 * (검사기: ui/tools/verify_timeline_player_js.py 가 가짜 시계로 이 함수를 돌린다.) */
function playbackPlan(nowMs, frame) {
  const atMs = Number((frame && (frame.act_at_ms || frame.at_ms)) || 0);
  const waitMs = atMs > nowMs ? atMs - nowMs : 0;
  return { atMs: atMs, waitMs: waitMs, late: waitMs === 0 };
}

/* 이 이벤트가 자기 좌석의 링을 켜는 구간. 이 산출이 유일한 출처다. */
function seatRingWindow(e) {
  if (!e || e.seat === undefined || e.seat === null) return null;
  const startMs = Number(e.clock_started_ms || 0);
  if (!startMs) return null;
  const baseMs = Number(e.base_deadline_ms || 0) || startMs;
  const bankMs = Math.max(baseMs, Number(e.bank_deadline_ms || 0) || baseMs);
  const untilMs = Number(e.act_at_ms || e.at_ms || 0) || bankMs;
  return { seat: e.seat, startMs: startMs, baseMs: baseMs, bankMs: bankMs, untilMs: untilMs };
}

const seatRings = new Map();      // seat -> {startMs, baseMs, bankMs, untilMs}
let seatRingTicker = null;

function setSeatRing(w) {
  if (!w) return;
  // 이미 끝난 구간(지난 행동·재접속 직후의 옛 예정표)은 그리지 않는다.
  if (serverNow() >= w.untilMs) return;
  const cur = seatRings.get(String(w.seat));
  // 같은 시계를 두 번 받아도(스트림 + 예정표 + bot_turn) 값이 같으므로 그대로 둔다.
  if (cur && cur.startMs === w.startMs && cur.untilMs === w.untilMs) return;
  seatRings.set(String(w.seat), w);
  paintSeatRing(w.seat);
  ensureSeatRingTicker();
}

/* 링을 끈다. startMs 를 주면 '그 시계'만 끈다 — 다른 차례의 링을 잘못 지우지 않는다. */
function dropSeatRing(seat, startMs) {
  const key = String(seat);
  const cur = seatRings.get(key);
  if (!cur) { paintSeatRing(seat, true); return; }
  if (startMs && cur.startMs !== Number(startMs)) return;
  seatRings.delete(key);
  paintSeatRing(seat, true);
}

function paintSeatRing(seat, clearOnly) {
  const pod = document.querySelector(`.pod[data-slot="${seat}"]`);
  const host = pod && pod.querySelector('.seatno');
  if (!host) return;
  if (clearOnly || !seatRings.get(String(seat))) {
    const c = host.querySelector(':scope > .actclock');
    if (c) c.remove();
    host.classList.remove('ac-on');
    return;
  }
  const w = seatRings.get(String(seat));
  boxClockPaint(host, w.startMs, w.baseMs, w.bankMs, serverNow());
}

function paintSeatRings() {
  const now = serverNow();
  seatRings.forEach((w, seat) => {
    if (now >= w.untilMs) { seatRings.delete(seat); paintSeatRing(seat, true); return; }
    paintSeatRing(seat);
  });
  if (!seatRings.size && seatRingTicker) { clearInterval(seatRingTicker); seatRingTicker = null; }
}

/* 링을 그리는 주기(하나). 좌석마다 setInterval 을 두지 않는다. */
function ensureSeatRingTicker() {
  if (seatRingTicker) return;
  seatRingTicker = setInterval(paintSeatRings, 100);
}


/* 박스 테두리 시계(WPL 방식): 포지션·스택 박스 둘레의 선이 남은 액션 시계 비율만큼 줄어든다.
 * HERO 외 봇·다른 플레이어의 .pod .meta 에만 쓴다(HERO 는 기존 #turnclock 링 그대로).
 * 차례 시작(clock_started) 전에는 보이지 않는다.
 */
function boxClockPaint(host, startMs, baseMs, bankMs, now) {
  if (!host) return;
  let c = host.querySelector(':scope > .actclock');
  if (now < startMs) { if (c) c.remove(); host.classList.remove('ac-on'); return; }
  if (!c) {
    c = document.createElement('div');
    c.className = 'actclock';
    c.innerHTML = '<svg class="ac-svg" preserveAspectRatio="none"><rect pathLength="100"></rect></svg>' +
                  '<span class="acnum"></span>';
    host.appendChild(c);
  }
  const inBank = now >= baseMs && bankMs > baseMs;
  c.classList.toggle('bank', inBank);
  // 선은 이름표 테두리 바깥에 네 변 같은 간격으로 붙는다. 예전에는 위치(left:-3px)는
  // 테두리 안쪽(padding box) 기준, 크기(offsetWidth+6)는 바깥 기준이라 왼쪽·위는
  // 이름표를 덮고 오른쪽·아래는 1px 남짓 떠 있었다. offsetWidth 의 정수 반올림도 뺀다.
  const cs = getComputedStyle(host);
  const px = v => parseFloat(v) || 0;
  const bl = px(cs.borderLeftWidth), bt = px(cs.borderTopWidth);
  // 이름표 테두리 상자의 실제(소수점) 크기. offsetWidth 는 정수로 반올림되고, 인라인
  // 요소는 computed width 가 auto 다. 테이블 축소(fitSeatsInView) 배율은 시계 상자를
  // 100px 로 놓고 화면 크기를 재서 구한다.
  Object.assign(c.style, { left: '0px', top: '0px', width: '100px', height: '100px', right: 'auto', bottom: 'auto' });
  const scale = (c.getBoundingClientRect().width / 100) || 1;
  const hr = host.getBoundingClientRect();
  const bw = hr.width / scale, bh = hr.height / scale;
  const rect = c.querySelector('rect'), svg = c.querySelector('svg');
  const sw = px(getComputedStyle(rect).strokeWidth) || 2.6;
  const out = sw - CLOCK_OVERLAP_PX;          // 선 안쪽 가장자리가 이름표 바깥 가장자리에 붙는다
  const w = bw + 2 * out, h = bh + 2 * out;
  Object.assign(c.style, { left: `${-(bl + out)}px`, top: `${-(bt + out)}px`,
                           width: `${w}px`, height: `${h}px` });
  svg.setAttribute('width', w); svg.setAttribute('height', h);
  svg.setAttribute('viewBox', `0 0 ${w} ${h}`);
  rect.setAttribute('x', sw / 2); rect.setAttribute('y', sw / 2);
  rect.setAttribute('width', Math.max(1, w - sw)); rect.setAttribute('height', Math.max(1, h - sw));
  // 모서리는 이름표 모서리와 같은 중심의 곡선(알약 모양이면 알약 그대로).
  const rTag = Math.min(px(cs.borderTopLeftRadius), bh / 2);
  rect.setAttribute('rx', Math.max(0, Math.min((h - sw) / 2, rTag + out - sw / 2)));
  /* 호는 기본 구간·타임뱅크 구간을 **한 번도 리셋하지 않고** 이어서 줄어든다.
   * total = 시작 → 마감(base + bank). 기본이 끝나는 순간 호는 그 자리에서 계속 갈 뿐
   * 0%로 되돌아가지 않는다(예전엔 base 가 끝나면 호가 가득 찬 채로 다시 채워져
   * '타이머가 리셋됐다 / 전환이 늦다'로 보였다).
   * 숫자는 지금 구간의 남은 초 — 기본 중엔 기본 잔여, 타임뱅크에 들어가면 뱅크 잔여. */
  const totalMs = Math.max(1, bankMs - startMs);
  const frac = Math.max(0, Math.min(1, 1 - (now - startMs) / totalMs));
  rect.setAttribute('stroke-dasharray', `${(frac * 100).toFixed(2)} 100`);
  const phaseEndMs = inBank ? bankMs : baseMs;
  const left = Math.max(0, Math.ceil((phaseEndMs - now) / 1000));
  c.classList.toggle('urgent', left <= 10);
  const num = c.querySelector('.acnum');
  // 숫자는 지금 구간의 남은 초(기본 중엔 기본 잔여, 타임뱅크에서는 뱅크 잔여).
  // 이름표를 오래 가리지 않도록 마지막 10초에만 쓰고, 타임뱅크에서는 라벨을 항상 보인다.
  num.textContent = left <= 10
    ? (inBank ? 'TIME BANK ' : '') + left
    : (inBank ? 'TIME BANK' : '');
  // 남은 시간 글자는 이름표 위에 겹쳐 이름 대신 보인다(.ac-on). 오른쪽 끝 좌석에서
  // 이름표보다 넓은 'TIME BANK 10' 이 화면 밖으로 나가면 그만큼 안쪽으로 민다.
  host.classList.toggle('ac-on', !!num.textContent);
  num.style.transform = '';
  if (num.textContent) {
    const nr = num.getBoundingClientRect(), pad = 3;
    const vw = document.documentElement.clientWidth || window.innerWidth;
    const shift = nr.right > vw - pad ? (vw - pad - nr.right)
                : nr.left < pad ? (pad - nr.left) : 0;
    if (shift) num.style.transform = `translate(calc(-50% + ${shift / scale}px), -50%)`;
  }
}

/* 호환 이름들 — 링을 지우는 곳은 여전히 이 이름들을 부른다. 구현은 장부 하나뿐이다. */
function clearSeatClock(seat) {
  seatRings.delete(String(seat));
  paintSeatRing(seat, true);
}

// 스트림 도중 끊김·오류·핸드 종료·재동기화 때 남은 링을 한꺼번에 지운다.
function clearAllSeatClocks() {
  seatRings.clear();
  document.querySelectorAll('.pod[data-slot] .seatno').forEach((host) => {
    const c = host.querySelector(':scope > .actclock');
    if (c) c.remove();
    host.classList.remove('ac-on');
  });
  if (seatRingTicker) { clearInterval(seatRingTicker); seatRingTicker = null; }
}

// 호환 이름: 좌석 시계를 그 구간으로 켠다. startMs 가 미래여도 된다(boxClockPaint 가 시작 전에는 그리지 않는다).
function seatClock(seat, startMs, baseMs, bankMs, untilMs) {
  setSeatRing({ seat: seat, startMs: Number(startMs), baseMs: Number(baseMs || startMs),
                bankMs: Number(bankMs || baseMs || startMs), untilMs: Number(untilMs || bankMs || baseMs) });
}

/* 봇 차례 시작 알림(bot_turn). 서버가 봇 판단을 계산하기 *전에* 보낸다 — 도착하는 즉시
 * 그 좌석의 링 구간을 장부에 넣는다. 판단 계산과 링은 동시에 진행되고, 행동이 재생될 때
 * 장부에서 빠진다. 실제로 링이 보이기 시작하는 시각은 서버가 정한 clock_started 이다.
 */
function showBotTurn(e) {
  const w = seatRingWindow(e);
  if (w) setSeatRing(w);
}

/* 예정표 조회. 서버가 준 봇 이벤트(스트림·응답 payload 의 bot_schedule)를 액션 기준으로 찾는다.
 * 모든 재생 경로(스트림, 새 핸드 프리플랍, 남은 액션 꼬리, 결과 꼬리)가 같은 함수를 쓴다 —
 * 첫 핸드만 고정 템포인 예외를 두지 않는다. 예정표가 없으면(시간 규칙 off) 기존 템포.
 */
S.sched = {};
const schedKeys = (e) => [
  [e.street || '', e.seat, e.action, Number(e.amount || 0)].join('|'),
  ['*', e.seat, e.action, Number(e.amount || 0)].join('|')
];
function noteSchedule(list) {
  S.streetSchedule = {};
  (list || []).forEach((ev) => {
    if (!ev) return;
    // street 이벤트의 at_ms 는 보드가 깔리는 시각이다(모션 900ms 뒤에 다음 시계).
    if (ev.kind === 'street' && ev.at_ms) S.streetSchedule[ev.street] = ev.at_ms;
    if (!ev.act_at_ms) return;
    schedKeys(ev).forEach((k) => { S.sched[k] = ev; });
    // 예정표도 링 구간의 출처다(재접속·새 핸드). 장부가 같은 값을 다시 받아도 무시한다.
    showBotTurn(ev);
  });
}
function schedOf(e) {
  if (!e || e.act_at_ms) return e && e.act_at_ms ? e : null;
  const ks = schedKeys(e);
  return S.sched[ks[0]] || S.sched[ks[1]] || null;
}
// 예정 시각 전이면 링 구간을 장부에 넣고 retry 를 예약한 뒤 true. 아니면 false(즉시 그린다).
function schedWait(e, retry) {
  const t = schedOf(e);
  if (!t) return false;
  const plan = playbackPlan(serverNow(), t);
  if (plan.waitMs > 0) {
    showBotTurn(t);
    S.timers.push(setTimeout(retry, plan.waitMs));
    return true;
  }
  dropSeatRing(e.seat, t.clock_started_ms);
  return false;
}
const schedPace = (e, fallback) => (schedOf(e) ? 0 : fallback);

// A snapshot seeks completed actions without replaying their visual effects.
// Events without a timestamp precede this response's scheduled tail.
function seekActionTail(ss, entries, at) {
  let i = 0;
  while (i < entries.length) {
    const e = entries[i];
    const t = schedOf(e);
    if (t && t.act_at_ms > at) break;
    applyEntry(ss, e);
    i++;
  }
  return i;
}

function snapshotPaint(draw) {
  S.snapshotPaint = true;
  try { draw(); } finally { S.snapshotPaint = false; }
}

function resumeStreetWait(street, retry) {
  const due = (S.streetSchedule || {})[street];
  const wait = Number(due || 0) - serverNow();
  if (wait <= 20) return false;
  S.timers.push(setTimeout(retry, wait));
  return true;
}

const fmt = (n) => (n === null || n === undefined || isNaN(n))
  ? '-' : Number(n).toLocaleString('en-US');

/* ---------------- 금액 단위(칩 ↔ BB) ----------------
 * 테이블의 금액(스택·벳·팟)을 누르면 칩 ↔ BB 가 번갈아 바뀐다. 보는 사람 기기에만 기억한다.
 * 금액은 <span class="amt" data-amt="칩">으로 그려서, 단위가 바뀌면 글자만 다시 쓴다. */
let AMT_UNIT = (() => { try { return localStorage.getItem('t2_amt_unit') === 'bb' ? 'bb' : 'chips'; }
                        catch (e) { return 'chips'; } })();
let CUR_BB = 0;
function noteBB(v) {
  const bb = Number(((v && v.level) || {}).bb || 0);
  if (bb > 0) CUR_BB = bb;
}
function amtText(n) {
  if (n === null || n === undefined || isNaN(n)) return '-';
  if (AMT_UNIT !== 'bb' || !(CUR_BB > 0)) return fmt(n);
  const x = Number(n) / CUR_BB;
  return (x >= 100 ? Math.round(x).toLocaleString('en-US') : String(Math.round(x * 10) / 10)) + 'BB';
}
function amt(n) {
  return `<span class="amt" data-amt="${Number(n) || 0}">${amtText(n)}</span>`;
}
function toggleAmtUnit() {
  AMT_UNIT = AMT_UNIT === 'bb' ? 'chips' : 'bb';
  try { localStorage.setItem('t2_amt_unit', AMT_UNIT); } catch (e) {}
  document.querySelectorAll('.amt[data-amt]').forEach(el => {
    el.textContent = amtText(Number(el.dataset.amt));
  });
  const box = $('#chips');
  if (box) requestAnimationFrame(() => positionRightChips(box));
}

/* ---------------- 칩 더미 ----------------
 * 금액은 숫자로 읽는다. 칩 더미는 보기 좋게 '크기 느낌'만 준다 — BB 대비 금액이 클수록
 * 기둥이 늘고 높아진다. 색은 테마(붉은색 · 비취 · 금)로 고정. */
const PILE_TIERS = [            // [BB 배수 이하, 기둥별 칩 수(왼쪽부터)]
  [1.01, [1]], [2.5, [2]], [5, [3, 1]], [12, [3, 2]], [25, [4, 3, 1]],
  [60, [5, 4, 2]], [Infinity, [6, 5, 3]],
];
const PILE_COLORS = ['cr', 'cj', 'cg'];
function chipPileHTML(n) {
  const r = CUR_BB > 0 ? Number(n) / CUR_BB : 1;
  const cols = PILE_TIERS.find(([lim]) => r <= lim)[1];
  return '<span class="pile">' + cols.map((k, i) =>
    `<span class="col">${('<i class="chip ' + PILE_COLORS[(cols.length - 1 - i) % 3] + '"></i>').repeat(k)}</span>`
  ).join('') + '</span>';
}

/* ---------------- 봇 메모 ----------------
 * 좌석 번호는 테이블 밸런싱으로 사람이 바뀌므로 pid 기준으로 저장한다.
 * 서버 live2_state.json의 hero_memos가 원본이고, 완료 핸드에는 그 핸드에
 * 앉아 있던 pid의 메모 스냅샷이 hand_archive2.jsonl에 함께 들어간다.
 *
 * localStorage는 화면 반응/연결 실패용 캐시일 뿐 원본이 아니다.
 * 메모는 봇 판단 로직에서 읽지 않는다.
 */
const memoKey = (pid) => 't2memo:' + pid;

function memoLocalGet(pid) {
  try { return localStorage.getItem(memoKey(pid)) || ''; }
  catch (e) { return ''; }
}

function memoGet(pid) {
  const k = String(pid);

  if (
    S.memos &&
    Object.prototype.hasOwnProperty.call(S.memos, k)
  ) {
    return S.memos[k] || '';
  }

  return memoLocalGet(pid);
}

function memoLocalSet(pid, txt) {
  try {
    if (txt) localStorage.setItem(memoKey(pid), txt);
    else localStorage.removeItem(memoKey(pid));
  } catch (e) {}
}

async function memoLoad() {

  try {
    const res = await fetch('/api/memos', {
      cache: 'no-store'
    });

    if (!res.ok) throw new Error('HTTP ' + res.status);

    const data = await res.json();
    const raw = data && data.memos && typeof data.memos === 'object'
      ? data.memos
      : {};

    S.memos = {};

    Object.keys(raw).forEach((pid) => {
      const txt = String(raw[pid] || '');
      if (!txt) return;
      S.memos[String(pid)] = txt;
      memoLocalSet(pid, txt);
    });

    if (S.view && S.view.type === 'decision') {
      renderSeats(S.view);
    }

  } catch (e) {
    // 서버를 못 읽었을 때만 기존 브라우저 캐시를 그대로 사용한다.
  }
}

function memoSet(pid, txt) {

  const k = String(pid);
  const val = String(txt || '').trim();

  if (val) S.memos[k] = val;
  else delete S.memos[k];

  memoLocalSet(k, val);

  const headers = {
    'Content-Type': 'application/json'
  };

  fetch('/api/memo', {
    method: 'POST',
    headers: headers,
    body: JSON.stringify({
      pid: Number(pid),
      memo: val
    })
  }).then(async (res) => {
    let data = null;
    try { data = await res.json(); } catch (e) {}

    if (!res.ok) {
      throw new Error(
        (data && data.error) || ('HTTP ' + res.status)
      );
    }

    if (data && data.memos && typeof data.memos === 'object') {
      S.memos = Object.assign({}, data.memos);
    }
  }).catch((e) => {
    toast('서버 메모 저장 실패: ' + e.message);
  });
}

function memoClearAll() {
  S.memos = {};

  try {
    const keys = [];
    for (let i = 0; i < localStorage.length; i++) {
      const k = localStorage.key(i);
      if (k && k.startsWith('t2memo:')) keys.push(k);
    }
    keys.forEach((k) => localStorage.removeItem(k));
  } catch (e) {}
}
const esc = (t) => String(t).replace(/[&<>"]/g,
  (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));

function openMemo(pid, label) {
  clearTimeout(S.autoTimer); S.autoTimer = null;
  showOverlay(`<h2>${esc(label)} 메모</h2>` +
    `<div class="sub">플레이어 #${esc(pid)} — 자리를 옮겨도 따라갑니다. ` +
    `서버와 핸드 기록에 함께 저장되며 봇 판단에는 쓰이지 않습니다.</div>` +
    `<textarea id="memoText" rows="7" placeholder="예: 플랍 체크레이즈 자주, 리버 오버벳은 거의 밸류"` +
    `>${esc(memoGet(pid))}</textarea>` +
    `<div class="actions"><button type="button" id="memoSave">저장</button>` +
    `<button type="button" id="memoClose">닫기</button></div>`);
  const ta = $('#memoText');
  ta.focus();
  $('#memoSave').addEventListener('click', () => {
    memoSet(pid, ta.value.trim());
    hideOverlay();
    if (S.view && S.view.type === 'decision') renderSeats(S.view);
    toast(ta.value.trim() ? '메모를 저장했습니다' : '메모를 지웠습니다', true);
  });
  $('#memoClose').addEventListener('click', hideOverlay);
}

/* ---------------- 카드 ---------------- */
function cardHTML(code, cls) {
  if (!code) return `<div class="card slot ${cls || ''}"></div>`;
  const c = String(code);
  const r = c.slice(0, c.length - 1);
  const s = c.slice(-1).toLowerCase();
  const red = RED[s] ? ' red' : '';
  const glyph = SUIT[s] || s;
  const path = SUIT_PATH[s];
  const pip = path
    ? `<svg class="pip" viewBox="0 0 24 24" aria-hidden="true"><path d="${path}"/></svg>`
    : `<span class="pip glyph">${glyph}</span>`;
  return `<div class="card${red} ${cls || ''}">` +
    `<span class="ix tl">${r}<i>${glyph}</i></span>` +
    `<span class="ix br">${r}<i>${glyph}</i></span>` +
    pip + `</div>`;
}
const backHTML = (cls) => `<div class="card back ${cls || ''}"></div>`;
const cardsHTML = (arr, cls) => (arr || []).map((c) => cardHTML(c, cls)).join('');

function winFive(seat) {
  return (S.bestFive && S.bestFive[String(seat)]) || [];
}
function isWinCard(seat, code) {
  if (!S.winners || !S.winners[String(seat)]) return false;
  return winFive(seat).indexOf(code) >= 0;
}
function boardWinCard(code) {
  if (!S.winners || !S.bestFive) return false;
  return Object.keys(S.winners).some((s) =>
    S.winners[s] && ((S.bestFive[String(s)] || []).indexOf(code) >= 0));
}

/* ---------------- 좌석 좌표 ----------------
 * 히어로 슬롯이 항상 하단 중앙이 되도록 회전한다. 히어로 자신은 타원 위가
 * 아니라 하단 바(#hero)에 그리므로, 타원에는 나머지 슬롯만 놓인다.
 * 화면 좌표는 y 가 아래로 커진다. 하단(+90도)에서 각도를 줄이면
 * 오른쪽 → 위 → 왼쪽 순서가 되어 포커의 시계방향과 맞는다. */
function slotPos(slot, heroSlot, n, rfx, rfy) {
  const off = (((slot - heroSlot) % n) + n) % n;
  const th = (90 - off * (360 / n)) * Math.PI / 180;
  // the far (top) seats sit a little further out so they clear the rail
  const sn = Math.sin(th);
  // 위쪽이 여유로워서 맨 위 두 자리를 뺀 나머지를 조금씩 위로 올린다(아래로 갈수록 조금 더, 최대 약 3.8%).
  const lift = 2.2 * Math.max(0, sn + 0.94);
  return { x: 50 + 42 * rfx * Math.cos(th), y: 44 + (sn < 0 ? 42 : 39) * rfy * sn - lift * rfy };
}

/* 좌석 자리. 내 바로 양옆 아래 두 자리(시계방향 첫·마지막)는 테이블 바깥쪽으로 조금 뺀다
 * (2026-11-07 폰 화면: 두 자리가 안쪽으로 몰려 보였다). 칩 위치도 이 자리를 기준으로 잡는다. */
const NEAR_HERO_OUT = 5;   // 가로 % 만큼 바깥으로
function nearHeroSide(slot, heroSlot, n) {
  if (n < 6 || heroSlot == null) return 0;
  const off = (((slot - heroSlot) % n) + n) % n;
  return off === 1 ? 1 : off === n - 1 ? -1 : 0;   // 1 = 오른쪽 아래, -1 = 왼쪽 아래
}
function seatPos(slot, heroSlot, n) {
  const p = slotPos(slot, heroSlot, n, 1, 1);
  const k = nearHeroSide(slot, heroSlot, n);
  if (k) p.x += k * NEAR_HERO_OUT;
  return p;
}

function sideSeatClass(p) {
  if (!p || p.y < 34 || p.y > 58) return '';
  if (p.x >= 84) return ' side-right';
  if (p.x <= 16) return ' side-left';
  return '';
}

/* ---------------- 상단 바 ---------------- */
const displayHandNo = v => v.display_hand_no ?? v.hand_no ?? '';
function noteTournamentClock(t, at = performance.now()) {
  if (!t || t.elapsed_seconds === undefined) return;
  if (S.tournamentClock && t.server_now_ms &&
      t.server_now_ms < S.tournamentClock.serverMs) return;
  S.elapsedSeconds = t.elapsed_seconds;
  S.levelRemainingSeconds = t.level_remaining_seconds;
  S.sessionRemainingSeconds = t.session_remaining_seconds;
  const elapsed = t.elapsed_started_ms != null && t.server_now_ms != null
    ? Math.max(0, (t.server_now_ms - t.elapsed_started_ms) / 1000)
    : t.elapsed_seconds;
  S.tournamentClock = {
    at, serverMs: Number(t.server_now_ms || 0), elapsed,
    running: !!t.clock_running, activeRunning: !!t.active_clock_running,
    levelRemaining: t.level_remaining_seconds,
  };
}

function tournamentClockValues(at = performance.now()) {
  const c = S.tournamentClock;
  if (!c) return {elapsed: S.elapsedSeconds, levelRemaining: S.levelRemainingSeconds};
  const delta = Math.max(0, (at - c.at) / 1000);
  return {
    elapsed: c.elapsed == null ? null : Math.floor(c.elapsed + (c.running ? delta : 0)),
    levelRemaining: c.levelRemaining == null ? null
      : Math.max(0, Math.ceil(c.levelRemaining - (c.activeRunning ? delta : 0))),
  };
}

function paintTournamentClock() {
  const clock = tournamentClockValues();
  const v = S.view;
  const lv = v && v.level;
  if (lv) {
    $('#lvl').innerHTML =
      `레벨 ${lv.n} &nbsp;${fmt(lv.sb)}/${fmt(lv.bb)}` +
      (lv.ante ? ` <span class="ante">ante ${fmt(lv.ante)}</span>` : '') +
      (clock.levelRemaining == null
        ? '' : ` <span class="leveltime">· ${clockText(clock.levelRemaining)}</span>`);
  }
  if ($('#fieldline')) {
    $('#fieldline').textContent = clock.elapsed == null
      ? '기존 대회 · 핸드 기준'
      : `경과 ${clockText(clock.elapsed)}`;
  }
}

/* quiet: /api/ready 를 부르지 않는다. 입장 대기 미리보기는 0.8초마다 다시 오는데,
 * 그때마다 상태를 또 조회하면 요청이 두 배가 되고 남은 봇 시계가 미리보기 좌석에
 * 그려질 수 있다(그 테이블의 차례가 아니다). */
function renderTop(v, quiet) {
  const lv = v.level;
  $('#lvl').innerHTML = lv
    ? `레벨 ${lv.n} &nbsp;${fmt(lv.sb)}/${fmt(lv.bb)}` +
      (lv.ante ? ` <span class="ante">ante ${fmt(lv.ante)}</span>` : '')
    : '—';
  $('#handno').textContent = v.hand_no ? `HAND ${displayHandNo(v)}` : '';
  paintTournamentClock();
  $('#notes').textContent = (v.notes || []).join('  ');
  if (!quiet) readReady().catch(() => {});
}

/* ---------------- 좌석 ---------------- */

/*
 * t2 봇 아바타
 *
 * pid 0~399를 정확히:
 *   얼굴 10 × 팔레트 5 × 소품 8 = 400
 * 로 일대일 대응한다.
 *
 * 이미지 파일이 아니라 inline SVG라 네트워크 요청도 없다.
 */
// Approved portrait layer restored from integration/ui-v49-money-jump-20260920.
function botAvatarHTML(id) {
  return PokerVisuals.avatarHTML(id);
}

function renderSeats(v) {
  noteBB(v);
  const n = v.n_slots || 8;
  const portraits = PokerVisuals.tablePortraits(portraitSeats(v));
  const box = $('#seats');
  // 카드가 가운데 덱에서 날아오게 하려면 '가운데 → 이 자리' 를 픽셀로 알아야
  // 한다. 좌석은 %로 배치되는데 CSS transform 의 %는 자기 박스 기준이라
  // 그대로 못 쓴다. 테이블 크기를 한 번 재서 환산한다.
  const wrap = $('#tablewrap');
  const W = wrap ? wrap.clientWidth : 0, H = wrap ? wrap.clientHeight : 0;
  const by = {};
  (v.seats || []).forEach((s) => { by[s.seat] = s; });
  let html = '';
  for (let slot = 1; slot <= n; slot++) {
    if (slot === v.hero_seat) continue;           // 히어로는 하단 바에 그린다
    const p = seatPos(slot, v.hero_seat, n);
    const d = by[slot];
    // '가운데 → 이 자리' 를 좌석 자신에 심는다. 커스텀 속성은 상속되므로
    // 카드가 var(--dx)/var(--dy) 를 그대로 받는다. 카드마다 style 을 따로
    // 찍지 않아야 딜링 중에 카드 한 장만 DOM 에 끼워 넣을 수 있다.
    const dp = deckAnchor(W, H);
    const dx = Math.round(dp.x - (p.x / 100 * W));
    const dy = Math.round(dp.y - (p.y / 100 * H));   // 44 = slotPos 의 세로 중심
    const style = `left:${p.x}%;top:${p.y}%;--dx:${dx}px;--dy:${dy}px`;
    if (!d) {
      const deadSB = String(v.sb_seat) === String(slot);
      const deadBTN = String(v.button_seat) === String(slot);
      const emptyLabel = deadSB ? 'SB · DEAD' : '빈자리';
      html += `<div class="pod empty" data-slot="${slot}" style="${style}">` +
              `<div class="avatar">·</div>` +
              (deadBTN ? `<div class="dealer">D</div>` : '') +
              `<div class="meta"><span class="pos">${emptyLabel}</span>` +
              `<span class="stack">&nbsp;</span></div></div>`;
      continue;
    }
    const award = awardLabel(slot);
    const cls = 'pod' + sideSeatClass(p) +
                (d.in_hand || S.folding[slot] ? '' : ' folded') +
                (award && !awardSplitOnly(slot) ? ' won' : '');
    // 방금 폴드한 좌석은 카드를 한 번 더 그려서 사라지는 모션을 보여준다
    const nc = dealtCount(slot);
    // 카드마다 자기 시각으로 지연을 계산한다. 한 장씩 들어오므로 두 장의
    // 비행 시점이 다르고, 프레임을 다시 그려도 각자 이어서 난다.
    // (딜링 중 정상 경로는 dealAppend 다. 여기는 딜링 도중 다른 이유로
    //  좌석을 통째로 다시 그리게 됐을 때의 복구용이다.)
    const cards = [];
    for (let ci = 0; ci < nc; ci++) {
      const st0 = S.dealt ? (S.dealt[slot] || [])[ci] : null;
      cards.push(`<div class="card back mini${S.dealt ? ' fly' : ''}"` +
        (st0 ? ` style="animation-delay:${dealDelay(st0)}"` : '') +
        '></div>');
    }
    // 쇼다운 공개 — 뒷면을 앞면으로 뒤집는다. 카드마다 순서대로 지연을 준다.
    const rv = S.reveal ? S.reveal[slot] : null;
    const backs = (rv && rv.length)
      ? `<div class="backs reveal">${rv.map((c, ci) =>
           `<div class="flip" style="animation-delay:${revealDelay(slot, ci)}">` +
           cardHTML(c, 'mini' + (isWinCard(slot, c) ? ' win5' : '')) +
           backHTML('mini') + '</div>').join('')}</div>`
      : (d.in_hand && nc)
      ? `<div class="backs">${cards.join('')}</div>`
      : (S.folding[slot]
         ? `<div class="backs out" style="animation-delay:${foldDelay(S.folding[slot])}">` +
           `${backHTML('mini')}${backHTML('mini')}</div>` : '');
    const memo = (WATCH_MODE || d.pid === undefined || d.pid === null) ? ''
      : `<button type="button" class="memo${memoGet(d.pid) ? ' has' : ''}" ` +
        `data-pid="${d.pid}" data-label="${slot}번(${d.pos || ''})">✎</button>`;
    const botNo = botName(d.pid);

    html += `<div class="${cls}" data-slot="${slot}" style="${style}">` + memo +
            backs +
            `<div class="avatar botavatar">${botAvatarHTML(portraits.get(slot))}</div>` +
            `<div class="seatno"><span class="nm">${esc(botNo)}</span></div>` +
            (award ? `<div class="winlabel">${esc(award)}</div>` : '') +
            (d.allin ? `<div class="tag">ALL-IN</div>` : '') +
            (v.button_seat === slot ? `<div class="dealer">D</div>` : '') +
            `<div class="meta"><span class="pos">${d.pos || ''}</span>` +
            `<span class="stack">${amt(d.stack)}</span></div></div>`;
  }
  // Keep decoded portraits and gaze state across action-clock/seat redraws.
  const keptAvatars = new Map(Array.from(box.querySelectorAll('.pod[data-slot] .botavatar'),
    el => [el.closest('.pod').dataset.slot, el]));
  box.innerHTML = html;
  box.querySelectorAll('.pod[data-slot] .botavatar').forEach(el => {
    const previous = keptAvatars.get(el.closest('.pod').dataset.slot);
    const portrait = el.querySelector('.portrait');
    const oldPortrait = previous && previous.querySelector('.portrait');
    if (portrait && oldPortrait && portrait.dataset.portrait === oldPortrait.dataset.portrait) {
      el.replaceWith(previous);
    }
  });
  fitSeatsInView(box);
  // renderSeats 가 좌석을 통째로 다시 그리면 링도 지워진다 — 다음 0.1초 주기를 기다리지 않고 바로 되살린다
  // (봇 차례 알림으로 링이 다른 이벤트 재생과 겹쳐 돌 때 깜빡이지 않게).
  // renderSeats 가 좌석을 통째로 다시 그리면 링도 지워진다 — 다음 0.1초 주기를 기다리지 않고
  // 바로 되살린다(장부가 가진 구간만 다시 그린다. 추측 링은 없다).
  paintSeatRings();
  PokerVisuals.scheduleGaze();
}

/* 3시·9시 좌석이 화면 밖으로 잘리지 않게, 렌더 후 실제 폭(스택 박스 포함)을 재서 안쪽으로 민다. */
function fitSeatsInView(box) {
  const vw = document.documentElement.clientWidth || window.innerWidth;
  box.querySelectorAll('.pod').forEach((pod) => {
    pod.style.translate = '';
    let l = Infinity, r = -Infinity;
    [pod].concat(Array.from(pod.querySelectorAll('.meta, .avatar, .memo'))).forEach((el) => {
      const b = el.getBoundingClientRect();
      if (b.width) { l = Math.min(l, b.left); r = Math.max(r, b.right); }
    });
    const pad = 4;
    const shift = l < pad ? pad - l : (r > vw - pad ? (vw - pad) - r : 0);
    if (shift) pod.style.translate = Math.round(shift) + 'px 0';
  });
}

/* ---------------- 좌석 앞 칩 ---------------- */
function chipPosition(v, seat) {
  const n = v.n_slots || 8;
  const side = sideSeatClass(slotPos(seat, v.hero_seat, n, 1, 1));
  // 아래쪽 좌석(테이블 중앙선 아래)은 칩이 좌석에서 너무 떨어져 보였다 — 좌석 쪽으로 당긴다.
  const lower = slotPos(seat, v.hero_seat, n, 1, 1).y > 44;
  // 위쪽 좌석은 가로로 더 벌려(각 좌석 아래) 맨 위 두 자리의 칩·금액이 서로 겹치지 않게 한다.
  const p = lower ? slotPos(seat, v.hero_seat, n, 0.52, 0.78) : slotPos(seat, v.hero_seat, n, 0.75, 0.62);
  // 내 양옆 아래 두 자리: 칩이 팟 쪽(가운데)으로 너무 들어가 있었다 → 그 자리 바로 안쪽 위에 둔다.
  const k = nearHeroSide(seat, v.hero_seat, n);
  if (k) {
    const sp = seatPos(seat, v.hero_seat, n);
    p.x = sp.x - k * 16; p.y = sp.y - 4;
  }
  if (side === ' side-left') { p.x = 26; p.y = 54; }
  if (side === ' side-right') { p.x = 78; p.y = 50; }
  return {p, side};
}

function positionRightChips(box) {
  const wrap = $('#tablewrap'), pot = $('#pot');
  if (!wrap || !pot) return;
  const area = wrap.getBoundingClientRect(), pr = pot.getBoundingClientRect();
  if (!pr.width) return;
  box.querySelectorAll('.chips.side-right:not(.toPot)').forEach(el => {
    const cr = el.getBoundingClientRect(), css = getComputedStyle(el);
    // Place the whole label to the right of the pot pill, inside the table.
    const left = Math.max(4, Math.min(pr.right-area.left+8, area.width-cr.width-4));
    const top = pr.top-area.top+(pr.height-cr.height)/2;
    el.style.left = (left-parseFloat(css.marginLeft || 0))+'px';
    el.style.top = (top-parseFloat(css.marginTop || 0))+'px';
  });
}

function renderChips(v, streetChanged) {
  noteBB(v);
  const box = $('#chips');
  const old = Array.from(box.children);
  if (streetChanged && old.length) {
    // 스트리트가 끝났다 — 칩을 중앙으로 보내고 지운다
    old.forEach((el) => {
      el.style.left = '50%'; el.style.top = '50%'; el.style.translate = '';
      el.classList.add('toPot');
    });
    setTimeout(() => old.forEach((el) => el.remove()), 420);
  } else {
    box.innerHTML = '';
  }
  (v.seats || []).forEach((s) => {
    if (!s.bet) return;
    const {p, side} = chipPosition(v, s.seat);
    const el = document.createElement('div');
    el.className = 'chips' + side;
    el.dataset.seat = String(s.seat);
    el.style.left = p.x + '%'; el.style.top = p.y + '%';
    el.innerHTML = chipPileHTML(s.bet) + amt(s.bet);
    box.appendChild(el);
  });
  // Board/pot rendering follows this call in several paths. Measure the
  // completed frame before paint to use the current pot label's position.
  requestAnimationFrame(() => { positionRightChips(box); nudgeChips(box); });
}

/* 칩이 이름표·포지션·스택·카드·보드·팟·다른 칩을 가리면 테이블 중앙 쪽(또는 옆)으로 조금씩 옮긴다.
 * 좌석 위치는 고정 비율이라 화면 크기·금액 길이에 따라 겹쳤다(2026-10-28 검사: 9자리 벳에서
 * LJ·UTG 포지션 글자, BB 이름, SB 카드가 가려짐). 옮길 자리가 없으면 가장 덜 가리는 자리에 둔다. */
function nudgeChips(box) {
  const wrap = $('#tablewrap');
  if (!wrap) return;
  const area = wrap.getBoundingClientRect();
  const keep = [];
  document.querySelectorAll('.pod .seatno, .pod .nm, .pod .pos, .pod .stack, .pod .card, .pod .memo, #board > *, #pot, #potsub')
    .forEach((e) => { const r = e.getBoundingClientRect(); if (r.width && r.height) keep.push(r); });
  const cx = area.left + area.width / 2, cy = area.top + area.height / 2;
  const hit = (a, b) => Math.max(0, Math.min(a.right, b.right) - Math.max(a.left, b.left)) *
                        Math.max(0, Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top));
  const placed = [];
  box.querySelectorAll('.chips:not(.toPot)').forEach((el) => {
    el.style.translate = '';
    const r0 = el.getBoundingClientRect();
    const mx = (r0.left + r0.right) / 2, my = (r0.top + r0.bottom) / 2;
    const len = Math.hypot(cx - mx, cy - my) || 1;
    const ux = (cx - mx) / len, uy = (cy - my) / len;          // 중앙 방향
    // 중앙 쪽, 중앙에서 비스듬히, 가로, 세로 순으로 가까운 거리부터 빈 자리를 찾는다.
    const dirs = [[ux, uy], [ux - uy * 0.6, uy + ux * 0.6], [ux + uy * 0.6, uy - ux * 0.6],
                  [Math.sign(ux) || 1, 0], [-(Math.sign(ux) || 1), 0], [0, Math.sign(uy) || 1], [0, -(Math.sign(uy) || 1)]];
    let best = null;
    for (let d = 0; d <= 64 && !(best && best.cost === 0); d += 6) {
      for (const [ax, ay] of dirs) {
        const dx = Math.round(ax * d), dy = Math.round(ay * d);
        const r = { left: r0.left + dx, right: r0.right + dx, top: r0.top + dy, bottom: r0.bottom + dy };
        if (r.left < area.left || r.right > area.right || r.top < area.top || r.bottom > area.bottom) continue;
        const cost = keep.concat(placed).reduce((a, k) => a + hit(r, k), 0);
        if (!best || cost < best.cost) best = { dx, dy, cost, r };
        if (cost === 0) break;
      }
    }
    if (best && (best.dx || best.dy)) el.style.translate = best.dx + 'px ' + best.dy + 'px';
    placed.push(best ? best.r : r0);
  });
}

/* ---------------- 보드 / 팟 ---------------- */
function renderBoard(v) {
  const b = v.board || [];
  const fresh = S.handNo !== v.hand_no;
  const known = fresh ? 0 : S.boardLen;
  const box = $('#board');

  /*
   * 같은 액션 스트리트에서 보드는 그대로 둔다. #board.innerHTML 전체를
   * 갈아엎으면 기존 카드 DOM까지 새로 생겨 딜 모션이 액션마다 다시 시작한다.
   * 실제 카드가 바뀐 슬롯만 교체하고, 빈 슬롯 -> 새 카드일 때만 deal 한다.
   */
  for (let i = 0; i < 5; i++) {
    const code = i < b.length ? String(b[i]) : '';
    let el = box.children[i] || null;
    const before = el ? (el.dataset.boardCode || '') : '';
    const changed = !el || before !== code;

    if (changed) {
      const cls = [];
      if (!S.snapshotPaint && code && (i >= known || before !== code)) cls.push('deal');
      if (code && boardWinCard(code)) cls.push('win5');

      const wrap = document.createElement('div');
      wrap.innerHTML = cardHTML(code || null, cls.join(' '));
      const next = wrap.firstElementChild;
      next.dataset.boardCode = code;

      if (el) box.replaceChild(next, el);
      else box.appendChild(next);

      if (code && next.classList.contains('deal')) {
        next.style.animationDelay = (Math.max(0, i - known) * 90) + 'ms';
      }
      el = next;
    } else {
      // 쇼다운 시 같은 카드 DOM을 유지하면서 승리 5장 표시만 갱신한다.
      el.classList.toggle('win5', !!code && boardWinCard(code));
    }
  }

  while (box.children.length > 5) box.removeChild(box.lastElementChild);
  S.boardLen = b.length;
}

/* 가운데 팟을 메인/사이드로 나눈다.
 *
 * **완료된 스트리트만 센다.** 실제 딜러도 베팅 라운드가 끝나야 사이드팟을
 * 만든다. 이번 스트리트 투입분은 아직 좌석 앞 칩으로 보이고 있다 —
 * 그게 곧 v.pot_center 의 정의라 숫자가 저절로 맞는다.
 *
 * 서버에 묻지 않는다. 로그의 amount 는 '그 액션 뒤 그 좌석의 이번 스트리트
 * 총 투입액'이라(runner.py:122-126), 스트리트마다 최댓값을 더하면 총 기여가
 * 나온다. 폴드·체크는 amount 0 이라 최댓값을 쓰면 알아서 무시된다.
 *
 * 쪼개는 방식은 session.award_pots 와 같다. 기여액 단계마다 한 칸씩 만들고,
 * 안테 같은 데드머니는 메인에만 얹는다. 그래야 합이 pot_center 와 같다.
 */
function potParts(v) {
  const pc = v.pot_center || 0;
  const live = {};
  (v.seats || []).forEach((x) => { if (x.in_hand) live[x.seat] = 1; });
  const per = {};                       // {스트리트: {좌석: 그 스트리트 투입}}
  (v.prior_log || []).forEach((e) => {
    const k = e.street || '?';
    const m = per[k] || (per[k] = {});
    m[e.seat] = Math.max(m[e.seat] || 0, e.amount || 0);
  });
  const total = {};
  Object.keys(per).forEach((k) => {
    const m = per[k];
    Object.keys(m).forEach((sd) => { total[sd] = (total[sd] || 0) + m[sd]; });
  });
  const vals = Object.keys(total).map((k) => total[k]).filter((x) => x > 0);
  if (!vals.length) return [{ amount: pc, eligible: Object.keys(live).map(Number) }];

  const levels = Array.from(new Set(vals)).sort((a, b) => a - b);
  const parts = [];
  let prev = 0;
  levels.forEach((lv) => {
    const at = Object.keys(total).filter((k) => total[k] >= lv);
    parts.push({ amount: (lv - prev) * at.length,
                 eligible: at.map(Number).filter((x) => live[x]) });
    prev = lv;
  });
  // 안테·데드머니는 재구성에 안 잡힌다. 차액을 메인에 얹어 합을 맞춘다.
  const sum = parts.reduce((a, p) => a + p.amount, 0);
  if (parts.length) parts[0].amount += pc - sum;

  // 자격자가 같은 칸은 한 팟이다. 자격자가 1명 이하인 칸은 겨룰 상대가 없어
  // 따로 세울 이유가 없으므로 앞 칸에 합친다 (합계는 그대로 유지된다).
  const out = [];
  parts.forEach((p) => {
    const key = p.eligible.slice().sort((a, b) => a - b).join(',');
    const last = out.length ? out[out.length - 1] : null;
    if (last && (last._key === key || p.eligible.length <= 1)) {
      last.amount += p.amount;
      return;
    }
    out.push({ _key: key, amount: p.amount, eligible: p.eligible });
  });
  return out;
}

function renderPot(v) {
  noteBB(v);
  $('#pot').innerHTML = '팟 ' + amt(v.pot_total);
  const parts = potParts(v);
  if (parts.length > 1) {
    // 올인 때문에 자격이 갈렸다 — 나눠서 보여준다
    $('#potsub').innerHTML = parts.map((p, i) =>
      (i === 0 ? '메인 ' : '사이드' + i + ' ') + amt(p.amount)).join(' · ');
    return;
  }
  $('#potsub').innerHTML = (v.pot_center && v.pot_center !== v.pot_total)
    ? '중앙 ' + amt(v.pot_center) : '';
}

/* ---------------- 히어로 ---------------- */
const CARD_RANK = {
  '2': 2, '3': 3, '4': 4, '5': 5, '6': 6, '7': 7, '8': 8, '9': 9,
  'T': 10, 'J': 11, 'Q': 12, 'K': 13, 'A': 14
};

function heroCardOrder(cards) {
  return (cards || []).slice(0, 2).sort((a, b) =>
    (CARD_RANK[(b || '')[0]] || 0) -
    (CARD_RANK[(a || '')[0]] || 0));
}

function ensureHeroSlots() {
  const root = $('#herocards');
  if (root.querySelector('.hero-slot')) return;

  root.innerHTML =
    '<div class="hero-slot left"></div>' +
    '<div class="hero-slot right"></div>';
}

function renderHeroSlot(side, code, seat) {
  ensureHeroSlots();

  const slot = $(`#herocards .hero-slot.${side}`);
  if (!slot) return;

  const oldCode = slot.dataset.card || '';
  const win = !!(code && isWinCard(seat, code));
  const oldWin = slot.dataset.win === '1';

  if (!code) {
    if (oldCode) slot.innerHTML = '';
    slot.dataset.card = '';
    slot.dataset.win = '0';
    return;
  }

  // 같은 카드면 DOM을 다시 만들지 않는다.
  if (oldCode === code && oldWin === win) return;

  const isNew = oldCode !== code;
  const cls =
    (isNew && !S.snapshotPaint ? 'deal' : '') +
    (win ? ' win5' : '');

  slot.innerHTML = cardHTML(code, cls.trim());
  slot.dataset.card = code;
  slot.dataset.win = win ? '1' : '0';
}

/* 관전 판에는 내 자리가 seats 에 없다. 초상화 배정에서 빠지면 봇이 내 얼굴을
 * 가져가고 나는 기본 얼굴이 된다 → 다음 판에 얼굴이 바뀐다. 배정에만 넣는다. */
function portraitSeats(v) {
  const seats = v.seats || [];
  const sp = v.spectating;
  if (!sp || sp.seat == null || seats.some((x) => x.seat === sp.seat)) return seats;
  return seats.concat([{ seat: sp.seat, pid: sp.pid, hero: true }]);
}

function renderHero(v) {
  noteBB(v);
  const me = (v.seats || []).find((x) => x.hero);
  const box = $('#hero');

  box.hidden = false;
  const portrait = $('#heroavatar');
  const portraitId = PokerVisuals.tablePortraits(portraitSeats(v)).get(
    me ? me.seat : v.hero_seat
  ) ?? 0;
  if (portrait && portrait.dataset.portraitId !== String(portraitId)) {
    portrait.innerHTML = PokerVisuals.avatarHTML(portraitId);
    portrait.dataset.portraitId = String(portraitId);
  }
  PokerVisuals.scheduleGaze();
  box.classList.toggle('folded', !!me && !me.in_hand);
  // 늦게 들어온 판: 자리는 있지만 이번 판은 카드 없이 관전(다음 판부터 참여).
  const spec = !me && v.spectating ? v.spectating : null;
  box.classList.toggle('spectating', !!spec);

  const d = v.button_seat === v.hero_seat ? ' · D' : '';
  const award = awardLabel(v.hero_seat);

  const heroName = WATCH_MODE ? '' : heroProfileNickname();
  $('#heroinfo .pos').textContent = spec
    ? (heroName ? heroName + ' · ' : '') + '관전 중 · 다음 판부터 참여'
    : (heroName ? heroName + (me && me.pos ? ' · ' : '') : '') +
    (me ? (me.pos || '') : '') +
    d +
    (me && me.allin ? ' · ALL-IN' : '') +
    (award ? ' · ' + award : '');

  // 대기 미리보기처럼 아직 내 스택이 정해지지 않은 관전이면 '-' 를 찍지 않는다.
  $('#heroinfo .stack').innerHTML = me ? amt(me.stack)
    : (spec && spec.stack != null ? amt(spec.stack) : '');

  ensureHeroSlots();

  const nc = dealtCount(v.hero_seat);
  const h = heroCardOrder(v.hero_hole || []);

  const high = h.length >= 2 ? h[0] : null;
  const low  = h.length >= 2 ? h[1] : (h[0] || null);

  // 첫 장: 낮은 카드가 오른쪽 최종 자리로.
  renderHeroSlot('right', nc >= 1 ? low : null, v.hero_seat);

  // 두 번째 장: 높은 카드가 왼쪽으로.
  // 오른쪽 기존 카드는 절대 재생성하지 않는다.
  renderHeroSlot('left', nc >= 2 ? high : null, v.hero_seat);

  S.heroSig = [
    v.hand_no,
    nc,
    high || '',
    low || '',
    award || '-',
    winFive(v.hero_seat).join(',')
  ].join('|');
}

/* ---------------- 쇼다운 공개 ----------------
 * 결과 창을 읽어야 누가 이겼는지 알 수 있던 것을, 테이블에서 바로 보이게 한다.
 * 카드를 한 장씩 뒤집고 이긴 자리를 강조한 뒤에 결과 창을 띄운다.
 *
 * **표시 전용이다.** 서버에 아무것도 묻지 않고, 결과 뷰가 이미 준 shown
 * (쇼다운에 깐 패)만 쓴다. 접은 사람의 패는 애초에 거기 없다.
 */
const REVEAL_STEP = 170;      // 카드 한 장 간격
const REVEAL_ANIM = animMs('--flip-anim', 520);
const REVEAL_HOLD = 900;      // 다 뒤집고 나서 결과 창까지의 여유

function revealDelay(slot, ci) {
  const t0 = S.reveal && S.reveal._t0;
  const n = (S.reveal && S.reveal._order ? S.reveal._order.indexOf(slot) : 0);
  const start = (n < 0 ? 0 : n) * 2 * REVEAL_STEP + ci * REVEAL_STEP;
  // 프레임마다 다시 그려도 이어서 뒤집히게 한다 (딜링·폴드와 같은 이유).
  const el = t0 ? Math.min(start + REVEAL_ANIM, Math.max(0, performance.now() - t0)) : 0;
  return (start - el).toFixed(0) + 'ms';
}

/* 결과 뷰에는 seats 가 없다 (render_result 가 stacks/pos 만 준다).
 * 마지막 decision 뷰를 바탕으로 공개용 프레임을 만든다. */
function revealView(res, finalState) {
  const base =
    S.showdownFrame ||
    S.view0 ||
    S.view;

  if (!base || !base.seats || !base.seats.length) {
    return null;
  }

  const folded = {};
  (res.log || []).forEach((e) => {
    if (e.action === 'fold') {
      folded[e.seat] = 1;
    }
  });

  const st = res.stacks || {};

  const seats = base.seats.map((x) =>
    Object.assign({}, x, {
      // 쇼다운 중에는 이미 베팅이 끝났으므로 칩은 팟으로 들어간 상태.
      bet: 0,
      in_hand: !folded[x.seat],

      // 공개/런아웃 도중에는 지급 후 스택을 쓰지 않는다.
      // 승패가 끝난 최종 화면에서만 서버의 최종 스택을 적용한다.
      stack:
        finalState &&
        st[String(x.seat)] !== undefined
          ? Number(st[String(x.seat)])
          : x.stack,

      allin: false
    })
  );

  const beforeRunout =
    !!res.allin_show && !finalState;

  return Object.assign({}, base, {
    seats: seats,

    stage:
      beforeRunout
        ? base.stage
        : 'river',

    board:
      beforeRunout
        ? (base.board || [])
        : (res.board || []),

    log: res.log || base.log || [],

    pot_center: res.pot || 0,
    pot_total: res.pot || 0
  });
}

/* 쇼다운이면 공개 연출을 하고 done() 을 부른다. 아니면 바로 done(). */
function revealShowdown(res, done) {
  const epoch = S.epoch || 0;
  const shown = res.shown || {};

  const serverOrder = (res.show_order || []).map(Number);

  let order = serverOrder.filter((s) =>
    (shown[String(s)] || []).length &&
    String(s) !== String(res.hero_seat)
  );

  // 구버전 결과에 show_order가 없을 때만 fallback.
  if (!order.length) {
    order = Object.keys(shown)
      .map(Number)
      .filter((s) =>
        (shown[String(s)] || []).length &&
        String(s) !== String(res.hero_seat)
      );
  }

  const fv =
    res.showdown && order.length
      ? revealView(res, false)
      : null;

  /*
   * 상대 공개 카드가 하나도 없어도 올인 쇼다운에서는
   * HERO 카드는 이미 하단에 보이고 있으므로 곧바로 다음 단계로 간다.
   */
  if (!fv) {
    done();
    return;
  }

  S.reveal = {
    _t0: performance.now(),
    _order: order
  };

  order.forEach((s) => {
    S.reveal[s] = shown[String(s)];
  });

  // 중요: 아직 승자를 표시하지 않는다.
  S.winners = null;
  S.awards = null;
  S.bestFive = null;

  $('#mainrow').innerHTML =
    '<div class="wait">쇼다운</div>';

  closeRaise();

  renderSeats(fv);
  renderChips(fv, false);
  renderBoard(fv);
  renderPot(fv);
  renderHero(fv);

  // revealView의 임의 stage가 아니라 실제 마지막 액션 street.
  renderLogLine(res);

  let ended = false;

  const finish = () => {
    if (ended || !epochAlive(epoch)) return;

    ended = true;
    S.replayDone = null;
    done();
  };

  S.replayDone = finish;

  const total =
    (order.length * 2 - 1) * REVEAL_STEP +
    REVEAL_ANIM +
    REVEAL_HOLD;

  epochTimer(finish, Math.max(0, total), epoch);
}

/* ---------------- 딜링 모션 ----------------
 * 핸드가 시작되면 SB 부터 딜러까지 한 바퀴 카드를 돌린 뒤에 액션을 재생한다.
 * 예전에는 핸드가 바뀌는 순간 이미 UTG 가 액션한 화면이 떠 있었다.
 *
 * **순전히 표시다.** 서버에 아무것도 묻지 않고, 이미 받은 뷰의 좌석 목록을
 * 순서대로 공개하는 것뿐이다. 엔진은 이 동안에도 계속 돌고 있다.
 *
 * 속도는 stepMs 하나에서 파생시킨다. 슬롯이 8개라 8로 나눠 한 바퀴가
 * 액션 하나 간격 정도에 끝나게 둔다.
 */
// 카드 돌리는 데 걸리는 총 시간. 좌석 수로 나눠 한 장씩 뿌린다.
// 8명이든 3명이든 한 바퀴가 같은 시간에 끝나 리듬이 일정하다.
const SHUFFLE_MS = 700;       // 가운데 덱이 섞이는 구간
// 실제 딜처럼 **한 장씩 두 바퀴** 돌린다. 한 장 간격은 폴드 연출과 같은
// 빠르기로 맞추되, 8인 테이블이면 카드가 16장이라 그대로 쓰면 12초가 된다.
// 그래서 간격은 그 1/3 로 두고, 대신 카드 한 장의 **비행 시간**을 폴드
// 모션만큼 길게 잡아 서로 겹쳐 날아가게 한다 — 딜러가 빠르게 튕겨도
// 카드 하나하나는 천천히 도는 것과 같은 그림이다.
const dealMs = () => Math.round(paceMs({ action:'fold' }) / 3);
const FORCED_POST_MS = 500;  // SB/BB/ante 표시 간격
// 서버가 새 판의 봇 시계를 딜 시작 + 이 시간 뒤에 시작한다(timing.DEAL_SECONDS 7.5초, ui_server HAND_START_SECONDS).
const HAND_DEAL_MS = 7500;

/* 이 응답의 새 판이 서버에서 딜된 시각(ms). 예정표의 첫 봇 시계 시작 또는 봇 예정표 끝(HERO 차례
 * 시작) 중 이른 쪽에서 딜 시간을 뺀다. 시각 정보가 없으면 null(딜 연출은 기본 간격). */
function handDealAtMs(resp) {
  const starts = (resp.bot_schedule || [])
    .map((e) => Number(e.clock_started_ms || e.at_ms || 0))
    .filter((x) => x > 0);
  if (resp.bot_ready_at_ms) starts.push(Number(resp.bot_ready_at_ms));
  return starts.length ? Math.min(...starts) - HAND_DEAL_MS : null;
}

/* 모션 길이는 style.css 의 :root 에서 읽는다. 같은 숫자를 두 곳에 적어두면
 * 한쪽만 고쳐진다 — 실제로 CSS 를 .24s 에서 .5s 로 늘리면서 여기 240 을
 * 그대로 둬서, 이미 받은 카드가 매 프레임 '남은 52%' 를 다시 날았다.
 * (renderSeats 가 프레임마다 카드를 새로 만들기 때문에, 음수 지연이
 *  애니메이션 길이보다 짧으면 그만큼 다시 재생된다.) */
function animMs(name, fallback) {
  try {
    const v = getComputedStyle(document.documentElement).getPropertyValue(name);
    const n = parseFloat(v);
    if (!isNaN(n)) return /\ds\s*$/.test(v.trim()) ? n * 1000 : n;
  } catch (e) { /* 못 읽으면 기본값 */ }
  return fallback;
}
const DEAL_ANIM = animMs('--deal-anim', 500);
function dealtCount(slot) {
  if (!S.dealt) return 2;                 // 딜링이 끝났으면 두 장 다
  return (S.dealt[slot] || []).length;
}
function dealtYet(slot) {
  return dealtCount(slot) > 0;
}
/* 폴드 모션과 같은 이유로 경과분을 건너뛴다. renderSeats 가 프레임마다
 * #seats 를 통째로 다시 그리므로, 이미 카드를 받은 좌석은 딜링이 한 바퀴
 * 도는 동안 애니메이션을 계속 처음부터 다시 시작하고 있었다. */
function dealDelay(t0) {
  const el = Math.min(DEAL_ANIM, Math.max(0, performance.now() - t0));
  return (-el).toFixed(0) + 'ms';
}

function dealOrder(v) {
  // 버튼 다음 자리부터 시계방향 = SB, BB, ... , 마지막이 버튼이다.
  //
  // **앉아 있는 사람 전원**에게 돌린다. in_hand 로 거르면 안 된다 — 화면에
  // 온 뷰는 이미 프리플랍 액션이 끝난 시점이라 접은 사람이 빠져 있고,
  // 그러면 그 자리만 카드를 못 받다가 재생이 시작되는 순간 불쑥 생긴다.
  // 실제로도 카드는 전원에게 돌리고 그 다음에 접는다.
  const n = v.n_slots || 8;
  const have = {};
  (v.seats || []).forEach((s) => { have[s.seat] = 1; });
  const btn = v.button_seat || n;
  const out = [];
  for (let k = 1; k <= n; k++) {
    const slot = ((btn - 1 + k) % n) + 1;
    if (have[slot]) out.push(slot);
  }
  return out;
}

/* 딜링 중에는 좌석을 통째로 다시 그리지 않는다.
 *
 * #seats 를 innerHTML 로 다시 만들면 날고 있는 카드가 전부 지워졌다 새로
 * 생긴다. 음수 지연으로 진행률은 맞출 수 있어도, 250ms 마다 좌석 7개분
 * 레이아웃이 다시 잡히는 것까지는 못 없앤다 — 그게 '살짝 끊기는' 느낌이다.
 * 새로 받은 카드 한 장만 끼워 넣으면 나머지 카드는 건드려지지 않는다.
 *
 * 붙이는 위치는 화면에 영향이 없다. .backs 는 z-index 0, .avatar 는 1,
 * .memo 는 3 으로 전부 정해져 있어서 DOM 순서로 겹침이 정해지지 않는다.
 */
function dealAppend(slot) {
  const pod = $(`#seats .pod[data-slot="${slot}"]`);
  if (!pod || pod.classList.contains('empty')) return false;
  let backs = pod.querySelector('.backs');
  if (!backs) {
    backs = document.createElement('div');
    backs.className = 'backs';
    pod.appendChild(backs);
  }
  const c = document.createElement('div');
  // 지금 만들어졌으니 지연이 필요 없다. 처음부터 날면 된다.
  c.className = 'card back mini fly';
  backs.appendChild(c);
  return true;
}

function blindSeat(v, kind) {
  const seats = v.seats || [];
  let s = seats.find((x) =>
    String(x.pos || '').split('/').indexOf(kind) >= 0 ||
    String(x.pos || '').indexOf(kind) >= 0
  );

  // 헤즈업에서 BTN/SB 표기가 따로인 경우의 안전망.
  if (!s && kind === 'SB' && seats.length === 2) {
    s = seats.find((x) =>
      String(x.seat) === String(v.button_seat)
    );
  }

  if (!s && kind === 'BB' && seats.length === 2) {
    s = seats.find((x) =>
      String(x.seat) !== String(v.button_seat)
    );
  }

  return s || null;
}

function blindAmount(v, seatObj, kind) {
  if (!seatObj) return 0;

  const nominal = Number(
    ((v.level || {})[kind === 'SB' ? 'sb' : 'bb']) || 0
  );

  // 현재 street 시작 시 사용 가능했던 칩.
  // short-stack 자동 올인이면 nominal보다 작을 수 있다.
  const available =
    Number(seatObj.stack || 0) +
    Number(seatObj.bet || 0);

  return Math.max(0, Math.min(nominal, available));
}

function forcedStartState(v) {
  /*
   * 서버의 decision 화면은 이미 블라인드/안테와
   * 앞선 봇 액션이 적용된 상태다.
   *
   * frameView(... bet=0)으로 이번 스트리트의
   * 모든 일반 투입분을 스택으로 되돌린다.
   */
  const zero = {};
  (v.seats || []).forEach((s) => {
    zero[s.seat] = 0;
  });

  const fv0 = frameView(v, zero, {});
  const bb = blindSeat(v, 'BB');

  /*
   * ante는 seat.bet이 아니라 dead money라
   * frameView가 되돌려주지 못한다.
   *
   * 안테는 참가 인원 전원이 균등 분담한다(서버 runner.post_antes).
   * 서버가 좌석별 실제 납부액(seat.ante)을 준다. 그 필드가 없는 예전
   * 핸드는 실제로 BB 혼자 낸 BB 안테였으므로 BB에 되돌린다.
   */
  const ante =
    Math.max(
      0,
      Math.min(
        Number((v.level || {}).ante || 0),
        Number(v.pot_center || 0)
      )
    );

  const perSeat = {};
  const hasShares = (v.seats || []).some((s) => s.ante !== undefined);
  if (hasShares) {
    (v.seats || []).forEach((s) => {
      const a = Number(s.ante || 0);
      if (a > 0) perSeat[String(s.seat)] = a;
    });
  } else if (bb && ante > 0) {
    perSeat[String(bb.seat)] = ante;
  }

  const seats = (fv0.seats || []).map((s) => {
    let stack = Number(s.stack || 0);

    if (perSeat[String(s.seat)] > 0) {
      stack += perSeat[String(s.seat)];
    }

    return Object.assign({}, s, {
      stack: stack,
      bet: 0,
      in_hand: true,
      allin: false
    });
  });

  return {
    base: Object.assign({}, fv0, {
      seats: seats,
      pot_center: 0,
      pot_total: 0
    }),

    state: {
      seats: seats.map((x) => Object.assign({}, x)),
      potCenter: 0,
      stage: 'preflop',
      boardShown: 0
    },

    ante: ante,
    antes: perSeat
  };
}


function renderForced(base, ss) {
  const bets =
    ss.seats.reduce(
      (a, x) => a + Number(x.bet || 0) + Number(x._antePaid || 0),
      0
    );

  const fv = Object.assign({}, base, {
    seats: ss.seats,
    stage: 'preflop',
    board: [],
    pot_center: ss.potCenter,
    pot_total: ss.potCenter + bets
  });

  renderSeats(fv);
  renderChips(fv, false);
  renderPot(fv);
  renderHero(fv);

  return fv;
}


function makeAnteChip(v, seat, amount) {
  const box = $('#chips');
  if (!box || !amount) return null;

  const {p, side} = chipPosition(v, seat);

  const el =
    document.createElement('div');

  /*
   * 일반 벳과 완전히 같은 .chips / .disc를 쓴다.
   * 별도 scale/translate 애니메이션 없음.
   */
  el.className = 'chips forced-ante' + side;
  el.dataset.seat = String(seat);
  el.style.left = p.x + '%';
  el.style.top = p.y + '%';

  el.innerHTML = chipPileHTML(amount) + amt(amount);

  box.appendChild(el);
  requestAnimationFrame(() => positionRightChips(box));

  return el;
}


function postBlindsThen(v, done, epoch) {
  if (!epochAlive(epoch)) return;

  const sb = blindSeat(v, 'SB');
  const bb = blindSeat(v, 'BB');

  const fs = forcedStartState(v);
  const base = fs.base;
  const ss = fs.state;
  const anteBySeat = fs.antes || {};

  const sbAmt =
    blindAmount(v, sb, 'SB');

  const bbAmt =
    blindAmount(v, bb, 'BB');


  const finish = () => {
    if (!epochAlive(epoch)) return;
    done();
  };


  const postAnte = () => {
    if (!epochAlive(epoch)) return;

    /*
     * 균등 분담 안테: 모든 참가 좌석이 동시에 자기 몫을 낸다.
     * 일반 bet처럼 스택 감소 -> 좌석 앞 칩 표시.
     * ante는 callable bet이 아니므로 st.bet에는 넣지 않는다.
     */
    let total = 0;
    ss.seats.forEach((st) => {
      const share = Number(anteBySeat[String(st.seat)] || 0);
      if (share <= 0) return;
      const paid = Math.min(share, Number(st.stack || 0));
      st.stack = Math.max(0, Number(st.stack || 0) - paid);
      if (st.stack <= 0) st.allin = true;
      st._antePaid = paid;
      total += paid;
    });

    if (total <= 0) {
      postSB();
      return;
    }

    const fv = renderForced(base, ss);
    const chips = [];
    ss.seats.forEach((st) => {
      if (st._antePaid > 0) {
        const chip = makeAnteChip(fv, st.seat, st._antePaid);
        if (chip) chips.push(chip);
      }
      delete st._antePaid;
    });

    if (!chips.length) {
      ss.potCenter += total;
      renderForced(base, ss);
      postSB();
      return;
    }

    /*
     * 평소 BET과 동일하게 좌석 앞 칩을 유지한다.
     * 별도의 70ms -> 중앙 이동 모션은 사용하지 않는다.
     */
    epochTimer(() => {
      if (!epochAlive(epoch)) return;

      ss.potCenter += total;

      chips.forEach((chip) => {
        try {
          chip.remove();
        } catch (e) {}
      });

      renderForced(base, ss);
      postSB();

    }, FORCED_POST_MS, epoch);
  };


  const postBB = () => {
    if (!epochAlive(epoch)) return;

    if (!bb || bbAmt <= 0) {
      finish();
      return;
    }

    /*
     * 일반 액션 재생과 같은 applyEntry를 실제로 재사용한다.
     */
    applyEntry(ss, {
      street: 'preflop',
      seat: bb.seat,
      action: 'bet',
      amount: bbAmt
    });

    renderForced(base, ss);

    epochTimer(
      finish,
      FORCED_POST_MS,
      epoch
    );
  };


  const postSB = () => {
    if (!epochAlive(epoch)) return;

    if (!sb || sbAmt <= 0) {
      postBB();
      return;
    }

    applyEntry(ss, {
      street: 'preflop',
      seat: sb.seat,
      action: 'bet',
      amount: sbAmt
    });

    renderForced(base, ss);

    epochTimer(
      postBB,
      FORCED_POST_MS,
      epoch
    );
  };


  /*
   * 카드 딜
   * -> 덱 제거
   * -> ante (참가 인원 균등 분담)
   * -> SB
   * -> BB
   * -> 실제 프리플랍 액션
   */
  renderForced(base, ss);
  // 게시 순서: 안테(전원 균등) → SB → BB — 서버 runner.post_forced_bets 와 같다.
  postAnte();
}

function dealThen(v, done) {
  const epoch = S.epoch || 0;
  const order = dealOrder(v);
  // 카드 간격: 딜 + 블라인드 게시가 서버의 첫 시계 시작(S.handFirstClockMs)에 맞춰 끝나게 늘이거나 줄인다.
  // 기본 간격으로 돌리면 서버 딜 시간(7.5초)보다 1~1.5초 일찍 끝나 첫 링이 뜰 때까지 화면이 멈춰 보였다.
  const gap = (() => {
    const base = dealMs();
    const first = S.handFirstClockMs;
    if (!first || !order.length) return base;
    const posts = (Number((v.level || {}).ante || 0) > 0 ? 1 : 0) + 2;   // 안테 → SB → BB
    const fixed = SHUFFLE_MS + Math.max(0, DEAL_ANIM - base) + 40 + posts * FORCED_POST_MS;
    const per = (first - serverNow() - fixed) / (order.length * 2);
    return Math.round(Math.max(base * 0.5, Math.min(base * 1.6, per)));
  })();

  if (!order.length) {
    S.dealt = null;
    deckHide(true);
    postBlindsThen(v, done, epoch);
    return;
  }

  /*
   * 카드 딜링 동안은 아직 SB/BB가 칩을 내기 전 화면으로 보인다.
   * 서버 값에는 블라인드/안테가 이미 들어가 있으므로 둘 다 되감아
   * 시각적으로만 게시 전 상태를 만든다.
   */
  // Rewind dead-money antes as well as ordinary bets. frameView alone keeps
  // the already-paid ante pot and stacks, causing the pot to jump backward
  // when postBlindsThen begins its unpaid frame.
  const fv0 = forcedStartState(v).base;

  const draw0 = () => {
    if (!epochAlive(epoch)) return;
    renderSeats(fv0);
    renderChips(fv0, false);
    renderPot(fv0);
    renderHero(fv0);
  };

  const seq = order.concat(order);

  S.dealt = {};
  draw0();
  deckShow();

  let i = 0;
  let ended = false;

  const afterBlinds = () => {
    if (!epochAlive(epoch) || ended) return;

    ended = true;
    S.replayDone = null;

    // 프리플랍 실제 액션 재생은 SB/BB 게시가 끝난 뒤에만 시작.
    done();
  };

  const finishCards = () => {
    if (!epochAlive(epoch) || ended) return;

    S.dealt = null;

    // 마지막 카드 비행이 끝난 뒤 중앙 덱을 먼저 치운다.
    deckHide(true);

    // 그 다음 안테 -> SB -> BB를 FORCED_POST_MS 간격으로 게시한다.
    postBlindsThen(v, afterBlinds, epoch);
  };

  S.replayDone = afterBlinds;

  const next = () => {
    if (!epochAlive(epoch) || ended) return;

    if (i >= seq.length) {
      // 마지막 카드도 비행 애니메이션을 끝까지 보여준다.
      const remain = Math.max(
        0,
        DEAL_ANIM - gap
      ) + 40;

      epochTimer(finishCards, remain, epoch);
      return;
    }

    const slot = seq[i++];

    (S.dealt[slot] = S.dealt[slot] || []).push(
      Math.max(1, performance.now())
    );

    if (slot === fv0.hero_seat) {
      renderHero(fv0);
    } else if (!dealAppend(slot)) {
      draw0();
    }

    epochTimer(next, gap, epoch);
  };

  epochTimer(next, SHUFFLE_MS, epoch);
}

/* ---------------- 가운데 덱 ----------------
 * 카드가 허공에서 생기는 대신, 가운데 덱에서 한 장씩 날아가게 한다.
 * 덱은 표시 전용 엘리먼트다 — 상태도 엔진도 건드리지 않는다.
 */
function deckAnchor(fallbackW, fallbackH) {
  const table = $('#tablewrap');
  const potline = $('#potline');

  if (table && potline) {
    const tr = table.getBoundingClientRect();
    const pr = potline.getBoundingClientRect();

    if (tr.width > 0 && tr.height > 0 &&
        pr.width > 0 && pr.height > 0) {
      return {
        x: (pr.left + pr.right) / 2 - tr.left,

        // POT + 보조문구 전체의 하단에서 충분히 떨어뜨린다.
        // 덱 높이 31px의 중심 좌표.
        y: pr.bottom - tr.top + 40
      };
    }
  }

  return {
    x: (fallbackW || 0) / 2,
    y: (fallbackH || 0) * 0.62
  };
}

function positionDeck() {
  const d = $('#deck');
  const table = $('#tablewrap');

  if (!d || !table) return;

  const tr = table.getBoundingClientRect();
  const p = deckAnchor(tr.width, tr.height);

  d.style.left = p.x + 'px';
  d.style.top = p.y + 'px';
}

function deckShow() {
  const d = $('#deck');
  if (!d) return;

  // 고정 %가 아니라 현재 POT 표시의 실제 화면 위치를 기준으로 잡는다.
  positionDeck();

  // 새 핸드 셔플이 실제로 시작됐으므로 이제 일반 deckHide를 허용한다.
  S.keepDeck = false;

  d.innerHTML = backHTML('mini') + backHTML('mini') + backHTML('mini');
  d.hidden = false;
  d.classList.remove('shuffle');
  void d.offsetWidth;              // 애니메이션 재시작
  d.classList.add('shuffle');
}
function deckHide(force) {
  const d = $('#deck');
  if (!d) return;

  // 결과 카드 수거가 끝난 뒤 다음 핸드 셔플 전까지는
  // 중앙 덱을 화면에서 유지한다.
  if (S.keepDeck && !force) return;

  d.hidden = true;
  d.classList.remove('shuffle');
}

/* ---------------- 말풍선 ---------------- */
/* 진행 중인 연출을 끊는다. **응답이 올 때마다 반드시 먼저 불러야 한다.**
 *
 * 예전에는 핸드 번호가 바뀔 때만(clearBubbles) 타이머를 정리했다. 그래서
 * 봇 액션 재생이 끝나기 전에 히어로가 액션을 누르면 새 응답의 재생 체인과
 * 예전 체인이 **동시에** 돌았다. 둘이 각자의 bets/folded 를 들고 drawFrame 을
 * 불러서 칩과 말풍선이 뒤섞였다. 화면이 깨지는 원인이 이것이었다.
 *
 * folding 도 같이 비운다. 폴드 모션을 지우는 타이머가 S.timers 에 있어서
 * 그것까지 취소되면 그 좌석이 영구히 '사라지는 중' 상태로 남는다.
 */
function epochAlive(epoch) {
  return (S.epoch || 0) === epoch;
}

function epochTimer(fn, ms, epoch) {
  const id = setTimeout(() => {
    if (!epochAlive(epoch)) return;
    fn();
  }, ms);
  S.timers.push(id);
  return id;
}

function stopReplay() {
  S.timers.forEach(clearTimeout); S.timers = [];
  S.replayDone = null;
  S.queuedAction = null;   // 응답이 왔으면 그 예약은 이미 의미가 없다
  S.dealt = null;          // 딜링 중에 끊겼으면 카드를 전부 보이는 상태로 되돌린다
  // folding 은 건드리지 않는다. 진행 중인 폴드 모션은 응답이 와도 끝까지 간다
  // (정리 타이머가 S.foldTimers 에 따로 있어서 취소되지 않는다).
}

function clearBubbles() {
  stopReplay();
  document.querySelectorAll('.bubble').forEach((b) => b.remove());
  document.querySelectorAll('#seats .pod.bubble-front').forEach((p) =>
    p.classList.remove('bubble-front'));
}
function actionText(e) {
  const t = ACT[e.action] || e.action;
  return (
    e.action === 'bet' ||
    e.action === 'raise' ||
    e.action === 'allin'
  ) && e.amount
    ? `${t} ${fmt(e.amount)}`
    : t;
}
/* 폴드 모션.
 *
 * renderSeats 는 프레임마다 #seats 를 통째로 다시 그린다. 그래서 .backs.out
 * 엘리먼트가 매번 새로 만들어지고, **CSS 애니메이션이 그때마다 처음부터
 * 다시 시작한다.** 그게 '버벅이다 사라지는' 증상이었다. 액션 간격이 짧아질수록
 * 다시 그리는 횟수가 늘어 더 눈에 띈다.
 *
 * 시작 시각을 들고 있다가 음수 animation-delay 로 경과분만큼 건너뛴다.
 * 엘리먼트가 새로 만들어져도 모션은 이어진 자리에서 계속된다.
 *
 * 정리 타이머는 S.timers 가 아니라 따로 둔다. stopReplay 가 재생 타이머를
 * 취소할 때 같이 취소되면 그 좌석이 영구히 '사라지는 중' 으로 남는다.
 */
const FOLD_ANIM = animMs('--fold-anim', 550);
function foldDelay(t0) {
  const el = Math.min(FOLD_ANIM, Math.max(0, performance.now() - t0));
  return (-el).toFixed(0) + 'ms';
}
function markFold(seat) {
  if (S.folding[seat]) return;            // 이미 도는 모션을 되감지 않는다
  S.folding[seat] = performance.now();
  S.foldTimers.push(setTimeout(() => { delete S.folding[seat]; }, FOLD_ANIM + 150));
}
function resetFolding() {
  S.foldTimers.forEach(clearTimeout); S.foldTimers = [];
  S.folding = {};
}

function bubbleAt(seat, e) {
  const pod = document.querySelector(`.pod[data-slot="${seat}"]`);
  if (!pod) return;
  const b = document.createElement('div');
  b.className = 'bubble' + (e.action === 'fold' ? ' fold' : '');
  b.textContent = actionText(e);
  pod.classList.add('bubble-front');
  pod.appendChild(b);
}

/* ---------------- 봇 액션 순차 재생 ----------------
 * 규칙을 다시 계산하지 않는다. 중간 프레임은 서버가 준 숫자들의 산술일 뿐이다.
 *   로그의 amount = 그 액션 뒤 그 좌석의 '이번 스트리트 총 투입액' (runner.py:122-126)
 *   한 스트리트 안에서 stack + bet 는 보존되므로  stack_i = 최종stack + 최종bet - bet_i
 *   pot_i = pot_center + Σ bet_i        (pot_center 는 스트리트 안에서 불변)
 * 마지막에는 반드시 서버 응답 그대로 다시 그린다. 중간은 연출, 최종은 진실.
 */
function baseBets(v, hasPrev) {
  const b = {};
  (v.seats || []).forEach((s) => { b[s.seat] = s.bet || 0; });
  if (hasPrev && S.prevBets) {
    Object.keys(S.prevBets).forEach((k) => { b[k] = S.prevBets[k]; });
    return b;
  }
  // 새 핸드/새 스트리트: 이번에 액션한 좌석만 액션 전 값으로 되돌린다.
  // 프리플랍은 블라인드가 로그보다 먼저 들어가 있으므로 그 값, 그 외는 0.
  const lv = v.level || {};
  (v.log || []).forEach((e) => {
    const st = (v.seats || []).find((x) => x.seat === e.seat);
    const pos = st ? st.pos : null;
    b[e.seat] = (v.stage === 'preflop')
      ? (pos === 'SB' ? (lv.sb || 0) : pos === 'BB' ? (lv.bb || 0) : 0)
      : 0;
  });
  return b;
}

/* 이 프레임 시점의 뷰를 만든다. 그리지는 않는다 —
 * 딜링은 프레임이 내내 같아서 한 번만 만들어 재사용한다. */
function frameView(v, bets, folded) {
  // allin 도 그 프레임 기준으로 다시 판정한다. v.seats 의 allin 은 **재생이 다
  // 끝난 뒤**의 상태라, 그대로 쓰면 아직 올인하지 않은 좌석에 ALL-IN 배지가
  // 미리 떴다 (칩과 폴드는 이미 프레임 기준으로 다시 계산하고 있었다).
  const seats = (v.seats || []).map((s) => {
    const st = s.stack + (s.bet || 0) - (bets[s.seat] || 0);
    return Object.assign({}, s, {
      bet: bets[s.seat] || 0,
      in_hand: !folded[s.seat],
      stack: st,
      allin: st <= 0 && !folded[s.seat] &&
        ((bets[s.seat] || 0) > 0 || (s.ante || 0) > 0),
    });
  });
  const sum = seats.reduce((a, s) => a + (s.bet || 0), 0);
  return Object.assign({}, v, { seats: seats,
                                pot_total: (v.pot_center || 0) + sum });
}

function drawFrame(v, bets, folded) {
  const fv = frameView(v, bets, folded);
  renderSeats(fv); renderChips(fv, false); renderPot(fv); renderHero(fv);
}

function finalFrame(v) {
  // 보드는 다음 시계 시작보다 먼저 깔리므로 재생이 HERO 차례보다 먼저 끝날 수 있다.
  // HERO 버튼은 서버가 정한 차례 시각(bot_ready_at_ms)에 띄운다 — 그 전 액션은 서버가 거절한다.
  if (v && v.type === 'decision' && S.timingOn && S.botReadyAtMs && serverNow() < S.botReadyAtMs - 20) {
    const ep = S.epoch || 0;
    S.timers.push(setTimeout(() => { if (epochAlive(ep)) finalFrame(v); }, S.botReadyAtMs - serverNow()));
    return;
  }
  renderActions(v);
  // clearBubbles -> stopReplay 가 예약을 지우므로 먼저 챙겨둔다.
  // stopReplay 가 지우는 이유는 '응답이 왔을 때' 를 위한 것이고,
  // 여기는 '재생이 끝났을 때' 라 의미가 반대다.
  const q = S.queuedAction;
  clearBubbles();
  renderSeats(v); renderPot(v); renderHero(v);
  const bets = {};
  (v.seats || []).forEach((s) => { bets[s.seat] = s.bet || 0; });
  S.prevBets = bets;
  renderLogLine(v);              // 재생이 끝났으니 이제 글로도 보여준다
  S.queuedAction = q;
  flushQueued();                 // 재생 중에 눌러둔 히어로 액션
}

function fullActionLog(v) {
  if (!v) return [];

  // result.log는 핸드 전체 로그.
  if (v.type === 'result') {
    return (v.log || []).slice();
  }

  // decision은 완료된 street + 현재 street를 연결.
  const prior = (v.prior_log || []).slice();

  const current = (v.log || []).map((e) =>
    Object.assign({}, e, {
      street: e.street || v.stage
    })
  );

  return prior.concat(current);
}

function actualLastStreet(v) {
  const log = fullActionLog(v);

  // result의 v.stage를 믿지 않고 실제 마지막 액션의 street를 사용.
  for (let i = log.length - 1; i >= 0; i--) {
    if (log[i] && log[i].street) {
      return log[i].street;
    }
  }

  return v && v.stage ? v.stage : 'preflop';
}

function actionIdentity(e) {
  if (!e) return '';

  return [
    String(e.street || ''),
    String(e.seat === undefined ? '' : e.seat),
    String(e.action || ''),
    String(Number(e.amount || 0))
  ].join('|');
}

function unseenActionTail(prev, next) {
  const before = fullActionLog(prev);
  const after = fullActionLog(next);

  /*
   * 서버가 street 전환 때 log -> prior_log로 옮기거나
   * 배열 구성을 다시 만들어도 길이 자체는 믿지 않는다.
   *
   * 이전 화면 로그의 suffix와 새 로그의 prefix가
   * 실제 액션 내용으로 일치하는 가장 긴 구간을 찾는다.
   */
  const max = Math.min(before.length, after.length);
  let overlap = 0;

  outer:
  for (let k = max; k >= 0; k--) {
    for (let i = 0; i < k; i++) {
      const a = before[before.length - k + i];
      const b = after[i];

      if (actionIdentity(a) !== actionIdentity(b)) {
        continue outer;
      }
    }

    overlap = k;
    break;
  }

  return after.slice(overlap);
}

function playDecisionTail(prev, v, resumeAt = null) {
  if (!prev ||
      prev.type !== 'decision' ||
      prev.hand_no !== v.hand_no) {
    return false;
  }

  const tail = unseenActionTail(prev, v);

  const ss = {
    seats: (prev.seats || []).map((x) => Object.assign({}, x)),
    potCenter: prev.pot_center || 0,
    stage: prev.stage,
    boardShown: (prev.board || []).length
  };

  function currentView() {
    const bets = ss.seats.reduce(
      (a, x) => a + (x.bet || 0),
      0
    );

    return Object.assign({}, v, {
      seats: ss.seats,
      stage: ss.stage,
      board: (v.board || []).slice(0, ss.boardShown),
      pot_center: ss.potCenter,
      pot_total: ss.potCenter + bets
    });
  }

  function renderCurrent(streetChanged) {
    const fv = currentView();

    renderSeats(fv);
    renderChips(fv, !!streetChanged);
    renderBoard(fv);
    renderPot(fv);
    renderHero(fv);
  }

  function enterStreet(street) {
    if (!street || street === ss.stage) return;

    /*
     * 반드시 이전 street 액션을 전부 본 뒤:
     * 1. 테이블 위 칩을 pot으로 넣고
     * 2. bet을 0으로 만들고
     * 3. 새 board를 공개한다.
     */
    ss.potCenter += ss.seats.reduce(
      (a, x) => a + (x.bet || 0),
      0
    );

    ss.seats.forEach((x) => {
      x.bet = 0;
    });

    ss.stage = street;

    if (BOARD_AT[street] !== undefined) {
      ss.boardShown = BOARD_AT[street];
    }

    renderCurrent(true);

    $('#logline').innerHTML =
      '<span class="cur">' +
      (STREET[ss.stage] || ss.stage) +
      '</span> —';
  }

  let i = resumeAt === null ? 0 : seekActionTail(ss, tail, resumeAt);
  if (resumeAt !== null && i === tail.length && ss.stage !== v.stage &&
      Number((S.streetSchedule || {})[v.stage] || 0) <= resumeAt) {
    applyEntry(ss, {street: v.stage});
  }
  if (resumeAt !== null) snapshotPaint(() => renderCurrent(false));
  let finished = false;

  const finish = () => {
    if (finished) return;
    finished = true;
    finalFrame(v);
  };

  S.replayDone = finish;

  const playEntry = (e) => {
    const mine = e.seat === v.hero_seat;
    if (!mine && schedWait(e, () => playEntry(e))) return;

    if (e.action === 'fold' && !mine) {
      markFold(e.seat);
    }

    applyEntry(ss, e);

    /*
     * 히어로 액션은 클릭 순간 previewHeroAction()에서 이미 보여줬다.
     * 서버가 확정한 값만 내부 상태에 적용하고 기다리지 않는다.
     */
    if (mine) {
      S.timers.push(setTimeout(next, 0));
      return;
    }

    // 봇 액션은 하나도 생략하지 않고 화면에 그린다.
    renderCurrent(false);
    bubbleAt(e.seat, e);

    S.timers.push(
      setTimeout(next, terminalFold(ss, e) ? 0 : schedPace(e, paceMs(e)))
    );
  };

  const next = () => {
    if (i >= tail.length) {
      /*
       * 새 street의 첫 액션이 HERO라 로그에 새 액션이 없어도
       * 여기서만 board를 연다.
       */
      if (ss.stage !== v.stage) {
        if (resumeAt !== null && resumeStreetWait(v.stage, next)) return;
        enterStreet(v.stage);
        S.timers.push(setTimeout(finish, resumeAt === null ? 360 : 0));
      } else {
        finish();
      }

      return;
    }

    const e = tail[i];
    const targetStreet = e.street || ss.stage;

    if (targetStreet !== ss.stage) {
      if (resumeAt !== null && resumeStreetWait(targetStreet, next)) return;
      i++;
      enterStreet(targetStreet);

      // 보드를 먼저 확인한 뒤 해당 street 첫 액션.
      S.timers.push(
        setTimeout(() => playEntry(e), resumeAt === null ? 360 : 0)
      );

      return;
    }

    i++;
    playEntry(e);
  };

  next();
  return true;
}

function playSequence(v, entries, streetChanged) {
  const bets = baseBets(v, !streetChanged && S.handNo === v.hand_no);
  const folded = {};
  (v.seats || []).forEach((s) => { if (!s.in_hand) folded[s.seat] = 1; });
  entries.forEach((e) => { if (e.action === 'fold') delete folded[e.seat]; });

  // 히어로 자신의 액션은 이미 본 것이다. 거기까지는 즉시 반영하고 그 뒤부터 재생한다.
  let from = 0;
  entries.forEach((e, i) => { if (e.seat === v.hero_seat) from = i + 1; });
  for (let i = 0; i < from; i++) {
    const e = entries[i];
    if (e.action === 'fold') folded[e.seat] = 1;
    else if (e.action !== 'check') bets[e.seat] = e.amount || bets[e.seat] || 0;
  }

  const rest = entries.slice(from).filter((e) => e.seat !== v.hero_seat);
  if (!rest.length) { finalFrame(v); return; }

  drawFrame(v, bets, folded);
  S.replayDone = () => finalFrame(v);
  let i = 0;
  (function next() {
    if (i >= rest.length) { finalFrame(v); return; }
    if (schedWait(rest[i], next)) return;
    const e = rest[i++];
    if (e.action === 'fold') { folded[e.seat] = 1; markFold(e.seat); }
    else if (e.action !== 'check') bets[e.seat] = e.amount || bets[e.seat] || 0;
    drawFrame(v, bets, folded);
    bubbleAt(e.seat, e);
    const aliveNow = (v.seats || []).filter((s) => !folded[s.seat]).length;
    S.timers.push(setTimeout(next,
      (e.action === 'fold' && aliveNow <= 1) ? 0 : schedPace(e, paceMs(e))));
  })();
}

/* ---------------- 관전 재생 ----------------
 * 히어로가 폴드하면 서버는 남은 진행을 한 번에 끝내고 결과만 돌려준다.
 * 그 결과의 log 가 핸드 전체 기록(full_log: street/seat/action/amount)이므로,
 * 아직 화면에 안 나온 뒷부분을 여기서 순서대로 재생한다.
 * **엔진을 다시 돌리지 않는다.** 서버가 준 숫자만 산술로 전개한다.
 *
 * 이미 보여준 개수 = 마지막 decision 뷰의 prior_log + log 길이.
 * prior_log 는 '완료된 스트리트'만 담고 현재 스트리트는 log 에 있어 겹치지 않는다
 * (session.py:234,325,669).
 */
const BOARD_AT = { preflop: 0, flop: 3, turn: 4, river: 5 };

/* 새 스트리트/히어로 액션 뒤의 화면 호흡.
 * 서버는 현재 모션의 ACK를 받기 전에는 다음 봇 판단을 시작하지 않는다. */
const STREET_OPEN_PAUSE = 800;
const HERO_ACTION_PAUSE = 800;

function terminalFold(ss, e) {
  return !!(ss && e && e.action === 'fold' &&
    (ss.seats || []).filter((x) => x.in_hand).length <= 1);
}

function applyEntry(ss, e) {
  if (e.street && e.street !== ss.stage) {
    // 스트리트가 끝났다 — 칩을 팟으로 넣고 베팅을 접는다
    ss.potCenter += ss.seats.reduce((a, x) => a + (x.bet || 0), 0);
    ss.seats.forEach((x) => { x.bet = 0; });
    ss.stage = e.street;
    if (BOARD_AT[e.street] !== undefined) ss.boardShown = BOARD_AT[e.street];
  }
  const st = ss.seats.find((x) => x.seat === e.seat);
  if (!st) return;
  if (e.action === 'fold') { st.in_hand = false; return; }
  if (e.action === 'check') return;
  // 로그의 amount = 그 액션 뒤 그 좌석의 '이번 스트리트 총 투입액' (runner.py:122-126)
  const add = Math.max(0, (e.amount || 0) - (st.bet || 0));
  st.stack = Math.max(0, (st.stack || 0) - add);
  st.bet = e.amount || 0;
  if (st.stack === 0) st.allin = true;
}

/* 예전에는 화면이 다음 차례를 추측해 링을 먼저 켰다(predictNextActor). 그 추측이
 * 서버의 진짜 차례와 어긋나면 링이 두 번 켜지고 서로 지웠다. 지금은 링 구간을
 * 서버가 정한 clock_started 로만 장부(seatRings)에 넣는다 — 추측 링은 없다. */

function heroRequestEntry(v, action, amount) {
  if (!v || v.type !== 'decision' || action === null) return null;
  const me = (v.seats || []).find((x) => x.seat === v.hero_seat);
  if (!me) return null;

  let target = me.bet || 0;
  if (action === 'call') {
    target += Number((v.legal || {}).call || 0);
  } else if (action === 'bet' || action === 'raise') {
    target = Number(amount || target);
  } else if (action === 'allin') {
    const rz = (v.legal || {}).raise;
    target = rz && rz.max_to !== undefined
      ? Number(rz.max_to)
      : (me.bet || 0) + (me.stack || 0);
  } else if (action === 'fold' || action === 'check') {
    target = 0;
  }

  return {
    street: v.stage,
    seat: v.hero_seat,
    action: action,
    amount: Math.max(0, Number(target || 0))
  };
}

function replaceHeroReplay(ss, shownLog, base, action, amount) {
  ss.seats = (base.seats || []).map((x) => Object.assign({}, x));
  ss.potCenter = base.pot_center || 0;
  shownLog.splice(0, shownLog.length, ...fullActionLog(base));
  const accepted = heroRequestEntry(base, action, amount);
  if (accepted) { applyEntry(ss, accepted); shownLog.push(accepted); }
}

function renderSpectate(base, res, ss) {
  const bets = ss.seats.reduce((a, x) => a + (x.bet || 0), 0);
  const fv = Object.assign({}, base, {
    seats: ss.seats, stage: ss.stage,
    board: (res.board || []).slice(0, ss.boardShown),
    pot_center: ss.potCenter, pot_total: ss.potCenter + bets,
  });
  renderSeats(fv); renderChips(fv, false); renderBoard(fv);
  renderPot(fv); renderHero(fv);
  // '관전 중' 은 히어로가 접었을 때만 쓴다. 히어로가 아직 핸드에 남아 있는데
  // 이 표기가 뜨면 재생이 시작되기도 전에 '봇들이 다 접어서 끝났다'가 드러난다.
  $('#logline').innerHTML = '<span class="cur">' +
    (STREET[ss.stage] || ss.stage) + '</span>' + (S.spectating ? ' 관전 중' : '');
}

function spectateTail(res, resumeAt = null) {
  const base = S.view0;

  if (!base ||
      base.type !== 'decision' ||
      base.hand_no !== res.hand_no) {
    return false;
  }

  const tail = unseenActionTail(base, res);

  if (!tail.length) {
    return false;
  }

  const ss = {
    seats: (base.seats || []).map((x) => Object.assign({}, x)),
    potCenter: base.pot_center || 0,
    stage: base.stage,
    boardShown: (base.board || []).length
  };

  const full = fullActionLog(res);

  const mine = full.filter(
    (e) => e.seat === res.hero_seat
  );

  S.spectating =
    mine.length > 0 &&
    mine[mine.length - 1].action === 'fold';

  /*
   * 내가 폴드한 뒤라면 관전 중이라는 정보만 남긴다.
   * 내가 살아 있는데 상대 폴드로 끝나는 경우에는
   * '진행 중…'으로 액션바를 덮지 않는다.
   */
  if (S.spectating) {
    $('#mainrow').innerHTML =
      '<div class="wait quiet">관전 중…</div>';
  }

  closeRaise();
  clearBubbles();

  function currentView() {
    const bets = ss.seats.reduce(
      (a, x) => a + (x.bet || 0),
      0
    );

    return Object.assign({}, base, {
      seats: ss.seats,
      stage: ss.stage,
      board: (res.board || []).slice(0, ss.boardShown),
      pot_center: ss.potCenter,
      pot_total: ss.potCenter + bets
    });
  }

  function renderCurrent(streetChanged) {
    const fv = currentView();

    renderSeats(fv);
    renderChips(fv, !!streetChanged);
    renderBoard(fv);
    renderPot(fv);
    renderHero(fv);

    $('#logline').innerHTML =
      '<span class="cur">' +
      (STREET[ss.stage] || ss.stage) +
      '</span>' +
      (S.spectating ? ' 관전 중' : '');
  }

  function enterStreet(street) {
    if (!street || street === ss.stage) return;

    ss.potCenter += ss.seats.reduce(
      (a, x) => a + (x.bet || 0),
      0
    );

    ss.seats.forEach((x) => {
      x.bet = 0;
    });

    ss.stage = street;

    if (BOARD_AT[street] !== undefined) {
      ss.boardShown = BOARD_AT[street];
    }

    renderCurrent(true);
  }

  let i = resumeAt === null ? 0 : seekActionTail(ss, tail, resumeAt);
  if (resumeAt !== null) snapshotPaint(() => renderCurrent(false));
  let finished = false;

  const finish = () => {
    if (finished) return;
    finished = true;

    // 쇼다운 공개 때 서버의 '팟 지급 후 스택'을 먼저 보여주면
    // 보드가 나오기도 전에 승자를 스택으로 알 수 있다.
    // 마지막 액션 직후, 팟 지급 전 프레임을 따로 보관한다.
    S.showdownFrame = currentView();

    finishResult(res, resumeAt);
  };

  S.replayDone = finish;

  const playEntry = (e) => {
    const mine = e.seat === res.hero_seat;
    if (!mine && schedWait(e, () => playEntry(e))) return;

    if (e.action === 'fold' && !mine) {
      markFold(e.seat);
    }

    applyEntry(ss, e);

    if (mine) {
      S.timers.push(setTimeout(next, 0));
      return;
    }

    renderCurrent(false);
    bubbleAt(e.seat, e);

    S.timers.push(
      setTimeout(next, schedPace(e, paceMs(e)))
    );
  };

  const next = () => {
    if (i >= tail.length) {
      finish();
      return;
    }

    const e = tail[i];
    const targetStreet = e.street || ss.stage;

    if (targetStreet !== ss.stage) {
      if (resumeAt !== null && resumeStreetWait(targetStreet, next)) return;
      i++;
      enterStreet(targetStreet);

      S.timers.push(
        setTimeout(() => playEntry(e), resumeAt === null ? 360 : 0)
      );

      return;
    }

    i++;
    playEntry(e);
  };

  next();
  return true;
}

/* ---------------- 액션 로그 한 줄 ---------------- */
function renderLogLine(v) {
  const all = fullActionLog(v);
  const stage = actualLastStreet(v);

  const hasStreet =
    all.some((e) => e && e.street);

  const rows = hasStreet
    ? all.filter((e) =>
        !e.street || e.street === stage)
    : (v.log || []);

  const txt = rows.map((e) => {
    const who =
      e.seat === v.hero_seat
        ? '나'
        : (e.seat + '번');

    return who + ' ' + actionText(e);
  }).join(' → ');

  $('#logline').innerHTML =
    '<span class="cur">' +
    (STREET[stage] || stage) +
    '</span> ' +
    (txt || '—');
}

/* ---------------- 액션 바 ---------------- */
function btn(id, label, sub, fn) {
  const b = document.createElement('button');
  b.type = 'button'; b.id = id;
  b.innerHTML = label + (sub ? `<span class="sub">${sub}</span>` : '');
  b.addEventListener('click', fn);
  return b;
}

function renderActions(v) {
  closeRaise();

  const row = $('#mainrow');
  row.innerHTML = '';
  const lg = v.legal || {};
  if (lg.fold) row.appendChild(btn('bFold', '폴드', '', () => send('fold', 0)));
  if (lg.check) row.appendChild(btn('bCheck', '체크', '', () => send('check', 0)));
  if (lg.call !== null && lg.call !== undefined) {
    row.appendChild(btn('bCall', lg.call_is_allin ? 'ALL-IN' : '콜',
      fmt(lg.call), () => send('call', 0)));
  }
  const rz = lg.raise;
  if (rz) {
    if (rz.allin_only) {
      row.appendChild(btn('bRaise', 'ALL-IN', fmt(rz.max_to), () => send('allin', 0)));
    } else {
      row.appendChild(btn('bRaise', rz.kind === 'bet' ? '벳' : '레이즈',
        `${fmt(rz.min_to)} ~ ${fmt(rz.max_to)}`, () => openRaise(v)));
    }
  }
  row.hidden = false;
  if (!row.children.length) {
    row.innerHTML = '<div class="wait">액션 없음</div>';
  }

  // 내 차례의 액션창만 아래에서 살짝 올라온다.
  // actionbar 자체는 flex layout 밖의 고정 dock라 테이블/배경 좌표는 변하지 않는다.
  const bar = $('#actionbar');
  if (bar) {
    bar.classList.remove('turn-open');
    void bar.offsetWidth;
    bar.classList.add('turn-open');
  }

  // 딜/앞선 봇 액션 재생이 끝나 실제 액션창이 보인 시점부터 15초를 센다.
  armActionClock(v);
}

/* --- 레이즈 패널. 금액은 전부 raise-to(이번 스트리트 총 투입 목표) --- */
function openRaise(v) {
  const rz = v.legal.raise;
  const me = (v.seats || []).find((s) => s.hero) || { bet: 0 };
  const P = v.pot_total, C = v.to_call, L = me.bet + C;
  const clamp = (x) => Math.max(rz.min_to, Math.min(rz.max_to, Math.round(x)));
  // 팟 비율 레이즈: 콜한 뒤의 팟(P+C)의 f 배를 얹는다
  const byPot = (f) => clamp(Math.round((L + f * (P + C)) / 100) * 100);

  const panel = $('#raisepanel');
  panel.hidden = false;
  $('#mainrow').hidden = true;
  $('#rrange').textContent = `${fmt(rz.min_to)} ~ ${fmt(rz.max_to)} raise-to`;

  const sl = $('#rslider');
  sl.min = 0; sl.max = 1000; sl.step = 1;
  const toVal = (p) => clamp(Math.round((rz.min_to + (rz.max_to - rz.min_to) * p / 1000) / 100) * 100);
  const toPos = (x) => rz.max_to === rz.min_to ? 1000
    : Math.round((x - rz.min_to) / (rz.max_to - rz.min_to) * 1000);

  let cur = rz.min_to;
  function set(x, movePos) {
    cur = clamp(x);
    $('#ramtval').textContent = fmt(cur);
    $('#rnum').value = cur;
    if (movePos !== false) sl.value = toPos(cur);
  }
  sl.oninput = () => set(toVal(Number(sl.value)), false);
  $('#rnum').oninput = () => {
    const x = Number($('#rnum').value);
    if (!isNaN(x)) { cur = clamp(x); $('#ramtval').textContent = fmt(cur); sl.value = toPos(cur); }
  };
  $('#rnum').onblur = () => set(Number($('#rnum').value) || rz.min_to);

  const pres = $('#rpresets');
  pres.innerHTML = '';
  const items = [['최소', rz.min_to], ['½팟', byPot(0.5)], ['팟', byPot(1)],
                 ['올인', rz.max_to]];
  const seen = {};
  items.forEach(([label, val]) => {
    if (seen[val] && label !== '올인') return;
    seen[val] = 1;
    pres.appendChild(btn('', label, fmt(val), () => set(val)));
  });

  const confirm = () => {
    closeRaise();
    // 상한이면 'allin' 으로 보낸다. 엔진이 스스로 올인 목표를 계산하므로
    // 반올림 때문에 1칩이 어긋날 일이 없다.
    if (cur >= rz.max_to) send('allin', 0);
    else send(rz.kind, cur);
  };
  $('#rok').onclick = confirm;
  // 금액 칸에서 엔터 = 확인. onblur 를 기다리면 값이 확정되기 전에 나가므로
  // 여기서 먼저 확정한다. 패널은 confirm 이 닫는다.
  $('#rnum').onkeydown = (e) => {
    if (e.key !== 'Enter') return;
    e.preventDefault();
    set(Number($('#rnum').value) || rz.min_to);
    confirm();
  };
  $('#rcancel').onclick = closeRaise;
  set(rz.min_to);
}
function closeRaise() { $('#raisepanel').hidden = true; $('#mainrow').hidden = false; }

function tableMoveNote(v) {
  return ((v && v.notes) || []).find((n) =>
    String(n || '').indexOf('자리 이동') >= 0
  ) || null;
}

function showTableMove(note, seat, done) {
  clearTimeout(S.autoTimer);
  S.autoTimer = null;

  const clean =
    String(note || '테이블이 변경되었습니다.')
      .replace(/^🔄\s*/, '');

  const seatText =
    (seat !== null && seat !== undefined)
      ? `<div class="sub" style="margin-top:8px">새 좌석 S${seat}</div>`
      : '';

  showOverlay(
    `<h2>테이블 이동</h2>` +
    `<div class="sub">${esc(clean)}</div>` +
    seatText +
    `<div class="actions">` +
    `<button type="button" id="bMoveOk">확인</button>` +
    `</div>`
  );

  $('#bMoveOk').addEventListener('click', () => {
    hideOverlay();
    if (done) done();
  });
}

/* ---------------- 결과 / 종료 화면 ---------------- */
function seatName(v, s) {
  const p = (v.pos || {})[String(s)];
  const me = String(s) === String(v.hero_seat);
  return (me ? '나' : s + '번') + (p ? `(${p})` : '');
}

function resultCardSeatName(v, s) {
  const label = seatName(v, s);
  if (String(s) === String(v.hero_seat)) return label;
  const name = (v.seat_names || {})[String(s)];
  const pid = (v.seat_pid || {})[String(s)];
  const nick = name || (pid !== undefined && pid !== null ? botName(pid) : '');
  return esc(label) + (nick ? ' · ' + esc(nick) : '');
}

const RUNOUT_HOLD = 2000;
const RESULT_HOLD = 2000;

const COLLECT_MS = 430;

function collectCards(done) {
  const epoch = S.epoch || 0;
  const deck = $('#deck');

  const safeDone = () => {
    if (!epochAlive(epoch)) return;
    done();
  };

  if (!deck) {
    safeDone();
    return;
  }

  S.keepDeck = true;

  deck.innerHTML =
    backHTML('mini') +
    backHTML('mini') +
    backHTML('mini');

  positionDeck();

  deck.hidden = false;
  deck.classList.remove('shuffle');

  const dr = deck.getBoundingClientRect();
  const targetX = dr.left + dr.width / 2;
  const targetY = dr.top + dr.height / 2;

  const cards = Array.from(
    document.querySelectorAll(
      '#herocards .card, #seats .backs .card, #board .card:not(.slot)'
    )
  ).filter((el) => {
    const r = el.getBoundingClientRect();
    return r.width > 0 && r.height > 0;
  });

  if (!cards.length) {
    epochTimer(safeDone, 70, epoch);
    return;
  }

  cards.forEach((el, i) => {
    const r = el.getBoundingClientRect();

    const dx =
      targetX - (r.left + r.width / 2);

    const dy =
      targetY - (r.top + r.height / 2);

    el.animate([
      {
        translate: '0px 0px',
        scale: '1',
        opacity: 1
      },
      {
        translate: `${dx}px ${dy}px`,
        scale: '.25',
        opacity: 0
      }
    ], {
      duration: COLLECT_MS,
      delay: Math.min(i * 10, 80),
      easing: 'cubic-bezier(.45,.05,.75,.25)',
      fill: 'forwards'
    });
  });

  epochTimer(
    safeDone,
    COLLECT_MS + 110,
    epoch
  );
}

function runoutThen(res, done) {
  const epoch = S.epoch || 0;

  if (!res.showdown || !(res.board || []).length) {
    done();
    return;
  }

  const fv = revealView(res, false);

  if (!fv) {
    done();
    return;
  }

  const target =
    Math.min(5, (res.board || []).length);

  let shown = Math.min(
    target,
    S.boardLen ||
      ((S.showdownFrame && S.showdownFrame.board) || []).length ||
      ((S.view0 && S.view0.board) || []).length
  );

  const seq = [];

  if (shown < 3 && target >= 3) seq.push(3);
  if (shown < 4 && target >= 4) seq.push(4);
  if (shown < 5 && target >= 5) seq.push(5);

  if (!seq.length) {
    done();
    return;
  }

  let i = 0;

  const showNext = () => {
    if (!epochAlive(epoch)) return;

    const n = seq[i++];

    const v2 = Object.assign({}, fv, {
      board: (res.board || []).slice(0, n)
    });

    renderSeats(v2);
    renderChips(v2, false);
    renderBoard(v2);
    renderPot(v2);
    renderHero(v2);

    // 홀카드는 S.reveal에 남아 있으므로 열린 채로 보드가 진행된다.
    $('#mainrow').innerHTML =
      '<div class="wait">쇼다운</div>';

    if (i >= seq.length) {
      epochTimer(done, RUNOUT_HOLD, epoch);
    } else {
      epochTimer(showNext, RUNOUT_HOLD, epoch);
    }
  };

  if (shown === 0) {
    showNext();
  } else {
    epochTimer(showNext, RUNOUT_HOLD, epoch);
  }
}

function finishResult(v, resumeAt = null) {
  clearBubbles();

  // 보드/홀카드 공개 완료 전에는 결과를 스포일러하지 않는다.
  S.winners = null;
  S.awards = null;
  S.bestFive = null;

  const showWinner = () => {
    S.awards = potAwards(v);
    S.winners = {};

    Object.keys(S.awards || {}).forEach((s) => {
      S.winners[String(s)] = 1;
    });

    S.bestFive = v.best_five || {};

    finishResult2(v);
  };

  // A completed snapshot shows the existing result immediately. Pending
  // scheduled actions still finish with the normal showdown/runout sequence.
  if (resumeAt !== null && (!S.botReadyAtMs || resumeAt >= S.botReadyAtMs)) {
    snapshotPaint(showWinner);
    return;
  }

  if (v.allin_show) {
    // 올인콜 -> 홀카드 공개 -> 보드 런아웃 -> 팟별 결과 표시
    revealShowdown(
      v,
      () => runoutThen(v, showWinner)
    );
  } else {
    runoutThen(
      v,
      () => revealShowdown(v, showWinner)
    );
  }
}

function finishResult2(v) {
  const epoch = S.epoch || 0;

  renderResult(v);
  // Only publish history after runout, reveals and winner rendering finish.
  if (S.historyHand === v) S.historyHandComplete = true;
  histPush(v);

  const amap = potAwards(v);
  const heroAward =
    awardLabelFor(amap, v.hero_seat);

  const afterHold = () => {
    if (!epochAlive(epoch)) return;

    if (S.pendingMoveNote) {
      const note = S.pendingMoveNote;
      S.pendingMoveNote = null;

      showTableMove(
        note,
        null,
        afterHold
      );
      return;
    }

    if (S.won) {
      showWin(v);
      return;
    }

    const waitReady = async () => {
      if (!epochAlive(epoch)) return;
      try {
        const ready = await readReady();
        if (!epochAlive(epoch)) return;
        if (ready.break_remaining > 0 || S.breakOpen) {
          renderBreak(ready);
        }
        if (ready.break_remaining > 0 || ready.working) {
          const elapsed = clockText(ready.worker_elapsed_seconds || 0);
          $('#mainrow').innerHTML = '<div class="wait">' +
            (ready.break_remaining > 0 ? '휴식 중…' : `다른 테이블 진행 완료 대기 중 · ${elapsed}`) + '</div>';
          S.autoTimer = setTimeout(waitReady, 1000);
          return;
        }
      } catch (e) {
        if (!epochAlive(epoch)) return;
        $('#mainrow').innerHTML = '<div class="wait">서버 연결 확인 중… 자동으로 다시 확인합니다.</div>';
        S.autoTimer = setTimeout(waitReady, 2000);
        return;
      }
      if (!autoOn()) {
        $('#mainrow').innerHTML = '<button type="button" id="bDeal">다음 핸드</button>';
        $('#bDeal').addEventListener('click', () => {
          if (!epochAlive(epoch)) return;
          clearTimeout(S.autoTimer);
          S.autoTimer = null;
          collectCards(() => send(null, 0));
        });
        return;
      }

      S.autoTimer = null;
      collectCards(() => {
        if (!epochAlive(epoch)) return;
        send(null, 0);
      });
    };

    waitReady();
  };

  S.handNo = null;
  S.stage = null;
  S.logLen = 0;
  S.prevBets = null;

  // 결과 문구는 숨긴다(사용자 결정 2026-10-20) — 자리는 그대로 둬서 액션바가 흔들리지 않는다.
  $('#mainrow').innerHTML =
    '<div class="wait quiet resultmsg">' +
    (heroAward || '핸드 종료') +
    ' · 팟 ' + fmt(v.pot) +
    '</div>';

  S.autoTimer =
    setTimeout(afterHold, RESULT_HOLD);
}

/* 사이드팟은 **올인한 사람 때문에 자격이 갈릴 때만** 생기는 개념이다.
 * 엔진은 기여액이 다른 구간마다 팟을 쪼개는데(session.award_pots), 프리플랍에
 * 블라인드·안테만 넣고 접은 사람들 때문에 구간이 생긴다. 돈 계산은 그게 맞지만
 * 화면에 '사이드1' 이라고 쓰면 아무도 올인하지 않은 핸드에 사이드팟이 뜬다.
 *
 * 자격자(살아서 다툰 사람)가 같은 구간은 하나로 합쳐서 보여준다. 올인이 없으면
 * 자격자가 내내 같으므로 팟이 하나가 되고, 올인이 있으면 자격자가 달라져 그대로
 * 갈린다. **표시만 합친다** — 금액과 분배는 엔진이 준 그대로다.
 */
/* 엔진의 pots 는 '투입 단계'별로 쪼갠 것이지 사이드팟이 아니다.
 *
 *  - 자격자가 같은 칸이 연달아 나오면 한 팟이다. 단계가 나뉜 것은
 *    누가 언제 얼마를 넣었냐일 뿐 나눠 줄 대상이 같다.
 *  - **자격자가 한 명인 칸은 팟이 아니다.** 상대가 다 콜하지 못한
 *    초과분이 그대로 돌아가는 것이다. 헤즈업 올인에서 항상 생긴다 —
 *    이걸 '사이드1' 로 찍어서, 둘이 치는 판에 사이드팟이 있는 것처럼
 *    보였다. view.py 도 이미 이걸 '반환' 으로 부른다.
 *
 * 사이드팟은 올인한 사람을 두고 **나머지가 계속 칠 때** 생긴다.
 * 그래서 자격자 2명 이상인 칸이 둘 이상일 때만 팟이 나뉜 것이다.
 */
function mergePots(pots) {
  const out = [];
  (pots || []).forEach((p) => {
    const key = (p.eligible || []).slice().sort().join(',');
    const last = out.length ? out[out.length - 1] : null;
    if (last && last._key === key) {
      last.amount = (last.amount || 0) + (p.amount || 0);
      return;
    }
    out.push({ _key: key, amount: p.amount, eligible: p.eligible, winners: p.winners });
  });
  return out;
}

/* 실제로 겨룬 팟과, 콜되지 않아 돌아간 몫을 가른다. */
function splitPots(pots) {
  const all = mergePots(pots);
  const real = all.filter((p) => (p.eligible || []).length > 1);
  const back = all.filter((p) => (p.eligible || []).length <= 1);
  return { real: real, back: back,
           backAmt: back.reduce((a, p) => a + (p.amount || 0), 0) };
}


function potAwards(v) {
  const out = {};
  const sp = splitPots((v && v.pots) || []);
  const real = sp.real || [];

  const add = (seat, label, split, potIndex) => {
    const k = String(seat);
    if (!out[k]) out[k] = [];

    if (!out[k].some((x) =>
      x.label === label &&
      x.split === split &&
      x.pot === potIndex)) {
      out[k].push({
        label: label,
        split: !!split,
        pot: potIndex
      });
    }
  };

  if (real.length) {
    real.forEach((p, i) => {
      const ws = (p.winners || []).map(Number);
      if (!ws.length) return;

      const split = ws.length > 1;
      const base = real.length === 1 ? '승리' : (i === 0 ? 'MAIN' : `SIDE ${i}`);

      ws.forEach((w) =>
        add(
          w,
          split ? `${base} SPLIT` : base,
          split,
          i
        )
      );
    });

    return out;
  }

  // 폴드 종료 등 실제 contested pots가 없는 결과의 fallback.
  const ws = ((v && v.winners) || []).map(Number);

  if (ws.length) {
    const split = ws.length > 1;

    ws.forEach((w) =>
      add(
        w,
        split ? '공동 승리' : '승리',
        split,
        0
      )
    );
  }

  return out;
}

function awardLabelFor(map, seat) {
  const xs = (map && map[String(seat)]) || [];
  return xs.map((x) => x.label).join(' · ');
}

function awardLabel(seat) {
  return awardLabelFor(S.awards, seat);
}

function awardMapSplitOnly(map, seat) {
  const xs = (map && map[String(seat)]) || [];
  return !!xs.length && xs.every((x) => x.split);
}

function awardSplitOnly(seat) {
  return awardMapSplitOnly(S.awards, seat);
}

function awardHasSolo(map, seat) {
  const xs = (map && map[String(seat)]) || [];
  return xs.some((x) => !x.split);
}

/* withLog — 라인 기록을 붙일지. 방금 끝난 핸드의 결과 화면에는 붙이지 않는다.
 * 그 화면은 방금 눈으로 본 것을 다시 글로 읽게 하고 5초 안에 지나간다.
 * 지난 핸드 상세('기록')에서는 그게 유일한 내용이라 붙인다. */
function resultBodyHTML(v, withLog) {
  const awards = potAwards(v);
  const winSet = {};

  Object.keys(awards).forEach((s) => {
    winSet[String(s)] = 1;
  });

  const label = (s) =>
    awardLabelFor(awards, s);

  let rows = '';

  if (v.showdown) {
    const order = (v.show_order || [])
      .map(String);

    const shownKeys =
      Object.keys(v.shown || {});

    const seen = {};

    order.concat(shownKeys).forEach((s) => {
      s = String(s);
      if (seen[s]) return;
      if (!(v.shown || {})[s]) return;

      seen[s] = 1;

      const lab = label(s);

      rows +=
        `<div class="row${lab && !awardMapSplitOnly(awards, s) ? ' win' : ''}">` +
        `<span class="who">${resultCardSeatName(v, s)}</span>` +
        `<span class="cards">${cardsHTML(v.shown[s], 'mini')}</span>` +
        `${lab ? `<span class="amt">${esc(lab)}</span>` : ''}` +
        `</div>`;
    });

    const hk = String(v.hero_seat);

    if ((v.hero_hole || []).length &&
        !(v.shown || {})[hk]) {
      const lab = label(hk);

      rows +=
        `<div class="row${lab && !awardMapSplitOnly(awards, hk) ? ' win' : ''}">` +
        `<span class="who">나</span>` +
        `<span class="cards">${cardsHTML(v.hero_hole, 'mini')}</span>` +
        `${lab ? `<span class="amt">${esc(lab)}</span>` : ''}` +
        `</div>`;
    }

  } else if ((v.hero_hole || []).length) {
    const hk = String(v.hero_seat);
    const myLab = label(hk);

    rows +=
      `<div class="row${myLab && !awardMapSplitOnly(awards, hk) ? ' win' : ''}">` +
      `<span class="who">나</span>` +
      `<span class="cards">${cardsHTML(v.hero_hole, 'mini')}</span>` +
      `${myLab ? `<span class="amt">${esc(myLab)} · 쇼다운 없음</span>` : ''}` +
      `</div>`;

    Object.keys(awards).forEach((s) => {
      if (String(s) === hk) return;

      const lab = label(s);

      rows +=
        `<div class="row${lab && !awardMapSplitOnly(awards, s) ? ' win' : ''}">` +
        `<span class="who">${seatName(v, s)}</span>` +
        `<span class="amt">${esc(lab)} · 쇼다운 없음</span>` +
        `</div>`;
    });

  } else {
    Object.keys(awards).forEach((s) => {
      const lab = label(s);

      rows +=
        `<div class="row${lab && !awardMapSplitOnly(awards, s) ? ' win' : ''}">` +
        `<span class="who">${seatName(v, s)}</span>` +
        `<span class="amt">${esc(lab)} · 쇼다운 없음</span>` +
        `</div>`;
    });
  }

  let potsHTML = '';
  const sp = splitPots(v.pots);

  if (sp.real.length > 1 || sp.back.length) {
    potsHTML =
      '<div class="potline">팟 분배</div>' +

      sp.real.map((p, i) => {
        const ws = p.winners || [];
        const split =
          ws.length > 1 ? ' SPLIT' : '';

        return (
          `<div class="row">` +
          `<span class="who">${i === 0 ? 'MAIN' : 'SIDE ' + i}${split}</span>` +
          `<span>${ws.map((w) => seatName(v, w)).join(', ') || '-'}</span>` +
          `<span class="amt">${fmt(p.amount)}</span>` +
          `</div>`
        );
      }).join('') +

      sp.back.map((p) =>
        `<div class="row">` +
        `<span class="who">반환</span>` +
        `<span>${(p.eligible || []).map((w) => seatName(v, w)).join(', ') || '-'}</span>` +
        `<span class="amt">${fmt(p.amount)}</span>` +
        `</div>`
      ).join('');
  }

  const how = {
    fold: '폴드로 종료',
    showdown: '쇼다운',
    void: '무효'
  }[v.how] || v.how;

  return (
    `<h2>HAND ${displayHandNo(v)} 결과</h2>` +
    `<div class="sub">${how} · 팟 ${fmt(v.pot)}</div>` +
    `<div class="boardrow">${
      (v.board || []).length
        ? cardsHTML(v.board)
        : '<span class="sub">보드 없음</span>'
    }</div>` +
    rows +
    potsHTML +
    (withLog ? logBoxHTML(v.log, v) : '') +
    (v.notes || [])
      .map((n) => `<div class="potline">${n}</div>`)
      .join('')
  );
}

function renderResult(v) {
  closeRaise();

  const fv = revealView(v, true);
  if (fv) {
    renderSeats(fv);
    renderChips(fv, false);
    renderBoard(fv);
    renderPot(fv);
    renderHero(fv);

    // 결과의 street 이름은 revealView가 아니라 실제 full_log에서 결정한다.
    renderLogLine(v);
  }
}


/* ---------------- 지난 핸드 기록 ----------------
 * 진행 중인 핸드는 화면으로 직접 본다(관전 재생). 그래서 '기록'은 **지난 핸드**를
 * 보여준다. 서버 아카이브(hand_archive2.jsonl)를 읽지 않는다 — 거기에는
 * 쇼다운하지 않은 좌석의 홀카드가 들어 있다. 이미 화면에 나왔던 결과 뷰만
 * 그대로 쌓는다. 쇼다운 좌석 외의 카드는 애초에 들어 있지 않다.
 */
// 결과 후 다음 핸드는 정산 완료 즉시 진행한다.
// 사용자 설정을 없애 hidden localStorage 상태 때문에 멈추는 일을 막는다.
function autoOn() { return true; }

const HIST_KEY = 't2hands';
const HIST_MAX = 40;

function histLoad() {
  try { return JSON.parse(localStorage.getItem(HIST_KEY) || '[]') || []; }
  catch (e) { return []; }
}
function histSave(list) {
  try { localStorage.setItem(HIST_KEY, JSON.stringify(list)); }
  catch (e) {
    // 용량이 차면 오래된 것부터 버린다
    try { localStorage.setItem(HIST_KEY, JSON.stringify(list.slice(0, 10))); }
    catch (e2) { /* 저장 못 해도 게임은 계속된다 */ }
  }
}
function histPush(v) {
  if (!v || v.type !== 'result') return;
  const list = histLoad().filter((x) => x.hand_no !== v.hand_no);
  list.unshift(v);
  histSave(list.slice(0, HIST_MAX));
}
function histClear() { try { localStorage.removeItem(HIST_KEY); } catch (e) {} }

function visibleHistory(list) {
  if (!Array.isArray(list)) return [];
  const current = S.historyHand;
  if (!current) return list;
  return list.filter(v => {
    if (!v) return false;
    if (current.hash && v.hash === current.hash) return S.historyHandComplete;
    // The engine may finish this hand (or deal the next one) ahead of replay.
    // Use engine hand_no, not the tournament-local display number.
    const no = Number(v.hand_no), limit = Number(current.hand_no);
    if (Number.isFinite(no) && Number.isFinite(limit)) {
      return no < limit || (no === limit && S.historyHandComplete);
    }
    return false;
  });
}

function renderHistoryList(list, fallbackNote) {
  // Filter at render time: history fetches can overlap live replay or runout.
  // This also protects the local fallback from an earlier cached result.
  list = visibleHistory(list);

  list.sort((a, b) =>
    Number(b && b.hand_no || 0) -
    Number(a && a.hand_no || 0)
  );

  if (!list.length) {
    showOverlayPersistent(
      '<h2>지난 핸드</h2>' +
      '<div class="sub">아직 끝난 핸드가 없습니다.</div>' +
      '<div class="actions">' +
      '<button type="button" id="bClose">닫기</button>' +
      '</div>'
    );

    $('#bClose').addEventListener('click', hideOverlay);
    return;
  }

  const rows = list.map((v, i) => {
    const amap = potAwards(v);
    const mineLabel = awardLabelFor(amap, v.hero_seat);
    const mine = !!mineLabel;
    const mineSolo = awardHasSolo(amap, v.hero_seat);

    const how = {
      fold: '폴드로 종료',
      showdown: '쇼다운',
      void: '무효'
    }[v.how] || v.how;

    return (
      `<div class="row hist${mineSolo ? ' win' : ''}" data-i="${i}">` +
      `<span class="who">HAND ${displayHandNo(v)}</span>` +
      `<span class="cards">${
        cardsHTML((v.board || []).slice(0, 5), 'mini')
      }</span>` +
      `<span class="amt">${
        mine ? esc(mineLabel) + ' ' : ''
      }${fmt(v.pot)}</span>` +
      `<div class="histsub">${how || ''}</div>` +
      `</div>`
    );
  }).join('');

  const note = fallbackNote
    ? `<div class="potline">${esc(fallbackNote)}</div>`
    : '';

  showOverlayPersistent(
    `<h2>지난 핸드</h2>` +
    `<div class="sub">${list.length}개 · 눌러서 자세히</div>` +
    note +
    rows +
    '<div class="actions">' +
    '<button type="button" id="bClose">닫기</button>' +
    '</div>'
  );

  $('#bClose').addEventListener('click', hideOverlay);

  document
    .querySelectorAll('#overlay .row.hist')
    .forEach((el) => {
      el.addEventListener('click', () =>
        showHandDetail(list[Number(el.dataset.i)])
      );
    });
}

async function showHistory() {
  showOverlayPersistent(
    '<h2>지난 핸드</h2>' +
    '<div class="sub">서버 기록 불러오는 중…</div>'
  );

  try {
    const res = await fetch('/api/history', {
      cache: 'no-store'
    });

    if (!res.ok) {
      throw new Error('HTTP ' + res.status);
    }

    const data = await res.json();
    const hands = Array.isArray(data.hands)
      ? data.hands
      : [];

    renderHistoryList(hands, '');
    return;

  } catch (e) {
    // 서버 기록을 못 읽을 때만 기존 브라우저 기록을 비상용으로 사용한다.
    renderHistoryList(
      histLoad(),
      '서버 기록을 불러오지 못해 이 기기의 임시 기록을 표시합니다.'
    );
  }
}

async function tournamentLoad(force) {
  if (!force && S.tournament) return S.tournament;
  const res = await fetch('/api/tournament', { cache: 'no-store' });
  if (!res.ok) throw new Error('HTTP ' + res.status);
  const data = await res.json();
  if (data && data.error) throw new Error(data.error);
  S.tournament = data;
  return data;
}

function tournamentInfoHTML(t) {
  if (!t || t.no_game) {
    return '<div class="sub">진행 중인 대회가 없습니다.</div>';
  }
  // 상금은 %가 아니라 칩으로 보인다(상금 총액 × 비율). 총액을 모르면(연습 게임) 순위만.
  const pool = Number(t.prize_pool || 0);
  const prize = (p) => pool > 0 ? fmt(Math.round(pool * Number(p || 0) / 100)) + '칩' : '';
  const row = (k, v, cls) => `<div class="row${cls ? ' ' + cls : ''}"><span class="who">${k}</span><span class="amt">${v}</span></div>`;

  const money = t.in_money
    ? row('인더머니', prize(t.current_prize_pct) ? '보장 ' + prize(t.current_prize_pct) : '진입', 'win')
    : row('ITM까지', `${fmt(t.players_to_jump)}명 탈락`);
  const jump = t.next_rank
    ? row('다음 머니점프', `${fmt(t.next_rank)}위${prize(t.next_prize_pct) ? ' · ' + prize(t.next_prize_pct) : ''}` +
          (t.in_money ? ` <span class="dim">(${fmt(t.players_to_jump)}명 더)</span>` : ''))
    : '';

  return (
    `<div class="sub">${esc(t.format || '대회')} · HAND ${fmt(displayHandNo(t))}</div>` +
    '<div class="grid">' +
      row('남은 인원', `${fmt(t.remaining)}/${fmt(t.entries)}`) +
      row('ITM', `${fmt(t.itm)}위`) +
      row('레벨', `${fmt(t.level)}${t.virtual_clock ? ' · ' + fmt(t.level_minutes) + '분' : ''}`) +
      row('블라인드', `${fmt(t.sb)}/${fmt(t.bb)}${t.ante ? ' · A ' + fmt(t.ante) : ''}`) +
      row('테이블', `${fmt(t.tables)}개`) +
      row('총 상금', pool > 0 ? fmt(pool) + '칩' : '-') +
    '</div>' +
    money + jump
  );
}

function renderRankDrawer(t) {
  const rows = Array.isArray(t && t.standings) ? t.standings : [];
  $('#rankMeta').textContent = t && !t.no_game
    ? `${fmt(t.remaining)}/${fmt(t.entries)} · ITM ${fmt(t.itm)}위`
    : '진행 중인 대회 없음';

  $('#rankSummary').innerHTML = t && !t.no_game
    ? `<div class="cell"><span class="k">내 칩순위</span><span class="v">${t.hero_rank ? fmt(t.hero_rank) + '위' : '-'}</span></div>` +
      `<div class="cell"><span class="k">내 스택</span><span class="v">${fmt(t.hero_stack)} · ${t.hero_bb}BB</span></div>` +
      `<div class="cell"><span class="k">평균 스택</span><span class="v">${fmt(t.avg_stack)} · ${t.avg_bb}BB</span></div>` +
      `<div class="cell"><span class="k">칩리더</span><span class="v">${fmt(t.leader)}</span></div>`
    : '';

  $('#rankList').innerHTML = rows.length
    ? rows.map((p) => {
        const rank = p.alive
          ? (p.chip_rank ? fmt(p.chip_rank) : '-')
          : (p.finish_rank ? '#' + fmt(p.finish_rank) : 'OUT');
        const who = p.hero ? '나 · ' + heroProfileNickname() : botName(p.pid);
        const loc = p.alive
          ? ('T' + (p.table ?? '-') + ' S' + (p.seat ?? '-') + (p.pos ? ' · ' + p.pos : ''))
          : '탈락';
        return `<div class="rankrow${p.hero ? ' hero' : ''}${p.alive ? '' : ' busted'}">` +
          `<span class="rk">${rank}</span>` +
          `<span class="bot">${esc(who)}</span>` +
          `<span class="stk">${fmt(p.stack)}</span>` +
          `<span class="bb">${p.alive ? p.bb + 'BB' : ''}</span>` +
          `<span class="seat">${esc(loc)}</span>` +
          '</div>';
      }).join('')
    : '<div class="rankempty">순위 정보가 없습니다.</div>';
}

async function openRankDrawer(fromMenu = false) {
  if (S.rankOpen) return;
  S.rankOpen = true;
  $('#rankScrim').hidden = false;
  $('#rankDrawer').classList.toggle('from-menu', fromMenu);
  $('#rankDrawer').classList.add('open');
  $('#rankDrawer').setAttribute('aria-hidden', 'false');
  if (S.tournament) renderRankDrawer(S.tournament);
  else $('#rankList').innerHTML = '<div class="rankempty">전체 순위 불러오는 중…</div>';
  try {
    const t = await tournamentLoad(true);
    renderRankDrawer(t);
  } catch (e) {
    $('#rankList').innerHTML =
      `<div class="rankempty">순위를 불러오지 못했습니다.<br>${esc(e.message || e)}</div>`;
  }
}

function closeRankDrawer() {
  if (!S.rankOpen) return;
  S.rankOpen = false;
  $('#rankDrawer').classList.remove('open');
  $('#rankDrawer').setAttribute('aria-hidden', 'true');
  setTimeout(() => {
    if (!S.rankOpen && !$('#rankDrawer').classList.contains('dragging')) $('#rankScrim').hidden = true;
  }, 250);
}

function clockText(seconds) {
  seconds = Math.max(0, Math.ceil(Number(seconds) || 0));
  const m = Math.floor(seconds / 60), sec = String(seconds % 60).padStart(2, '0');
  return m >= 60 ? `${Math.floor(m / 60)}:${String(m % 60).padStart(2, '0')}:${sec}` : `${String(m).padStart(2, '0')}:${sec}`;
}

function stopActionClock() {
  if (S.actionTimer) clearInterval(S.actionTimer);
  S.actionTimer = null;
  S.actionDeadlineMs = null;
  S.actionToken = null;
  S.actionArmPending = false;
  S.timeoutSubmitting = false;
  S.actionBaseMs = null;
  S.actionStartMs = null;
  S.heroClock = null;
  const el = $('#turnclock');
  if (el) {
    el.hidden = true;
    el.classList.remove('urgent', 'ring', 'bank');
    el.textContent = '';
  }
}

function heroTimeoutAction(v) {
  const legal = (v && v.legal) || {};
  return legal.fold ? 'fold' : legal.check ? 'check' : 'fold';
}

/* HERO 시계의 단일 상태. 시작·기본 끝·마감이 한 덩어리로 와서 따로 늦게 도착할 수 없다.
 * 서버가 주는 hero_clock 이 원본이고, 옛 응답(필드 세 개)이면 그걸로 같은 모양을 만든다. */
function heroClockState() {
  if (S.heroClock) return S.heroClock;
  if (!S.actionDeadlineMs) return null;
  const startMs = Number(S.actionStartMs || 0);
  const baseMs = Number(S.actionBaseMs || S.actionDeadlineMs);
  const deadlineMs = Number(S.actionDeadlineMs);
  if (!startMs || baseMs < startMs || deadlineMs < baseMs) return null;
  return { started_ms: startMs, base_deadline_ms: baseMs, deadline_ms: deadlineMs };
}

function paintActionClock() {
  const el = $('#turnclock');
  if (!el || !S.actionDeadlineMs || S.actionToken !== S.token) return;
  const now = serverNow();
  const hc = S.timingOn ? heroClockState() : null;
  if (hc) {
    if (now < hc.started_ms) {
      el.hidden = true;
      return;
    }
    /* 호는 기본 구간과 타임뱅크를 이어서 한 번도 리셋하지 않고 줄어든다.
     * total = 시작 → 마감. 기본이 끝나는 순간 호는 그 자리에서 계속 갈 뿐이다.
     * 숫자는 지금 구간의 남은 초: 기본 중엔 기본 잔여, 타임뱅크에서는 뱅크 잔여. */
    const totalMs = Math.max(1, hc.deadline_ms - hc.started_ms);
    const frac = Math.max(0, Math.min(1, 1 - (now - hc.started_ms) / totalMs));
    const inBank = now >= hc.base_deadline_ms && hc.deadline_ms > hc.base_deadline_ms;
    const phaseEnd = inBank ? hc.deadline_ms : hc.base_deadline_ms;
    const sec = Math.max(0, Math.ceil((phaseEnd - now) / 1000));
    el.hidden = false;
    el.classList.add('ring');
    el.classList.toggle('bank', inBank);
    el.style.setProperty('--p', (frac * 100).toFixed(1) + '%');
    el.textContent = (inBank ? 'TIME BANK ' : '') + sec + '초';
    el.classList.toggle('urgent', sec <= 5);
  } else {
    const sec = Math.max(0, Math.ceil(Math.max(0, S.actionDeadlineMs - now) / 1000));
    el.hidden = false;
    el.textContent = sec + '초';
    el.classList.toggle('urgent', sec <= 5);
  }

  if (S.actionDeadlineMs - now <= 0 && !S.timeoutSubmitting && S.view && S.view.type === 'decision') {
    S.timeoutSubmitting = true;
    closeRaise();
    send(heroTimeoutAction(S.view), 0);
  }
}

/* 서버 시각 표본. 응답마다 오프셋을 덮어쓰면 왕복 편차(±RTT/2)만큼 링 시작·재생 판정이
 * 매번 태엽처럼 흔들린다. 가장 빨리 돌아온 표본만 채택해 한 값을 유지한다. */
function noteClockSample(serverNowMs, sentAtMs, recvAtMs) {
  const nowMs = serverNowMs === undefined || serverNowMs === null ? 0 : Number(serverNowMs);
  if (!nowMs) return;
  if (!sentAtMs) {
    // 왕복 시간을 모르는 표본은 처음 한 번만 쓴다.
    if (!S.clockSample) S.clockOffset = nowMs - Date.now();
    return;
  }
  const sent = Number(sentAtMs), recv = Number(recvAtMs || Date.now());
  const rtt = Math.max(0, recv - sent);
  const offset = nowMs - (sent + recv) / 2;
  if (!S.clockSample || rtt <= S.clockSample.rtt) {
    S.clockSample = {rtt: rtt, offset: offset};
    S.clockOffset = offset;
  }
}

function noteTiming(t) {
  // 서버 시간 정보(시간 규칙). 꺼져 있으면 timing_on 이 false 라 기존 표시 그대로다.
  if (!t) return;
  noteTournamentClock(t);
  S.timingOn = !!t.timing_on;
  if (t.server_now_ms) noteClockSample(t.server_now_ms);
  // HERO 시계는 한 덩어리(hero_clock)로만 받는다. 옛 필드도 호환을 위해 반영한다.
  if (t.hero_clock) {
    S.heroClock = {started_ms: Number(t.hero_clock.started_ms),
                   base_deadline_ms: Number(t.hero_clock.base_deadline_ms),
                   deadline_ms: Number(t.hero_clock.deadline_ms),
                   token: t.hero_clock.token};
    S.actionStartMs = S.heroClock.started_ms;
    S.actionBaseMs = S.heroClock.base_deadline_ms;
  } else {
    if (t.action_base_deadline_ms) S.actionBaseMs = Number(t.action_base_deadline_ms);
    if (t.action_started_ms) S.actionStartMs = Number(t.action_started_ms);
  }
  if (t.bot_ready_at_ms !== undefined) S.botReadyAtMs = t.bot_ready_at_ms ? Number(t.bot_ready_at_ms) : 0;
  /* 이 응답의 마감 시각. 응답의 token 과 그 시계의 token 이 같을 때만 받는다 —
   * 다른 차례의 마감을 이 화면에 붙이지 않는다. */
  const responseToken = (t.token !== undefined ? t.token : S.token);
  if (t.action_deadline_ms && (t.action_token === undefined || t.action_token === responseToken)) {
    S.actionDeadlineMs = Number(t.action_deadline_ms);
  }
}

function startActionClock(deadlineMs, token) {
  if (S.actionSubmitted) return;
  if (!deadlineMs || token !== S.token || !S.view || S.view.type !== 'decision') return;
  if (S.actionTimer) clearInterval(S.actionTimer);
  S.actionDeadlineMs = Number(deadlineMs);
  S.actionToken = token;
  S.timeoutSubmitting = false;
  paintActionClock();
  S.actionTimer = setInterval(paintActionClock, 100);
}

/* HERO 차례 화면을 띄우는 순간의 시계. 서버가 결정 응답에 이미 실어 보내므로
 * 예전처럼 /api/action-clock 을 한 번 더 왕복하며 시작 시각을 늦추지 않는다. */
function armActionClock(v) {
  if (S.actionSubmitted) return;
  if (!v || v.type !== 'decision' || S.token == null) return;
  if (S.actionToken === S.token && S.actionDeadlineMs) {
    paintActionClock();
    return;
  }
  S.actionStartMs = S.heroClock ? S.heroClock.started_ms : S.actionStartMs;
  S.actionBaseMs = S.heroClock ? S.heroClock.base_deadline_ms : S.actionBaseMs;
  if (S.actionDeadlineMs) startActionClock(S.actionDeadlineMs, S.token);
}

async function readReady() {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), 8000);
  try {
    const response = await fetch('/api/ready', {cache: 'no-store', signal: controller.signal});
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    const ready = await response.json();
    noteTiming(ready);
    if (ready.bot_schedule) noteSchedule(ready.bot_schedule);
    /* 남은 봇 시계는 예정표에서 장부로 바로 들어간다(noteSchedule). 예전에는 재동기화마다
     * 따로 링을 다시 그리는 함수가 있었는데, 그 함수와 다른 네 곳이 서로 링을 지웠다.
     * 지금은 장부 하나가 남은 구간만 그린다. */
    paintTournamentClock();
    if (!S.actionSubmitted && ready.action_token === S.token && ready.action_deadline_ms && S.view && S.view.type === 'decision') {
      /* 시계가 아직 돌고 있지 않으면(응답에 시계가 빠졌거나 화면이 늦게 붙었으면) 여기서 켠다.
       * noteTiming 이 actionDeadlineMs 를 먼저 채우므로 값 비교만으로는 켜지지 못했다 —
       * 실제로 액션 뒤 결정에서 시계가 영영 뜨지 않던 원인 중 하나다. */
      const armed = S.actionToken === S.token && !!S.actionTimer;
      if (!armed) {
        startActionClock(ready.action_deadline_ms, S.token);
      } else if (Math.abs(S.actionDeadlineMs - Number(ready.action_deadline_ms)) > 250) {
        startActionClock(ready.action_deadline_ms, S.token);
      }
    }
    return ready;
  } finally { clearTimeout(timer); }
}
function updateBreakFromReady(ready) {
  // Finish the last visible hand before covering it with the break sheet.
  if (S.breakOpen || (ready.break_remaining > 0 && S.historyHandComplete)) {
    renderBreak(ready);
  }
}

function renderBreak(ready) {
  if (!ready.break_remaining && !ready.working) {
    if (S.breakOpen) { S.breakOpen = false; hideBreakBanner(); }
    return;
  }
  if (!S.breakOpen) {
    S.breakOpen = true;
    showBreakBanner(ready.scheduled_tournament);
    if ($('#breakSkip')) $('#breakSkip').addEventListener('click', async () => {
      try {
        const r = await fetch('/api/break', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({skip:true})});
        if (!r.ok) throw new Error(`HTTP ${r.status}`);
        renderBreak(await readReady());
      } catch (e) { toast('휴식을 종료하지 못했습니다. 다시 시도해 주세요.'); }
    });
  }
  if ($('#breakCountdown')) $('#breakCountdown').textContent = ready.break_remaining > 0
    ? `남은 시간 ${clockText(ready.break_remaining)}` : '다른 테이블 진행 완료 대기 중';
}
/* 브레이크 알림: 화면을 덮지 않고 위에서 빠르게 내려오는 알림(휴대폰 알림처럼).
 * 브레이크 동안 테이블(보드·카드·칩·팟)은 비운다. ×는 알림만 올려 보낸다. */
function showBreakBanner(scheduled) {
  let b = $('#breakBanner');
  if (!b) {
    b = document.createElement('div');
    b.id = 'breakBanner';
    $('#app').appendChild(b);
  }
  b.innerHTML = '<div class="bb-text"><b>브레이크</b><span id="breakCountdown" role="status" aria-live="polite"></span></div>' +
    (scheduled ? '' : '<button type="button" id="breakSkip">건너뛰기</button>') +
    '<button type="button" class="bb-close" aria-label="알림 닫기">×</button>';
  b.querySelector('.bb-close').addEventListener('click', () => b.classList.remove('show'));
  $('#app').classList.add('breaktime');
  requestAnimationFrame(() => requestAnimationFrame(() => b.classList.add('show')));
}
function hideBreakBanner() {
  const b = $('#breakBanner');
  if (b) b.classList.remove('show');
  $('#app').classList.remove('breaktime');
}
async function showMenu() {
  showOverlayPersistent(
    '<h2>대회 정보</h2><div class="sub">현재 상태 불러오는 중…</div>'
  );

  let t = null;
  let err = '';
  try {
    t = await tournamentLoad(true);
  } catch (e) {
    err = e.message || String(e);
  }

  showOverlayPersistent(
    '<h2>대회 정보</h2>' + newGameFormHTML() +
    (err
      ? `<div class="sub">대회 정보를 불러오지 못했습니다: ${esc(err)}</div>`
      : tournamentInfoHTML(t)) +
    '<button type="button" id="mLobby">로비로 나가기</button>' +
    '<div class="actions"><button type="button" id="mClose">닫기</button></div>'
  );

  bindMenuRankSwipe($('#overlay .sheet'));
  $('#mLobby').addEventListener('click', () => { location.href = '/'; });
  $('#mClose').addEventListener('click', hideOverlay);
}

function bindMenuRankSwipe(sheet) {
  if (!sheet) return;
  sheet.classList.add('tournament-menu');
  sheet.tabIndex = 0;
  bindRankDrag(sheet, true, () => !S.rankOpen, true);
  sheet.addEventListener('keydown', e => {
    if (e.key === 'ArrowRight') { e.preventDefault(); openRankDrawer(true); }
  });
}

// 순위 창을 여는 끌기는 화면 왼쪽 끝 이 폭 안에서 시작해야 한다. 탭은 그대로 통과(메모 단추 등).
const RANK_EDGE_PX = 28;
function bindRankDrag(host, opening, enabled, fromMenu = false, edgePx = 0) {
  let drag = null, suppressClick = false;
  const drawer = $('#rankDrawer'), scrim = $('#rankScrim');
  const paint = e => {
    const dx = e.clientX-drag.x, dy = e.clientY-drag.y;
    if (!drag.active) {
      if (Math.abs(dy) > 8 && Math.abs(dy) >= Math.abs(dx)) { drag = null; return; }
      if ((opening ? dx : -dx) <= 8 || Math.abs(dx) <= Math.abs(dy)) return;
      drag.active = true;
      drag.width = drawer.getBoundingClientRect().width * 1.02;
      drawer.classList.toggle('from-menu', fromMenu);
      drawer.classList.add('dragging');
      drawer.style.transition = 'none';
      scrim.hidden = false;
      if (opening && S.tournament) renderRankDrawer(S.tournament);
      try { host.setPointerCapture(e.pointerId); } catch (_) {}
    }
    const now = performance.now();
    const dt = now-drag.at;
    if (dt > 0 && e.clientX !== drag.lastX) {
      drag.velocity = (e.clientX-drag.lastX)/dt;
      drag.at = now; drag.lastX = e.clientX;
    }
    drag.distance = Math.max(0, Math.min(drag.width, opening ? dx : -dx));
    const visible = opening ? drag.distance : drag.width-drag.distance;
    drawer.style.transform = `translateX(${visible-drag.width}px)`;
    scrim.style.opacity = String(visible/drag.width);
  };
  const finish = (e, cancelled) => {
    if (!drag || drag.id !== e.pointerId) return;
    if (!cancelled) paint(e);
    if (!drag || !drag.active) { drag = null; return; }
    const d = drag;
    const velocity = performance.now()-d.at < 100 ? d.velocity : 0;
    const commit = !cancelled && (d.distance >= d.width*0.35 ||
      (d.distance >= 24 && (opening ? velocity : -velocity) >= 0.45));
    suppressClick = true;
    drag = null;
    try { host.releasePointerCapture(e.pointerId); } catch (_) {}
    // Start settling at the exact last dragged frame, never at the edge.
    drawer.getBoundingClientRect();
    drawer.classList.add('settling');
    drawer.classList.remove('dragging');
    drawer.style.transition = '';
    if (commit) {
      if (opening) openRankDrawer(fromMenu);
      else closeRankDrawer();
    }
    drawer.style.transform = '';
    scrim.style.opacity = '';
    setTimeout(() => {
      drawer.classList.remove('settling');
      if (!S.rankOpen && !drawer.classList.contains('dragging')) scrim.hidden = true;
      suppressClick = false;
    }, 250);
    drag = null;
  };
  host.addEventListener('pointerdown', e => {
    if (!enabled() || (e.pointerType === 'mouse' && e.button !== 0)) return;
    if (edgePx && e.clientX > edgePx) return;
    drag = {x:e.clientX, y:e.clientY, lastX:e.clientX, id:e.pointerId,
      at:performance.now(), velocity:0, distance:0, active:false};
  }, {passive:true});
  host.addEventListener('pointermove', e => {
    if (drag && drag.id === e.pointerId) paint(e);
  }, {passive:true});
  host.addEventListener('pointerup', e => finish(e, false), {passive:true});
  host.addEventListener('pointercancel', e => finish(e, true), {passive:true});
  // 끌기를 시작하면 host 가 터치를 넘겨받는다(setPointerCapture). 그때 처음 눌린 자식 요소가
  // 잡고 있던 터치를 놓치며 lostpointercapture 가 올라오는데, 이것을 '끌기 취소'로 보면 순위 창이
  // 열리다 바로 닫혔다(화면만 어두워졌다 밝아짐). host 자신이 놓친 경우만 취소로 본다.
  host.addEventListener('lostpointercapture', e => { if (e.target === host) finish(e, true); }, {passive:true});
  host.addEventListener('click', e => {
    if (suppressClick) {e.preventDefault(); e.stopImmediatePropagation();}
  }, true);
}

function showHandDetail(v) {
  showOverlayPersistent(resultBodyHTML(v, true) +
    '<div class="actions"><button type="button" id="bBack">목록으로</button></div>');
  $('#bBack').addEventListener('click', showHistory);
}

function logBoxHTML(log, v) {
  if (!log || !log.length) return '';
  let out = '<div class="logbox">';
  let cur = null;

  log.forEach((raw) => {
    // 실시간 UI 로그는 object,
    // hand_archive2.jsonl의 full_log는
    // [street, seat, action, amount] 배열이다.
    // 둘 다 같은 렌더러에서 처리한다.
    const e = Array.isArray(raw)
      ? {
          street: raw[0],
          seat: raw[1],
          action: raw[2],
          amount: raw[3]
        }
      : raw;

    if (!e) return;

    if (e.street !== cur) {
      cur = e.street;
      out += `<div><span class="st">${STREET[cur] || cur}</span>`;
    } else {
      out += ' · ';
    }

    const who =
      String(e.seat) === String(v.hero_seat)
        ? '나'
        : e.seat + '번';

    out += `${who} ${actionText(e)}`;
  });

  return out + '</div></div>';
}

/* 우승 화면. 마지막 핸드 결과를 그대로 보여주고 그 위에 우승을 얹는다.
 * 여기서 멈춘다 — 다음 핸드를 부르지 않는다. 한 명 남은 대회에 딜을 걸면
 * 엔진이 테이블을 못 찾는다. */
function showWin(v) {
  clearTimeout(S.autoTimer); S.autoTimer = null;
  $('#mainrow').innerHTML = '<div class="wait">대회 종료</div>';
  closeRaise();
  showOverlay('<h2>🏆 우승</h2>' +
    `<div class="sub">${S.entries ? S.entries + '명 중 ' : ''}1위</div>` +
    resultBodyHTML(v, true) +
    newGameFormHTML() +
    '<div class="actions"><button type="button" id="bNew">토너먼트 로비</button>' +
    '<button type="button" id="bClose">닫기</button></div>');
  $('#bNew').addEventListener('click', startNew);
  $('#bClose').addEventListener('click', hideOverlay);
}

function showGameOver(resp) {
  clearBubbles();
  clearTimeout(S.autoTimer); S.autoTimer = null;
  $('#mainrow').innerHTML = '<div class="wait">토너먼트 종료</div>';
  closeRaise();

  if (resp.won) {
    S.won = true;
    S.entries = resp.entries || S.entries;
    showOverlay(
      `<h2>🏆 우승</h2>` +
      `<div class="sub">${S.entries ? S.entries + '명 중 ' : ''}1위</div>` +
      newGameFormHTML() +
      `<div class="actions"><button type="button" id="bNew">토너먼트 로비</button></div>`);
  } else {
    showOverlay(
      `<h2>탈락</h2><div class="sub">최종 ${resp.rank ? resp.rank + '위' : '순위 미상'}</div>` +
      newGameFormHTML() +
      `<div class="actions"><button type="button" id="bNew">토너먼트 로비</button></div>`);
  }
  $('#bNew').addEventListener('click', startNew);
}

function showNewGame(msg) {
  $('#mainrow').innerHTML = '<div class="wait">진행 중인 게임 없음</div>';
  closeRaise();
  $('#hero').hidden = true;
  showOverlay(`<h2>t2 포커</h2><div class="sub">${msg || '로비에서 토너먼트에 참가하세요.'}</div>` +
    newGameFormHTML() +
    `<div class="actions"><button type="button" id="bNew">토너먼트 로비</button></div>`);
  $('#bNew').addEventListener('click', startNew);
}

function newGameFormHTML() {
  const r=S.last || {}, w=r.wallet, e=r.my_entry;
  if(!w) return '<div class="sub">로비에서 예정·진행 중인 토너먼트를 선택하세요.</div>';
  return `<div class="sub">보유 칩 ${fmt(w.balance)}${e && e.payout != null ?
    ' · 지급 상금 ' + fmt(e.payout) + ' 칩' : ''}</div>` +
    (r.can_reenter ? '<div class="sub">등록 마감 전입니다. 로비에서 리바이인할 수 있습니다.</div>' : '');
}
function startNew() { location.href='/'; }

function showOverlay(html, pinned) {
  const o = $('#overlay');
  S.overlayPinned = !!pinned;
  const close = pinned
    ? '<button type="button" class="sheetClose" aria-label="닫기">×</button>'
    : '';
  // 올라오는 움직임은 닫혀 있다가 열릴 때만(내용만 바뀌는 갱신에서는 다시 올라오지 않게).
  o.classList.toggle('opening', o.hidden);
  o.innerHTML = `<div class="sheet">${close}${html}</div>`;
  o.hidden = false;
  const x = o.querySelector('.sheetClose');
  if (x) x.addEventListener('click', hideOverlay);
}
function showOverlayPersistent(html) { showOverlay(html, true); }
function hideOverlay() {
  $('#overlay').hidden = true;
  S.overlayPinned = false;
}

/* ---------------- 기록 보기 ---------------- */
/* ---------------- 토스트 ---------------- */
function toast(msg, ok) {
  const t = $('#toast');
  t.textContent = msg; t.hidden = false;
  t.classList.toggle('ok', !!ok);
  clearTimeout(S.toastTimer);
  S.toastTimer = setTimeout(() => { t.hidden = true; }, 4200);
}

/* ---------------- 로딩 ----------------
 * 핸드를 끝내는 액션은 finish() 안에서 다른 테이블까지 진행한다.
 * 실측으로 엔트리 100 기준 중앙 8.9초, 최대 13.0초였다. 멈춘 것처럼
 * 보이면 안 되므로 경과 시간과 이유를 같이 보여준다. */
function setBusy(on, msg, quiet) {
  S.busy = on;
  const box = $('#status');

  document.querySelectorAll('#actionbar button:not(#waitLobby)').forEach((b) => {
    b.disabled = on;
  });

  clearInterval(S.busyTimer);
  S.busyTimer = null;

  if (!on) {
    box.hidden = true;
    return;
  }

  // 실제 플레이 액션은 테이블을 가리지 않는다.
  if (quiet) {
    box.hidden = true;
    return;
  }

  const t0 = Date.now();
  box.hidden = false;
  box.querySelector('.msg').textContent = msg || '진행 중…';
  box.querySelector('.el').textContent = '';
  box.querySelector('.hint').textContent = '';

  S.busyTimer = setInterval(() => {
    const s = (Date.now() - t0) / 1000;

    if (s >= 1.2) {
      box.querySelector('.el').textContent = s.toFixed(1) + '초';
    }

    if (s >= 4) {
      box.querySelector('.msg').textContent = '핸드 정산 중…';
      box.querySelector('.hint').textContent =
        '다른 테이블도 함께 진행됩니다. 15초 정도 걸릴 수 있습니다.';
    }
  }, 100);
}

/* ---------------- 통신 ---------------- */
async function req(path, body) {
  const init = body
    ? { method: 'POST',
        headers: {
          'Content-Type': 'application/json'
        },
        body: JSON.stringify(body) }
    : {};
  const sentAt = Date.now();
  const res = await fetch(path, init);
  let json = null;
  try { json = await res.json(); } catch (e) { json = null; }
  // 왕복 시간을 아는 표본으로 서버 시각을 맞춘다(가장 빨리 돌아온 표본만 채택).
  if (json && json.server_now_ms) noteClockSample(json.server_now_ms, sentAt, Date.now());
  return { status: res.status, json };
}

function resumeAfterBreak(body, msg) {
  const epoch = S.epoch || 0;
  const poll = async () => {
    if (!epochAlive(epoch)) return;
    try {
      const ready = await readReady();
      if (!epochAlive(epoch)) return;
      renderBreak(ready);
      if (!ready.break_remaining && !ready.working) {
        call('/api/step', body, msg);
        return;
      }
    } catch (_) { /* Keep the result; retry the readiness request. */ }
    S.autoTimer = setTimeout(poll, 1000);
  };
  S.autoTimer = setTimeout(poll, 1000);
}

// Both transports deliver the same events. Sequence de-duplication prevents
// double bets / animation when a previously buffered stream catches up.
function stepEventReceiver(onStart, onEvent, onFinal, onError, onTurn) {
  const seen = new Set();
  let started = false, finished = false;
  return (obj) => {
    if (finished || !obj) return;
    if (obj.type === 'stream_start') {
      if (!started) { started = true; onStart(obj); }
    } else if (obj.type === 'bot_action') {
      if (seen.has(obj.seq)) return;
      seen.add(obj.seq);
      onEvent(obj);
    } else if (obj.type === 'bot_turn') {
      // 봇 차례 시작 알림은 순서 대기 없이 바로 넘긴다(스트림과 진행 조회가 둘 다 줘도 한 번만).
      const key = 'turn:' + obj.turn_seq;
      if (seen.has(key)) return;
      seen.add(key);
      if (onTurn) onTurn(obj);
    } else if (obj.type === 'final') {
      finished = true;
      onFinal(obj.payload);
    } else if (obj.type === 'error') {
      finished = true;
      onError(new Error(obj.error || '서버 스트림 오류'));
    }
  };
}

async function callStepStream(body, msg) {
  // 화면이 다시 보이며 현재 상태로 맞추면(resyncLive) 이 스트림의 남은 재생은 버린다.
  const gen = S.resyncGen || 0;
  const stale = () => gen !== (S.resyncGen || 0);
  if (S.busy) {
    toast('앞선 요청을 처리하는 중입니다 — 끝나면 다시 눌러 주세요');
    return null;
  }

  const base = (S.view0 && S.view0.type === 'decision') ? S.view0 : S.view;
  const heroEntry = heroRequestEntry(base, body.action, body.amount);
  const ss = base && base.type === 'decision' ? {
    seats: (base.seats || []).map((x) => Object.assign({}, x)),
    potCenter: base.pot_center || 0,
    stage: base.stage,
    boardShown: (base.board || []).length,
    board: (base.board || []).slice()
  } : null;
  const shownLog = base ? fullActionLog(base).slice() : [];

  if (ss && heroEntry) {
    applyEntry(ss, heroEntry);
    shownLog.push(heroEntry);
  }

  let queue = [];
  let playing = false;
  // 이미 재생한 봇 행동의 (좌석, 시계 시작). 늦게 도착한 bot_turn 을 걸러내는 기준이다.
  const playedTurns = new Set();
  const turnKey = (e) => (e && e.seat !== undefined && e.clock_started_ms) ? e.seat + '|' + e.clock_started_ms : null;
  let heroPauseUntil = 0;
  let streamId = null;
  let finalPayload = null;
  let settled = false;
  let resolveDrain = null;
  const drained = new Promise((resolve) => {
    resolveDrain = resolve;
  });

  const publishPrev = () => {
    if (!base || !ss) return;
    const sum = ss.seats.reduce((a, x) => a + (x.bet || 0), 0);
    S.view0 = Object.assign({}, base, {
      seats: ss.seats.map((x) => Object.assign({}, x)),
      stage: ss.stage,
      board: ss.board.slice(0, ss.boardShown),
      pot_center: ss.potCenter,
      pot_total: ss.potCenter + sum,
      prior_log: [],
      log: shownLog.slice()
    });
  };

  const maybeFinish = () => {
    if (!settled && stale()) { settled = true; resolveDrain(null); return; }
    if (settled || playing || queue.length || !finalPayload) { maybePendingHint(); return; }
    settled = true;
    clearAllSeatClocks();
    clearPendingHint();
    const payload = finalPayload;
    apply(payload);
    resolveDrain(payload);
  };

  const playNext = () => {
    if (playing || !queue.length) {
      maybeFinish();
      return;
    }
    const head = queue[0];

    /* 단일 시계 재생: 프레임의 서버 시각까지 기다린다. 그동안 봇 좌석 링은 장부가
     * 자기 구간(clock_started → act_at)에서 그리고 있다. 예전에는 이 자리에서
     * 다음 링을 미리 켜거나(_nx_), 늦은 이벤트에 0.55초를 더 붙였다(lateRings).
     * 지금은 기다릴 때도 더할 때도 없다 — 예정보다 늦었으면 바로 그린다. */
    const plan = head ? playbackPlan(serverNow(), head) : {waitMs: 0, late: true};
    const dueMs = plan.atMs;
    if (dueMs && plan.waitMs > 0) {
      playing = true;
      if (head.kind !== 'street') showBotTurn(head);   // 링 구간을 장부에 넣어 둔다(제 시각에 켜진다)
      setTimeout(() => { playing = false; playNext(); }, plan.waitMs);
      return;
    }
    // 이미 지난 액션이면 그 좌석의 링은 끝났다(행동이 보이는 순간 링은 꺼진다).
    if (head && head.kind !== 'street' && head.seat !== undefined) {
      dropSeatRing(head.seat, head.clock_started_ms);
    }

    /*
     * HERO 액션 직후 같은 스트리트의 첫 봇 액션에는 짧은 호흡을 둔다(예정표가 없는 경로만).
     * 단, HERO가 스트리트를 닫았다면 street 이벤트는 막지 않는다.
     */
    if (head && !dueMs && head.kind !== 'street' && Date.now() < heroPauseUntil) {
      playing = true;
      setTimeout(() => {
        playing = false;
        playNext();
      }, Math.max(0, heroPauseUntil - Date.now()));
      return;
    }

    playing = true;
    const e = queue.shift();
    if (turnKey(e)) playedTurns.add(turnKey(e));
    const oldStage = ss ? ss.stage : null;

    if (ss && e.kind === 'street') {
      // 보드 전환은 다음 봇 판단과 독립이다. 직전 HERO 액션이 스트리트를
      // 닫았으면 이 이벤트가 먼저 오므로, 봇 계산을 기다리지 않고 카드를 깐다.
      ss.potCenter += ss.seats.reduce((a, x) => a + (x.bet || 0), 0);
      ss.seats.forEach((x) => { x.bet = 0; });
      ss.stage = e.street || ss.stage;
      if (Array.isArray(e.board)) ss.board = e.board.slice();
      if (BOARD_AT[ss.stage] !== undefined) ss.boardShown = BOARD_AT[ss.stage];

      const sum = ss.seats.reduce((a, x) => a + (x.bet || 0), 0);
      const fv = Object.assign({}, base, {
        seats: ss.seats,
        stage: ss.stage,
        board: ss.board.slice(0, ss.boardShown),
        pot_center: ss.potCenter,
        pot_total: ss.potCenter + sum
      });
      renderSeats(fv);
      renderChips(fv, true);
      renderBoard(fv);
      renderPot(fv);
      renderHero(fv);
      $('#logline').innerHTML =
        '<span class="cur">' + (STREET[ss.stage] || ss.stage) + '</span> —';
      publishPrev();

      // 새 스트리트는 보드 모션(900ms)이 끝난 뒤 다음 좌석 시계가 켜진다.
      heroPauseUntil = 0;
      setTimeout(() => {
        playing = false;
        playNext();
      }, e.at_ms ? 360 : 360 + STREET_OPEN_PAUSE);
      return;
    }

    if (ss) {
      if (Array.isArray(e.board)) ss.board = e.board.slice();
      if (e.action === 'fold' && e.seat !== (base && base.hero_seat)) {
        markFold(e.seat);
      }
      applyEntry(ss, e);

      const renderOne = () => {
        const sum = ss.seats.reduce((a, x) => a + (x.bet || 0), 0);
        const fv = Object.assign({}, base, {
          seats: ss.seats,
          stage: ss.stage,
          board: ss.board.slice(0, ss.boardShown),
          pot_center: ss.potCenter,
          pot_total: ss.potCenter + sum
        });
        renderSeats(fv);
        renderChips(fv, false);
        renderBoard(fv);
        renderPot(fv);
        renderHero(fv);
        bubbleAt(e.seat, e);
        $('#logline').innerHTML =
          '<span class="cur">' + (STREET[ss.stage] || ss.stage) + '</span> —';

        shownLog.push({
          street: e.street || ss.stage,
          seat: e.seat,
          action: e.action,
          amount: e.amount || 0
        });
        publishPrev();

        // 모션은 그대로 두고, 다음 프레임은 서버 시각에 맞춰 바로 이어 간다.
        // (예정표가 없는 경로만 예전 템포를 쓴다 — 링은 장부가 자기 구간에서만 그린다.)
        setTimeout(() => {
          playing = false;
          playNext();
        }, e.act_at_ms ? 0 : terminalFold(ss, e) ? 0 : paceMs(e));
      };

      // 새 스트리트는 기존 재생과 똑같이 보드를 먼저 확인한 뒤 첫 액션을 보여준다.
      if (oldStage !== ss.stage) {
        const sum = ss.seats.reduce((a, x) => a + (x.bet || 0), 0);
        const boardView = Object.assign({}, base, {
          seats: ss.seats,
          stage: ss.stage,
          board: ss.board.slice(0, ss.boardShown),
          pot_center: ss.potCenter,
          pot_total: ss.potCenter + sum
        });
        renderSeats(boardView);
        renderChips(boardView, true);
        renderBoard(boardView);
        renderPot(boardView);
        renderHero(boardView);
        setTimeout(renderOne, 360);
      } else {
        renderOne();
      }
      return;
    }
    playing = false;
    playNext();
  };

  const pushEvent = (e) => {
    if (!e || settled || stale()) return;
    clearPendingHint();
    if (computingHint) {
      const row = $('#mainrow');
      if (row) row.innerHTML = '';
      computingHint = false;
    }
    queue.push(e);
    playNext();
  };

  const controller = new AbortController();
  S.abortStream = () => controller.abort();
  const requestId = crypto.randomUUID();
  const requestBody = Object.assign({}, body, {request_id: requestId});
  let progressTimer = null, progressCursor = 0, streamError = null, progressStopped = false;
  let computingHint = false;
  // 마지막 봇 이벤트를 다 보여 준 뒤 final 이 아직 안 왔을 때의 빈 화면을 없앤다.
  // 예전에는 이 시간이 화면 어디에도 표현되지 않았다(진단 §2.3).
  let pendingTimer = null, pendingHint = false;
  const clearPendingHint = () => {
    clearTimeout(pendingTimer); pendingTimer = null;
    if (!pendingHint) return;
    const row = $('#mainrow');
    if (row && row.querySelector('.wait.live')) row.innerHTML = '';
    pendingHint = false;
  };
  const maybePendingHint = () => {
    clearTimeout(pendingTimer); pendingTimer = null;
    if (settled || finalPayload || streamError || queue.length || playing) return;
    pendingTimer = setTimeout(() => {
      if (settled || finalPayload || streamError || queue.length || playing) return;
      const row = $('#mainrow');
      if (!row) return;
      row.innerHTML = '<div class="wait live">마무리 중<span class="dots"></span></div>';
      pendingHint = true;
    }, 450);
  };
  const computingTimer = setTimeout(() => {
    if (settled || playing || queue.length || finalPayload || streamError) return;
    const row = $('#mainrow');
    if (row) { row.innerHTML = '<div class="wait live">봇 판단 계산 중<span class="dots"></span></div>'; computingHint = true; }
  }, 1200);
  const receive = stepEventReceiver(
    (obj) => {
      streamId = obj.stream_id || null;
      // The request can cross the deadline in transit. Rebuild the hero
      // preview and replay from the action accepted by the server.
      if (ss && obj.hero_action &&
          (obj.hero_action !== body.action || obj.hero_amount !== body.amount)) {
        replaceHeroReplay(ss, shownLog, base, obj.hero_action, obj.hero_amount);
        previewHeroAction(obj.hero_action, obj.hero_amount);
        publishPrev();
      }
      // A buffered stream_start has an old timestamp. Fresh /ready and
      // progress responses synchronize the clock; replay never moves it back.
    },
    (obj) => {
      noteSchedule([obj.event || {}]);
      pushEvent(Object.assign({}, obj.event || {}, {_ackSeq: obj.seq}));
    },
    (payload) => { finalPayload = payload; maybeFinish(); },
    (error) => { streamError = error; resolveDrain(null); },
    (obj) => {
      // 봇 차례 시작 알림: 링 구간을 장부에 넣는다. 실제로 켜지는 시각은 서버가 정한
      // clock_started 이고(이전 봇 모션이 끝난 뒤), 행동이 재생될 때 장부에서 빠진다.
      if (settled || stale() || playedTurns.has(turnKey(obj.event))) return;
      showBotTurn(obj.event);
    }
  );
  const pollProgress = async () => {
    if (progressStopped || settled || finalPayload || streamError) return;
    const pollController = new AbortController();
    const timeout = setTimeout(() => pollController.abort(), 4000);
    try {
      const response = await fetch('/api/step-progress?request_id=' +
        encodeURIComponent(requestId) + '&after=' + progressCursor,
        {cache: 'no-store', signal: pollController.signal});
      if (response.ok && !settled && !streamError) {
        const progress = await response.json();
        if (progressStopped || settled || streamError) return;
        if (progress.server_now_ms) noteClockSample(progress.server_now_ms);
        (progress.messages || []).forEach(receive);
        progressCursor = Number(progress.cursor || progressCursor);
      }
    } catch (_) { /* The stream remains active; retry the read, never the action. */ }
    finally {
      clearTimeout(timeout);
      if (!progressStopped && !settled && !finalPayload && !streamError) progressTimer = setTimeout(pollProgress, 300);
    }
  };

  setBusy(true, msg, true);
  // HERO 액션 뒤 0.8초 호흡은 화면에만 적용한다. 서버 계산은 즉시 시작한다.
  heroPauseUntil = Date.now() + HERO_ACTION_PAUSE;
  progressTimer = setTimeout(pollProgress, 300);
  try {
    const transport = (async () => {
      const res = await fetch('/api/step-stream', {
        method: 'POST',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify(requestBody),
        signal: controller.signal
      });

      if (!res.ok) {
        let j = null;
        try { j = await res.json(); } catch (e) {}
        if (res.status === 409) {
          // 차례가 이미 넘어간 옛 요청(token 불일치)은 알릴 일이 아니다 — 조용히 현재 상태로 맞춘다.
          if (!/token 불일치/.test(((j) && (j).error) || '')) toast(((j) && (j).error) || '요청이 충돌했습니다 — 화면을 다시 맞춥니다');
          const cur = await req('/api/state', null);
          if (cur.status === 200 && cur.json) apply(cur.json);
          return null;
        }
        throw new Error((j && j.error) || ('서버 오류 ' + res.status));
      }

      if (!res.body || !res.body.getReader) {
        throw new Error('이 브라우저가 스트리밍 응답을 지원하지 않습니다');
      }

      const reader = res.body.getReader();
      const dec = new TextDecoder();
      let buf = '';

      while (true) {
        const part = await reader.read();
        buf += dec.decode(part.value || new Uint8Array(), {stream: !part.done});
        let nl;
        while ((nl = buf.indexOf('\n')) >= 0) {
          const line = buf.slice(0, nl).trim();
          buf = buf.slice(nl + 1);
          if (!line) continue;
          const obj = JSON.parse(line);
          receive(obj);
          if (streamError) throw streamError;
        }
        if (part.done) break;
      }

      const tail = buf.trim();
      if (tail) {
        const obj = JSON.parse(tail);
        receive(obj);
        if (streamError) throw streamError;
      }

      if (!finalPayload && !settled) {
        throw new Error('서버 스트림이 최종 상태 없이 종료됐습니다');
      }

      return await drained;
    })();
    const result = await Promise.race([transport, drained]);
    if (streamError) throw streamError;
    return result;
  } catch (e) {
    if (!settled) {
      settled = true;
      resolveDrain(null);
    }
    if (stale()) return null;          // resyncLive 가 끊은 스트림 — 화면은 이미 현재 상태다
    clearAllSeatClocks();
    toast('연결 실패: ' + e.message);
    try {
      const cur = await req('/api/state', null);
      if (cur.status === 200 && cur.json) apply(cur.json);
    } catch (_) {}
    return null;
  } finally {
    progressStopped = true;
    clearTimeout(progressTimer);
    clearTimeout(computingTimer);
    clearPendingHint();
    controller.abort();
    setBusy(false);
    if (S.queuedNew) {
      const q = S.queuedNew; S.queuedNew = null;
      clearTimeout(S.autoTimer); S.autoTimer = null;
      call('/api/new', q.body, q.msg);
    }
  }
}

async function call(path, body, msg, opts) {
  if (S.busy) {
    // 조용히 무시하면 버튼이 고장난 것처럼 보인다. 실제로 '새 게임 시작이
    // 안 먹는다'는 신고가 여기서 나왔다 — 다른 테이블 정산이 30~50초 걸리는
    // 동안 눌러도 아무 일도 일어나지 않았고 아무 표시도 없었다.
    // (액션바 버튼은 setBusy 가 비활성화하지만 오버레이 시트의 버튼은 아니다.)
    if (path === '/api/new') {
      // 새 게임만 예약해 둔다. 게임 액션을 예약하면 안 된다 — 직전 응답을
      // 보지 못한 채로 다음 액션을 미리 잡아두는 셈이 된다.
      S.queuedNew = { body: body, msg: msg };
      toast('정산이 끝나면 새 게임을 시작합니다');
    } else {
      toast('앞선 요청을 처리하는 중입니다 — 끝나면 다시 눌러 주세요');
    }
    return null;
  }
  setBusy(true, msg, (opts && opts.quiet) || path === '/api/step');
  const gen = S.resyncGen || 0;
  try {
    const r = await req(path, body);
    if (gen !== (S.resyncGen || 0)) {
      // 기다리는 동안 화면이 다시 보여 현재 상태로 맞췄다. 이 요청이 서버를 바꿨을 수 있으니 한 번 더 받는다.
      const s = await req('/api/state', null);
      if (s.status === 200 && s.json) apply(s.json);
      return null;
    }
    // An older server can report the same boundary as a ValueError/500.
    // Keep the automatic next-deal request alive across that response too.
    if (path === '/api/step' && body && body.action === null &&
        r.status !== 200 && r.json && /브레이크/.test(r.json.error || '')) {
      resumeAfterBreak(body, msg);
      return null;
    }
    if (r.status === 409) {
      if (path === '/api/step' && body && body.action === null &&
          r.json && r.json.code === 'break_active') {
        renderBreak(r.json);
        resumeAfterBreak(body, msg);
        return null;
      }
      // 차례가 이미 넘어간 옛 요청(token 불일치)은 알릴 일이 아니다 — 조용히 현재 상태로 맞춘다.
          if (!/token 불일치/.test(((r.json) && (r.json).error) || '')) toast(((r.json) && (r.json).error) || '요청이 충돌했습니다 — 화면을 다시 맞춥니다');
      const s = await req('/api/state', null);          // 추정하지 않고 다시 받는다
      if (s.status === 200 && s.json) apply(s.json);
      return null;
    }
    if (r.status !== 200 || !r.json) {
      toast((r.json && r.json.error) || ('서버 오류 ' + r.status));
      return null;
    }
    /* 늦게 도착한 대기 응답은 버린다.
     * 보낼 때의 화면 세대(결정/결과를 반영할 때마다 +1)와 지금 세대가 다르면, 그 사이
     * 방금 뜬 결정 화면이 있다는 뜻이다. 이 응답을 반영하면 대기 화면이 결정 화면과
     * 예약된 재생·시계를 덮어쓴다. 폴링 자체는 다음 주기에 계속된다. */
    if (r.json.waiting && opts && opts.gen !== undefined &&
        opts.gen !== liveGeneration()) {
      return null;
    }
    apply(r.json);
    return r.json;
  } catch (e) {
    toast('연결 실패: ' + e.message);
    return null;
  } finally {
    setBusy(false);
    if (S.queuedNew) {                 // 기다리는 동안 눌러둔 새 게임
      const q = S.queuedNew; S.queuedNew = null;
      clearTimeout(S.autoTimer); S.autoTimer = null;
      call('/api/new', q.body, q.msg);
    }
  }
}

/* 재생이 도는 중이면 히어로 액션을 **예약**한다.
 *
 * 예전에는 바로 보냈고, 그러면 응답이 와서 stopReplay 가 남은 봇 액션 재생을
 * 끊어버렸다 — 앞사람들이 뭘 했는지 못 보고 화면이 건너뛰었다.
 * 이제는 재생이 끝나는 순간(finalFrame)에 보낸다. 테이블 터치로 재생을
 * 건너뛰는 동작은 두지 않는다.
 *
 * '다음 핸드'(action === null)는 예약하지 않는다. 그건 결과 화면에서 누르는
 * 것이라 재생 중일 수가 없다.
 */
function previewHeroAction(action, amount) {
  const actionBar = $('#actionbar');
  if (actionBar) actionBar.classList.remove('turn-open');
  const v = S.view;
  if (!v || v.type !== 'decision' || action === null) return;

  const seats = (v.seats || []).map((x) => Object.assign({}, x));
  const me = seats.find((x) => x.seat === v.hero_seat);
  if (!me) return;

  if (action === 'fold') {
    me.in_hand = false;

  } else if (action !== 'check') {
    let target = me.bet || 0;

    if (action === 'call') {
      target += Number((v.legal || {}).call || 0);

    } else if (action === 'bet' || action === 'raise') {
      target = Number(amount || target);

    } else if (action === 'allin') {
      const rz = (v.legal || {}).raise;

      target = rz && rz.max_to !== undefined
        ? Number(rz.max_to)
        : (me.bet || 0) + (me.stack || 0);
    }

    target = Math.max(me.bet || 0, target);

    const add = Math.max(0, target - (me.bet || 0));

    me.stack = Math.max(0, (me.stack || 0) - add);
    me.bet = target;
    me.allin = me.stack <= 0;
  }

  const sum = seats.reduce((a, x) => a + (x.bet || 0), 0);

  const pv = Object.assign({}, v, {
    seats: seats,
    pot_total: (v.pot_center || 0) + sum
  });

  renderSeats(pv);
  renderChips(pv, false);
  renderPot(pv);
  renderHero(pv);

  const row = $('#mainrow');

  if (row) {
    let txt = ACT[action] || action;

    if ((action === 'bet' || action === 'raise') && amount) {
      txt += ' ' + fmt(amount);
    }

    row.innerHTML = '<div class="wait quiet">나 ' + txt + '</div>';
  }

  closeRaise();
}

function send(action, amount) {
  if (S.token === null || S.token === undefined) {
    sync();
    return;
  }

  if (action !== null && S.timingOn && S.botReadyAtMs && serverNow() < S.botReadyAtMs - 250) {
    toast('아직 차례가 아닙니다');
    return;
  }

  if (action !== null && S.actionDeadlineMs && serverNow() >= S.actionDeadlineMs) {
    action = heroTimeoutAction(S.view);
    amount = 0;
    S.timeoutSubmitting = true;
  }

  // 클릭/자동 액션이 확정되는 순간 카운트다운은 즉시 끝난다.
  // 응답 전 readReady()가 같은 서버 deadline을 다시 받아도 재-arm하지 않는다.
  if (action !== null) {
    S.actionSubmitted = true;
    stopActionClock();
  }

  if (action !== null && S.replayDone) {
    S.queuedAction = {
      action: action,
      amount: amount | 0
    };
    markQueued(action);
    return;
  }

  // 클릭 즉시 내 액션을 먼저 보여준다.
  previewHeroAction(action, amount);

  const payload = {
    action: action,
    amount: amount | 0,
    token: S.token
  };

  if (action === null) {
    call('/api/step', payload, '다음 핸드 준비 중…');
  } else {
    callStepStream(payload, '진행 중…');
  }
}

function markQueued(action) {
  const actionBar = $('#actionbar');
  if (actionBar) actionBar.classList.remove('turn-open');
  const row = $('#mainrow');
  if (row) {
    row.innerHTML = '<div class="wait quiet">' + (ACT[action] || action) +
      ' 예약됨 — 앞사람 액션이 끝나면 진행합니다</div>';
  }
  closeRaise();
}

function flushQueued() {
  if (!S.queuedAction) return false;

  const q = S.queuedAction;
  S.queuedAction = null;

  previewHeroAction(q.action, q.amount);

  callStepStream(
    {
      action: q.action,
      amount: q.amount,
      token: S.token
    },
    '진행 중…'
  );

  return true;
}

function sync(quiet) {
  // 대기 중 폴링은 quiet — 0.8초마다 '상태를 받는 중…' 로딩 상자가 테이블을 가리면 안 된다.
  // 요청 시점의 화면 세대를 함께 넘겨, 늦게 도착한 대기 응답이 방금 뜬 결정 화면을 덮지 않게 한다.
  call('/api/state', null, '상태를 받는 중…', {quiet: !!quiet, gen: liveGeneration()});
}

/* ---------------- 입장 대기: 실제 핸드 1배속 관전 ----------------
 * 필드를 따라잡는(동기화) 동안에는 아직 내 결정 화면이 없다. 예전에는 이 구간을
 * 빈 펠트 + '토너먼트 대기' 시트로 덮었고, a65410a 뒤로는 필드의 **정지 스냅샷**을
 * 보여 줬다(판이 진행되지 않았다).
 *
 * 지금은 서버가 대표 테이블의 최근 완료 핸드를 `spectate` 프레임으로 내려 주고,
 * 화면은 그 프레임을 서버 시각(t0 + at)에 맞춰 1배속으로 그린다 — 딜·베팅·보드·
 * 쇼다운이 실제로 지나간다. `preview_view` 는 그 테이블의 모양(좌석·포지션·블라인드·
 * 레벨)으로 남는다.
 *
 * 대기 응답은 **내 화면 상태(S.view/S.handNo/S.stage)를 덮지 않는다.** 늦게 도착한
 * 대기 응답이 방금 뜬 결정 화면을 미리보기로 되돌리던 경합(§5-2)을 여기서 끊는다.
 * 표시 전용이다 — 서버 상태·엔진·기록은 그대로이고 여기서 보내는 요청도 없다.
 */
function waitBandText(resp) {
  const m = String(resp.message || '');
  const pct = Math.max(0, Math.min(99, Math.round(Number(resp.sync_progress) || 0)));
  const rest = m.match(/남은 시간\s*([^.]*)/);
  if (/휴식/.test(m)) {
    return {label: '관전 중 · 대회 휴식' +
      (rest ? ' · 남은 시간 ' + rest[1].trim() : ' 중'), pct: null};
  }
  if (/동기화 중/.test(m)) return {label: '관전 중 · 동기화 ' + pct + '%', pct};
  if (/좌석을 준비/.test(m)) return {label: '관전 중 · 좌석 준비 중', pct};
  if (/시작을 기다리고/.test(m)) return {label: '관전 중 · 대회 시작을 기다리는 중', pct: null};
  if (/참가가 접수/.test(m)) return {label: '관전 중 · 다음 완료 핸드에 입장', pct: null};
  // 모르는 문구는 서버 문장의 첫 마디만 짧게 싣는다(의미를 지어내지 않는다).
  const cut = m.indexOf('. ');
  const one = cut > 0 ? m.slice(0, cut) : m;
  return {label: '관전 중' + (one ? ' · ' + one : ''), pct: null};
}

/* 관전 재생 상태. 같은 핸드(table_id|hand_no)를 다시 받으면 처음부터 되감지 않는다 —
 * 0.8초마다 딜이 다시 시작하면 정지 화면과 다를 바 없다. */
const SPECTATE = {
  key: null,          // table_id|hand_no
  t0: 0,              // 그 핸드의 프레임 0점(서버 절대 ms)
  frames: [],
  cursor: 0,
  timer: null,
  base: null,         // preview_view (좌석·포지션·레벨)
  ss: null,           // {seats, potCenter, stage, boardShown, board}
  stacks: {},         // seat -> 시작 스택
  revealed: {},
};

function stopSpectate() {
  if (SPECTATE.timer) clearInterval(SPECTATE.timer);
  SPECTATE.timer = null;
  SPECTATE.key = null;
  SPECTATE.frames = [];
  SPECTATE.cursor = 0;
  SPECTATE.base = null;
  SPECTATE.ss = null;
}

/* 관전 상태를 렌더 함수가 아는 뷰 모양으로 만든다. */
function spectateView() {
  const b = SPECTATE.base || {};
  const ss = SPECTATE.ss;
  if (!ss) return b;
  const bets = ss.seats.reduce((a, x) => a + (x.bet || 0), 0);
  return Object.assign({}, b, {
    type: 'preview', hand_no: SPECTATE.handNo || 0, stage: ss.stage,
    seats: ss.seats, board: (ss.board || []).slice(0, ss.boardShown),
    pot_center: ss.potCenter, pot_total: ss.potCenter + bets,
    hero_seat: null, hero_hole: [], legal: {}, log: [], prior_log: [],
    spectating: b.spectating || {seat: null, pid: null, stack: null},
  });
}

function drawSpectate() {
  const v = spectateView();
  if (!v || !v.seats) return;
  renderSeats(v);
  renderChips(v, S.spectateStreetChanged === true);
  S.spectateStreetChanged = false;
  renderBoard(v);
  renderPot(v);
  renderHero(v);
}

/* 서버가 준 관전 타임라인을 받아 재생 위치를 맞춘다. */
function applySpectatePayload(spec, preview) {
  const key = String(spec.table_id) + '|' + String(spec.hand_no);
  if (SPECTATE.key === key) {
    SPECTATE.base = preview;           // 레벨·블라인드 등 테이블 모양은 갱신
    return;
  }
  stopSpectate();
  SPECTATE.key = key;
  SPECTATE.handNo = spec.hand_no;
  SPECTATE.base = preview;
  SPECTATE.t0 = Number(spec.t0 || 0);
  SPECTATE.frames = (spec.frames || []).slice();
  SPECTATE.cursor = 0;
  SPECTATE.stacks = spec.stack_by_seat || {};
  SPECTATE.revealed = {};
  const seatsBySlot = {};
  (preview.seats || []).forEach((s) => { seatsBySlot[s.seat] = s; });
  const seatPid = spec.seat_pid || {};
  SPECTATE.ss = {
    seats: (preview.seats || []).map((s) => Object.assign({}, s, {
      pid: seatPid[s.seat] !== undefined ? seatPid[s.seat] : s.pid,
      stack: SPECTATE.stacks[s.seat] !== undefined ? SPECTATE.stacks[s.seat] : s.stack,
      bet: 0, in_hand: true, allin: false,
    })),
    potCenter: 0, stage: 'preflop', boardShown: 0, board: [],
  };
  S.dealt = null;                    // 관전은 딜 애니메이션 없이 바로 카드가 놓인 상태로
  S.reveal = null;
  resetFolding();
  clearBubbles();
  drawSpectate();
  // 이미 지난 프레임은 즉시 반영하고(늦게 들어와도 따라잡기), 남은 프레임은 tick 이 그린다.
  spectateSeek();
  if (SPECTATE.timer) clearInterval(SPECTATE.timer);
  SPECTATE.timer = setInterval(spectateSeek, 100);
}

/* 지금 시각까지의 프레임을 반영한다. 클라가 시간을 더하지 않는다. */
function spectateSeek() {
  if (!SPECTATE.frames.length) return;
  const now = serverNow();
  let drew = false;
  while (SPECTATE.cursor < SPECTATE.frames.length &&
         SPECTATE.t0 + Number(SPECTATE.frames[SPECTATE.cursor].at || 0) <= now) {
    applySpectateFrame(SPECTATE.frames[SPECTATE.cursor]);
    SPECTATE.cursor++;
    drew = true;
  }
  if (drew) drawSpectate();
  if (SPECTATE.cursor >= SPECTATE.frames.length && SPECTATE.timer) {
    clearInterval(SPECTATE.timer);
    SPECTATE.timer = null;           // 재생 끝 — 다음 폴링이 다음 핸드를 준다
  }
}

function applySpectateFrame(f) {
  const ss = SPECTATE.ss;
  if (!ss || !f) return;
  if (f.kind === 'deal') {
    ss.seats.forEach((s) => { s.in_hand = true; s.bet = 0; });
    return;
  }
  if (f.kind === 'street') {
    // 베팅을 팟으로 모으고 보드를 공개한다(applyEntry 와 같은 산술).
    applyEntry(ss, {street: f.street, seat: -1, action: 'street', amount: 0});
    if (Array.isArray(f.board)) ss.board = f.board.slice();
    S.spectateStreetChanged = true;
    return;
  }
  if (f.kind === 'action') {
    const e = {street: f.street, seat: f.seat, action: f.action, amount: f.amount};
    if (f.action === 'fold') markFold(f.seat);
    applyEntry(ss, e);
    bubbleAt(f.seat, e);
    return;
  }
  if (f.kind === 'result') {
    const shown = f.shown_hole || {};
    Object.keys(shown).forEach((seat) => {
      S.reveal = S.reveal || {};
      S.reveal[Number(seat)] = shown[seat];
    });
    const names = (f.winners || []).map((seat) => {
      const s = ss.seats.find((x) => x.seat === seat);
      return s ? (s.pos || (seat + '번')) : (seat + '번');
    });
    if (names.length) {
      $('#logline').innerHTML = '<span class="cur">' + (f.showdown ? 'SHOWDOWN' : 'RESULT') +
        '</span> — ' + esc(names.join(', ')) + ' 승';
    }
  }
}

/* 대기 중에는 0.8초마다 다시 묻는다. 그때마다 '상태를 받는 중…' 로딩 상자를 띄우면
 * 바로 보여 주려던 테이블을 상자가 반복해서 가린다 — 조용히 다시 묻는다. */
function renderWaitPreview(resp, v, spec) {
  const row = $('#mainrow');
  const sheet = !!$('#waitingLobby');
  stopReplay();
  closeRaise();
  clearBubbles();
  resetFolding();
  // 앞선 폴링이 띄운 대기 시트만 걷는다(사용자가 연 기록/설정 시트는 그대로 둔다).
  if (sheet || $('#overlay').hidden) hideOverlay();

  S.spectating = true;
  S.prevBets = null;
  S.reveal = null;
  S.winners = null;
  S.awards = null;
  S.bestFive = null;
  S.heroSig = null;
  S.showdownFrame = null;
  clearAllSeatClocks();              // 이 테이블은 아직 내 차례가 아니다 — 좌석 링 없음
  // 주의: S.view / S.view0 / S.handNo / S.stage 는 건드리지 않는다(내 화면의 기준값이다).

  /* 0.8초마다 좌석을 통째로 다시 그리면 초상화·이름표가 계속 새로 만들어져 깜빡인다.
   * 테이블 모양(테이블·좌석·레벨·자리)이 그대로면 테이블은 그대로 두고 띠만 고친다. */
  const sig = JSON.stringify([
    v.table_id, v.n_slots, v.button_seat, v.sb_seat, v.bb_seat,
    (v.level || {}).n, (v.level || {}).sb, (v.level || {}).bb, (v.level || {}).ante,
    (v.seats || []).map((s) => [s.seat, s.pid, s.pos, s.stack])
  ]);
  if (spec && (spec.frames || []).length) {
    applySpectatePayload(spec, v);
  } else {
    stopSpectate();
    if (S.waitPreviewSig !== sig) {
      S.waitPreviewSig = sig;
      renderTop(v, true);            // 미리보기에서는 /api/ready 를 따로 부르지 않는다
      renderSeats(v);
      renderChips(v, false);
      renderBoard(v);
      renderHero(v);
      // 이 테이블의 팟은 서버 상태가 아니다 — 지난 판의 숫자를 남기지 않는다.
      $('#pot').textContent = '';
      $('#potsub').innerHTML = '';
    }
  }
  if (S.waitPreviewSig !== sig) {
    S.waitPreviewSig = sig;
    renderTop(v, true);
  }

  row.hidden = false;
  let band = row.querySelector('.waitband');
  if (!band) {
    row.innerHTML = '';
    band = document.createElement('div');
    band.className = 'waitband';
    band.innerHTML = '<span class="wbdot" aria-hidden="true"></span>' +
      '<span class="wbtxt"></span><span class="wbprog"><i></i></span>' +
      '<button type="button" id="waitLobby">로비로</button>';
    row.appendChild(band);
    band.querySelector('#waitLobby').onclick = () => { location.href = '/'; };
  }
  const t = waitBandText(resp);
  const txt = band.querySelector('.wbtxt');
  if (txt.textContent !== t.label) txt.textContent = t.label;
  const prog = band.querySelector('.wbprog');
  prog.hidden = t.pct == null;
  if (t.pct != null) prog.querySelector('i').style.width = t.pct + '%';
  S.waitBand = true;
}

/* ---------------- 응답 반영 ---------------- */
/* 세대 가드: 대기 폴링 응답이 방금 뜬 결정/결과 화면을 덮지 않게 한다.
 * apply() 는 실제(비대기) 화면을 반영할 때마다 S.liveGen 을 올리고, sync() 는
 * 요청을 보낼 때의 세대를 기억했다가 응답이 대기 상태면 비교한다. */
function liveGeneration() { return S.liveGen || 0; }

function apply(resp) {
  /* 순서가 중요하다: 이전 화면의 시계를 먼저 지우고, 이 응답의 시계를 그 위에 놓는다.
   * 예전에는 반대라서 응답에 실려 온 base/시작 시각이 방금 지워졌다 — 그 뒤에는
   * '링 없이 70초'만 흐르거나 타임뱅크 전환이 일어나지 않았다. */
  stopActionClock();
  noteTiming(resp);
  if (resp && resp.bot_schedule) {
    noteSchedule(resp.bot_schedule);
    noteTiming(resp);
  }
  // 서버 응답이 새 화면의 원본이다. 같은 decision으로 돌아온 경우에도
  // 그 화면에서 다시 정상적으로 deadline을 arm할 수 있다.
  S.actionSubmitted = false;
  S.last = resp;
  S.token = resp.token;
  if (resp && !resp.waiting) S.liveGen = liveGeneration() + 1;   // 실제 화면 = 새 세대

  clearTimeout(S.autoTimer);
  S.autoTimer = null;

  if (resp.waiting) {
    S.waitingOpen = true;
    const preview = (!resp.registration_refunded && resp.preview_view &&
                     (resp.preview_view.seats || []).length) ? resp.preview_view : null;
    if (preview) {
      // 필드를 따라잡는 동안에도 실제 테이블에서 지금 끝난 핸드를 1배속으로 본다.
      renderWaitPreview(resp, preview, resp.spectate || null);
    } else {
      S.waitBand = false;              // 직전 폴링의 미리보기 띠는 innerHTML 로 걷힌다
      S.waitPreviewSig = null;
      $('#mainrow').innerHTML = '<div class="wait">'+(resp.registration_refunded ? '참가비 환불 완료' : '토너먼트 입장 준비 중')+'</div>';
      closeRaise(); $('#hero').hidden = true;
      // Polling owns the waiting sheet, not a history/settings sheet opened over it.
      if ($('#waitingLobby') || $('#overlay').hidden) {
        showOverlayPersistent('<h2>'+(resp.registration_refunded ? '참가비 환불 완료' : '토너먼트 대기')+'</h2><div class="sub">'+esc(resp.message)+
          '</div><div class="actions"><button id="waitingLobby" type="button">로비로</button></div>');
        $('#waitingLobby').onclick=()=>location.href='/';
      }
    }
    if(!resp.registration_refunded) S.autoTimer=setTimeout(()=>sync(true),800);
    return;
  }

  // 실제 화면(결정/결과)이 왔으면 대기 관전 재생은 끝난다 — 관전 ticker 가 좌석을 덮지 않게 멈춘다.
  stopSpectate();

  if (S.waitBand) {
    S.waitBand = false;
    S.waitPreviewSig = null;
    const row = $('#mainrow');
    const band = row && row.querySelector('.waitband');
    if (band) band.remove();
  }

  if (S.waitingOpen) {
    S.waitingOpen = false;
    if ($('#waitingLobby')) hideOverlay();
  }

  if (resp.no_game) {
    showNewGame();
    return;
  }

  if (resp.game_over) {
    showGameOver(resp);
    return;
  }

  const v = resp.view;

  if (!v) {
    showNewGame('상태를 읽지 못했습니다.');
    return;
  }

  // 새 결정 화면부터는 다시 내 차례다 — 이전 판의 관전 상태를 지운다.
  if (v.type === 'decision') {
    S.spectating = false;
  }

  const moveNote = tableMoveNote(v);
  if (moveNote) {
    S.pendingMoveNote = moveNote;
  }

  // 새 서버 응답으로 덮기 전에 직전 decision을 보관.
  const prevView = S.view0;

  S.view = v;
  S.historyHand = v;
  S.historyHandComplete = false;

  // 새 서버 응답은 새 렌더 세대다.
  // 이전 핸드에서 늦게 깨어난 timeout/fetch 콜백은 화면을 건드리지 못한다.
  S.epoch = (S.epoch || 0) + 1;

  stopReplay();

  // 새 판의 첫 시계(봇 링 또는 HERO 차례)가 시작되는 서버 시각. 딜 연출을 여기에 맞춰 끝낸다(dealThen).
  const dealAt0 = (!resp.resume && S.handNo !== v.hand_no) ? handDealAtMs(resp) : null;
  S.handFirstClockMs = dealAt0 === null ? null : dealAt0 + HAND_DEAL_MS;

  if (resp.resume) {
    const at = serverNow();
    const opening = resp.opening_view;
    // 처음 보는 판이고 서버에서 아직 딜 시간 안이면(입장 첫 판, 딜 직후 복귀) 딜 모션을 남은 시간에 맞춰 보여 준다.
    const resumeDealAt = S.handNo !== v.hand_no ? handDealAtMs(resp) : null;
    const dealLive = v.type === 'decision' && opening && opening.type === 'decision' &&
      resumeDealAt !== null && at < resumeDealAt + HAND_DEAL_MS - 1500;
    clearBubbles();
    resetFolding();
    S.prevBets = null;
    S.reveal = null;
    S.winners = null;
    S.awards = null;
    S.bestFive = null;
    S.heroSig = null;
    S.showdownFrame = null;
    S.pendingMoveNote = null;
    S.boardLen = 0;
    S.handNo = v.hand_no;
    S.stage = v.stage;
    S.logLen = (v.log || []).length;
    if (!S.overlayPinned) hideOverlay();
    renderTop(v);
    closeRaise();
    $('#mainrow').hidden = false;
    $('#mainrow').innerHTML = '';
    S.view0 = opening || null;
    if (v.type === 'result') {
      S.won = (resp.remaining === 1 && !resp.busted);
      S.entries = resp.entries || S.entries;
      if (!spectateTail(v, at)) finishResult(v, at);
    } else if (dealLive) {
      S.handFirstClockMs = resumeDealAt + HAND_DEAL_MS;
      const ep = S.epoch || 0;
      renderBoard(opening);
      dealThen(opening, () => {
        if (!epochAlive(ep)) return;
        if (!playDecisionTail(opening, v, serverNow())) {
          snapshotPaint(() => { renderBoard(v); finalFrame(v); });
        }
        S.view0 = v;
      });
    } else {
      if (!playDecisionTail(opening, v, at)) {
        snapshotPaint(() => { renderBoard(v); finalFrame(v); });
      }
      S.view0 = v;
    }
    return;
  }

  if (v.type === 'result') {
    S.won = (resp.remaining === 1 && !resp.busted);
    S.entries = resp.entries || S.entries;

    const opening = resp.opening_view || null;
    const freshAutoResult =
      !!opening &&
      String(S.handNo) !== String(v.hand_no);

    if (freshAutoResult) {
      const resultEpoch = S.epoch || 0;

      clearBubbles();
      resetFolding();

      S.boardLen = 0;
      S.prevBets = null;
      S.reveal = null;
      S.winners = null;
      S.awards = null;
      S.bestFive = null;
      S.heroSig = null;
      S.showdownFrame = null;

      if (!S.overlayPinned) {
        hideOverlay();
      }

      renderTop(opening);
      closeRaise();

      $('#mainrow').hidden = false;
      $('#mainrow').innerHTML = '';

      renderBoard(opening);

      $('#logline').innerHTML =
        '<span class="cur">' +
        (STREET[opening.stage] || opening.stage) +
        '</span> —';

      S.view0 = opening;
      S.handNo = opening.hand_no;
      S.stage = opening.stage;
      S.logLen = 0;

      dealThen(opening, () => {
        if (!epochAlive(resultEpoch)) return;

        S.view0 = opening;

        if (!spectateTail(v)) {
          finishResult(v);
        }
      });

    } else {
      if (!spectateTail(v)) {
        finishResult(v);
      }
    }

    return;
  }

  const freshHand = S.handNo !== v.hand_no;
  const streetChanged =
    !freshHand &&
    S.stage !== v.stage;

  const newLog =
    (freshHand || streetChanged)
      ? (v.log || [])
      : (v.log || []).slice(S.logLen);

  if (freshHand) {
    clearBubbles();
    resetFolding();

    S.boardLen = 0;
    S.prevBets = null;
    S.reveal = null;
    S.winners = null;
    S.awards = null;
    S.bestFive = null;
    S.heroSig = null;
    S.showdownFrame = null;
  }

  if (!S.overlayPinned) {
    hideOverlay();
  }

  renderTop(v);
  closeRaise();

  $('#mainrow').hidden = false;

  /*
   * 일반 액션 응답에서는 previewHeroAction()이 만든 마지막 자연스러운
   * 프레임을 그대로 유지한다.
   *
   * 새 핸드만 이전 결과 버튼/문구를 비운다.
   */
  if (freshHand) {
    $('#mainrow').innerHTML = '';
  }

  if (freshHand) {
    const startFreshHand = () => {
      renderBoard(v);

      $('#logline').innerHTML =
        '<span class="cur">' +
        (STREET[v.stage] || v.stage) +
        '</span> —';

      dealThen(
        v,
        () => playSequence(v, newLog, true)
      );
    };

    if (S.pendingMoveNote) {
      const note = S.pendingMoveNote;
      S.pendingMoveNote = null;

      showTableMove(
        note,
        v.hero_seat,
        startFreshHand
      );
    } else {
      startFreshHand();
    }

  } else {
    /*
     * 최종 서버 화면을 먼저 띄우지 않는다.
     *
     * 현재 화면
     * -> 남은 봇 액션
     * -> 칩 수거
     * -> 새 보드
     * -> 다음 스트리트 액션
     */
    if (!playDecisionTail(prevView, v)) {
      if (streetChanged) {
        renderChips(v, true);
        renderBoard(v);
        playSequence(v, v.log || [], true);
      } else {
        playSequence(v, newLog, false);
      }
    }
  }

  // 다음 서버 응답의 출발점.
  S.view0 = v;

  S.handNo = v.hand_no;
  S.stage = v.stage;
  S.logLen = (v.log || []).length;

  if (v.error) {
    toast(v.error);
  }
}

/* ---------------- 시작 ---------------- */
$('#bLog').addEventListener('click', showHistory);
$('#bMenu').addEventListener('click', showMenu);
$('#rankScrim').addEventListener('click', closeRankDrawer);

// 순위 창은 화면 왼쪽 가장자리를 누르고 오른쪽으로 끌 때만 열린다(아무 데서나 열리면 화면이
// 어두워졌다 밝아지는 오작동이 있었다). 닫기: 창을 왼쪽으로 밀거나 바깥(어두운 곳)을 누른다.
bindRankDrag($('#tablewrap'), true, () => !S.rankOpen && $('#overlay').hidden, false, RANK_EDGE_PX);
bindRankDrag($('#hero'), true, () => !S.rankOpen && $('#overlay').hidden, false, RANK_EDGE_PX);
bindRankDrag($('#rankDrawer'), false, () => S.rankOpen);

// 금액(스택·벳·팟)을 누르면 칩 ↔ BB.
document.addEventListener('click', (e) => {
  const t = e.target.closest && e.target.closest('.amt, .chips, #potline, .pod .meta, #heroinfo .stack');
  if (!t || (e.target.closest && e.target.closest('button'))) return;
  toggleAmtUnit();
});
$('#seats').addEventListener('click', (e) => {
  const b = e.target.closest && e.target.closest('button.memo');
  if (!b) return;
  e.stopPropagation();
  openMemo(b.dataset.pid, b.dataset.label);
});
$('#seats').addEventListener('pointerdown', (e) => {
  if (e.target.closest && e.target.closest('button.memo')) e.stopPropagation();
}, true);
document.addEventListener('keydown', (e) => {
  if (e.key !== 'Escape') return;
  if (S.rankOpen) closeRankDrawer();
  else hideOverlay();
});
/* 좌석(캐릭터·이름표·스택) 크기를 화면 면적에 비례시킨다. 기준 화면 390×844 에서 1배,
 * S23(약 360×760)은 약 0.91배(0.80배는 너무 작다는 사용자 의견, 2026-10-20). 0.7~1.05 사이로 묶는다. */
function applySeatScale() {
  const w = window.innerWidth || 390, h = window.innerHeight || 844;
  const s = Math.max(0.7, Math.min(1.05, Math.sqrt((w * h) / (390 * 844))));
  document.documentElement.style.setProperty('--seat-scale', s.toFixed(3));
  const box = $('#seats');
  if (box) fitSeatsInView(box);
}
applySeatScale();
window.addEventListener('resize', applySeatScale);
memoLoad().finally(sync);

if (location.hash === '#history') {
  setTimeout(showHistory, 250);
}

/* 앱을 나갔다 돌아왔을 때: 안드로이드는 안 보이는 웹 화면을 멈추지만 서버의 게임은 계속 진행된다.
 * 다시 보이면 서버의 현재 상태(/api/state, 재접속 응답)를 받아 지금 시점으로 맞춘다 — 지난 딜·블라인드·
 * 봇 행동은 끝난 모습으로, 아직 오지 않은 봇 행동은 제 시각에, HERO 차례면 서버 기준 남은 시간으로.
 * 진행 중이던 재생·스트림·다음 판 예약은 버린다(옛 화면이 판 처음부터 다시 틀던 문제). */
let hiddenSince = 0;
document.addEventListener('visibilitychange', () => {
  if (document.hidden) { hiddenSince = Date.now(); return; }
  const away = hiddenSince ? Date.now() - hiddenSince : 0;
  hiddenSince = 0;
  if (away >= 1500) resyncLive();
});
// 안드로이드 WebView 가 visibilitychange 를 보내지 않는 경우의 안전장치: 화면이 얼었다 풀리면
// 1초 간격 타이머 사이의 실제 시간이 크게 벌어진다 — 그때도 지금 시점으로 맞춘다.
let lastBeat = Date.now();
setInterval(() => {
  const now = Date.now();
  if (now - lastBeat > 4000 && !document.hidden) resyncLive();
  lastBeat = now;
}, 1000);
async function resyncLive() {
  S.resyncGen = (S.resyncGen || 0) + 1;
  const gen = S.resyncGen;
  if (S.abortStream) { try { S.abortStream(); } catch (_) {} }
  clearTimeout(S.autoTimer); S.autoTimer = null;
  stopReplay();
  clearAllSeatClocks();
  try {
    const r = await req('/api/state', null);
    if (gen !== S.resyncGen || !r.json) return;
    if (r.status === 200) { setBusy(false); apply(r.json); }
  } catch (_) { /* 연결이 돌아오면 평소 흐름(ready 조회)이 다시 맞춘다 */ }
}

// Keep the clock moving during hero decisions and animations too.
let clockRequestPending = false;
// Display time advances from the last server anchor, independently of HTTP.
setInterval(() => {
  if (!document.hidden) paintTournamentClock();
}, 200);
setInterval(async () => {
  if (clockRequestPending || document.hidden) return;
  clockRequestPending = true;
  try {
    const ready = await readReady();
    updateBreakFromReady(ready);
  } catch (_) { /* Retain the last confirmed value; retry next tick. */ }
  finally { clockRequestPending = false; }
}, 1000);
