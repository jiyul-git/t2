# 보드 계산 대기열

- `queue.json`: 스택 순서(`order`), 스택별 조정 브랜치(`coord`), 맨 앞으로 당길 보드(`first`, 예 "30-17"), 뺄 보드(`hold`).
  대기열에 들어가는 보드는 자동: 각 스택의 지금 단계(`assign.tsv`)에서 안 끝났고 아무도 작업 표시를 안 건 보드. 순서를 바꾸려면 이 파일만 고친다.
- `ft_pull.py`: 작업기. 대기열 순서대로 하나 뽑아 `ft_worker.sh` 로 계산하고, 끝나면 다음 것을 뽑는다.
- 작업 표시: `claude/ft_claims`. 오래돼도 다른 작업기가 가져가지 않는다 — 멈췄는지는 사람이 확인하고 정한다(사용자 결정 12-01).
- 누가 무엇을 (2026-12-08 저녁 사용자 지시로 바뀜): GitHub Actions 는 100·40bb(`claude/gha_pull_main` 에 커밋을 쌓아 다시 띄운다 — 같은 브랜치여야 빌드 캐시를 나눠 쓴다. `gha_pull.txt` = "100,40 20 338", 방법은 test3 `docs/GHA_BOARD_WATCH.md`), 연구실 봇은 30·60bb. 100bb 2단계 트리 풀이는 GHA `ft-step`(claude/gha_step_100_s2_*)이 맡는다.
