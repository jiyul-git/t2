# 보드 계산 감시 안내 (피클·다른 감시용, 2026-12-01 갱신)

**역할(사용자 결정 12-01):** 60·100bb = 연구실 봇, 30·40bb = GitHub Actions. 취합·판정·끊긴 작업 다시 띄우기 = 피클. Claude = 피클 판정 2차 검증.
취합 결과(`data/ft<스택>/step<k>/collect/report.json`)와 판정은 조정 브랜치에 올려야 2차 검증을 할 수 있다.

## 대기열 방식 (12-01부터)
- 대기열: `claude/ft_queue` 의 `queue.json` — 스택 순서(`order`), 맨 앞으로 당길 보드(`first`, 예 "30-17"), 뺄 보드(`hold`). 순서를 바꾸려면 이 파일만 고친다.
- 대기열에 들어가는 보드는 자동: 각 스택 지금 단계(`assign.tsv`)에서 안 끝났고 작업 표시(`claude/ft_claims`)가 없는 보드.
- GitHub Actions 작업기: 실행 하나 = 작업 N개. 각 작업은 대기열에서 하나 뽑아 끝내고 다음 것을 뽑는다. 대기열이 비면 10분마다 다시 본다. 5시간 20분이면 저장·표시 풀고 끝.
- 연구실 봇: 같은 대기열 순서로 60·100bb 보드를 뽑는다.
- 작업 표시가 오래돼도 아무도 자동으로 가져가지 않는다. 멈춘 것 같으면 정말 멈췄는지 확인하고 사용자에게 알린다.

## 12-02 인계(다른 계정이 GitHub Actions 를 맡음)
- 작업기 다시 띄우기: 아래 "실행이 끝나면 다시 띄우기" 명령 그대로(`claude/gha_pull_main` 한 브랜치에 커밋을 쌓는다, 캐시 공유). `gha_pull.txt` 첫 줄 "30,40 20 338"(트리 단계 실행이 함께 돌면 19).
- 30·40bb 단계 넘기기(트리+prepare): 브랜치 `claude/gha_step_<스택>_s<k>_<시각>` 에 `ft-step.yml`(보드 작업 꺼짐, 예: `claude/gha_step_30_s2_12020416`)과 `gha_step.txt` = "<스택> <k> claude/ft<스택>_coord [FT_CFG=...]". **30bb 는 `FT_CFG=/home/user/calc/data/gto_spot/plan_a/cfg_p30_v1.json` 필수**(기본 o25 설정이면 트리 노드가 안 맞아 바로 죽음). 40bb 설정은 연구실 config 의 cfg_file 확인.
- 판정(collect·judge)·next_tables 는 연구실 봇(30bb)·피클. 3인 끝점 10개는 30·40·100bb 다음 prepare 때 처음 고정된다(`data/ft<S>/threeway_lines.json`).
- 100bb: 2단계 트리 멈춤 원인 = 기존 끝점 섞기 0.5. 시험 D(섞기 0.25, `claude/ft100_diag3`)는 200회 gap 0.044(지금 표 0.130). **α 0.25 로 바꿀지 사용자 승인 대기.**
- 다른 계정 클라우드 세션이 보드를 돌릴 때는 `FT_ALLOW_CLOUD=1`.

## 실행이 끝나면 다시 띄우기 (보드마다가 아니라 실행 하나)
작업 하나는 5시간 45분 쓰고 끝난다(6시간 한도, 사용자 12-01). 끝나면 틀(`claude/ft_queue` 의 `gha_template/`)로 새 실행을 올린다.
**브랜치는 늘 `claude/gha_pull_main` 하나에 커밋을 쌓는다**(12-01): GitHub 캐시는 같은 브랜치끼리만 나눠 써서, 브랜치를 매번 새로 만들면
계산 프로그램을 작업마다 다시 빌드한다(작업당 약 2분). 같은 브랜치면 첫 실행만 빌드하고 다음부터는 꺼내 쓴다(3초).
```
git fetch origin claude/ft_queue && T=$(mktemp -d) && git archive FETCH_HEAD gha_template | tar -x -C $T
if git fetch origin claude/gha_pull_main; then git checkout -q --detach FETCH_HEAD; else git checkout -q --orphan relaunch && { git rm -rqf . 2>/dev/null || true; }; fi
cp -r $T/gha_template/. . && rm -rf $T && echo "# $(date -u +%m%d%H%M)" >> gha_pull.txt && git add -A && git commit -qm "GHA pull relaunch"
git push origin HEAD:refs/heads/claude/gha_pull_main      # 새 커밋이어야 실행이 생긴다(강제 푸시 금지)
```
`gha_pull.txt` 첫 줄 = "<스택들> <작업 수> <분>" (기본 "30,40 20 338"). 동시 20개가 GitHub 무료 한도.

진짜 오류: 작업 로그에 `WORKER_FAIL`(branch·setup·push), `error: 400`, 또는 보드 브랜치에 1시간 넘게 커밋 없음 → 사용자에게.
손대지 말 것: master, test3, 계산 방법·기준(`docs/DECISIONS.md`), 연구실 control.json.
