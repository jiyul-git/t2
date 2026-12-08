# 보드 계산 대기열

- `queue.json`: 스택 순서(`order`), 스택별 조정 브랜치(`coord`), 맨 앞으로 당길 보드(`first`, 예 "30-17"), 뺄 보드(`hold`).
  대기열에 들어가는 보드는 자동: 각 스택의 지금 단계(`assign.tsv`)에서 안 끝났고 아무도 작업 표시를 안 건 보드. 순서를 바꾸려면 이 파일만 고친다.
- `ft_pull.py`: 작업기. 대기열 순서대로 하나 뽑아 `ft_worker.sh` 로 계산하고, 끝나면 다음 것을 뽑는다.
- 작업 표시: `claude/ft_claims`. 오래돼도 다른 작업기가 가져가지 않는다 — 멈췄는지는 사람이 확인하고 정한다(사용자 결정 12-01).
- 누가 무엇을: GitHub Actions 는 100·40bb(`claude/gha_pull_main` 에 커밋을 쌓아 다시 띄운다 — 같은 브랜치여야 빌드 캐시를 나눠 쓴다. `gha_pull.txt` = "100,40 20 338", 방법은 test3 `docs/GHA_BOARD_WATCH.md`), 연구실 봇은 30·60bb. (2026-12-08 저녁 사용자 지시로 30bb는 6단계까지 GHA, 7단계부터 연구실 봇 — claude/lab_status c31 `30 boards=true`. 100bb는 연구실에서 끄고 GHA로.)

## GHA 단계 넘기기(ft-step) 끝점 고르기 규칙 — 꼭 지킬 것 (사용자 12-03)
`claude/gha_step_<이름>` 의 `gha_step.txt` 는 스택마다 끝점 고르기 규칙을 넣는다. 안 넣으면 prepare 가 "도달 큰 순 40개"로 고른다.

| 스택 | 규칙 | gha_step.txt 끝에 붙일 것 |
|---|---|---|
| 30bb | 도달 ≥ 1e-3 전부 | `FT_PREP_ENV=FT_MIN_REACH=1e-3` (그리고 `FT_CFG=.../cfg_p30_v1.json`) |
| 40bb | 도달 ≥ 1e-3 전부 | `FT_PREP_ENV=FT_MIN_REACH=1e-3` (그리고 `FT_CFG=.../cfg_p40_v1.json`) |
| 60bb | 헤즈업 끝점 40개(사용자 10-31) | 붙이지 않음(기본값이 맞음) |
| 100bb | 도달 기준(FT_MIN_REACH) — 값은 그 스택 문서 확인 | `FT_PREP_ENV=FT_MIN_REACH=<값>` |

- 12-03: 30bb 3단계(GHA)가 이 줄 없이 넘어가 40개로 골라짐(규칙대로면 약 25개). 사용자 결정: 그대로 끝내고 다음 단계부터 규칙대로.
- 3인 끝점: 조정 브랜치에 `tools/gto_fulltree/ft_3way.py` 가 있어야 묶음 준비에 3인 묶음 10개가 들어간다(40bb 는 12-03 에 `claude/ft40_gha_base` 로 합침).
