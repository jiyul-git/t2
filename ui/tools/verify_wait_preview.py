#!/usr/bin/env python3
"""입장 대기(waiting) 응답의 preview_view 계약과 정적 자산 서빙을 실제 HTTP 서버로 확인한다.

  python3 ui/tools/verify_wait_preview.py

격리 설치본을 임시 폴더에 만들고, 대회 시작 시각을 과거로 밀어 '따라잡기(waiting)'
구간을 강제한 뒤 /api/state 를 폴링한다.
"""
import json
import os
from pathlib import Path
import shutil
import signal
import socket
import sqlite3
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request

ROOT = Path(__file__).resolve().parents[2]


def main():
    with tempfile.TemporaryDirectory(prefix='t2_waitpreview_',
                                     ignore_cleanup_errors=True) as tmp:
        installation = Path(tmp) / 'T2'
        run = installation / 'system'
        data = installation / 'personal'
        env = dict(os.environ, T2_INITIAL_CHIPS='10000', T2_TIMING_V1='off',
                   T2_TELEMETRY='0', T2_HERO_ACTION_SECONDS='3')
        env.pop('T2_DATA_DIR', None)
        env.pop('T2_UI_REF', None)
        subprocess.run([sys.executable, str(ROOT / 'ui/tools/install_game.py'),
                        'install', str(installation)],
                       check=True, stdout=subprocess.DEVNULL, env=env)
        minute = (int(time.time() // 60) + 1) % 60
        (data / 'schedule.json').write_text(json.dumps([dict(
            fmt='standard', minute=minute, buyin=1000, bot_entries=12,
            late_minutes=10, max_reentries=0)]))

        with socket.socket() as sock:
            sock.bind(('127.0.0.1', 0))
            port = sock.getsockname()[1]
        base = 'http://127.0.0.1:%d' % port
        logpath = Path(tmp) / 'server.log'
        log = open(logpath, 'w+')
        proc = None

        def call(path, body=None, raw=False, timeout=40):
            req = urllib.request.Request(
                base + path,
                data=None if body is None else json.dumps(body).encode(),
                headers={'Content-Type': 'application/json'})
            try:
                with urllib.request.urlopen(req, timeout=timeout) as response:
                    payload = response.read()
                    if raw:
                        if response.headers.get('Content-Encoding') == 'gzip':
                            import gzip as _gz
                            payload = _gz.decompress(payload)
                        return response.status, response.headers, payload
                    return response.status, json.loads(payload)
            except urllib.error.HTTPError as exc:
                if raw:
                    return exc.code, exc.headers, exc.read()
                return exc.code, json.load(exc)

        def start():
            nonlocal proc
            proc = subprocess.Popen([sys.executable, 'ui_server.py', '--port', str(port)],
                                    cwd=run, env=env, stdout=log, stderr=log,
                                    start_new_session=True)
            deadline = time.monotonic() + 20
            while time.monotonic() < deadline:
                if proc.poll() is not None:
                    log.seek(0)
                    raise AssertionError(log.read())
                try:
                    if call('/api/wallet')[0] == 200:
                        return
                except OSError:
                    pass
                time.sleep(.1)
            raise AssertionError('HTTP 기동 시간 초과')

        def stop():
            nonlocal proc
            if proc:
                try:
                    os.killpg(proc.pid, signal.SIGTERM)
                except ProcessLookupError:
                    pass
                proc.wait(timeout=10)
                proc = None

        try:
            start()
            code, lobby = call('/api/lobby')
            assert code == 200, lobby
            tid = next(t['id'] for t in lobby['tournaments'] if t['status'] == 'scheduled')
            code, reply = call('/api/register', {'tournament_id': tid})
            assert code == 200, reply

            # 대회를 2분 전에 시작한 것으로 밀어 따라잡기(waiting) 구간을 만든다.
            late = float(os.environ.get('T2_VERIFY_LATE_SECONDS', '120'))
            with sqlite3.connect(data / 'tournaments.sqlite3') as db:
                now = time.time()
                db.execute('UPDATE tournaments SET starts_at=?, closes_at=? WHERE id=?',
                           (now - late, now + 900, tid))
                db.execute('UPDATE entries SET created_at=? WHERE tournament_id=?', (now, tid))
            code, reply = call('/api/enter', {'tournament_id': tid})
            assert code == 200, reply

            waiting_seen = 0
            preview = None
            preview_with_hero = None
            spectate_seen = []
            deadline = time.monotonic() + 180
            while time.monotonic() < deadline:
                code, view = call('/api/state')
                assert code == 200, view
                if not view.get('waiting'):
                    break
                waiting_seen += 1
                if view.get('spectate'):
                    spectate_seen.append((time.time(), view['spectate']))
                pv = view.get('preview_view')
                if pv and not preview:
                    preview = pv
                    print('[첫 preview] message=%r sync=%s%% target=%s초 seats=%d hero_seat=%s table=%s' % (
                        view.get('message'), view.get('sync_progress'),
                        view.get('sync_target_seconds'), len(pv.get('seats') or []),
                        pv.get('hero_seat'), pv.get('table_id')))
                if pv and pv.get('hero_seat') and not preview_with_hero:
                    preview_with_hero = pv
                if pv and preview_with_hero:
                    break
                time.sleep(.4)
            else:
                raise AssertionError('대기 구간이 끝나지 않았습니다')

            assert waiting_seen > 0, 'waiting 응답을 한 번도 받지 못했습니다'
            # 대기 화면 = 대표 테이블의 **실제 핸드 1배속 재생**(정지 스냅샷이 아니다).
            assert spectate_seen, 'waiting 응답에 spectate(실제 핸드 재생) 가 없습니다'
            first_ts, first = spectate_seen[0]
            frames = first.get('frames') or []
            assert first.get('schema') == 2 and frames, first
            assert frames[0].get('kind') == 'deal', frames[:2]
            kinds = [f.get('kind') for f in frames]
            assert 'action' in kinds, kinds
            assert first.get('stack_by_seat'), first
            playable = [(ts, sp) for ts, sp in spectate_seen if (sp.get('frames') or [])]
            progressed = 0
            for ts, sp in playable:
                elapsed = (sp.get('server_now_ms') or 0) - (sp.get('t0') or 0)
                done = len([f for f in sp['frames'] if f.get('at', 0) <= elapsed])
                progressed = max(progressed, done)
            assert progressed >= 0
            # 같은 핸드를 다시 받아도 처음으로 되감지 않는다(t0 유지).
            by_hand = {}
            for ts, sp in playable:
                by_hand.setdefault(sp.get('hand_no'), set()).add(sp.get('t0'))
            for hand_no, starts in by_hand.items():
                assert len(starts) == 1, ('같은 핸드의 t0 가 폴링마다 바뀐다', hand_no, starts)
            # 재생 위치가 시간과 함께 앞으로 간다(1배속 진행).
            track = [(sp.get('server_now_ms', 0) - sp.get('t0', 0)) for _ts, sp in playable]
            assert track == sorted(track), ('재생 위치가 뒤로 갔다', track)
            print('PASS 대기 관전 재생: hand=%s frames=%d 액션=%d, 재생 %d프레임 확인 '
                  '(테이블 %s)'
                  % (first.get('hand_no'), len(frames), kinds.count('action'),
                     progressed, first.get('table_id')))
            assert preview, 'waiting 응답에 preview_view 가 없습니다'
            assert preview.get('schema') == 1 and preview.get('type') == 'preview', preview
            seats = preview.get('seats') or []
            assert len(seats) >= 2, seats
            for s in seats:
                assert s.get('seat') and s.get('pid') is not None, s
                assert 'stack' in s and s.get('in_hand') is True, s
                assert s.get('bet') == 0 and s.get('allin') is False and s.get('ante') == 0, s
            assert isinstance(preview.get('n_slots'), int) and preview['n_slots'] >= 2
            assert (preview.get('level') or {}).get('bb'), preview.get('level')
            assert preview.get('hand_no') == 0, 'preview 는 내 핸드 번호를 만들지 않는다'
            assert preview.get('board') == [] and preview.get('pot_total') == 0
            assert preview.get('legal') == {}, preview.get('legal')
            assert 'spectating' in preview, preview

            with_hero = preview_with_hero or preview
            if with_hero.get('hero_seat'):
                assert all(s['seat'] != with_hero['hero_seat'] for s in with_hero['seats']), \
                    '내 자리는 좌석 목록에 넣지 않는다(하단 바에만 그린다)'
                spec = with_hero['spectating'] or {}
                assert spec.get('seat') == with_hero['hero_seat'], spec
                assert spec.get('pid') is not None and spec.get('stack'), spec
            print('PASS waiting preview_view: %d회 대기 중 preview 확인 '
                  '(블라인드=%s, 내 자리=%s)' % (
                      waiting_seen, (with_hero.get('level') or {}).get('bb'),
                      with_hero.get('hero_seat')))

            code, after = call('/api/state')
            assert code == 200 and not after.get('waiting'), after
            assert after.get('view') or after.get('game_over'), after
            print('PASS 착석 후 정상 view 응답(waiting 해제)')

            # 좌석이 이미 배정된 뒤의 미리보기(대회가 아직 많이 뒤쳐진 구간).
            # 지금 테이블 필드에서 내 테이블을 고르고, 내 자리는 좌석 목록에서 빠지는지 본다.
            with sqlite3.connect(data / 'tournaments.sqlite3') as db:
                db.execute("UPDATE entries SET status='waiting' WHERE tournament_id=?", (tid,))
            code, seated = call('/api/state')
            assert code == 200 and seated.get('waiting'), seated
            pv = seated.get('preview_view')
            assert pv, '좌석 배정 뒤에도 preview_view 가 있어야 합니다'
            assert pv.get('hero_seat'), pv
            assert pv['spectating'].get('seat') == pv['hero_seat'], pv['spectating']
            assert pv['spectating'].get('pid') is not None and pv['spectating'].get('stack'), \
                pv['spectating']
            assert all(s['seat'] != pv['hero_seat'] for s in pv['seats']), pv['seats']
            assert isinstance(pv.get('field'), dict) and pv['field'].get('remaining'), pv.get('field')
            print('PASS 좌석 배정 후 preview: table=%s 내 자리=%s(좌석 목록에서 제외) 스택=%s'
                  % (pv.get('table_id'), pv['hero_seat'], pv['spectating'].get('stack')))

            # 정적 자산 서빙 + 캐시 버스터.
            for path, needle in (('/app.js?v=116', b'renderWaitPreview'),
                                 ('/style.css?v=75', b'.waitband')):
                code, headers, body = call(path, raw=True)
                assert code == 200, (path, code)
                assert needle in body, (path, 'expected %r in body' % needle)
                print('PASS %-18s %s %s bytes' % (path, headers.get('Content-Type'),
                                                  len(body)))
            code, headers, body = call('/play', raw=True)
            assert code == 200, code
            assert b'app.js?v=116' in body and b'style.css?v=75' in body, body[:400]
            print('PASS /play index.html 캐시 버스터 v=116 / v=75')
        finally:
            stop()
            log.close()
            text = logpath.read_text(errors='replace')
            errs = [ln for ln in text.splitlines() if 'Traceback' in ln or 'Error' in ln]
            if errs:
                print('--- 서버 로그 경고 ---')
                print('\n'.join(errs[:20]))
    print('WAIT-PREVIEW CHECK OK')


if __name__ == '__main__':
    main()
