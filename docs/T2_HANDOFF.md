# T2 이어받기 매뉴얼 (봇 판단 검증 · GTO 연결 · 화면)

> 지금 상태는 `docs/STATUS.md`, 사용자 결정은 `docs/DECISIONS.md`, GTO 전체 트리 계산은 `docs/GTO_FULLTREE_STATUS.md`.
> 이 문서는 일하는 방법(0장 규칙, 2·4장 연결 구조·절차, 5장 검사 함정, 6장 배포)의 기준이다. 2026-12-01 에 지난 현황 기록(옛 1·3·8장)을 줄였다 — 원문은 git 기록.

---

## 0. 먼저 지킬 것 (사용자 규칙)

- 답은 **한국어**, 짧게, 전문용어 없이. 그림은 **PNG**로만 보낸다(SVG 파일 금지).
- 풀이·계산은 정답에 맞춰 거꾸로 맞추지 않는다. 결과가 다르면 다르다고 말한다.
- **master(배포)는 사용자 승인 후에만.** test3 가 시험 배포 브랜치다. force push 금지.
- 커밋 메시지에 모델 이름을 넣지 않는다. 끝줄은 `Co-Authored-By: ...` / `Claude-Session: ...`(세션 안내를 따른다).
- master 에 올리기 전에는 **화면(UI)·게이트웨이 검사도 같이** 돌린다(사용자 지적: "UI 도 확인했어야지").
- 사용자에게 Termux 명령을 줄 때는 **한 덩어리로 붙여넣을 수 있게** 준다(6장).
- 사용자 계정의 칩·개인정보는 출시 전 초기화돼도 된다. **버전 관리만** 신경 쓴다.
- GTO 계산 데이터를 봇에 붙이는 것은 사용자 승인 사항이다. 승인·규칙은 `docs/DECISIONS.md`.

## 1. 지도

- 브랜치(`master`·`test3`·`claude/*`)와 폴더는 `README.md`. 계산 세션·조정 브랜치·연구실 봇은 `docs/GTO_FULLTREE_STATUS.md`, `docs/HANDOFF_ACCOUNT.md`, Actions 보드 계산 감시는 `docs/GHA_BOARD_WATCH.md`.
- 계산 세션은 계산만 하고, 봇에 붙이는 일(연결)은 T2 세션이 한다. 다른 계정 세션과는 `send_message` 가 안 닿으므로 브랜치 문서로 주고받는다.
- 예전 간이(quick) 기록 사본은 `data/gto_records/*.json.gz`(출처표 `MANIFEST.tsv`). 계산 브랜치가 지워져도 표를 다시 만들 수 있다.

## 2. GTO 기준 연결 구조

### 2.1 파일
| 파일 | 하는 일 |
|---|---|
| `gto_pf.py` | 기준 데이터 조회. 버킷 사이 직선 보간, ±0.25bb 경계, 6~9인 → 9인 자리 변환(dead button 이름표 포함), 노안테는 안테 표로 근사, 범위 밖은 None |
| `gto_pf_data.json` | 기준 데이터(실행 폴더에 평평하게 복사된다). `tools/gto_pf_build.py` 가 만든다 |
| `tools/gto_pf_build.py` | 계산 기록 → `gto_pf_data.json` |
| `data/gto_records/` | 연결에 쓰는 기록 사본(압축) + `MANIFEST.tsv`(파일별 sha256, 브랜치별 커밋). `refresh_records.sh` 가 만든다 |
| `tools/t2_handoff/verify_gto_connect.py` | 연결 검사(값 일치·실제 엔진 경로·경로 선택·실패 내성). 4장 |
| `preflop.py` | 연결 지점(아래 2.3). `T2_GTO_PF=0` 이면 전부 끔. 모듈·데이터가 없으면 None(기존 판단) |
| `plan.py` `preflop_plan` | 연결 결과를 실제 행동으로 바꿈 |
| `session.py` | `pf_other_live_actors`, `pf_actor_acted`, `pf_aggressor_total_bb` 계산(공개 행동 기록 `action_meta`) |
| 실행 폴더 목록 | `ui/tools/setup_run_dir.sh`, `ui/tools/setup_run_dir.py`, `install_game.py` STATIC_DATA, `verify_fresh_install_startup.py` — **새 모듈·데이터는 네 곳 모두에 넣는다**(빠뜨려서 게이트웨이 서버가 죽은 적 있음, 27d0424b) |

### 2.2 데이터 표 (`gto_pf_data.json`)
| 표 | 내용 | 기록 |
|---|---|---|
| `first_in` | 첫 진입 jam/open/limp 빈도 (SB 는 림프가 있는 30bb 이상에서 뺌) | pf10~25, s30, s40, s60, s100 |
| `vs_jam` | 단독 올인에 콜 | pf10~25 |
| `vs_3bjam` | 오픈 후 3벳 올인에 콜 | pf15~s60 |
| `vs_open` | 단독 오픈에 대한 공격(3벳·3벳 올인)만 | pf15~s100 |
| `vs_3bet` | 3벳 받은 오프너의 4벳 올인 | s30~s60 |
| `vs_open_full` | **플랫콜 루프로 보정된 자리**: 단독 오픈을 받은 BB 의 폴드·콜·3벳·올인 전체 + 오픈 크기(`open_bb`) | p30/p40_flat_*_vs_bb |
| `vs_open_full_o25` | 같은 수비를 **오픈 2.5bb** 로 푼 기록(10-25). 실제 오픈 2.0~2.5 는 두 표 직선 보간, 2.5~3.125 는 이 표, 이 표가 없는 스택은 2.0 표만 | p30/p40_flat_*_vs_bb_o25 (`claude/flat_open25_20261025`; 지금 p40 BTN·CO, 30bb 계산 중) |
| `vs_3bet_full` | **3벳 받은 오프너**의 폴드·콜·작은 4벳(`r4`)·올인 전체 + 3벳 크기(`threebet_bb`), 4벳 크기. 기록에 없는 클래스(그 오프너가 오픈하지 않는 패)는 null → 기존 판단 | p30/p40v1_*_vs_* (10-24) |
| `vs_limp_full` | **SB 림프를 받은 BB** 의 체크·레이즈(3.5bb) + 불안정 몫(`unstable_share`) | p30/p40_flat_sb_limp_vs_bb (CFR+ 재시도 기록, 10-24) |

- 공격자 콤보 < 10 인 노드는 뺀다(거의 안 쓰는 올인).
- 버킷: 4, 6, 8(2026-10-31, 올인/폴드), 10, 15, 20, 25, 30, 40, 60, 100bb. 3.75bb 미만은 범위 밖(기존 판단). 3벳 받은 4벳 올인(`vs_3bet`)은 100bb 트리에 작은 4벳이 있어 비운다 → 60bb 초과는 기존 판단. 유효 스택 = 핸드 시작 기준, 상대와의 작은 쪽.

### 2.3 연결 지점 (preflop.py)
| 함수 | 상황 | 막는 조건 |
|---|---|---|
| `gto_pf_first_in_choice` | 첫 진입. 10-31부터 머니점프 진입 폭 배수(range_factor)를 기준 빈도에 합성(`preflop.compose_first_in`, `docs/GTO_MONEY_GATE_STUDY_20261031.md`) | 범위 밖, 배수가 퇴화(숫자 아님·0.2~5 밖), 머니점프 값 없이 BF > 1.05 |
| `gto_pf_call_choice` | 단독 올인 콜, 내가 오픈 후 3벳 올인 콜 | 콜러가 낀 팟, 행동 여부 모름 |
| `gto_pf_aggr_choice` | 오픈 받음(3벳/3벳 올인), 3벳 받음(4벳 올인). 보정된 자리는 콜·폴드까지. **3벳 받은 오프너 중 기록이 있는 짝은 폴드·콜·작은 4벳·올인**(`'4bet'` = 3벳 크기 × reraise_mult(2): IP 2.15 / OOP 2.35, 계산기 메뉴와 같음) | 위와 같음 + 3벳 크기가 기록의 0.9~1.25배 밖 |
| `gto_pf_limp_choice` (10-24) | SB 가 림프하고 나머지 전원 폴드, BB 차례: 체크 / 레이즈 3.5bb | BB 아님, 림퍼가 SB 한 명이 아님, 다른 사람이 돈을 넣음, 체크 불가, ICM 압력, 유효 스택(둘 중 작은 쪽) 범위 밖 |

- 기준 범위 안에서 봇이 오픈할 때는 **계산기와 같은 크기(2.0bb, SB 3.0bb)** 로 친다(사용자 결정 10-20).
- 보정된 자리(`vs_open_full`)는 실제 오픈 크기가 기록 크기의 0.9~1.25배일 때만 쓴다.
- 플랫콜 기록의 3벳은 크기 두 개(7·8bb)를 합쳐 빈도만 연결한다. 크기는 봇 습관(BB 3.5배 = 7bb, 10-31 에 3.7배에서 기록 우세 크기로 바꿈 — 아래 '블라인드 3벳 크기'). 40bb UTG+1 오픈 vs BB 의
  KK·AA 처럼 계산기가 8bb 를 고르는 패도 봇은 대부분 7bb 로 친다(연결 검사 size_split 에 기록).
- 버킷 사이는 양쪽 기록이 모두 있어야 쓴다. 한쪽만 있는 자리는 그 버킷 ±0.25bb 에서만 쓰인다(10-24 UTG+2 40bb 연결로 30~40bb BB 수비는 전 자리 양쪽 있음). **→ 30bb 이상은 11-30 에 대체: 가장 가까운 기록 버킷 근사(`docs/DECISIONS.md`).**

### 블라인드 3벳 크기 (2026-10-31)

`preflop.reraise_mult(1, pos)`: IP(LJ·HJ·CO·BTN) 3.0 그대로, **SB 4.0, BB 3.5**(예전 둘 다 3.7). 계산기 메뉴는 블라인드에 3.5x/4.0x 두 크기.
- SB 4.0: 부모 트리 s30~s100 에서 단독 오픈 대면 SB 3벳의 63~89% 가 4.0x, 3벳 받은 오프너 서브게임(`vs_3bet_full`, `*_vs_sb_3b40`)도 4.0x 가정.
- BB 3.5: 보정된 BB 수비 기록(`vs_open_full*` 28개) 합산 3벳의 71% 가 3.5x(2.0 오픈 64%, 2.5 오픈 75%, SB 오픈 대면 100%).
  보정 안 된 부모 트리는 BB 도 4.0x 우세(62~86%)지만 BB 수비 연결은 보정 기록을 쓴다.
- UTG+1·UTG+2 콜드 3벳(OOP 판정)은 3.7 그대로(기록 메뉴는 3.0). 4벳·5벳 배수, 멀티웨이 콜러 +1.0×n 은 그대로.

### 급함(urgency)은 GTO 표 자리에서 뺌 (2026-11-01)

`money_pressure.unopened_modifiers` 가 `range_factor`(기존 경로용)와 함께 `range_factor_gto = (1+pressure)/(1+브레이크, 급함 항 없음)` 를 돌려주고, GTO 첫 진입 합성(`preflop._gto_pf_money_rf` → `compose_first_in`)과 spot 의 `rf`(상대 레인지 모델)는 이 값을 쓴다(없으면 `range_factor`). GTO 표 없는 기존 경로는 `range_factor` 그대로.
이유: GTO 표는 이미 지금 블라인드·안테 부담을 반영한 칩EV 답인데 급함(강제 비용 비중·짧은 스택)이 짧은 스택에서 커져 첫 진입을 거의 2배로 넓혀 같은 효과가 두 번 들어갔다(pf4/pf6 BTN·SB 첫 진입이 기록보다 넓음). 버블 압박(pressure)과 포지션 인식 BF 브레이크는 그대로.

## 3. 지금 연결된 표 (2026-12-01)

`gto_pf_data.json` 표별 스택 버킷. `*` = 전체 트리 값(40bb 6단계, 60bb 7단계), 나머지는 예전 간이 기록.

| 표 | 버킷 |
|---|---|
| first_in (첫 진입) | 4 6 8 10 15 20 25 30 40* 60* 100 |
| vs_jam (단독 올인 콜) | 4 6 8 10 15 20 25 |
| vs_3bjam (3벳 올인 콜) | 15 20 25 30 40 60 |
| vs_open (오픈 받은 공격 빈도) | 15 20 25 30 40 60 100 |
| vs_3bet (3벳 받은 4벳 올인) | 30 40 60 |
| vs_open_full (2.0 오픈 수비 전체) | 30 40* |
| vs_open_full_o25 (2.5 오픈 수비 전체) | 30 40 60* 100 |
| vs_3bet_full (3벳 받은 오프너 전체) | 30 40* 60* 100 |
| vs_limp_full (SB 림프 받은 BB) | 30 40* 60* |

조회 규칙(보간·근사·크기 창)은 `docs/DECISIONS.md` 의 "GTO 표를 봇에 붙이는 규칙", 효과 측정은 `docs/STATUS.md` 4-0.
30bb 는 전체 트리 3단계(균형 패널 값)가 나오면 바꾼다.

## 4. 새 기록이 오면 연결하는 절차

```
cd <test3 체크아웃>
sh tools/t2_handoff/refresh_records.sh               # (새 기록이 왔을 때만) 계산 브랜치 → data/gto_records/ 사본 갱신.
                                                     #   새 브랜치·파일은 스크립트 목록에 한 줄 추가. 지운 브랜치는 archive 에서 읽는다
sh tools/t2_handoff/fetch_records.sh /tmp/rec        # 사본을 한 폴더에 풀기
sh tools/t2_handoff/rebuild_gto_pf.sh /tmp/rec       # gto_pf_data.json 다시 만들기 + verify_gto_pf
python3 tools/t2_handoff/flat_check.py /tmp/rec      # 보정 자리: 연결 값 = 기록 값(클래스별 ≤ 0.002)
python3 tools/t2_handoff/verify_gto_connect.py /tmp/rec 40 /tmp/connect.json   # 연결 검사(약 30분, 아래)
# 기존 표 값이 바뀌지 않았는지: 이전 gto_pf_data.json 과 표·키별 비교(바뀐 키가 없어야 함)
python3 tools/verify_range_sync.py                  # 상대 레인지 동기화(필수, 약 30초): 레인지 클래스 질량 = 훅 빈도(≤ 0.005)
bash tools/t2_handoff/regress.sh                     # 레인지 동기화 + 회귀 20개 = 기준(모두 0)
bash tools/t2_handoff/ui_checks.sh                   # 화면·게이트웨이(모두 0, opencv 필요)
```

- 연결 검사(`verify_gto_connect.py`): A 조회 값 = 기록 값(≤ 0.002, 기록에 없는 클래스는 None) /
  B 실제 엔진 경로로 기록 상황을 재현해 클래스마다 40회: GTO 경로를 탔는가(100%여야), 행동 종류별 빈도(도착 콤보 가중)가
  기록과 3%p 안인가, 클래스마다 표본 오차 안인가, 엔진 오류 0 / C 경로 선택(버킷 사이·범위 밖·크기 밖·멀티웨이·ICM·다른 림퍼) /
  D 새 표·모듈이 없어도 예외 없이 기존 판단. 결과 JSON 에 클래스별 숫자와 크기 배분(size_split)이 남는다.
- 새 종류의 노드는 빌더(`gto_pf_build.py`: id 로 종류를 가른다 — `_limp_`, `v1_`, 나머지 플랫콜)·조회(`gto_pf.py`)·연결 지점(`preflop.py`)·
  `plan.py` 행동 변환·`verify_gto_connect.py` 를 함께 만든다. 빌더는 `_dcfr_stop` 기록(옛 정지 기록)을 건너뛴다.
- **상대 레인지 모델 동기화는 연결의 일부다(필수, 2026-10-30).** 봇이 기준 빈도로 행동하는 자리에서 상대가 옛 경로
  (`gto.rfi` × 성향, `defend_thresholds`)로 레인지를 읽으면 포스트플랍 EV 가 틀린 레인지 위에서 계산된다. 구조:
  훅은 `preflop.gto_pf_spot_freqs(spot, hand)` 로만 빈도를 읽고, 행동을 정했으면 spot(자리·스택·크기 = 공개 정보)을
  남긴다 → `plan.preflop_plan` 이 `seed_info['pf_gto_spot']`, `session._merge_pf_seed` 가 `pf_line[].gto_spot` 에 옮긴다 →
  `session._preflop_story_range`(조건부 v1 경로보다 먼저)가 `ranges.gto_pf_story_range` 로 같은 함수를 169 클래스에 불러
  가중 레인지(콤보 질량 = 그 행동의 클래스 빈도, 앞 행동도 기준이면 곱함)를 만든다. partial(공격만 기준) 콜 = 'pass' 빈도 ×
  관찰자 모델의 기존 계속 확률, 기록 없는 클래스 = 기존 경로 질량. 기준 밖은 옛 경로 그대로. 관찰자 실력·인지 층
  (`reconstruct_range_with_accuracy`, `blend_action_range_by_grasp`)은 이 기준값 위에 그대로 얹힌다.
  새 표·새 조회 함수·새 훅을 연결할 때 함께 바꿀 곳: `preflop.GTO_PF_SPOT_TABLES`·`gto_pf_spot_freqs`(훅은 이것만 부른다),
  `ranges.GTO_ACT_KEY`(관찰 행동 → 빈도 키), `tools/verify_range_sync.py`(격자·행동 목록). 빠뜨리면
  `verify_range_sync.py` 가 실패한다(표가 목록에 없음 / 조회 함수가 spot 함수를 안 거침 / 클래스 질량 ≠ 훅 빈도).
  `regress.sh` 는 이 검사가 실패하면 회귀 20개 전에 멈춘다(RANGE_SYNC_FAIL).
- 실제 봇 행동 비교(옛 기록 형식 spot_record_v2 전용): `tools/t2_handoff/pfcmp.py`. quick 기록은 verify_gto_connect 를 쓴다.
- 커밋 메시지에 계산기 값과 봇 값(폴드/콜/3벳/올인 %)을 적어 둔다(지금까지 그렇게 해 왔다).

## 5. 검사에서 알아야 할 함정

- **`pkill -f <패턴>` 을 같은 셸 명령 안에 쓰면 자기 셸도 죽는다**(명령줄에 패턴이 들어 있어서). 테스트 서버는
  `/proc/*/cmdline` 을 보고 `python3 ui_server.py --port 879*` 로 시작하는 것만 kill 한다.
- 검사는 `T2_DATA_DIR` 를 빈 임시 폴더로 준다. 안 주면 `~/.local/share/T2/personal` 의 참가 기록 때문에
  `/api/new` 가 "로비에서 예약 토너먼트에 바이인해 주세요"로 막혀 검사가 실패한다.
- 화면 검사(`ui/tools/verify_*.js`)는 `app.js` 에서 함수를 잘라 실행한다. 함수가 새 함수를 부르면 검사 쪽에 막이(stub)를 추가해야 한다.
- 화면 확인은 Playwright(크롬 내장)로 실제로 눌러 본다: `require('/opt/node-tools/node_modules/playwright')`,
  `executablePath: '/opt/pw-browsers/chromium-1194/chrome-linux/chrome'`. 터치는 CDP `Input.dispatchTouchEvent`.
  S23 화면은 360×760. 낮/밤 로비는 `timezoneId`(예 'America/Los_Angeles' 낮, 'Asia/Seoul' 밤)로 바꾼다.
- 웹 파일을 바꾸면 `index.html`/`lobby.html` 의 `?v=` 캐시 번호를 꼭 올린다(한 번 빠뜨렸다).
- 라운지 자산 검사(`verify_lounge_assets.py`, `lounge_check_assets.py`)는 `opencv-python-headless` 가 없으면 환경 오류로 실패한다.
- 이 클라우드 세션 권한으로는 원격 **태그 생성과 브랜치 삭제가 거부(403)** 된다. 브랜치 정리는 보관 브랜치를 만든 뒤 사용자가 GitHub 에서 지운다.

## 6. 배포·사용자 환경

- 사용자는 안드로이드 앱(WebView) → Termux 게이트웨이(`127.0.0.1:8080`) 로 플레이한다.
- 사용자에게 주는 서버 갱신 명령(그대로 붙여넣기):
```
pkill -f run_forever.sh; pkill -f gateway.py; pkill -f ui_server.py; sleep 1
cd ~/t2 && git fetch origin && git checkout test3 && git pull origin test3 && git log -1 --oneline
termux-wake-lock
sh gateway/run_forever.sh
```
- `gateway/run_forever.sh`: 게이트웨이가 죽으면(안드로이드 signal 9) 다시 켠다. 게이트웨이는 시작할 때 같은 폴더에 남은 게임 서버를 정리한다(`run/<uid>/server.pid`).
- **앱(APK)**: `android/**` 를 바꿔 push 하면 `android-apk.yml` 이 빌드해 릴리스 `android-latest` 를 덮어쓴다.
  테스트 서명 키는 `~/.t2-signing/test.jks` 를 캐시(키 `t2-test-signing-key-v2`, **브랜치별 캐시**)한다.
  test3 에서 빌드하는 동안은 같은 키. master 에서 빌드하면 키가 달라질 수 있다 → 출시 전 저장소 비밀값
  `T2_KEYSTORE_B64`/`T2_KEYSTORE_PASSWORD` 로 영구 키를 넣어야 한다(사용자 작업).
- 앱 안의 JS 다리 `T2App`: `signIn()`, `tap()`(버튼 진동). 앱은 왼쪽 가장자리(가운데 높이 200dp)의 뒤로가기 끌기를 막는다(순위 창용).

## 7. 화면(UI) 상태

**1인칭 가로 화면 개편 (2026-10-26, 설계·시제품 단계 — 게임 코드는 아직 안 바꿈)**
- 사양: `docs/presentation-spec.md`(화면 방향 규칙, 그림체 규칙, 좌석별 카메라, 말풍선·채팅창 규칙, 손 동작, 구현 순서, 열린 질문)
- 시안 PNG: `docs/presentation/`(가로 로비 `lobby_landscape.png`, 인게임 `ingame_landscape.png`, 구도 `layout_fov55.png`)
- 손 동작 시제품: `ui/web/proto/motions.html`(Three.js 0.160.0 동봉, `ui/web/vendor/`). 로그인 후 `/proto/motions.html`
- 사용자는 이 시제품 수준으로 충분하다고 했고, 이후 작업은 사용자의 프로젝트에서 이어간다.


**test3 에 들어간 것(10-19~21)**: 버튼 눌림(입체 음영+금테)·진동, 길게 누르기 메뉴 막기, 봇·새 가입자 이름 `T-########`(가입 때 닉네임 없음),
칩/BB 전환(금액 터치), 칩 더미(테마 3색, 펠트 위), 좌석 크기 = √(화면 면적/390×844), 타임뱅크 글자를 이름표 자리에,
안내 창(옻칠 갈색+금테, 아래에서 올라옴), 대회 정보 창 정리(상금은 칩), 브레이크 = 위에서 내려오는 알림 + 테이블 비우기,
결과·예약 문구 숨김, 순위 창 = 왼쪽 가장자리 끌기로 열기·왼쪽으로 밀어 닫기.

**보류(사용자 "UI 보류", 10-21)** — 코드는 `docs/handoff/lobby_ui_wip_20261020.patch`(정리로 빠짐 — `docs/ARCHIVE_INDEX.md` 의 커밋에서 꺼내 test3 위에 `git apply`):
- 대회 카드에 `참가 신청 ↔ 참가 취소` 단추(카드를 누르면 대회 정보), 상황별 문구(대기실로/테이블로/결과 보기)
- 낮에는 모래·상아색 바탕(밤은 청록), 하늘빛 테두리·민트 상태 표시 → 금색, 선 아이콘
- 사용자 반응: 로비 시안 2안(밤 **남색**+금 / 낮 상아+금)이 좋다고 함. 3안(캐릭터 얼굴·단청 띠)은 별로.
  → 패치를 다시 쓸 때는 밤 색을 청록이 아니라 남색으로.
- 미결정: 게임 상단 단추 시안 A(금테 원형 아이콘)/B(알약 묶음)/C(아이콘+글자), 순위 창·대회 정보 창 새 시안 적용 여부.

**라운지 캐릭터 상호작용(다마고치형) — 설계만, 구현 안 함.** 사용자 결정 대기 5가지:
① 폴짝·흔들기(그림 전체 이동) 허용? ② 터치 중 여러 마리 동시 움직임? ③ 친밀도 저장 위치(기기/계정)?
④ 캐릭터 성격·말투(호랑이 허세·토끼 수줍음·거북이 느긋), 펭귄 포함? ⑤ 효과음?
기존 설계 `docs/LOUNGE_SCENE_DESIGN.md`(프레임 그림만, 포즈 그래프, 움직임 잠금)와 부딪히는 점 정리는 대화 기록 기준 —
결정이 나면 그 문서에 새 장으로 쓴다.

## 8. 남은 일

`docs/STATUS.md` 의 "사용자 결정 대기"와 GTO 진행(`docs/GTO_FULLTREE_STATUS.md`)이 기준이다.
