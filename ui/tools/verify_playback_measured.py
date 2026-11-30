#!/usr/bin/env python3
"""실제 격리 HTTP 서버에서 '모션 → 다음 타이머'와 '기본 → 타임뱅크' 전환을 측정한다.

사용자 요구(2026-12-01)의 ②③을 실제 서버 응답으로 확인한다.
  ② 한 봇의 액션과 그 모션(칩 이동·폴드)이 끝난 뒤에 다음 봇의 타이머가 켜진다.
     → 스트림의 bot_action 이벤트에서  다음 시계 시작 - 이 액션 시각 >= 이 액션의 모션
  ③ 기본 타이머가 0 이 되는 순간 타임뱅크로 전환되고, 그 경계에서 시계가 리셋되지 않는다.
     → /api/ready 의 hero_clock 을 0.1초 간격으로 표본해 시작 시각 불변·경계 정확·호 연속을 본다.

테스트 전용: T2_TIMING_TEST_BASE=2 / T2_TIMING_TEST_BANK=4 로 시계를 짧게 둔다.
실행 폴더·개인 지갑은 임시 폴더라 사용자의 실제 대회 데이터를 건드리지 않는다.
"""
import json
import os
import pathlib
import socket
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parents[2]
BASE_S = 2.0
BANK_S = 4.0


def main():
    with tempfile.TemporaryDirectory(prefix='t2_playback_', ignore_cleanup_errors=True) as td:
        run = pathlib.Path(td) / 'run'
        data = pathlib.Path(td) / 'data'
        run.mkdir(parents=True)
        data.mkdir(parents=True)
        subprocess.run(['sh', str(ROOT / 'ui/tools/setup_run_dir.sh'), str(run)],
                       check=True, stdout=subprocess.DEVNULL)
        with socket.socket() as sock:
            sock.bind(('127.0.0.1', 0))
            port = sock.getsockname()[1]
        env = dict(os.environ, T2_UI_DEFER='0', T2_ALLOW_PRACTICE_NEW='1',
                   T2_SCHEDULE_ENABLED='0', T2_DATA_DIR=str(data),
                   T2_TIMING_V1='enforce', T2_TELEMETRY='0',
                   T2_TIMING_TEST_BASE=str(BASE_S), T2_TIMING_TEST_BANK=str(BANK_S))
        log = open(pathlib.Path(td) / 'server.log', 'w+')
        proc = subprocess.Popen([sys.executable, 'ui_server.py', '--port', str(port)],
                                cwd=run, env=env, stdout=log, stderr=log,
                                start_new_session=True)

        def request(path, body=None, timeout=60):
            req = urllib.request.Request(
                'http://127.0.0.1:%d' % port + path,
                data=None if body is None else json.dumps(body).encode(),
                headers={'Content-Type': 'application/json'})
            try:
                with urllib.request.urlopen(req, timeout=timeout) as r:
                    return r.status, json.load(r)
            except urllib.error.HTTPError as e:
                return e.code, json.load(e)

        def stream(body):
            req = urllib.request.Request(
                'http://127.0.0.1:%d/api/step-stream' % port,
                data=json.dumps(body).encode(),
                headers={'Content-Type': 'application/json'})
            out = []
            with urllib.request.urlopen(req, timeout=120) as r:
                for raw in r:
                    raw = raw.strip()
                    if raw:
                        out.append(json.loads(raw))
            return out

        def passive(view):
            legal = (view or {}).get('legal') or {}
            if legal.get('check'):
                return 'check'
            if legal.get('call') is not None:
                return 'call'
            return 'fold'

        try:
            for _ in range(200):
                try:
                    if request('/api/ready')[0] == 200:
                        break
                except OSError:
                    time.sleep(.05)
            code, r = request('/api/new', {'entries': 27, 'seed': 20261201,
                                           'level_minutes': 10})
            assert code == 200 and (r.get('view') or {}).get('type') == 'decision', r

            # 기다렸다가 히어로 액션 → 스트림에서 봇 일정을 받는다.
            started_ms = r.get('bot_ready_at_ms') or 0
            while time.time() * 1000 < started_ms + 50:
                time.sleep(.05)
            lines = stream({'token': r['token'], 'action': passive(r['view']), 'amount': 0})
            events = [x['event'] for x in lines if x.get('type') == 'bot_action']
            final = [x for x in lines if x.get('type') == 'final'][-1]['payload']

            timed = [e for e in events if e.get('act_at_ms') and e.get('clock_started_ms')]
            assert len(timed) >= 2, ('봇 일정 이벤트가 부족합니다', events)
            # ② 이전 액션의 모션이 끝난 뒤에 다음 봇의 시계가 켜진다.
            worst = None
            for prev, cur in zip(timed, timed[1:]):
                motion = int(prev.get('motion_ms') or 0)
                gap = int(cur['clock_started_ms']) - int(prev['act_at_ms'])
                assert motion > 0, ('액션 모션 길이가 없습니다', prev)
                assert gap >= motion, ('다음 타이머가 이전 모션 중에 켜졌다', gap, motion, prev, cur)
                worst = gap if worst is None else min(worst, gap)
            print('PASS ② 다음 봇 타이머는 이전 액션 모션(%d~%dms)이 끝난 뒤: 최소 간격 %dms'
                  % (min(int(e['motion_ms']) for e in timed),
                     max(int(e['motion_ms']) for e in timed), worst))

            # 타임라인 프레임도 같은 계약을 지킨다.
            tl = final.get('timeline') or {}
            frames = tl.get('frames') or []
            assert tl.get('schema') == 2 and frames, tl
            prev = None
            for f in frames:
                if prev is not None:
                    assert f['at'] >= prev['end'], ('프레임이 모션 중에 시작', prev, f)
                prev = f
            print('PASS 타임라인 프레임 %d개: 다음 프레임은 이전 모션 end 이후(at 단조)' % len(frames))

            # 기본 초를 넘겨 행동하지 않고 기다리면 ③ 전환이 일어난다.
            assert (final.get('view') or {}).get('type') == 'decision', final.get('view')
            # 스트림 final 은 /api/state 와 같은 시간 필드를 실어야 한다. 이게 빠지면
            # 화면은 액션 뒤 새 결정에서 시계를 켜지 못한다(0 도달 전에 타이머가 사라짐
            # — 2026-12-01 실제 크로미움 화면 검증에서 발견된 회귀).
            assert final.get('timing_on') is True, (
                '스트림 final 에 timing_on 이 없다 — 화면이 시계를 켜지 못한다',
                sorted(k for k in final if k != 'view'))
            assert final.get('action_deadline_ms'), (
                '스트림 final 에 action_deadline_ms 가 없다', sorted(final))
            assert final.get('action_token') == final.get('token'), (
                'action_token 과 token 이 다르다', final.get('action_token'), final.get('token'))
            _hc_final = final.get('hero_clock') or {}
            assert _hc_final.get('token') == final.get('token'), _hc_final
            assert _hc_final.get('deadline_ms') == final.get('action_deadline_ms'), \
                (_hc_final, final.get('action_deadline_ms'))
            print('PASS 스트림 final 에 HERO 시계 동봉(timing_on·action_deadline_ms·token)')
            token = final['token']
            samples = []
            deadline = time.time() + BASE_S + BANK_S + 6
            while time.time() < deadline:
                code, ready = request('/api/ready', timeout=20)
                assert code == 200, ready
                hc = ready.get('hero_clock')
                if hc:
                    samples.append((ready.get('server_now_ms'), hc))
                    if ready.get('server_now_ms', 0) >= hc['deadline_ms'] - 300:
                        break
                time.sleep(.1)
            assert len(samples) >= 8, samples
            starts = {hc['started_ms'] for _now, hc in samples}
            assert len(starts) == 1, ('시계가 다시 시작됐다(리셋)', starts)
            hc0 = samples[0][1]
            assert abs(hc0['base_seconds'] - BASE_S) < .05, hc0
            assert abs(hc0['bank_seconds'] - BANK_S) < .05, hc0
            before = [s for s in samples if s[0] < hc0['base_deadline_ms'] - 120]
            after = [s for s in samples if s[0] >= hc0['base_deadline_ms'] + 120]
            assert before and after, ('전환 전후 표본이 없습니다', hc0, len(samples))
            # 경계를 넘는 표본이 정확히 하나(≈0.1초 간격)이고, 시작·기본 끝은 움직이지 않는다.
            crossing = [s for s in samples if abs(s[0] - hc0['base_deadline_ms']) <= 120]
            assert crossing, '기본 종료 시각 근처 표본이 없습니다'
            for _now, hc in samples:
                assert hc['started_ms'] == hc0['started_ms'], hc
                assert hc['base_deadline_ms'] == hc0['base_deadline_ms'], hc
                assert hc['deadline_ms'] == hc0['deadline_ms'], hc
            # 호(연속 링)가 경계에서 리셋되지 않는다: 남은 비율이 단조 감소.
            fracs = [(hc['deadline_ms'] - now) / max(1, hc['deadline_ms'] - hc['started_ms'])
                     for now, hc in samples]
            for a, b in zip(fracs, fracs[1:]):
                assert b <= a + 1e-6, ('링이 뒤로 갔다(리셋처럼 보임)', a, b)
            print('PASS ③ 기본 %.1f초 → 타임뱅크 %.1f초: 시작/기본끝 불변, 경계 표본 %d개, '
                  '링 연속(%.2f→%.2f)' % (BASE_S, BANK_S, len(crossing), fracs[0], fracs[-1]))

            # 마감을 넘기면 그 차례는 서버가 자동 액션으로 끝낸다(전환 뒤 시계가 계속 흐른다).
            # 서버 tick 이 먼저 끝냈으면 409, 화면 요청이 먼저 닿으면 auto_folded 로 응답한다.
            time.sleep(max(0.0, (hc0['deadline_ms'] - time.time() * 1000) / 1000.0) + .5)
            code, out = request('/api/step', {'token': token, 'action': 'raise',
                                              'amount': 10 ** 9})
            assert code == 200 or (code == 409 and 'token' in (out.get('error') or '')), out
            if code == 200:
                assert out.get('auto_folded') is True or out.get('auto_action'), out
            code, ready = request('/api/ready')
            assert ready.get('action_deadline_ms') is None or ready.get('action_token') != token, ready
            print('PASS 타임뱅크 종료 → 자동 액션으로 차례 종료(연장 없음)')
        finally:
            proc.terminate()
            try:
                proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                proc.kill()
            log.seek(0)
            errs = [ln for ln in log.read().splitlines()
                    if 'Traceback' in ln or 'Error' in ln]
            if errs:
                print('--- 서버 로그 경고 ---')
                print('\n'.join(errs[:10]))
    print('PLAYBACK MEASUREMENT OK')


if __name__ == '__main__':
    main()
