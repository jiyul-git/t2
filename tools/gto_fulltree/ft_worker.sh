#!/bin/bash
# 보드 세션용 단일 명령(AI 판단 최소화). 언제 다시 불러도 이어서 한다.
#   bash tools/gto_fulltree/ft_worker.sh <보드번호> <묶음> [<묶음> ...]
# 하는 일: 브랜치 claude/ft<STACK>_board_<n> 준비 → setup(되어 있으면 건너뜀) → ft_board.py 실행
#          (이미 돌고 있으면 붙어서 기다림, 죽으면 남은 하위 프로세스 정리 후 다시 실행) → 최대 FT_WORKER_MIN(기본 110)분 기다림.
# 출력: 마지막 줄 하나만 의미 있음
#   WORKER_ALL_DONE            모든 묶음 done.json 푸시 끝 → 세션 종료
#   WORKER_RUNNING <진행>      아직 계산 중 → 같은 명령을 다시 실행
#   WORKER_FAIL <이유>         같은 자리에서 5번 연속 죽음 등 → 조정 세션이 확인
# 환경: FT_STACK(60), FT_BASE(묶음 목록이 있는 브랜치, 기본 claude/ft60_3way_s5), FT_SESSION.
set -u
N=$1; shift; B="$*"
ST=${FT_STACK:-60}; BASE=${FT_BASE:-claude/ft60_3way_s5}; BR=claude/ft${ST}_board_$N
MIN=${FT_WORKER_MIN:-110}
R=$(git rev-parse --show-toplevel 2>/dev/null) || { echo "WORKER_FAIL not in repo"; exit 1; }
cd "$R"; G=/home/user/gto_ckpt; mkdir -p $G; L=$G/ft_worker.log; BL=$G/ft${ST}_board.log
log() { echo "$(date -u +%H:%M) $*" >> $L; }
# 1) 브랜치(이미 있으면 원격 것을 이어받음). git pull 은 모든 브랜치를 받으므로 쓰지 않는다.
if [ "$(git rev-parse --abbrev-ref HEAD)" != "$BR" ]; then
  # 예전 단계의 보드 브랜치면 도구가 옛것 → 결과는 그대로 두고 기준 브랜치의 도구를 합친다(같은 계산 코드 보장)
  if git fetch -q origin "$BR" 2>/dev/null; then git checkout -q -B "$BR" FETCH_HEAD &&
    git fetch -q origin "$BASE" && { git merge-base --is-ancestor FETCH_HEAD HEAD || git merge -q --no-edit -X theirs FETCH_HEAD; }
  else git fetch -q origin "$BASE" && git checkout -q -B "$BR" FETCH_HEAD; fi || { echo "WORKER_FAIL branch"; exit 1; }
  log "branch $BR"
fi
# 2) setup
sh tools/gto_fulltree/ft_board_setup.sh > $G/ft_setup.log 2>&1; tail -1 $G/ft_setup.log | grep -q FT_BOARD_SETUP_OK || { echo "WORKER_FAIL setup: $(tail -1 $G/ft_setup.log)"; exit 1; }
done_local() { for b in $B; do ls data/ft$ST/results/step*/$b/done.json > /dev/null 2>&1 || return 1; done; }
# 끝났으면 커밋·푸시가 원격에 반영됐는지까지 확인(ft_board 가 푸시하지만, 실패했을 때를 대비)
done_all() {
  done_local || return 1
  [ "${FT_NO_PUSH:-}" = 1 ] && return 0
  git add "data/ft$ST/results" && { git diff --cached --quiet || git commit -q -m "ft$ST board $N: worker final commit"; }
  for i in 1 2 3 4 5; do
    [ "$(git ls-remote origin "refs/heads/$BR" | cut -f1)" = "$(git rev-parse HEAD)" ] && return 0
    git push -q -u origin "$BR" 2>/dev/null || sleep $((i*5))
  done
  echo "WORKER_FAIL push"; exit 1
}
prog() { git log -1 --format=%s 2>/dev/null | cut -c1-60; }
launch() {
  pkill -f solve_panel.py 2>/dev/null; pkill -f t2_cont_panel 2>/dev/null; pkill -f "t2_3way solve" 2>/dev/null; sleep 2
  FT_STACK=$ST FT_SESSION=${FT_SESSION:-worker} setsid nohup $G/py311bin/python3 tools/gto_fulltree/ft_board.py $B >> $BL 2>&1 < /dev/null &
  log "launch $B"
}
done_all && { echo "WORKER_ALL_DONE"; exit 0; }
# 공용 작업판(claude/ft_claims, 연구실 봇과 같은 규칙): 보드 번호를 잡고 30분마다 갱신. 남이 잡고 있으면 시작하지 않는다.
K=$(awk -F'\t' -v b="${B%% *}" '$1==b{print $2}' data/ft$ST/step*/bundles.tsv data/ft$ST/step*/bundles3.tsv 2>/dev/null | head -1)
# 공용 작업판 claim 용 연구실 봇 코드(autopilot.py 혼자는 judge.py·config.json 없이 안 돌아 claim 이 조용히 실패했었음)
mkdir -p $G/ap; AP=$G/ap/autopilot.py; git fetch -q origin claude/lab_autopilot && for f in autopilot.py judge.py config.json; do git show FETCH_HEAD:tools/gto_fulltree/lab_autopilot/$f > $G/ap/$f; done
OWNER=${FT_OWNER:-worker-${FT_SESSION:-$(hostname)}}
# 2026-11-30: GitHub Actions 에서 claim 이 조용히 실패했다(autopilot 은 저장소가 /home/user/t2 에 있다고 보고 원격 주소를 읽는다 →
# 다른 위치면 None 으로 죽음, 종료코드 1 이라 3(남이 잡음)만 보는 아래 검사를 통과). 또 autopilot 은 claim 을 자기 복제본에서
# 푸시하는데, Actions 의 푸시 토큰은 체크아웃 저장소 설정에만 있다. → Actions 에서는 저장소 위치와 토큰을 넘겨 준다.
if [ "${GITHUB_ACTIONS:-}" = true ]; then
  mkdir -p "$HOME/t2lab"; printf '{"repo": "%s"}\n' "$R" > "$HOME/t2lab/config.local.json"
  # 토큰 헤더를 전역으로 옮긴다(로컬에서는 지운다). 로컬·전역 둘 다 두면 헤더가 두 번 붙어 GitHub 가 400 을 돌려
  # 결과 푸시가 전부 실패한다(2026-12-01 실행 46529282860 에서 발생).
  XH=$(git config --local --get http.https://github.com/.extraheader 2>/dev/null)
  if [ -n "$XH" ]; then
    git config --global --replace-all http.https://github.com/.extraheader "$XH"
    git config --local --unset-all http.https://github.com/.extraheader
  fi
fi
claim() {
  [ -z "$K" ] && return 0; [ "${FT_NO_PUSH:-}" = 1 ] && return 0
  local out rc; out=$(python3 $AP claim $ST $K board_$N --owner "$OWNER" 2>&1); rc=$?
  [ $rc -eq 0 ] || [ $rc -eq 3 ] || log "CLAIM_ERROR rc=$rc $(echo "$out" | tail -1 | cut -c1-200)"
  [ $rc -eq 0 ] && log "claim ok ft$ST step$K board_$N $OWNER"
  return $rc
}
FT_OWNER="$OWNER" bash tools/gto_fulltree/ft_preflight.sh $ST "${K:-0}" board_$N --long > /tmp/ftw_pf.txt 2>&1 || { echo "WORKER_FAIL $(tail -1 /tmp/ftw_pf.txt)"; exit 1; }
claim; rc=$?; [ $rc -eq 3 ] && { echo "WORKER_FAIL claimed by other (ft$ST step$K board_$N)"; exit 1; }
[ $rc -ne 0 ] && echo "claim error rc=$rc (계산은 계속, 로그 $L)" >&2
END=$(( $(date +%s) + MIN*60 )); fails=0; last=$(git rev-parse HEAD)
pgrep -f ft_board.py > /dev/null || launch
hb=0
while [ $(date +%s) -lt $END ]; do
  sleep 60; hb=$((hb+1)); [ $((hb % 30)) -eq 0 ] && claim
  if ! pgrep -f ft_board.py > /dev/null; then
    done_all && { [ -n "$K" ] && [ "${FT_NO_PUSH:-}" != 1 ] && python3 $AP release $ST $K board_$N --owner "$OWNER" > /dev/null 2>&1; echo "WORKER_ALL_DONE"; exit 0; }
    now=$(git rev-parse HEAD); [ "$now" = "$last" ] && fails=$((fails+1)) || fails=0; last=$now
    [ $fails -ge 5 ] && { echo "WORKER_FAIL died 5x without progress: $(tail -2 $BL | tr '\n' ' ' | cut -c1-150)"; exit 1; }
    launch
  fi
done
# GitHub Actions 는 작업이 끝나면 컴퓨터가 사라진다 → 끊길 때 claim 을 풀어 다음 실행(감시 봇)이 바로 이어받게 한다
[ "${GITHUB_ACTIONS:-}" = true ] && [ -n "$K" ] && [ "${FT_NO_PUSH:-}" != 1 ] && python3 $AP release $ST $K board_$N --owner "$OWNER" > /dev/null 2>&1
echo "WORKER_RUNNING $(prog)"
