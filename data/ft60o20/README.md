# ft60o20 — 60bb, 오픈 2.0bb(UTG~BTN), SB 3.0 (사용자 12-10)
- 설정: cfg.json = cfg_p60_o25 에서 오픈만 2.0.
- 0단계 표(step0/tables): ft60 9단계 표 66개를 같은 모양 끝점으로 옮김(tools/gto_fulltree/o20). 팟 같은 4개(SB 오픈·림프)는 그대로 복사, 나머지 62개는 첫 추측(값 × 새팟/옛팟).
- 0→1단계 next_tables 는 FT_REPLACE=1 로 돌린다(추측값을 섞지 않고 실제 보드 계산값으로 교체).
- 시작: gha_step.txt "60o20 -1 claude/ft60o20_coord" (K=-1 → 트리 풀이 0 → prepare 0 → 보드).
- 판정 전에 claude/lab_autopilot 설정 stacks 에 "60o20" 항목 필요.
