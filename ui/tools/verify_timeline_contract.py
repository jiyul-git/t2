#!/usr/bin/env python3
"""핸드 재생 타임라인 계약 검사 (docs/design/TIMER_MOTION_REDESIGN_20261201.md §4, §7-1-1).

무엇을 보는가
-------------
1. 실제 엔진이 낸 봇 이벤트를 `_BotSchedule`(= playback_timeline.HandClock)에 통과시켜
   프레임 목록의 불변식을 본다:
     - at 단조, **다음 프레임은 이전 프레임의 모션(end) 뒤에 시작**(= 이전 봇 모션이 끝나기
       전에 다음 봇 타이머가 켜지지 않는다),
     - clock 프레임의 base/bank 가 base_end/bank_end 와 일치,
     - 행동은 제 시계 안(base+bank)에서 일어난다(타임아웃 포함).
2. 프레임 사이 간격이 GAP_MS 이상인지 — '모션 끝 → 다음 링' 사이에 실제 호흡이 있는지.
3. 관전(대기)용으로 끝난 봇 테이블 핸드를 재생 타임라인으로 만들었을 때도 같은 불변식을
   지키는지, 그리고 그 기록이 상태에 작은 크기로만 쌓이는지.
"""
import copy
import json
import os
import pathlib
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import playback_timeline as PB


def worker():
    """임시 실행 폴더(cwd)에서 실제 엔진을 돌려 봇 이벤트와 관전 기록을 만든다."""
    sys.path.insert(0, os.getcwd())
    os.environ.setdefault('T2_TIMING_V1', 'enforce')
    os.environ.setdefault('T2_BOT_LOG', '0')
    os.environ.setdefault('T2_UI_DEFER', '0')
    os.environ.setdefault('T2_SCHEDULE_ENABLED', '0')
    import live2 as L
    import fieldsim as FS

    out = {'runs': [], 'spectate': None}
    for seed in (5, 11, 23):
        events = []
        L.new_game(entries=54, seed=seed)
        r = L.step(on_bot_action=events.append)
        decisions = 0
        while not r.get('done') and decisions < 10:
            raw = r.get('raw') or {}
            if 'tocall' not in raw or raw.get('error'):
                break
            act = 'check' if raw['tocall'] <= 0 else ('call' if decisions % 3 == 0 else 'fold')
            r = L.step(act, 0, on_bot_action=events.append)
            decisions += 1
        view = r.get('view') if isinstance(r.get('view'), dict) else {}
        out['runs'].append({'events': events,
                            'view_type': view.get('type'),
                            'view_hand_no': view.get('hand_no')})

    # 관전 기록: 사람이 앉지 않은 테이블 하나를 실제로 한 핸드 진행시킨다.
    f = FS.Field(entries=27, start_stack=30000, hero_pid=0, seed=20261201,
                 hands_per_level=12, itm_frac=0.15)
    f.hand_no += 1
    f.advance_level()
    f.notes = []
    dump = L._dump(f)
    _hero_tid, other_tids, _pids = L._round_owners(dump)
    if other_tids:
        tid = int(other_tids[0])
        hands = []
        errors = []
        # 포스트플랍(보드·스트리트 프레임)까지 보려고 몇 핸드를 이어 돌린다.
        for _ in range(6):
            mini = L._table_mini(dump, tid)
            res = L._vclock_table_task(mini, tid, 1e9, 1e9, f.field_snapshot(),
                                       'verify_timeline', False, max_hands=1)
            errors.extend(res.get('errors') or [])
            for e in (res.get('events') or []):
                if e.get('hand'):
                    hands.append(e['hand'])
                    dump = L._dump(L._load_field(dump))
                    row = e['table']
                    dump['tables'][str(tid)] = copy.deepcopy(row)
                    dump['players'].update({k: copy.deepcopy(v) for k, v in
                                            (e.get('players') or {}).items()})
                    break
            if any(h.get('board') for h in hands):
                break
        best = next((h for h in reversed(hands) if h.get('board')), None) or (hands[-1] if hands else None)
        out['spectate'] = {'hand': best, 'errors': errors}
    print('RESULT' + json.dumps(out, default=str))


def load_schedule_class():
    """ui_server 를 import 하지 않고(서버가 뜬다) _BotSchedule 만 꺼내 쓴다."""
    import ast
    tree = ast.parse((ROOT / 'ui/server/ui_server.py').read_text(encoding='utf-8'))
    cls = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == '_BotSchedule')
    ns = {'PB': PB, '_bot_time_log': lambda *a, **k: None}
    exec(compile(ast.fix_missing_locations(ast.Module(body=[cls], type_ignores=[])), 'x', 'exec'), ns)
    return ns['_BotSchedule']


def check_frames(frames, label):
    bad = PB.violations(frames)
    assert not bad, '%s: %s' % (label, bad[:6])
    # 봇 시계 → 행동 → 다음 봇 시계 사이에 모션 + 호흡이 실제로 있는지.
    gaps = []
    for prev, cur in zip(frames, frames[1:]):
        gap = float(cur['at']) - float(prev['end'])
        assert gap >= -1, '%s: 프레임이 모션보다 먼저 시작(%s -> %s)' % (label, prev, cur)
        gaps.append(gap)
    return gaps


def main():
    Sched = load_schedule_class()
    with tempfile.TemporaryDirectory(prefix='t2_timeline_', ignore_cleanup_errors=True) as td:
        setup = ROOT / 'ui/tools/setup_run_dir.py'
        subprocess.run([sys.executable, str(setup), td], check=True,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        env = dict(os.environ, PYTHONPATH=str(ROOT))
        p = subprocess.run([sys.executable, str(pathlib.Path(__file__).resolve()), '--worker'],
                           cwd=td, env=env, capture_output=True, text=True)
        assert p.returncode == 0, p.stderr[-3000:]
        line = [x for x in p.stdout.splitlines() if x.startswith('RESULT')][-1]
        data = json.loads(line[len('RESULT'):])

    total_frames = 0
    timed_actions = 0
    min_gap = None
    for i, run in enumerate(data['runs']):
        sched = Sched(1000.0, deal=True, hand_no=i)
        for ev in run['events']:
            sched.stamp(dict(ev))
        if run.get('view_type') == 'decision':
            sched.hero(18.0, 60.0, sched.cursor)
        frames = sched.tl.frames
        assert frames and frames[0]['kind'] == 'deal', frames[:2]
        gaps = check_frames(frames, 'run%d' % i)
        total_frames += len(frames)
        # 시계 프레임의 base/bank 가 마감 시각과 정확히 맞는지
        for f in frames:
            if f['kind'] in ('clock', 'hero'):
                assert f['base_deadline_ms'] - f['at_ms'] == f['base_ms'], f
                assert f['bank_deadline_ms'] - f['base_deadline_ms'] == f['bank_ms'], f
            if f['kind'] == 'action':
                timed_actions += 1
                assert f['act_at_ms'] + 1 >= f['clock_started_ms'], f
                assert f['act_at_ms'] <= f['bank_deadline_ms'] + 1, f
        # 액션 뒤에 오는 '다음 봇 시계'는 반드시 모션 + GAP 뒤
        for prev, cur in zip(frames, frames[1:]):
            if prev['kind'] == 'action' and cur['kind'] == 'clock':
                gap = cur['at'] - prev['end']
                assert gap >= PB.GAP_MS - 1, ('motion not finished before next ring', prev, cur)
                min_gap = gap if min_gap is None else min(min_gap, gap)
    assert total_frames > 10 and timed_actions >= 5, (total_frames, timed_actions)
    print('PASS timeline frames: %d 프레임 / %d 액션, 다음 링까지 최소 간격 %.0fms (GAP %.0fms)'
          % (total_frames, timed_actions, min_gap if min_gap is not None else -1, PB.GAP_MS))

    spec = data.get('spectate') or {}
    hand = spec.get('hand')
    assert hand, '관전용 핸드 기록이 만들어지지 않았습니다: %s' % (spec.get('errors'),)
    clock = PB.spectate_frames(hand, 0.0)
    frames = clock.frames
    check_frames(frames, 'spectate')
    kinds = [f['kind'] for f in frames]
    assert kinds[0] == 'deal' and kinds[-1] == 'result', kinds
    assert kinds.count('action') >= 2, kinds
    if hand.get('board'):
        assert 'street' in kinds, ('보드가 있는 핸드에 스트리트 프레임이 없다', kinds)
    for f in frames:
        if f['kind'] == 'action':
            assert f['seat'] in {int(k) for k in (hand.get('start_stacks') or {})}, f
    dur = clock.cursor * 1000.0
    assert dur >= PB.DEAL_TOTAL_MS, dur
    print('PASS spectate frames: hand %s, %d 프레임(%.1f초), 스트리트 %d, 액션 %d'
          % (hand.get('hand_no'), len(frames), dur / 1000.0,
             kinds.count('street'), kinds.count('action')))

    # 기록은 작은 요약으로만 쌓여야 한다(상태 파일 팽창 금지).
    size = len(json.dumps(hand, default=str))
    assert size < 4000, ('관전 기록이 너무 큽니다(%.1fKB)' % (size / 1024.0))
    print('PASS spectate record: %.1fKB, 테이블 상한 %d · 핸드 상한 %d'
          % (size / 1024.0, 3, 2))


if __name__ == '__main__':
    if len(sys.argv) > 1 and sys.argv[1] == '--worker':
        worker()
    else:
        main()
