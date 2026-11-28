# 연구실 봇 상태: **error** — 2026-11-28T16:40:47Z (live)

- 호스트 DESKTOP-FUUG7O5, 가동 5.2시간, 코드 46bf54941c, CPU 6/6 코어, 메모리 여유 None GB, 디스크 여유 83.9 GB
- 감시 60bb: boards 보드 번호 59/60 끝 → boards (마지막 시작: 2026-11-28T16:09:46Z claude/gha_ft_60_s6_11281609)
- 감시 100bb: solve 단계 2 표는 있음, 트리 풀이 없음 → busy (마지막 시작: 2026-11-28T13:34:29Z claude/gha_step_100_s2_11281334)
- 특별 작업 대기열(먼저 함): 3way_9c8d2c, 3way_AcKhJd, 3way_7c6c4c
- 지금 하는 일: ftspecial 단계0 3way_9c8d2c(9c8d2c 반복 최대 300)
- **30bb** 단계 2: boards — 보드 번호 4/20 끝
- **40bb** 단계 6: boards — 보드 번호 0/20 끝
- **60bb** 단계 4: collect — 묶음 전부 끝 → collect
- **100bb** 단계 2: solve — 단계 2 표는 있음, 트리 풀이 없음

## 경고 (status != ok)
- [error] supervise_limit 60|boards:6: 60bb boards:6 을 24시간에 3번 다시 띄웠는데도 안 끝남 — 원인 확인 필요(GitHub Actions 로그) (x1, 처음 2026-11-28T16:40:45Z)

## 원격 명령 처리
- c7 enqueue: OK 특별 작업 대기열 추가 3way_9c8d2c (대기 1개) — 돌고 있는 묶음이 끝나면 시작
- c8 enqueue: OK 특별 작업 대기열 추가 3way_AcKhJd (대기 2개) — 돌고 있는 묶음이 끝나면 시작
- c9 enqueue: OK 특별 작업 대기열 추가 3way_7c6c4c (대기 3개) — 돌고 있는 묶음이 끝나면 시작
- c10 stack: OK 스택 100 설정 {'coord_actions': False}
- c11 resume: OK 다시 시작
