# GitHub Actions 보드 계산 감시 안내 (다른 감시 AI·세션용, 2026-12-01)

지금 도는 것(시각 KST):
- 실행 46529282860 (트리거 브랜치 `claude/gha_ft_3040b_11302234`): 30bb 2단계 보드 9~20, 40bb 6단계 보드 1~20. 동시 20개.
- 실행 46467935951 (`claude/gha_ft_30_78_11301658`): 30bb 2단계 보드 7·8.
- 60bb 7단계 보드 18 (`claude/gha_ft_60_s7_11301307`) — 연구실 감시 봇 담당.

정상 모습:
- 보드 브랜치 `claude/ft<스택>_board_<n>` 에 4보드마다 커밋 `ft30 s2_t04_A: 44/72 boards` 같은 것이 올라온다(보통 20~40분 간격).
- 작업 하나는 330분(5.5시간) 제한이라 묶음이 남아 있으면 **실패로 끝나는 게 정상**. 다시 올리면 저장된 곳부터 이어 푼다.
- 작업 표시: `claude/ft_claims` 의 `claims/ft<스택>/step<k>/board_<n>.json` (소유 `worker-gha-<실행번호>`).

끊긴 작업 이어 돌리기:
1. 실행이 끝났으면(전체 completed): `gh api -X POST repos/jiyul-git/t2/actions/runs/<실행번호>/rerun-failed-jobs`
2. 실행이 아직 진행 중이면: 끊긴 보드만 새 트리거 브랜치로. 기존 트리거 브랜치를 받아 `gha_jobs.txt` 를 그 보드 줄만 남기고
   **새 커밋**을 만들어 `git push origin HEAD:refs/heads/claude/gha_ft_<이름>` (같은 커밋만 새 이름으로 올리면 실행이 안 생긴다).
3. 이어받기 전에, 끊긴 실행 소유의 claim 파일이 남아 있으면 지운다(남아 있으면 새 작업이 "남이 잡음"으로 멈춘다).
4. 같은 보드를 두 실행이 동시에 돌리지 않게, 올리기 전에 진행 중 실행 목록을 본다:
   `gh api "repos/jiyul-git/t2/actions/runs?status=in_progress" --jq '.workflow_runs[]|[.id,.head_branch]|@tsv'`

진짜 오류(이어 돌리면 안 됨): 작업 로그 마지막에 `WORKER_FAIL ...`(setup·push·5번 연속 죽음 등) 또는 4보드 커밋이 1시간 넘게 없음 → 사용자에게 알린다.

손대지 말 것: master, test3, 계산 방법·기준(docs/DECISIONS.md), 연구실 control.json(연구실 봇 명령) — 필요하면 사용자에게 먼저.
30bb 2단계 보드 20개가 모두 끝나면(각 보드 브랜치 data/ft30/results/step2/*/done.json) 다음은 모으기·3단계 트리 풀이 — Claude 세션(session_01XV9GKU)이 처리한다.
