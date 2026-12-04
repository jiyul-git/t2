> **2026-12-05 개편 안내** — 이 문서는 첫 착석 캐릭터(뒷모습·5등신 사극) 버전이다.
> 같은 날 지율님 시안에 맞춰 테이블 폭·좌석 타원·캐릭터 크기/비율/방향·홀카드·이름표를
> 다시 잡았다. **현재 규격은 `TABLE_SD_20261205.md` 를 따른다.**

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

## 레이아웃 불변 규칙

좌석·이름패·홀카드·칩·액션바 좌표는 한 픽셀도 바꾸지 않는다(`style.css`).

- 캐릭터는 `.avatar`(54×56) 상자 안에서 `position:absolute`로 위아래로 삐져나온다.
  `left:50%; margin-left:-36px; bottom:-27px; width:72px; height:78px`.
- 그림 아래끝 27px은 이름패(`.meta`, z-index 2) 뒤로 들어가 숨는다 →
  하반신·의자가 테이블(이름패) 앞에 가려진 "앉은" 모습이 된다.
- 그래서 `.avatar.botavatar`는 `.backs`(z 0) 뒤, `.meta`는 위(z 2), `.seatno`는 4.
- 자리별 원근(먼 자리 0.88, 위 0.94, 옆 1, 가까운 자리 1.08)은
  `transform: scale()`이라 상자 크기를 바꾸지 않는다.
- 히어로는 `#heroavatar`(58×55, flex 자리 불변) 안에서 `84×96`으로 얹는다.

검증: 이전 커밋 빌드와 새 빌드를 같은 seed 로 띄워 `.pod .avatar / .backs /
.seatno / .meta / #board / #potline / #pot / #hero / #heroinfo / #herocards /
#actionbar / #topbar / #tablewrap / #felt / #chips` 좌표를 비교해 393×852,
360×640 모두 0px 차이를 확인했다.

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
