# 연구실 봇 상태: **error** — 2026-12-04T03:40:40Z (live)

- 호스트 DESKTOP-FUUG7O5, 가동 38.8시간, 코드 8763b06cd4, CPU 3/6 코어, 메모리 여유 None GB, 디스크 여유 71.5 GB
- 감시 60bb: solve 단계 8 표는 있음, 트리 풀이 없음 → busy (마지막 시작: 2026-12-01T10:29:14Z claude/gha_step_60_s8_12011029)
- 감시 100bb: solve 단계 2 표는 있음, 트리 풀이 없음 → step (마지막 시작: 2026-11-30T05:46:18Z claude/gha_step_100_s2_11300546)
- 지금 하는 일: ft100 단계2 coord_solve()
- **30bb** 단계 4: boards — 보드 번호 20/100 끝
- **40bb** 단계 6: collect — 묶음 전부 끝 → collect
- **60bb** 단계 9: solve — 단계 9 표는 있음, 트리 풀이 없음
- **100bb** 단계 2: solve — 단계 2 표는 있음, 트리 풀이 없음

## 경고 (status != ok)
- [error] coord_failed 100|2|coord_solve: coord_failed (실패 3번째, 60분 뒤 다시): RuntimeError: ft_solve.sh 실패 rc=1 (로그 /home/user/t2lab/logs/coord_ft100.log) (x3, 처음 2026-12-04T00:57:59Z)

## 원격 명령 처리
- c19 stack: OK 스택 60 설정 {'enabled': False, 'coord_actions': False}
- c20 stack: OK 스택 60 설정 {'enabled': True, 'coord_actions': True, 'boards': True}
- c21 stack: OK 스택 60 설정 {'enabled': True, 'coord_actions': False, 'boards': True}
- c22 stack: OK 스택 100 설정 {'coord_actions': True, 'supervise': False, 'enabled': True, 'boards': True}
- c23 stack: OK 스택 60 설정 {'enabled': True, 'coord_actions': True, 'boards': True}
