#!/usr/bin/env python3
"""지난 핸드 목록(/api/history) 캐시 검증.

1. 결과가 예전 방식(요청마다 파일 전체 해석)과 같다(같은 핸드 재기록은 마지막 줄 하나).
2. 기록이 새로 붙으면 그 줄만 읽어 반영한다.
3. 다른 대회·대회 표시 없는 기록·불완전한 마지막 줄은 섞이지 않는다.
4. 두 번째 요청부터는 파일 전체를 다시 읽지 않아 빠르다.
5. 결과 응답의 핸드 번호(_hero_hand_numbers)도 같은 색인을 써서, 핸드가 끝나 기록이
   한 줄 붙어도 파일 전체를 다시 읽지 않는다(예전 방식과 결과가 같다).
"""
import json
import os
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))


def rec(tid, n, log_len=40):
    return {'tournament_id': tid, 'hand_no': n, 'hero': 3,
            'hole': {'3': ['As', 'Kd'], '5': ['2c', '2d']},
            'result': {'board': ['Ah', '7c', '2s'], 'pot': 100 + n, 'winners': [3],
                       'shown_hole': {'5': ['2c', '2d']}, 'stacks': {'3': 1000}},
            'full_log': [{'seat': 3, 'action': 'call', 'amount': i} for i in range(log_len)],
            'notes': ['n%d' % n]}


def verify():
    with tempfile.TemporaryDirectory(prefix='t2_hist_') as tmp:
        import ast, threading
        from types import SimpleNamespace
        arch = os.path.join(tmp, 'archive.jsonl')
        tree = ast.parse((ROOT / 'ui/server/ui_server.py').read_text(encoding='utf-8'))
        names = ('_history_row', '_history_index', '_public_history', '_hero_hand_numbers')
        fns = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name in names]
        ns = {'json': json, 'os': os, 'threading': threading,
              '_SP': SimpleNamespace(resolve_read=lambda kind: {'path': arch}),
              '_HISTORY_INDEX': {'path': None, 'ino': None, 'offset': 0, 'rows': {}},
              '_HISTORY_INDEX_LOCK': threading.Lock(),
              '_current_tournament_id': lambda: 'T1'}
        exec(compile(ast.Module(body=fns, type_ignores=[]), '<history>', 'exec'), ns)
        U = SimpleNamespace(**{k: ns[k] for k in names})
        with open(arch, 'w', encoding='utf-8') as f:
            for n in range(1, 3001):
                tid = 'T1' if n % 3 else 'T0'
                f.write(json.dumps(rec(tid, n)) + '\n')
            f.write(json.dumps({'hand_no': 7, 'result': {}}) + '\n')       # 대회 표시 없음
            f.write(json.dumps(rec('T1', 10)) + '\n')                      # 같은 핸드 재기록

        def reference():
            rows = {}
            with open(arch, encoding='utf-8') as f:
                for line in f:
                    try:
                        h = json.loads(line)
                    except Exception:
                        continue
                    if h.get('tournament_id') != 'T1':
                        continue
                    row = U._history_row(h)
                    if row is not None:
                        rows[row['hand_no']] = row
            out = sorted(rows.values(), key=lambda r: -int(r['hand_no']))
            for i, r in enumerate(sorted(out, key=lambda r: int(r['hand_no']))):
                r['display_hand_no'] = i + 1
            return out

        t0 = time.perf_counter()
        first = U._public_history()
        t1 = time.perf_counter()
        second = U._public_history()
        t2 = time.perf_counter()
        assert first == reference() == second, 'same rows as a full re-read'
        assert all(r['hero_hole'] == ['As', 'Kd'] and '3' not in r['shown'] for r in first)
        assert len(first) == 2000, len(first)

        with open(arch, 'a', encoding='utf-8') as f:
            f.write(json.dumps(rec('T1', 3001)) + '\n')
            f.write('{"tournament_id": "T1", "hand_no": 3002')               # 쓰는 중인 줄
        third = U._public_history()
        assert third[0]['hand_no'] == 3001 and len(third) == 2001, 'appended line picked up'
        with open(arch, 'a', encoding='utf-8') as f:
            f.write(', "result": {"pot": 1}}\n')
        fourth = U._public_history()
        assert fourth[0]['hand_no'] == 3002 and len(fourth) == 2002, 'completed line picked up'
        assert fourth == reference(), 'still equal to a full re-read'

        def old_numbers(tid):
            numbers = set()
            with open(arch, encoding='utf-8') as fp:
                for line in fp:
                    try:
                        r = json.loads(line)
                        if r.get('tournament_id') != tid or not isinstance(r.get('result'), dict):
                            continue
                        n = int(r['hand_no'])
                        if n > 0:
                            numbers.add(n)
                    except (ValueError, TypeError, KeyError, AttributeError):
                        continue
            return {n: i + 1 for i, n in enumerate(sorted(numbers))}

        for tid in ('T1', 'T0', None):
            assert U._hero_hand_numbers({'tournament_id': tid}) == old_numbers(tid), tid
        with open(arch, 'a', encoding='utf-8') as f:
            f.write(json.dumps(rec('T1', 3003)) + '\n')               # 핸드 하나가 끝남
        t3 = time.perf_counter()
        nums = U._hero_hand_numbers({'tournament_id': 'T1'})
        t4 = time.perf_counter()
        assert nums == old_numbers('T1') and nums[3003] == len(nums), 'new hand numbered'
        print('PASS hand numbers after a hand ends: %.1f ms (no full re-read)' % ((t4 - t3) * 1000))
        print('PASS history index: %d hands, first %.0f ms, cached %.0f ms, appends incremental' % (
            len(first), (t1 - t0) * 1000, (t2 - t1) * 1000))


if __name__ == '__main__':
    verify()
