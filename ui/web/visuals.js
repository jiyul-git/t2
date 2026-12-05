/* Presentation only: stable portraits and bounded gaze, independent of game RNG. */
(function (root) {
  'use strict';
  // Static portraits; eye centers use each extracted image's local pixels.
  const portraits = [
    // 판타지 모험가 소년(내 초상화) — 눈동자·하이라이트를 그림 안에 직접 그렸다(baked).
    // 그래서 흰자 위에 눈동자를 덧그리지 않는다.
    {size:[433,410], eyes:[[175,204],[260,204]], baked:true},
    {size:[395,367], eyes:[[108,201],[246,200]]},
    {size:[375,408], eyes:[[106,243],[244,242]]},
    {size:[405,345], eyes:[[123,164],[281,163]]},
    {size:[365,394], eyes:[[108,227],[255,226]]},
    {size:[341,399], eyes:[[100,237],[240,237]]},
    {size:[398,367], eyes:[[111,172],[286,171]]},
    {size:[406,382], eyes:[[126,212],[280,212]]},
    {size:[385,329], eyes:[[110,141],[281,141]]}
  ];
  function portraitIndex(pid) {
    const n = Number(pid);
    return Number.isFinite(n) ? ((Math.trunc(n) % portraits.length) + portraits.length) % portraits.length : 0;
  }
  function gazeOffset(dx, dy, radius) {
    if (![dx, dy, radius].every(Number.isFinite) || radius <= 0) return {x:0, y:0};
    const distance = Math.hypot(dx, dy);
    const scale = distance ? Math.min(1, distance / 120) * radius / distance : 0;
    return {x: dx * scale, y: dy * scale};
  }
  // 프로필에서 고른 내 캐릭터(로비 lobby.js 가 저장). 없으면 예전처럼 pid 로 정한다.
  function heroPortrait() {
    try {
      const raw = localStorage.getItem('t2profile_avatar');
      if (raw === null || raw === '') return null;
      const v = Number(raw);
      return Number.isInteger(v) && v >= 0 && v < portraits.length ? v : null;
    } catch (e) { return null; }
  }
  // Keep continuing players' portraits and assign newcomers an unused portrait.
  // Hero participates in the same pool; missing pid falls back to the seat.
  function createTableAllocator() {
    let previous = new Map();
    const key = s => s.hero ? 'hero' : s.pid != null ? 'pid:'+s.pid : 'seat:'+s.seat;
    return function tablePortraits(seats) {
      const roster = [...seats].sort((a,b) => Number(b.hero)-Number(a.hero) || a.seat-b.seat);
      const next = new Map(), used = new Set(), result = new Map();
      // 프로필에서 고른 내 캐릭터는 항상 내 것이다(봇이 먼저 쓰고 있었어도 비켜 준다).
      const pick = heroPortrait(), me = roster.find(s => s.hero);
      if (me && pick !== null) { next.set(key(me), pick); used.add(pick); result.set(me.seat, pick); }
      for (const s of roster) {
        if (result.has(s.seat)) continue;
        const id = previous.get(key(s));
        if (id !== undefined && !used.has(id)) {
          next.set(key(s), id); used.add(id); result.set(s.seat, id);
        }
      }
      for (const s of roster) {
        if (result.has(s.seat)) continue;
        let id = s.hero && heroPortrait() !== null ? heroPortrait() : portraitIndex(s.pid);
        for (let count=0; count<portraits.length && used.has(id); count++) id=(id+1)%portraits.length;
        next.set(key(s), id); used.add(id); result.set(s.seat, id);
      }
      previous = next;
      return result;
    };
  }
  const tablePortraits = createTableAllocator();
  function avatarHTML(pid) {
    const index = portraitIndex(pid), p = portraits[index];
    const [w,h] = p.size;
    // 눈동자 크기는 초상화마다 다르다(눈 흰자가 작은 그림은 작은 눈동자).
    // baked 초상화는 그림에 이미 눈동자가 있어 덧그리지 않는다.
    const [pw,ph] = p.pupil || [28,32];
    const eyes = p.baked ? '' : p.eyes.map(([ex,ey]) =>
      '<i class="portrait-pupil" style="left:'+(ex/w*100)+'%;top:'+(ey/h*100)+'%;width:'+(pw/w*100)+'%;height:'+(ph/h*100)+'%"></i>'
    ).join('');
    return '<span class="portrait" data-portrait="'+index+'" aria-hidden="true" style="aspect-ratio:'+w+'/'+h+'">'+
      '<img draggable="false" alt="" src="assets/portraits/'+String(index+1).padStart(2,'0')+'.png" style="width:100%;left:0;top:0">'+eyes+'</span>';
  }
  /* ---------------- 좌석 착석 캐릭터 ----------------
   * 9인 테이블 둘레에 실제로 앉은 16비트 캐릭터. 캐릭터는 pid 가 아니라
   * '테이블에서 그 자리가 어느 각도인가'로 정해진다 — 자리마다 몸이 돌아간
   * 그림이 따로 있어서, 그 자리에 앉은 사람은 그 각도로 앉아 있게 된다.
   * 히어로(내 자리, 맨 아래)는 테이블을 바라보는 뒷모습(의자 등·하반신 포함).
   * 순서: 1=아래 오른쪽, 2=오른쪽, 3=위 오른쪽, 4=맨 위 오른쪽,
   *       5=맨 위 왼쪽, 6=위 왼쪽, 7=왼쪽, 8=아래 왼쪽 (시계 방향). */
  const SEAT_CHAR_BY_BUCKET = {
    1: 'bear',      // 아래 오른쪽 — 반쯤 등진 자세
    2: 'magpie',    // 오른쪽 — 옆모습(테이블 쪽으로)
    3: 'warrior',   // 위 오른쪽 — 반정면
    4: 'tiger',     // 맨 위 오른쪽 — 정면
    5: 'crane',     // 맨 위 왼쪽 — 정면
    6: 'merchant',  // 위 왼쪽 — 반정면
    7: 'fox',       // 왼쪽 — 옆모습
    8: 'otter'      // 아래 왼쪽 — 반쯤 등진 자세
  };
  function seatCharKey(slot, heroSlot, n) {
    const total = Number(n) || 9;
    if (heroSlot == null) return SEAT_CHAR_BY_BUCKET[1];
    const off = ((Number(slot) - Number(heroSlot)) % total + total) % total;
    if (!off) return 'hero';
    // 자리 각도(화면 기준: 0=오른쪽, 90=아래). app.js slotPos 와 같은 식이라
    // 인원이 9가 아니어도(6·8인) 그 자리가 실제로 놓이는 방향과 맞는 몸을 고른다.
    const deg = 90 - off * 360 / total;
    let best = 1, bestD = Infinity;
    for (let b = 1; b <= 8; b++) {
      const target = 50 - (b - 1) * 40;             // 9인 테이블의 8방위 각도
      const d = Math.abs(((deg - target) % 360 + 540) % 360 - 180);
      if (d < bestD) { bestD = d; best = b; }
    }
    return SEAT_CHAR_BY_BUCKET[best];
  }
  function seatAvatarHTML(key) {
    const k = key || 'otter';
    return '<span class="seatchar" data-char="' + k + '" aria-hidden="true">' +
      '<img draggable="false" alt="" src="assets/pixel/seat/seat_' + k + '.png">' +
      '</span>';
  }
  function heroAvatarHTML() {
    return seatAvatarHTML('hero');
  }
  /* 내 자리 초상화: 프로필에서 고른 캐릭터(없으면 1번)의 16비트 얼굴.
   * 테이블 하단 바(#heroavatar)가 금테 액자에 넣어 쓴다. */
  function heroPortraitHTML() {
    const pick = heroPortrait();
    return avatarHTML(pick === null ? 0 : pick);
  }
  function updateGaze() {
    const felt = document.getElementById('felt');
    if (!felt) return;
    const table = felt.getBoundingClientRect();
    if (!table.width || !table.height) return;
    const cx = table.left + table.width / 2, cy = table.top + table.height / 2;
    document.querySelectorAll('.portrait').forEach(el => {
      const r = el.getBoundingClientRect();
      const p = gazeOffset(cx-(r.left+r.width/2), cy-(r.top+r.height/2), r.width*.029);
      el.style.setProperty('--gaze-x', p.x.toFixed(3)+'px');
      el.style.setProperty('--gaze-y', p.y.toFixed(3)+'px');
    });
  }
  let queued = false;
  function scheduleGaze() {
    if (queued || typeof document === 'undefined') return;
    queued = true;
    requestAnimationFrame(() => { queued = false; updateGaze(); });
  }
  const api = {avatarHTML, portraitIndex, gazeOffset, scheduleGaze, tablePortraits, createTableAllocator,
               seatCharKey, seatAvatarHTML, heroAvatarHTML, heroPortraitHTML};
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
  root.PokerVisuals = api;
  if (typeof document !== 'undefined') {
    const start = () => {
      const observer = typeof ResizeObserver === 'undefined' ? null : new ResizeObserver(scheduleGaze);
      ['tablewrap','hero'].forEach(id => { const el = document.getElementById(id); if (el && observer) observer.observe(el); });
      window.addEventListener('resize', scheduleGaze);
      scheduleGaze();
    };
    if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', start, {once:true});
    else start();
  }
})(typeof globalThis !== 'undefined' ? globalThis : this);
