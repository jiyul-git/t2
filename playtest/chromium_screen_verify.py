#!/usr/bin/env python3
"""실제 헤드리스 Chromium(Playwright) 390×844 에서 T2 화면을 직접 플레이하며 검증한다.

  --mode wait : 예약 대회에 늦게 입장 → ① 입장 대기 1배속 관전·착석 전환
  --mode play : 새 대회를 만들어 바로 플레이 → ③ 기본 0→타임뱅크, ② 모션 후 다음 링, ④ 카드 겹침·콘솔

사용법:
    LD_LIBRARY_PATH=/workspace/.tmp/libs/usr/lib/x86_64-linux-gnu \
    PLAYWRIGHT_BROWSERS_PATH=/workspace/.cache/ms-playwright TMPDIR=/workspace/.tmp \
    python3 playtest/chromium_screen_verify.py --mode wait --out DIR [--entries 40] [--late-seconds 600]
"""
import argparse
import json
import os
import pathlib
import shutil
import signal
import socket
import sqlite3
import subprocess
import sys
import tempfile
import time
import traceback
import urllib.error
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parents[1]
TMP = pathlib.Path('/workspace/.tmp')
TMP.mkdir(parents=True, exist_ok=True)

INSTRUMENT = r"""
(() => {
  const frames = [];
  let lastSig = '';
  let lastAt = 0;
  const q = (sel) => document.querySelector(sel);
  const txt = (e) => (e ? e.textContent.replace(/\s+/g, ' ').trim() : null);

  function podRings() {
    const out = [];
    document.querySelectorAll('#seats .pod[data-slot]').forEach((pod) => {
      const slot = pod.getAttribute('data-slot');
      const host = pod.querySelector('.seatno');
      const c = host ? host.querySelector(':scope > .actclock') : null;
      out.push([slot, c ? txt(c.querySelector('.acnum')) : null, c ? c.className : null,
                c && c.querySelector('rect') ? c.querySelector('rect').getAttribute('stroke-dasharray') : null,
                host ? host.classList.contains('ac-on') : false]);
    });
    return out;
  }
  function podBubbles() {
    const out = [];
    document.querySelectorAll('#seats .pod[data-slot]').forEach((pod) => {
      const b = pod.querySelector('.bubble');
      if (b) out.push([pod.getAttribute('data-slot'), b.className, txt(b)]);
    });
    return out;
  }
  function podFolds() {
    const out = [];
    document.querySelectorAll('#seats .pod[data-slot]').forEach((pod) => {
      const b = pod.querySelector('.backs');
      if (b && b.className !== 'backs') out.push([pod.getAttribute('data-slot'), b.className]);
    });
    return out;
  }
  function podBets() {
    return Array.from(document.querySelectorAll('#chips .chips')).map((c) =>
      [c.style.left, c.style.top, c.className, txt(c.querySelector('.amt'))]);
  }
  function cardCodes(sel) {
    return Array.from(document.querySelectorAll(sel + ' .card'))
      .filter((c) => !c.classList.contains('back') && !c.classList.contains('slot'))
      .map((c) => c.textContent.replace(/\s+/g, ''));
  }
  function anims() {
    const out = [];
    let list = [];
    try { list = document.getAnimations(); } catch (e) { return out; }
    list.forEach((a) => {
      if (a.playState !== 'running') return;
      let name = '';
      try {
        if (a.animationName) name = 'a:' + a.animationName;
        else if (a.transitionProperty) name = 't:' + a.transitionProperty;
      } catch (e) {}
      const t = a.effect && a.effect.target;
      let start = null, end = null;
      try {
        const tm = a.effect.getTiming();
        if (a.startTime !== null && a.startTime !== undefined) {
          start = a.startTime + (tm.delay || 0);
          end = a.startTime + a.effect.getComputedTiming().endTime;
        }
      } catch (e) {}
      const pod = t && t.closest ? t.closest('.pod[data-slot]') : null;
      out.push([pod ? pod.getAttribute('data-slot') : (t && t.id ? '#' + t.id : (t ? String(t.className) : '?')),
                name, start === null ? null : Math.round(start), end === null ? null : Math.round(end),
                t ? String(t.className || '') : '']);
    });
    return out;
  }
  function heroClock() {
    const el = q('#turnclock');
    if (!el) return null;
    return [txt(el), el.hidden, el.className, (el.style.getPropertyValue('--p') || '').trim()];
  }
  function heroPanel() {
    const h = q('#hero');
    return [h ? h.hidden : null, cardCodes('#herocards'), txt(q('#heroinfo .pos')),
            txt(q('#heroinfo .stack'))];
  }
  function band() {
    const b = q('.waitband');
    return b ? [txt(b.querySelector('.wbtxt')), b.querySelector('.wbprog').hidden,
                b.querySelector('.wbprog i') ? b.querySelector('.wbprog i').style.width : null]
             : null;
  }
  function waitSheet() {
    const o = q('#overlay');
    return [o ? o.hidden : null, txt(q('#overlay h2'))];
  }
  function snapshot() {
    return {
      w: performance.now(),
      band: band(), sheet: waitSheet(), hero: heroPanel(), hc: heroClock(),
      rings: podRings(), bub: podBubbles(), fold: podFolds(), bets: podBets(),
      board: cardCodes('#board'), pot: txt(q('#pot')), st: txt(q('#status .msg')),
      btns: Array.from(document.querySelectorAll('#mainrow button')).map((b) => [b.id, txt(b)]),
      nseats: document.querySelectorAll('#seats .pod[data-slot]').length,
      anim: anims(),
    };
  }
  function sigOf(s) {
    return JSON.stringify([s.band, s.sheet, s.hero, s.hc, s.rings, s.bub, s.fold, s.bets,
                           s.board, s.pot, s.st, s.btns, s.nseats,
                           s.anim.map((a) => [a[0], a[1], a[2], a[3]])]);
  }
  function tick() {
    try {
      const s = snapshot();
      const sig = sigOf(s);
      if (sig !== lastSig || s.w - lastAt > 400) { lastSig = sig; lastAt = s.w; frames.push(s); }
    } catch (e) { frames.push({w: performance.now(), err: String(e)}); }
    requestAnimationFrame(tick);
  }
  window.__drain = () => frames.splice(0, frames.length);
  window.__sig = () => snapshot();
  window.__cardCheck = () => {
    const out = [];
    const rect = (e) => (e ? e.getBoundingClientRect() : null);
    const inter = (a, b) => (a && b)
      ? Math.max(0, Math.min(a.right, b.right) - Math.max(a.left, b.left)) *
        Math.max(0, Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top)) : 0;
    document.querySelectorAll('.card').forEach((c) => {
      if (c.classList.contains('back') || c.classList.contains('slot')) return;
      const cr = c.getBoundingClientRect();
      if (cr.width < 2 || cr.height < 2) return;
      const tl = rect(c.querySelector('.ix.tl')), br = rect(c.querySelector('.ix.br')),
            pip = rect(c.querySelector('.pip'));
      out.push({
        host: c.closest('#herocards') ? 'hero' : c.closest('#board') ? 'board'
            : c.closest('#seats') ? 'seat' : 'other',
        code: c.textContent.replace(/\s+/g, ''),
        w: +cr.width.toFixed(1), h: +cr.height.toFixed(1),
        tlArea: +(tl ? tl.width * tl.height : 0).toFixed(1),
        pipArea: +(pip ? pip.width * pip.height : 0).toFixed(1),
        overlapTL: +inter(tl, pip).toFixed(2), overlapBR: +inter(br, pip).toFixed(2),
        cls: c.className,
        ixOverflow: !!(tl && pip && (tl.bottom > cr.bottom + 0.5 || tl.right > cr.right + 0.5)),
      });
    });
    return out;
  };
  requestAnimationFrame(tick);
})();
"""


def free_port():
    with socket.socket() as s:
        s.bind(('127.0.0.1', 0))
        return s.getsockname()[1]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--mode', choices=['wait', 'play'], required=True)
    ap.add_argument('--out', required=True)
    ap.add_argument('--entries', type=int, default=40)
    ap.add_argument('--late-seconds', type=float, default=600.0)
    ap.add_argument('--wait-budget', type=float, default=100.0)
    ap.add_argument('--seat-budget', type=float, default=110.0)
    ap.add_argument('--bank-wait', type=float, default=26.0)
    ap.add_argument('--hands', type=int, default=8)
    ap.add_argument('--play-seconds', type=float, default=150.0)
    ap.add_argument('--pre-wait', type=float, default=0.0,
                    help='대기 모드: 입장 전에 대회를 이만큼 먼저 돌린다(관전할 완료 핸드를 만든다)')
    ap.add_argument('--stop-after-wait', action='store_true')
    args = ap.parse_args()

    out = pathlib.Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    result = {'mode': args.mode, 'started_at': time.strftime('%Y-%m-%d %H:%M:%S'), 'items': {}}

    tmp = tempfile.mkdtemp(prefix='t2_chromium_', dir=str(TMP))
    installation = pathlib.Path(tmp) / 'T2'
    run = installation / 'system'
    data = installation / 'personal'
    env = dict(os.environ, T2_INITIAL_CHIPS='10000', T2_TELEMETRY='0', TMPDIR=str(TMP))
    if args.mode == 'play':
        # 연습 대회: 예약·지갑 없이 바로 새 대회를 만든다(검사 경로와 같다).
        env.update(T2_SCHEDULE_ENABLED='0', T2_ALLOW_PRACTICE_NEW='1')
    env.pop('T2_DATA_DIR', None)
    env.pop('T2_UI_REF', None)
    print('[설치] 격리 설치본 생성', flush=True)
    subprocess.run([sys.executable, str(ROOT / 'ui/tools/install_game.py'), 'install', str(installation)],
                   check=True, stdout=subprocess.DEVNULL, env=env)

    if args.mode == 'wait':
        minute = (int(time.time() // 60) + 1) % 60
        (data / 'schedule.json').write_text(json.dumps([dict(
            fmt='standard', minute=minute, buyin=1000, bot_entries=args.entries,
            late_minutes=20, max_reentries=0)]))

    port = free_port()
    base = 'http://127.0.0.1:%d' % port
    log = open(pathlib.Path(tmp) / 'server.log', 'w+')
    proc = subprocess.Popen([sys.executable, 'ui_server.py', '--port', str(port)],
                            cwd=str(run), env=env, stdout=log, stderr=log, start_new_session=True)

    def call(path, body=None, timeout=120):
        req = urllib.request.Request(base + path,
                                     data=None if body is None else json.dumps(body).encode(),
                                     headers={'Content-Type': 'application/json'})
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.status, json.load(r)
        except urllib.error.HTTPError as e:
            return e.code, json.load(e)

    frames, console_errors = [], []
    try:
        deadline = time.monotonic() + 40
        while time.monotonic() < deadline:
            if proc.poll() is not None:
                log.seek(0)
                raise SystemExit('서버 기동 실패\n' + log.read())
            try:
                if call('/api/wallet')[0] == 200:
                    break
            except OSError:
                pass
            time.sleep(0.15)

        if args.mode == 'wait':
            code, lobby = call('/api/lobby')
            assert code == 200, lobby
            tid = next(t['id'] for t in lobby['tournaments'] if t['status'] == 'scheduled')
            code, reply = call('/api/register', {'tournament_id': tid})
            assert code == 200, reply
            with sqlite3.connect(data / 'tournaments.sqlite3') as db:
                now = time.time()
                db.execute('UPDATE tournaments SET starts_at=?, closes_at=? WHERE id=?',
                           (now - args.late_seconds, now + 3600, tid))
                db.execute('UPDATE entries SET created_at=? WHERE tournament_id=?', (now, tid))
            if args.pre_wait > 0:
                print('[입장 전] 대회를 %.0f초 먼저 돌린다' % args.pre_wait, flush=True)
                time.sleep(args.pre_wait)
            code, reply = call('/api/enter', {'tournament_id': tid})
            assert code == 200, reply
            await_ms = time.time()
            while reply.get('waiting') and (reply.get('sync_target_seconds') or 0) > 30 \
                    and time.time() - await_ms < 60:
                # 동기화 대상이 충분히 길어질 때까지(입장 요청이 이미 따라잡은 경우) 잠시 둔다.
                time.sleep(2)
                _, reply = call('/api/state')
            result['entry'] = {
                'tournament_id': tid, 'late_seconds': args.late_seconds, 'entries': args.entries,
                'waiting': reply.get('waiting'), 'message': reply.get('message'),
                'sync_target': reply.get('sync_target_seconds'),
                'sync_progress': reply.get('sync_progress'),
                'preview_table': (reply.get('preview_view') or {}).get('table_id'),
                'spectate_hand': (reply.get('spectate') or {}).get('hand_no'),
                'spectate_duration_ms': (reply.get('spectate') or {}).get('duration_ms'),
                'spectate_frame_count': len(((reply.get('spectate') or {}).get('frames') or [])),
                'spectate_at_ms': [(f.get('type'), f.get('at_ms'), f.get('seat'), f.get('action'),
                                    (f.get('board') or '')) for f in
                                   ((reply.get('spectate') or {}).get('frames') or [])][:120],
            }
            print('[입장] %s 대기=%s 대상=%s초 진행=%s%% 관전핸드=%s 프레임=%d'
                  % (tid, reply.get('waiting'), reply.get('sync_target_seconds'),
                     reply.get('sync_progress'), result['entry']['spectate_hand'],
                     result['entry']['spectate_frame_count']), flush=True)
        else:
            code, reply = call('/api/new', {'entries': args.entries, 'seed': 20261201,
                                            'level_minutes': 10})
            assert code == 200 and (reply.get('view') or {}).get('type') == 'decision', reply
            result['new_game'] = {'entries': args.entries, 'hand_no': (reply.get('view') or {}).get('hand_no'),
                                  'bot_ready_at_ms': reply.get('bot_ready_at_ms')}
            print('[새 대회] %d명, HAND %s' % (args.entries, result['new_game']['hand_no']), flush=True)

        from playwright.sync_api import sync_playwright

        with sync_playwright() as pw:
            browser = pw.chromium.launch(headless=True, args=[
                '--no-sandbox', '--disable-dev-shm-usage', '--disable-gpu', '--mute-audio'])
            ctx = browser.new_context(viewport={'width': 390, 'height': 844},
                                      device_scale_factor=3, is_mobile=True, has_touch=True,
                                      locale='ko-KR')
            ctx.add_init_script(INSTRUMENT)
            page = ctx.new_page()
            page.on('console', lambda m: console_errors.append(
                {'where': 'console.error', 'text': m.text, 'at': time.strftime('%H:%M:%S')})
                if m.type == 'error' else None)
            page.on('pageerror', lambda e: console_errors.append(
                {'where': 'pageerror', 'text': str(e), 'at': time.strftime('%H:%M:%S')}))
            t_page0 = time.time()
            page.goto(base + '/play', wait_until='domcontentloaded')
            print('[브라우저] %s/play (390×844 dpr3, headless chromium) 로드' % base, flush=True)

            def drain():
                frames.extend(page.evaluate("() => window.__drain()"))

            def probe():
                return page.evaluate("() => window.__sig()")

            shots = []
            def shot(name):
                p = out / ('%s_%s.png' % (name, time.strftime('%H%M%S')))
                page.screenshot(path=str(p))
                shots.append(str(p))
                return str(p)

            def hero_action(btns):
                for want in ('bCheck', 'bCall', 'bFold'):
                    if want in btns:
                        return want
                return None

            # ---------------- ① 대기 관전 + 착석 전환 ----------------
            if args.mode == 'wait':
                t_wait = time.time()
                wait_mark = len(frames)
                first_band = None
                band_seen = False
                transitions = []
                seat_seen = False
                last_kind = None
                while time.time() - t_wait < args.wait_budget + (0 if args.stop_after_wait else args.seat_budget):
                    drain()
                    st = probe()
                    if st is None:
                        time.sleep(0.15)
                        continue
                    kind = 'band' if st.get('band') else ('decision' if st.get('btns') else
                                                          ('sheet' if st.get('sheet') and not st['sheet'][0] else 'other'))
                    if kind != last_kind:
                        transitions.append({'dt': round(time.time() - t_wait, 2), 'kind': kind,
                                            'band': st['band'], 'sheet': st['sheet'],
                                            'hero_hidden': st['hero'][0], 'nseats': st['nseats'],
                                            'board': st['board'], 'pot': st['pot'],
                                            'btns': st['btns'], 'hc': st['hc']})
                        last_kind = kind
                        if kind == 'band' and not band_seen:
                            band_seen = True
                            first_band = st['band']
                            shot('01_wait_start')
                            # 같은 순간의 서버 관전 프레임(at_ms)과 화면 시계 오프셋을 같이 남긴다
                            # — 나중에 화면 사건 시각과 맞춰 '1배속' 기울기를 잰다.
                            try:
                                _, _st = call('/api/state')
                                _spec = _st.get('spectate') or {}
                                result['spectate_at_band'] = {
                                    't0': _spec.get('t0'),
                                    'hand_no': _spec.get('hand_no'),
                                    'frames': [{'at_ms': f.get('at_ms'),
                                                'pot_total': f.get('pot_total'),
                                                'board_len': len(f.get('board') or []),
                                                'type': f.get('type'),
                                                'seat': f.get('seat'),
                                                'action': f.get('action')}
                                               for f in (_spec.get('frames') or [])],
                                    'clock_offset': page.evaluate('() => (S.clockOffset || 0)'),
                                    'dom_perf_now': page.evaluate('() => performance.now()'),
                                    'dom_wall_now': page.evaluate('() => Date.now()'),
                                }
                            except Exception as _e:
                                result['spectate_at_band_error'] = str(_e)
                            print('[①-1] 대기 띠 %r (좌석 %d, 보드 %s, 팟 %r)' %
                                  (st['band'][0], st['nseats'], st['board'], st['pot']), flush=True)
                        elif kind == 'band' and (time.time() - t_wait) > 6:
                            shot('01b_wait_mid')
                        elif kind == 'decision' and not seat_seen:
                            seat_seen = True
                            shot('02_seated')
                            print('[①-2] 착석 후 결정 화면 (%.1f초, 보드 %s, 팟 %r)'
                                  % (time.time() - t_wait, st['board'], st['pot']), flush=True)
                    if seat_seen and kind == 'decision':
                        break
                    if args.stop_after_wait and (time.time() - t_wait) > args.wait_budget:
                        break
                    time.sleep(0.1)
                drain()
                result['items']['1_wait_spectate'] = {
                    'wait_seen': band_seen, 'seated': seat_seen,
                    'seconds': round(time.time() - t_wait, 2),
                    'first_band': first_band, 'transitions': transitions[:60],
                    'frames': len(frames) - wait_mark,
                }
                result['shots'] = shots
                browser.close()
                return finish(result, frames, console_errors, out, log, proc, tmp, args)

            # ---------------- ③ 기본 0 → 타임뱅크 (첫 결정, 아무것도 누르지 않음) ----------------
            item3 = {'samples': [], 'transition': None}
            # 첫 결정이 화면에 뜰 때까지 기다린다(첫 /api/state 는 필드 로딩으로 수십 초 걸린다).
            t_first = time.time()
            first_state = None
            while time.time() - t_first < 120:
                drain()
                st = probe()
                if st and st.get('btns') and (st.get('hc') or [None])[0]:
                    first_state = st
                    break
                time.sleep(0.2)
            t3 = time.time()
            start_st = first_state or probe()
            item3['first_decision_seconds'] = round(t3 - t_page0, 2)
            item3['at_start'] = {'hc': start_st.get('hc') if start_st else None,
                                 'btns': start_st.get('btns') if start_st else None,
                                 'hero': start_st.get('hero') if start_st else None}
            seen_bank = False
            while time.time() - t3 < args.bank_wait:
                drain()
                st = probe()
                if st is None:
                    time.sleep(0.1)
                    continue
                hc = st.get('hc') or [None, None, None, None]
                item3['samples'].append({'dt': round(time.time() - t3, 2), 'text': hc[0],
                                         'hidden': hc[1], 'cls': hc[2], 'p': hc[3],
                                         'btns': [b[0] for b in st['btns']]})
                if hc[0] and 'TIME BANK' in hc[0]:
                    if not seen_bank:
                        seen_bank = True
                        item3['transition'] = {'prev': item3['samples'][-2] if len(item3['samples']) > 1 else None,
                                               'now': item3['samples'][-1]}
                        shot('03_timebank')
                        print('[③] 타임뱅크 진입 text=%r cls=%r p=%r (%.1f초)'
                              % (hc[0], hc[2], hc[3], time.time() - t3), flush=True)
                    else:
                        break
                if st['btns'] and not seen_bank and time.time() - t3 > 2:
                    # 결정이 이미 바뀐 경우 대비: 버튼이 있어도 계속 기다린다(타이머 관찰이 목적).
                    pass
                time.sleep(0.08)
            drain()
            item3['seen_bank'] = seen_bank
            result['items']['3_hero_base_to_bank'] = item3
            # 타임뱅크 확인 후 행동해서 다음 핸드로 넘어간다.
            st = probe()
            want = hero_action([b[0] for b in st['btns']])
            if want:
                page.click('#' + want, timeout=3000)
                print('[③] 타임뱅크 뒤 %s 로 응답' % want, flush=True)
            time.sleep(1.0)

            # ---------------- ②④ 실제 핸드 플레이 ----------------
            play = {'hands': 0, 'actions': [], 'card_samples': [], 'card_unique': {},
                    'seconds': 0, 'frames': 0}
            t_play = time.time()
            play_mark = len(frames)
            last_sig = None
            last_click = 0
            while play['hands'] < args.hands and time.time() - t_play < args.play_seconds:
                drain()
                st = probe()
                if st is None:
                    time.sleep(0.15)
                    continue
                btns = [b[0] for b in st['btns']]
                # 카드 겹침 표본(카드가 하나라도 보이면 1초에 한 번)
                if st.get('hero') and st['hero'][1] or st['board']:
                    cc = page.evaluate("() => window.__cardCheck()")
                    key = json.dumps([[c['host'], c['code'], c['w'], c['h'], c['overlapTL'],
                                       c['overlapBR'], c['tlArea'], c['pipArea']] for c in cc])
                    if key not in play['card_unique']:
                        play['card_unique'][key] = cc
                        play['card_samples'].append({'dt': round(time.time() - t_play, 2), 'cards': cc})
                        if len(play['card_samples']) in (2, 6, 10):
                            shot('04_cards_%d' % len(play['card_samples']))
                if 'bDeal' in btns:
                    play['hands'] += 1
                    try:
                        page.click('#bDeal', timeout=3000)
                        play['actions'].append({'dt': round(time.time() - t_play, 2), 'btn': 'bDeal'})
                    except Exception as e:
                        play['actions'].append({'error': str(e)})
                    time.sleep(1.2)
                    continue
                sig = json.dumps([btns, st['hero'], st['pot'], st['board'], st['hc'][0]])
                if btns and sig != last_sig and time.time() - last_click > 0.75:
                    want = hero_action(btns)
                    if want:
                        try:
                            page.click('#' + want, timeout=3000)
                            last_click = time.time()
                            last_sig = sig
                            play['actions'].append({'dt': round(time.time() - t_play, 2), 'btn': want,
                                                    'btns': btns, 'pot': st['pot'],
                                                    'board': st['board'], 'hero': st['hero'][1]})
                            if want == 'bFold':
                                play['hands'] += 1
                        except Exception as e:
                            play['actions'].append({'error': str(e), 'btn': want})
                            last_click = time.time()
                        time.sleep(0.85)
                        continue
                time.sleep(0.15)
            drain()
            play['frames'] = len(frames) - play_mark
            play['seconds'] = round(time.time() - t_play, 2)
            play['card_unique'] = list(play['card_unique'].values())
            result['items']['2_play'] = play
            print('[②④] 플레이 %.1f초 액션 %d회 핸드 %d 카드표본 %d'
                  % (play['seconds'], len(play['actions']), play['hands'], len(play['card_samples'])),
                  flush=True)
            result['shots'] = shots
            browser.close()
    except BaseException as e:
        result['fatal'] = '%s: %s' % (type(e).__name__, e)
        result['traceback'] = traceback.format_exc()
        print('[오류]', result['traceback'], flush=True)
    finally:
        try:
            os.killpg(proc.pid, signal.SIGTERM)
            proc.wait(timeout=15)
        except Exception:
            pass
        log.flush()
        try:
            log.seek(0)
            (out / 'server.log').write_text(log.read())
        except Exception:
            pass

    return finish(result, frames, console_errors, out, log, proc, tmp, args)


def finish(result, frames, console_errors, out, log, proc, tmp, args):
    result['console_errors'] = console_errors
    result['frames'] = len(frames)
    (out / 'frames.json').write_text(json.dumps(frames))
    (out / 'result.json').write_text(json.dumps(result, ensure_ascii=False, indent=1))
    shutil.rmtree(tmp, ignore_errors=True)
    print('[저장]', out, '프레임', len(frames), '콘솔에러', len(console_errors), flush=True)
    return 0 if not result.get('fatal') else 1


if __name__ == '__main__':
    sys.exit(main())
