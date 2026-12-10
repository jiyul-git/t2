# 연구실 봇 상태: **error** — 2026-12-10T13:36:30Z (live)

- 호스트 DESKTOP-FUUG7O5, 가동 8.3시간, 코드 8763b06cd4, CPU 6/6 코어, 메모리 여유 None GB, 디스크 여유 53.1 GB
- 감시 60bb: solve 단계 8 표는 있음, 트리 풀이 없음 → busy (마지막 시작: 2026-12-01T10:29:14Z claude/gha_step_60_s8_12011029)
- 감시 100bb: solve 단계 2 표는 있음, 트리 풀이 없음 → step (마지막 시작: 2026-11-30T05:46:18Z claude/gha_step_100_s2_11300546)
- 지금 하는 일: ft30 단계7 board_3(0/4 묶음), ft30 단계7 board_4()
- **30bb** 단계 7: boards — 보드 번호 2/30 끝
- **40bb** 단계 6: collect — 묶음 전부 끝 → collect
- **60bb** 단계 9: next_tables — 단계 9 판정 continue → 단계 10 표 만들기
  - 판정(단계 9): continue, D≤U 69/80, D/U 중앙값 0.51
- **100bb** 단계 2: solve — 단계 2 표는 있음, 트리 풀이 없음

## 경고 (status != ok)
- [error] update_failed 959ad19f5c: 봇 코드 업데이트 실패(이전 버전 유지): Command '['/usr/bin/python3', '/home/user/t2lab/releases/959ad19f5c/tools/gto_fulltree/lab_autopilot/autopilot.py', 'selfcheck']' timed out after 900 seconds (x1, 처음 2026-12-10T13:36:30Z)
- [warn] bot_restarted bot: 봇이 비정상 종료 후 다시 시작됨(이전 실행이 끝났다는 기록 없음) — 로그 확인 (x1, 처음 2026-12-10T05:19:01Z)

## 원격 명령 처리
- c30 stack: OK 스택 100 설정 {'coord_actions': False, 'supervise': False, 'enabled': False, 'boards': False}
- c31 stack: OK 스택 30 설정 {'boards': True, 'enabled': True}
- c32 stack: OK 스택 30 설정 {'boards': True, 'enabled': True, 'coord_actions': True}
- c33 retry: OK 실패·대기·건너뜀 기록 3개 지움 — 다음 틱에 다시 시도
- c34 priority: OK 우선순위 ['60', '30', '100', '40']
