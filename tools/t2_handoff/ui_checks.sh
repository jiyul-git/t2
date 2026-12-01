#!/bin/bash
# 화면·게이트웨이 검사. 2026-10-24 기준 모두 통과해야 한다(원래 실패하던 4개는 0d9dfa5c 로 갱신).
# 2026-12-01: 화면 모양·장식(라운지 그림·조명·해·날씨, 메뉴 스와이프, 패널 배치) 검사기는 뺐다 — 화면은 스크린샷으로 직접 본다(docs/DECISIONS.md).
#   남은 것은 서버·게임 규칙(시계·타임아웃·이어하기·예약 대회·설치·카드 누출)과 화면이 가진 게임 상태 논리(올인 표시·타임아웃 행동·블라인드 순서).
cd "$(dirname "$0")/../.."
export T2_DATA_DIR="${T2_DATA_DIR:-$(mktemp -d)}"
for t in "python3 tools/verify_gto_pf.py" "python3 gateway/verify_gateway.py" "python3 gateway/verify_stale_backend.py" \
  "python3 ui/tools/verify_profile_api.py"  \
  "python3 ui/tools/verify_action_timeout.py" "python3 ui/tools/verify_clock_ui.py" "python3 ui/tools/verify_vclock_finish_ownership.py" \
  "python3 ui/tools/verify_async_refill.py" "python3 ui/tools/verify_vclock_session.py" \
  "python3 ui/tools/verify_bot_turn.py" "python3 ui/tools/verify_break_boundary.py" "python3 ui/tools/verify_fresh_install_startup.py" \
  "python3 ui/tools/verify_hero_hand_numbers.py" "python3 ui/tools/verify_personal_installation.py" "python3 ui/tools/verify_play_review.py" \
  "python3 ui/tools/verify_required_table_break.py" "python3 ui/tools/verify_resume_snapshot.py" "python3 ui/tools/verify_same_event_resume.py" \
  "python3 ui/tools/verify_scheduled_ui.py" "python3 ui/tools/verify_step_progress.py" "python3 ui/tools/verify_stream_write_timeout.py" \
  "python3 ui/tools/verify_timing_clock.py" "python3 ui/tools/verify_ui.py"; do
  timeout 900 $t > /dev/null 2>&1; echo "$? $t"
done
for f in ui/tools/verify_*.js; do timeout 300 node $f > /dev/null 2>&1; echo "$? node $f"; done
