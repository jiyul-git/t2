# 연구실 봇 상태: **error** — 2026-12-04T18:28:17Z (live)

- 호스트 DESKTOP-FUUG7O5, 가동 13.5시간, 코드 8763b06cd4, CPU 6/6 코어, 메모리 여유 None GB, 디스크 여유 66.6 GB
- 감시 60bb: solve 단계 8 표는 있음, 트리 풀이 없음 → busy (마지막 시작: 2026-12-01T10:29:14Z claude/gha_step_60_s8_12011029)
- 감시 100bb: solve 단계 2 표는 있음, 트리 풀이 없음 → step (마지막 시작: 2026-11-30T05:46:18Z claude/gha_step_100_s2_11300546)
- 지금 하는 일: ft60 단계9 board_1(0/1 묶음), ft60 단계9 board_2(0/1 묶음)
- **30bb** 단계 4: boards — 보드 번호 90/100 끝
- **40bb** 단계 6: collect — 묶음 전부 끝 → collect
- **60bb** 단계 9: boards — 보드 번호 0/90 끝
- **100bb** 단계 2: solve — 단계 2 표는 있음, 트리 풀이 없음

## 경고 (status != ok)
- [error] coord_failed 100|2|coord_solve: coord_failed (실패 5번째, 720분 뒤 다시): RuntimeError: ft_solve.sh 실패 rc=1 (로그 /home/user/t2lab/logs/coord_ft100.log) (x1, 처음 2026-12-04T07:46:03Z)
- [error] update_failed 7f7596d1b6: 봇 코드 업데이트 실패(이전 버전 유지): Command '['/usr/bin/python3', '/home/user/t2lab/releases/7f7596d1b6/tools/gto_fulltree/lab_autopilot/autopilot.py', 'selfcheck']' timed out after 900 seconds (x1, 처음 2026-12-04T18:28:17Z)
- [warn] bot_restarted bot: 봇이 비정상 종료 후 다시 시작됨(이전 실행이 끝났다는 기록 없음) — 로그 확인 (x1, 처음 2026-12-04T04:59:01Z)

## 원격 명령 처리
- c21 stack: OK 스택 60 설정 {'enabled': True, 'coord_actions': False, 'boards': True}
- c22 stack: OK 스택 100 설정 {'coord_actions': True, 'supervise': False, 'enabled': True, 'boards': True}
- c23 stack: OK 스택 60 설정 {'enabled': True, 'coord_actions': True, 'boards': True}
- c24 stack: OK 스택 100 설정 {'coord_actions': False, 'supervise': False, 'enabled': False, 'boards': False}
- c25 config: OK cpu.coord_threads = 6
