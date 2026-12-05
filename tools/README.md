# tools/ — 지금 쓰는 검사·도구

2026-12-01 정리: 지금 돌리는 검사와 GTO 연결 도구만 남겼다. 예전 일회성 조사(진단·반사실·귀속·측정) 스크립트
326개는 `docs/ARCHIVE_INDEX.md` 에 무엇이었는지와 되살리는 방법을 적고 뺐다.

## 올리기 전 검사 (`tools/t2_handoff/`)

| 명령 | 내용 | 기준 |
|---|---|---|
| `bash tools/t2_handoff/regress.sh` | 봇 판단 회귀 20개 + 레인지 동기화·머니점프 합성·개인 층 | 끝줄 `SAME_AS_BASELINE` (기준 `regress_baseline.txt`) |
| `bash tools/t2_handoff/ui_checks.sh` | 게이트웨이, 서버 규칙(시계·타임아웃·봇 차례·휴식·이어하기·예약 대회·설치·스트림·카드 누출), 화면의 게임 상태 논리(`ui/tools/verify_*.js`). 화면 모양·배치 검사는 없다(스크린샷으로 직접 판단) | 전부 0 |
| `bash ui/tools/predeploy_check.sh` | 배포 전: 새 설치·실제 서버 시작·강제 블라인드 올인·병렬 테이블 | 전부 통과 |
| `python3 tools/regress.py check` | 고정 시드 대회의 모든 행동 지문(SHA) — 리팩터가 행동을 안 바꿨는지 | 기준 지문과 같음 |

## 검사기 (`verify_*.py`)

- `verify_gto_pf.py`, `verify_range_sync.py`, `verify_pf_personal.py`, `verify_money_compose.py`, `verify_preflop_closure.py` — GTO 표 조회·상대 레인지 모델 동기화·프리플랍 개인 층·머니점프 합성.
- `verify_core_*`, `verify_hand130_*`, `verify_human_model_v3*`, `verify_money_*`, `verify_p6_calloff.py`, `verify_calloff_price_routing.py` — 과거에 고친 판단 버그가 돌아오지 않는지(regress.sh 가 돌림). 고정 입력은 `fixtures/`.
- `verify_forced_blind_allin_*`, `verify_parallel_tables.py` — predeploy_check.sh 가 돌림.
- `verify_timing_familiarity.py`, `verify_preflop_error_fallback.py` — CI(timing-familiarity-test3).

## GTO 표 연결

- `gto_ft_connect.py` — 전체 트리 덤프 → `gto_pf_data.json` 한 스택 버킷(사용법은 파일 머리, 규칙은 `docs/DECISIONS.md`).
- `gto_pf_build.py`, `t2_handoff/rebuild_gto_pf.sh`, `refresh_records.sh`, `fetch_records.sh` — 예전 간이(quick) 기록 → 표. 지금 30bb 등 일부 버킷이 이 값이다.
- `t2_handoff/verify_gto_connect.py <기록폴더>`, `verify_gto_deep.py`, `flat_check.py`, `pfcmp.py` — 간이 기록과 표 대조(손으로 돌림). `r2_freeze_defend_baseline.py` 는 이들이 쓰는 최고 숙련 프로필.
- `t2_handoff/ft_progress.sh <스택> <단계>` — 전체 트리 보드 진행 세기.

## 기타

- `baseline_9max*.json` — `regress.py` 의 행동 지문 기준(동결. 새 행동에 맞춰 덮어쓰지 않는다).
- `art/` — 라운지 그림 손질 도구(블렌더·SAM).

새 일회성 조사 스크립트는 작업 브랜치에서 쓰고, test3 에는 결론(문서)과 계속 돌릴 검사만 올린다.
