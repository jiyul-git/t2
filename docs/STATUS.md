# T2 현재 상태 (2026-12-01)

**지금 무엇이 어디까지 왔는지는 이 문서 하나로 본다.** 다른 계정으로 넘길 때는 `docs/HANDOFF_ACCOUNT.md` 부터. 날짜가 박힌 인계 문서(`docs/handoff/`)는 그때의 기록이다.
일하는 방법(규칙·연결 절차·검사 함정·배포 명령)은 `docs/T2_HANDOFF.md` 0·2·4·5·6장이 기준이다.

## 0. 2026-11-30 지연·표시 수정 (fix/lag-and-sync, 원격 push 안 함)

진단: `playtest/T2_test3_코드구조분석_2026-11-30.md`. 실측 전/후(같은 환경, 44명 토너먼트).

| 항목 | 전 | 후 |
|---|---|---|
| 히어로 액션 응답 중앙 | 3.83초 | **1.15초** |
| 다음 핸드 응답 중앙 | 4.2초 | **0.81초** |
| `Store.load_active()` 1회 | 131~147ms | **0.6~4ms** |
| 요청당 상태 읽기 총합 | 26.7초/150초 런 | **0.43초** |
| 입장(2분 늦은 44명) | 18.7초 | 11.3초 |

- 저장소: 읽기를 쓰기 트랜잭션(`BEGIN IMMEDIATE`+`synchronous=FULL` commit)에서 분리하고,
  스레드별 읽기 연결을 재사용한다. 쓰기 내구성 규칙은 그대로.
- 저장 횟수: 스텝 앞 무조건 저장 제거, 봇 예정표를 스텝 마지막 저장에 합침, `_wrap` 상태 1회 로드.
  예약 대회에서 JSON 호환 사본의 fsync 는 생략(SQLite 가 원본).
- 아카이브 표시 번호: 파일 전체 재파싱 → 오프셋 증분 스캔(O(n²) 제거).
- 폴드 뒤 관전: 2.5배속 표시를 되돌렸다 — 서버 예정표(`act_at_ms`) 그대로 1배속(2026-11-30).
- 빈 화면: 마지막 봇 이벤트 뒤 final 대기 / 계산 중을 보이는 띠로 표시(예전 `visibility:hidden`).
- 입장 자산: hanok·초상화 WebP(3.3MB → 약 0.24MB), gzip(JS 178KB→58KB), `?v=` 자산 장기 캐시 + ETag(304).
- 카드: 모서리 인덱스 + 중앙 SVG 핍, 보드 34px→40px, 히어로 46px→54px. 베팅: 커스텀 슬라이더/알약 프리셋.
- GTO: `verify_range_sync` 가 정책(`nearest_bucket`)을 표로 오인하던 FAIL 수정(2211 스팟/64만 비교 통과).
  45~75bb 경계(2.0 오픈 수비·일반 3벳 60bb 표 없음)를 `verify_gto_pf` 가 고정.
- 검사기 자체 수정: `verify_action_timeout` 개인 폴더 격리, `verify_bot_turn` `_bot_time_log` 스텁,
  `verify_fresh_install_startup` 정리 오류 무시.
- 남은 것: 입장 따라잡기(느린 필드), 7.5초 딜, 소리·진동, 첫 진입 GTO 머니게이트 1e-9, 아카이브 파일 성장.

## 0-1. 2026-12-01 입장 대기 = 바로 테이블(관전) / 봇 타이머 링 (fix/lag-and-sync)

- **입장 대기 중 바로 테이블**: `waiting` 응답에 `preview_view` 를 더한다(`ui_server._preview_view`).
  따라잡기가 끝나기 전에도 오프스크린 필드의 대표 테이블(내 테이블이 있으면 그것, 없으면 가장 큰
  테이블)을 액션·시계 없는 `spectating` 모양으로 내려 준다. 내 자리는 좌석 목록에서 빼고
  `spectating`(seat·pid·stack)으로만 알린다. `waiting/message/sync_progress/sync_seconds` 계약은 그대로.
- **화면**: `preview_view` 가 있으면 '토너먼트 대기' 시트 대신 바로 테이블을 그리고 액션바 자리에
  얇은 상태 띠(`.waitband` — 동기화 % 진행 막대 + 로비로)만 둔다(`renderWaitPreview`). 폴링 3초→0.8초,
  그 폴링은 로딩 상자를 띄우지 않는다(`sync(true)`). 미리보기 내용이 같으면 좌석을 다시 그리지 않는다.
  `preview_view` 가 없는 응답(환불·서버 미지원)은 기존 시트 경로 그대로다.
- **봇 타이머 생략(2026-12-01 영상 2)**: ① 예정 시각(`act_at_ms`)이 이미 지난 봇 이벤트도
  `clock_started_ms` 로 링을 한 번 그리고 550ms 유지한 뒤 행동을 재생한다(`playNext`).
  ② `/api/ready` 의 남은 예정표는 재동기화마다 다시 이어 그린다(`S.scheduleReplayed` 일회 가드 제거).
  ③ step-progress 폴링 1000→300ms.
- 검사: `ui/tools/verify_wait_preview.py`(격리 HTTP — waiting preview 계약·내 자리 제외·자산 서빙),
  `ui/tools/verify_wait_preview_js.py`(quickjs 가짜 DOM — 띠 문구·진행률·재그리기 생략·시트 처리).
- `?v=` app.js 114→115, style.css 72→73.

## 0-2. 2026-12-01 타이머·모션·대기 전면 재설계 (fix/lag-and-sync)

설계: `docs/design/TIMER_MOTION_REDESIGN_20261201.md` §4. 사용자 지시 4개를 그대로 구현했다.
이전 절(0-1)의 임시 보정(550ms 피드백, 늦은 링, 추측 링, 재접속 재그리기)은 **모두 삭제**했다.

- **시계는 하나**: `playback_timeline.HandClock` 이 핸드 하나의 재생 커서를 가진다. 계약은
  `다음 이벤트 시작 >= 이전 이벤트 시작 + 그 모션 길이 + GAP(200ms)` 하나다. 그래서
  "이전 봇 모션이 끝난 뒤 다음 봇 타이머가 켜진다"가 화면 눈금이 아니라 산술로 보장된다.
  `timing.py` 의 `max(1.5초, 계산)` 모델은 그대로다(판단 시간은 손대지 않았다).
- **모션 상수는 서버 소유**(`playback_timeline.ACTION_MOTION_MS`): 폴드 550ms(=`--fold-anim`),
  칩 이동 350ms(`.chips transition`), 보드 공개 900ms, 액션 사이 GAP 200ms.
  `verify_motion_constants.py` 가 CSS·app.js·서버를 비교한다.
- **화면은 시킹 플레이어**: `playbackPlan(now, frame)` — 지난 프레임은 즉시, 앞 프레임만 예약.
  화면이 시간을 더하지 않는다(0.55초 피드백·늦은 링 없음).
- **링의 주인은 하나**: 좌석 링 장부(`seatRings`) + 0.1초 ticker 하나. `showBotTurn`(bot_turn 알림)과
  예정표(`noteSchedule`)가 구간만 넣고, 행동이 그려질 때 빠진다. 좌석별 setInterval·추측 링·
  재접속 재그리기는 삭제.
- **이중 타이머**: HERO 시계는 `hero_clock` 한 덩어리(시작·기본끝·마감·기본초·뱅크초)로만 온다.
  숫자는 기본 중엔 기본 잔여 초, 타임뱅크에서는 `TIME BANK` + 뱅크 잔여 초. 호는 시작→마감을
  한 번도 리셋하지 않고 줄어든다(기본이 끝나도 0%로 돌아가지 않는다). 서버가 결정을 만드는
  순간 시계를 정하므로 화면은 `/api/action-clock` 왕복 없이 표시만 한다(엔드포인트는 호환 유지).
- **서버 시각 동기화**: 응답마다 오프셋을 덮어쓰지 않고, 왕복이 가장 짧은 표본만 채택한다
  (`noteClockSample`, `req()` 가 송수신 시각을 넘긴다).
- **입장 대기 = 실제 핸드 1배속 관전**: 워커가 대표 테이블(hybrid 대회에서도 그 한 테이블만 진짜 엔진,
  `format_rules.spectate_table`)의 최근 2핸드를 요약해 `spectate_hands` 에 남기고, waiting 응답의
  `spectate` 로 같은 프레임 형식을 내려 준다. 화면은 `t0` 기준 1배속으로 딜·베팅·보드·쇼다운을
  재생한다(정지 스냅샷 아님). 같은 핸드는 폴링마다 되감지 않는다(t0 유지).
  대기 응답은 `S.view/handNo/stage` 를 덮지 않고, 늦게 도착한 대기 응답은 화면 세대(`S.liveGen`)
  비교로 버린다 — 방금 뜬 결정 화면을 덮어쓰지 않는다.
- 검사: `verify_timeline_contract.py`(실제 엔진 프레임 불변식), `verify_timeline_player_js.py`
  (가짜 시계 — 순서·모션 후 링·따라잡기), `verify_hero_clock_js.py`(기본→타임뱅크 즉시 전환·호 연속),
  `verify_playback_measured.py`(격리 HTTP — ② 모션 끝→다음 타이머, ③ 기본 0→타임뱅크),
  `verify_wait_preview.py` 에 관전 재생(프레임·t0 유지·진행) 확인 추가, `verify_js_syntax.py`(quickjs).
  `predeploy_check.sh` 에 모두 넣었다.
- `?v=` app.js 115→116, style.css 74→75. 모듈 추가: `playback_timeline.py`(setup_run_dir·install 포함).

## 0-3. 2026-12-01 실제 헤드리스 Chromium(390×844) 화면 검증 (fix/lag-and-sync)

설계(0-2)가 화면에서 실제로 그렇게 도는지 Playwright 실제 크로미움으로 직접 플레이해 확인했다.
검사기: `playtest/chromium_screen_verify.py`(플레이·프레임 수집) · `playtest/chromium_analyze.py`(수치 분석).
격리 설치본 + 임시 폴더라 사용자 대회 데이터는 건드리지 않는다.

발견·고친 것 1건:

- **HERO 액션 뒤 새 결정에서 시계가 켜지지 않았다.** 스트림의 final payload 가 `_wrap` 만 써서
  `/api/state` 와 달리 `timing_on`·`action_deadline_ms`·`action_token` 이 빠졌다. 그래서 화면은
  `S.timingOn=false`·`S.actionDeadlineMs=null` 로 응답을 반영해 `armActionClock` 이 아무것도 켜지
  못했고(실측: 결정 후 60초 넘게 링·숫자 없음), 자동 타임아웃도 화면이 아니라 서버 tick 의 30초 유예
  뒤에야 걸렸다. 고침: 스트림 final 에 `_ui_timing(st)` 를 병합(`ui_server.py` 스트림 경로).
  화면 쪽 안전장치로 `/api/ready` 가 "시계가 안 돌고 있으면" 다시 켜도록 `readReady` 를 고쳤다
  (이전에는 noteTiming 이 deadline 을 먼저 채워 값 비교로는 재-arm 이 안 됐다).
- 회귀: `verify_playback_measured.py` 에 "스트림 final 에 HERO 시계 동봉" assert 추가. 수정 전
  FAIL(누락 키 목록까지 출력) → 수정 후 PASS 를 실제로 확인했다. `?v=` app.js 117.

실측 결과(390×844, headless Chromium, 실기기와 같은 서버 경로):

| 항목 | 측정 |
|---|---|
| ② 모션 후 다음 타이머 | 링이 켜지는 순간 실행 중인 모션 0건, 이전 모션 끝 이후 최소 **201~202ms**(GAP 200ms). 위반 0/34, 0/30 |
| ③ 기본 0 → 타임뱅크 | `18초(p 99.9%) → 1초(p 78.2%) → TIME BANK 60초(p 76.9%%) → 59초(p 75.5%)`. 호 리셋 없음, 전환 표본 간격 90ms |
| ④ 카드 겹침 / 콘솔 | 보드 40×56·히어로 54×76·좌석 24~26×36 전부 모서리 인덱스↔중앙 문양 교차 면적 **0**(203~221 표본), `pageerror`/`console.error` **0건** |
| ① 늦은 입장 1배속 | 대기 띠('관전 중 · 좌석 준비 중') 안에서 팟 0→400→800→1,200→1,600, 플랍/턴/리버가 진행. 서버 관전 프레임 시각과 화면 사건 시각 차이: 플랍 +25.10s↔+25.29s, 턴 +32.35s↔+32.59s, 리버 +37.55s↔+37.79s(≈1배속). 착석 뒤에도 팟 300→900→1,500으로 이어짐. 좌석 0장 프레임 0, 띠·시트 깜빡임 1회(첫 로드 1.6초) |

남은 것: 첫 `/api/state` 가 27명 연습 대회에서도 20초 안팎 걸린다(늦은 입장 따라잡기와 같은 필드 로딩 비용).
이 구간에는 대기 띠가 뜨고 그 안에서 관전이 돌지만, 체감 대기는 여전히 길다.

## 1. 배포

| 브랜치 | 상태 |
|---|---|
| `master` | `6abff659` (11-07 사용자 승인으로 test3 를 fast-forward) |
| `test3` | master + 3커밋: 서버 처리 시간 로그, 내 양옆 아래 두 자리·칩 위치, 정리 1단계 |

- master 로 올린 직후 앱(APK) 자동 빌드가 돌았는데 **서명 단계 전에 취소**했다. master 빌드는 서명 키가 달라질 수 있어서다.
  출시 전에 저장소 비밀값으로 영구 서명 키를 넣어야 한다(사용자 작업, `T2_HANDOFF.md` 6장).
- 사용자 폰 서버 갱신 명령: `T2_HANDOFF.md` 6장(브랜치 이름만 master/test3 로 바꿔 쓴다).

## 2. 화면(UI) — 최근 바뀐 것 (11-07~08)

- 늦은 입장: 테이블이 이미 돌고 있으면 첫 판은 카드·블라인드 없이 관전, 다음 판부터 참여(`hero_wait_hand`).
- 내 양옆 아래 두 자리를 바깥쪽으로 5%, 그 자리 칩은 자리 바로 안쪽에.
- 서버 로그 `[처리시간]`: 진행 요청이 0.5초 넘으면 남긴다(폰에서만 생기는 멈춤 조사용).

## 3. 화면(UI) — 남은 문제

| 문제 | 상태 |
|---|---|
| 리버 폴드 뒤 결과까지 약 15초 멈춤(폰만) | 로컬 재현 안 됨(0.2~1.4초). 폰 `server.log` 의 `[처리시간]` 줄 필요 |
| 입장 로딩창 7~13초 | 없애려면 입장 대기 구조 변경(관전 2단계). 미착수 |
| 관전 판 다음 판에 블라인드 없이 BTN 을 받는 경우 | 엔진 기존 버튼 규칙. 손대지 않음 |
| 앱을 나갔다 돌아올 때 따라잡기 | 폰 확인 필요 |

## 4-0. GTO 전체 트리 60bb 연결 (11-30 사용자 지시)

- `gto_pf_data.json` 의 60bb 버킷을 전체 트리 60bb **7단계** 결과로 바꿨다(`tools/gto_ft_connect.py`, 덤프 그대로).
  첫 진입(SB 림프 포함), 단독 오픈 수비 36쌍, 3벳 받은 오프너 36쌍, SB 림프 → BB.
- 60bb 표는 다른 쪽 버킷이 비어 있으면 **45~75bb** 에서 그대로 쓴다(`gto_pf._nearest`). 75~100bb 는 새 60bb 와 예전 100bb 표를 보간한다.
- 주의: 전체 트리는 아직 수렴 판정 전(연구실 봇 판정 continue, 6→7단계 최대 빈도 변화 16.5%p — SB 첫 진입).
  3인 팟 보정 전(SB 선베팅 과대). 다음 단계가 나오면 같은 명령으로 다시 만든다:
  `python3 tools/gto_ft_connect.py <data/ft60/step<k>/solve/dump.jsonl.gz> 60 ft60_step<k>`
- 검사: `tools/verify_gto_pf.py` 66개 통과, 고정 시드 토너 6개 정상 종료(45~75bb 첫 진입 조회 7,951번 전부 표 사용).

## 4. GTO 계산 — 방향 (11-07 사용자 결정)

- **짝별(hu_spot) 정밀 검사는 하지 않는다.** 9인 프리플랍 **전체 트리** 방식(모든 자리가 한 트리에서 같이 결정)으로 간다.
- 전체 트리 풀이 오차 기준: **0.02bb 미만이면 진행**(문서 원래 기준 0.010 은 기록에만 남긴다).
- 진행 현황·세션·브랜치: `docs/GTO_FULLTREE_STATUS.md`.
- 봇에 붙이는 연결은 여전히 사용자 승인 사항. 전체 트리 결과는 아직 연결하지 않았다.

## 5. 사용자 결정 대기

1. 정밀 결과 저장 방식(턴·리버 카드별 전체 저장 여부, 저장 위치). **60bb 가 끝난 뒤 같이 정하기로 함.** 측정: `claude/strategy_percard_20261108`.
2. 연구실 컴퓨터(24시간)를 보드 계산에 쓰기: 운영체제·코어 수·GitHub 로그인 여부를 알려 주면 실행 스크립트를 만든다.
3. 멀티웨이 3명 이상 플랍 갈래(전체 플랍의 37~53%)는 아직 간이 값 — 정밀하게 풀지 여부.
4. 체크다운 규칙(남은 사람끼리 서로 베팅 안 하기) 미구현.

## 6. 코드 정리

- 1단계(끝, `912796c`): 안 쓰는 맨 위 파일 → `legacy/root_20261107/`, 설계 문서 → `docs/design/`, `README.md`.
- 2단계(이 커밋): 이 문서, `docs/GTO_FULLTREE_STATUS.md`, 인계 문서 색인, 안 쓰는 GitHub Actions 설정 → `legacy/workflows/`.
- 3단계(다음): `ui/web/app.js`, `ui/server/ui_server.py` 를 동작 그대로 나누기.
- 봇 판단 코드(`plan.py`, `session.py`)는 GTO 연결이 끝난 뒤.
