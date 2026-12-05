> **2026-12-05 v9 안내 — 테이블은 이제 이 스프라이트를 쓰지 않는다.**
> 지율님 최종 결정으로 테이블 장면은 **시안 B 원본 그림 한 장**을 그대로 쓰고, 그림 속
> 캐릭터 위에 이름표·홀카드·칩만 얹는다. 좌석별 스프라이트·`table_mask.png` 가림막·
> `--pscale2/3` 원근 보정은 테이블에서 모두 빠졌다(현재 규격: `TABLE_SCENE_20261205.md`).
> 이 문서는 그 전에 만든 9종 스프라이트의 기록으로만 남긴다(파일은 `ui/web/assets/pixel/seat/` 에 그대로 있다).

# 테이블 좌석 착석 캐릭터 9종 (2026-12-05)

테이블 좌석의 얼굴 초상화(`assets/portraits/01~09.png`, `.portrait`)를 없애고,
**테이블 둘레의 그 자리에 실제로 앉아 있는 16비트 캐릭터**를 세운다.

## 무엇이 바뀌었나

| 자리 | 캐릭터 | 그림 | 각도 |
|---|---|---|---|
| 히어로(맨 아래, seat 0) | 선비(학사모·옥색 도포) | `seat_hero.png` | 뒷모습(의자 등·하반신 포함) |
| 아래 오른쪽 | 곰(초록 조끼) | `seat_bear.png` | 반쯤 등진 3/4 |
| 오른쪽 | 까치(쪽빛 두루마기 위 노란 저고리) | `seat_magpie.png` | 옆모습(테이블 쪽) |
| 위 오른쪽 | 무사(붉은 머리띠) | `seat_warrior.png` | 반정면 |
| 맨 위 오른쪽 | 호랑이(갈색 두루마기) | `seat_tiger.png` | 정면 |
| 맨 위 왼쪽 | 학(한지빛 한복·붉은 관) | `seat_crane.png` | 정면 |
| 위 왼쪽 | 상인(갓·주머니) | `seat_merchant.png` | 반정면 |
| 왼쪽 | 여우(보랏빛 도포·부채) | `seat_fox.png` | 옆모습 |
| 아래 왼쪽 | 수달(노란 상인 저고리) | `seat_otter.png` | 반쯤 등진 3/4 |

- 캐릭터는 **pid 가 아니라 그 자리의 각도**로 정해진다(`visuals.js` `seatCharKey`).
  9인 테이블이면 히어로 기준 시계방향 한 칸이 곧 위 표의 한 줄이다.
- 히어로가 자리를 옮겨도(hero_seat 회전) 각 자리의 각도는 그대로이므로
  표의 매핑이 유지된다.
- 로비의 프로필 캐릭터 고르기(`assets/portraits`, `t2profile_avatar`)는 남아
  있지만 테이블에는 쓰이지 않는다(테이블 히어로는 항상 선비 뒷모습).

## 레이아웃 규칙 (2026-12-05 6차 기준)

좌석 좌표는 장면 그림의 의자에서 잰다(`app.js SEAT_ANCHORS`, 표는
`TABLE_SCENE_20261205.md`). 좌석 하나는 **허리 점 하나**로만 위치를 잡는다.

- `.pod` 는 `left/top` = 허리 %, `margin-top: -var(--sh)` → **상자의 아래 끝이 허리**다.
- 캐릭터 그림 아래(허리 아래)는 `table_mask.png` 마스크가 지운다 —
  테이블 레일이 허리를 가로지르는 것처럼 보인다. 마스크 좌표는
  `placeSeatMasks()` 가 `--mkx/--mky/--mkw/--mkh` 로 심는다.
  여기에 캐릭터별 `--mcut`(가슴 아래, 88~91%) 세로 그라디언트를
  `mask-composite: intersect` 로 교집합해 **얼굴·머리·귀·주둥이는 절대 안 자른다**.
- 스프라이트 아래 11px 은 `linear-gradient` 마스크로 부드럽게 지운다(허리 칼자국 제거).
- 이름패(`.meta`, z 2)는 `top: calc(var(--sh) + var(--pdy))` — 허리 바로 아래.
  화면 밖으로 나가면 `--pnx` 로 패만 안쪽으로 민다(좌석 좌표는 그대로).
- 홀카드(`.backs`)는 `--cdx/--cdy`(이름패 옆/아래, 테이블 안쪽)에 놓는다.
- `.seatno`(액션 시계)는 이름패 위, `.dealer`(D)는 홀카드 옆 펠트 위(`--ddx/--ddy`).
  빈자리는 이름패 왼쪽.
- 자리별 원근은 `--pscale2`(먼 자리 0.93, 위 0.97, 옆 1, 가까운 자리 1.04)로
  **안쪽 그림에만** 건다 — 마스크 좌표가 어긋나지 않게.
- 옆·아래 자리는 `--pscale3`(`app.js seatScaleFor`, 최대 0.82)로 한 번 더 줄인다.
  스프라이트를 아래 끝 기준으로 줄여 이름패·홀카드 정렬은 그대로 둔다.
- 히어로는 `#heroavatar` 안에서 `104×148` 로 얹고, 그 뒤에 등받이 없는 방석 +
  나무 앞테(`#hero::before/::after`)가 깔린다. 6시에는 의자가 없다.

## 다시 만들기 (pixel_ui_gen.py)

```sh
python3 ui/tools/pixel_ui_gen.py --list
python3 ui/tools/pixel_ui_gen.py --category seat_char --target seat_tiger   # 1종
python3 ui/tools/pixel_ui_gen.py --category seat_char --force               # 9종 전부
python3 ui/tools/pixel_ui_gen.py --verify
```

- 사양: `ui/tools/pixel_style.json` 의 `categories.seat_char` +
  `assets` 의 `seat_*` 9개.
- `native_box`(native 픽셀 격자) 안에 **비율 유지하며 아래 맞춤**(`fit.anchor=bottom`),
  `native_width`·팔레트·`BOX→quantize→NEAREST`는 기존 카테고리와 같다.
  그래서 생성 결과의 구도가 조금 달라도 항상 같은 격자·같은 키 기준으로 선다.
- 결과 해시·프롬프트·파라미터는 `pixel_manifest.json` 에 남는다.
