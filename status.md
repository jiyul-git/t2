# 연구실 봇 상태: **warn** — 2026-11-30T16:57:33Z (live)

- 호스트 DESKTOP-FUUG7O5, 가동 10.8시간, 코드 4e39956370, CPU 6/6 코어, 메모리 여유 None GB, 디스크 여유 82.1 GB
- 감시 60bb: boards 보드 번호 79/80 끝 → busy (마지막 시작: 2026-11-30T13:07:43Z claude/gha_ft_60_s7_11301307)
- 감시 100bb: solve 단계 2 표는 있음, 트리 풀이 없음 → step (마지막 시작: 2026-11-30T05:46:18Z claude/gha_step_100_s2_11300546)
- 지금 하는 일: ft30 단계2 board_7(0/3 묶음), ft30 단계2 board_8(0/3 묶음)
- **30bb** 단계 2: boards — 보드 번호 6/20 끝
- **40bb** 단계 6: boards — 보드 번호 0/20 끝
- **60bb** 단계 4: collect — 묶음 전부 끝 → collect
- **100bb** 단계 2: solve — 단계 2 표는 있음, 트리 풀이 없음

## 경고 (status != ok)
- [warn] process_dead 30|2|board_8: 종료코드 -15, 마지막 줄: {"bundle": "s2_t03_B", "boards_done": 60, "retried": 0, "min": 400.9} (x1, 처음 2026-11-30T16:57:33Z)
- [warn] process_dead 30|2|board_7: 종료코드 -15, 마지막 줄: {"bundle": "s2_t03_A", "boards_done": 60, "retried": 0, "min": 403.0} (x1, 처음 2026-11-30T16:57:33Z)

## 원격 명령 처리
- c12 stack: OK 스택 100 설정 {'coord_actions': False}
- c13 stack: OK 스택 100 설정 {'coord_actions': False, 'supervise': False}
- c14 stack: OK 스택 30 설정 {'boards': False}
- c15 cancel: OK cancel 30|*|board_7 (실행 중 1개 취소)
- c16 cancel: OK cancel 30|*|board_8 (실행 중 1개 취소)
