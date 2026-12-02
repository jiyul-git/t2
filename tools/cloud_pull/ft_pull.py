#!/usr/bin/env python3
"""대기열에서 일을 뽑아 계산하는 작업기(GitHub Actions 작업 하나 = 이것 하나).

  python3 ft_pull.py --stacks 30,40 --minutes 320 --owner worker-gha-<실행>-<번호>

반복: 대기열(claude/ft_queue 의 queue.json) 순서대로, 허용된 스택의 지금 단계 보드 중
  - 아직 안 끝났고(보드 브랜치에 그 단계 묶음 done.json 이 다 있으면 끝),
  - 아무도 작업 표시를 안 건(claude/ft_claims 에 그 보드 파일이 없는) 첫 보드를 뽑아
ft_worker.sh 로 계산한다(작업 표시 걸기·30분 갱신·결과 올리기·끝나면 표시 풀기는 ft_worker.sh 가 한다).
끝나면 다시 대기열을 본다. 남은 시간이 모자라면 하던 보드를 저장하고 표시를 풀고 끝낸다.
작업 표시가 오래돼도 가져가지 않는다(사용자 결정 12-01: 멈췄는지는 사람이 확인하고 정한다).

queue.json:
  {"order": ["60","100","30","40"],          스택 순서
   "coord": {"30": "claude/ft30_coord", ...}, 스택별 조정 브랜치(지금 단계의 assign.tsv 가 있는 곳)
   "first": ["30-17"],                        맨 앞으로 당길 보드(선택)
   "hold":  ["40-5"]}                         잠시 뺄 보드(선택)
"""
import argparse, json, os, re, subprocess, sys, time

QUEUE_BR = 'claude/ft_queue'
CLAIMS_BR = 'claude/ft_claims'


PEEK = '/tmp/ft_pull_peek'     # 대기열·작업 표시·보드 상태를 읽는 별도 저장소. 작업용 저장소에 얕은 ref 를 만들면
                               # ft_worker.sh 가 보드 브랜치와 조정 브랜치를 합칠 때 공통 기록을 못 찾는다(2026-12-01 시험에서 확인)


def _peek_init():
    if not os.path.isdir(PEEK):
        url = subprocess.run(['git', 'config', '--get', 'remote.origin.url'], capture_output=True, text=True).stdout.strip() \
            or 'https://github.com/jiyul-git/t2.git'
        subprocess.run(['git', 'init', '-q', '--bare', PEEK], check=True)
        subprocess.run(['git', '-C', PEEK, 'remote', 'add', 'origin', url], check=True)


def git(*a, check=False):
    _peek_init()
    r = subprocess.run(['git', '-C', PEEK] + list(a), capture_output=True, text=True)
    if check and r.returncode:
        raise RuntimeError('git %s: %s' % (' '.join(a[:3]), r.stderr.strip()[-200:]))
    return r


def fetch(*refs):
    for i in range(4):
        if git('fetch', '-q', '--depth=1', 'origin', *refs).returncode == 0:
            return True
        time.sleep(5 * (i + 1))
    return False


def show(ref, path):
    r = git('show', '%s:%s' % (ref, path))
    return r.stdout if r.returncode == 0 else None


def ls(ref, path):
    r = git('ls-tree', '-r', '--name-only', ref, path)
    return r.stdout.split() if r.returncode == 0 else []


def current_step(coord, S):
    """조정 브랜치에서 assign.tsv 가 있는 가장 큰 단계와 그 보드 → 묶음 목록."""
    steps = sorted({int(m.group(1)) for p in ls(coord, 'data/ft%s' % S)
                    for m in [re.match(r'data/ft%s/step(\d+)/assign\.tsv$' % S, p)] if m})
    if not steps:
        return None, {}
    k = steps[-1]
    boards = {}
    for line in (show(coord, 'data/ft%s/step%d/assign.tsv' % (S, k)) or '').splitlines()[1:]:
        p = line.split('\t')
        if len(p) >= 2:
            boards.setdefault(int(p[1]), []).append(p[0])
    return k, boards


def candidates(q, stacks, me):
    """뽑을 순서대로 (스택, 단계, 보드, 묶음들). 끝난 것·남이 잡은 것·보류는 뺀다."""
    fetch('+refs/heads/%s:refs/remotes/origin/%s' % (CLAIMS_BR, CLAIMS_BR))
    claims = {}
    for p in ls('origin/' + CLAIMS_BR, 'claims'):
        m = re.match(r'claims/ft(\d+)/step(\d+)/board_(\d+)\.json$', p)
        if m:
            d = json.loads(show('origin/' + CLAIMS_BR, p) or '{}')
            claims[(m.group(1), int(m.group(2)), int(m.group(3)))] = d.get('owner')
    first = [x for x in q.get('first', [])]
    hold = set(q.get('hold', []))
    out = []
    for S in [s for s in q['order'] if s in stacks]:
        coord = 'origin/' + q['coord'][S]
        fetch('+refs/heads/%s:refs/remotes/%s' % (q['coord'][S], coord))
        k, boards = current_step(coord, S)
        if k is None:
            continue
        fetch('+refs/heads/claude/ft%s_board_*:refs/remotes/origin/claude/ft%s_board_*' % (S, S))
        rows = []
        for n, bundles in sorted(boards.items()):
            name = '%s-%d' % (S, n)
            if name in hold:
                continue
            owner = claims.get((S, k, n))
            if owner and owner != me:
                continue
            br = 'origin/claude/ft%s_board_%d' % (S, n)
            done = set(ls(br, 'data/ft%s/results/step%d' % (S, k)))
            if all('data/ft%s/results/step%d/%s/done.json' % (S, k, b) in done for b in bundles):
                continue
            mine = 0 if owner == me else 1                 # 내가 잡아 둔 보드(끊겼다 다시 부름)를 먼저
            rows.append(((mine, first.index(name) if name in first else len(first)), S, k, n, bundles))
        if os.environ.get('FT_PULL_REVERSE') == '1':     # 클라우드 세션: 대기열 끝(큰 보드 번호)부터. 연구실 봇은 앞에서부터
            rows.reverse()
        out += rows
    out.sort(key=lambda r: r[0])                       # 'first' 가 앞, 나머지는 스택 순서·보드 번호 그대로(정렬 안정)
    return [r[1:] for r in out]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--stacks', required=True)
    ap.add_argument('--minutes', type=float, default=320)
    ap.add_argument('--owner', required=True)
    ap.add_argument('--dry', action='store_true', help='뽑을 순서만 출력')
    a = ap.parse_args()
    stacks = a.stacks.split(',')
    end = time.time() + a.minutes * 60
    worker = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'ft_worker.sh')
    skip = set()
    while True:
        left = (end - time.time()) / 60
        if left < 8:                                       # 6시간 한도 안에서 5시간 45분까지 쓴다(사용자 12-01)
            print('PULL_END time', flush=True)
            return 0
        fetch('+refs/heads/%s:refs/remotes/origin/%s' % (QUEUE_BR, QUEUE_BR))
        q = json.loads(show('origin/' + QUEUE_BR, 'queue.json'))
        cand = [c for c in candidates(q, stacks, a.owner) if (c[0], c[1], c[2]) not in skip]
        if a.dry:
            for S, k, n, b in cand:
                print('%s-%d step%d %s' % (S, n, k, ' '.join(b)))
            return 0
        if not cand:                                       # 비었으면 10분 뒤 다시 본다(다른 작업이 놓은 보드·다음 단계 보드를 기다림)
            print('PULL_WAIT queue empty (남은 %d분)' % left, flush=True)
            time.sleep(600)
            skip.clear()
            continue
        S, k, n, bundles = cand[0]
        print('PULL %s-%d step%d %s (남은 %d분)' % (S, n, k, ' '.join(bundles), left), flush=True)
        env = dict(os.environ, FT_STACK=S, FT_BASE=q['coord'][S], FT_OWNER=a.owner,
                   FT_WORKER_MIN=str(int(left - 3)))
        r = subprocess.run(['bash', worker, str(n)] + bundles, env=env, capture_output=True, text=True)
        last = (r.stdout.strip().splitlines() or [''])[-1]
        print('  -> %s' % last, flush=True)
        if last.startswith('WORKER_ALL_DONE'):
            continue
        if last.startswith('WORKER_RUNNING'):              # 시간이 다 됨: 저장·표시 풀기는 ft_worker.sh 가 했다
            print('PULL_END time (보드 %s-%d 이어서 할 것)' % (S, n), flush=True)
            return 0
        skip.add((S, k, n))                                # 남이 먼저 잡았거나 오류 → 이 작업에서는 다음 보드로
        if 'claimed by other' not in last:
            print('PULL_WARN %s-%d: %s' % (S, n, last), flush=True)


if __name__ == '__main__':
    sys.exit(main())
