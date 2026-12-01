#!/bin/sh
# 엔진 실행 폴더를 만든다. 구현은 setup_run_dir.py 하나(이 파일은 게이트웨이·Termux 명령 호환용 껍데기).
#   sh ui/tools/setup_run_dir.sh [대상폴더]
#   T2_UI_REF=master sh ui/tools/setup_run_dir.sh ~/t2_play
exec python3 "$(dirname "$0")/setup_run_dir.py" "$@"
