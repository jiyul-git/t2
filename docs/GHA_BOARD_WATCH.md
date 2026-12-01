# 보드 계산 감시 안내 (피클·다른 감시용, 2026-12-01 갱신)

**역할(사용자 결정 12-01):** 60·100bb = 연구실 봇, 30·40bb = GitHub Actions. 취합·판정·끊긴 작업 다시 띄우기 = 피클. Claude = 피클 판정 2차 검증.
취합 결과(`data/ft<스택>/step<k>/collect/report.json`)와 판정은 조정 브랜치에 올려야 2차 검증을 할 수 있다.

## 대기열 방식 (12-01부터)
- 대기열: `claude/ft_queue` 의 `queue.json` — 스택 순서(`order`), 맨 앞으로 당길 보드(`first`, 예 "30-17"), 뺄 보드(`hold`). 순서를 바꾸려면 이 파일만 고친다.
- 대기열에 들어가는 보드는 자동: 각 스택 지금 단계(`assign.tsv`)에서 안 끝났고 작업 표시(`claude/ft_claims`)가 없는 보드.
- GitHub Actions 작업기: 실행 하나 = 작업 N개. 각 작업은 대기열에서 하나 뽑아 끝내고 다음 것을 뽑는다. 대기열이 비면 10분마다 다시 본다. 5시간 20분이면 저장·표시 풀고 끝.
- 연구실 봇: 같은 대기열 순서로 60·100bb 보드를 뽑는다.
- 작업 표시가 오래돼도 아무도 자동으로 가져가지 않는다. 멈춘 것 같으면 정말 멈췄는지 확인하고 사용자에게 알린다.

## 실행이 끝나면 다시 띄우기 (보드마다가 아니라 실행 하나)
지금 실행: `claude/gha_pull_12011122` (작업 18개) + `claude/gha_pull_test_*` (2개). 끝나면(5시간 반) 같은 내용으로 새 브랜치를 올린다:
```
git fetch origin claude/gha_pull_12011122 && git checkout --detach FETCH_HEAD
echo "# $(date -u +%m%d%H%M)" >> gha_pull.txt && git commit -qam "GHA pull relaunch"
git push origin HEAD:refs/heads/claude/gha_pull_$(date -u +%m%d%H%M)      # 새 커밋이어야 실행이 생긴다
```
`gha_pull.txt` 첫 줄 = "<스택들> <작업 수> [분]" (예 "30,40 20 320"). 동시 20개가 GitHub 무료 한도.

진짜 오류: 작업 로그에 `WORKER_FAIL`(branch·setup·push), `error: 400`, 또는 보드 브랜치에 1시간 넘게 커밋 없음 → 사용자에게.
손대지 말 것: master, test3, 계산 방법·기준(`docs/DECISIONS.md`), 연구실 control.json.
