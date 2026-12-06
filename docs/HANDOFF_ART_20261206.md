# 인수인계: 캐릭터 그림 (PixelLab) — 12-06

새 세션은 이 문서부터 읽는다. 저장소 `jiyul-git/t2`, 브랜치 `ccr-a2aedd33-2ramti` (같은 내용이 `test3` 에도 있음).
master 는 5e6c4ac 그대로이고, 사용자 승인 없이는 옮기지 않는다.

## 먼저 읽을 파일

1. `docs/DECISIONS.md` 의 **"## 그림·캐릭터"** 표: 사용자가 정한 것 전부.
2. `docs/PIXELLAB.md`: PixelLab 메뉴, 비용, zip 구조, 품질 메모, 색 바꾸기 결과. 모두 사용자 화면과 zip 으로 확인한 내용.
3. `docs/TABLE_MOTIONS.md`: 테이블 동작 설계(칩 던지기·흩뿌리기·올인·체크·팟 끌어오기, 대기 자세 3종), 방향 규칙, 프롬프트 틀.
4. 참고만 할 이전 문서: `docs/TABLE_ART_PROMPTS.md`, `docs/LOUNGE_ART_PROMPTS.md`, `docs/LOUNGE_SCENE_DESIGN.md`. 한국풍 시절 문서라 **화풍은 따르지 않는다**.

## 무슨 일을 하고 있나

- 포커 게임(T2)의 캐릭터 그림을 바꾸는 중이다. 기존 한국풍 그림은 없앤다.
  - 대상: `ui/web/assets/hanok.png`, `ui/web/assets/portraits/01~09.png`, 라운지 동물.
  - 실제로 지우거나 바꾸는 것은 새 그림이 다 나온 뒤에 한다.
- 새 화풍은 **판타지 선술집 픽셀아트**이다. 사용자가 Gemini 로 만든 목업("Tavern Tournament / The Golden Tankard" 테이블)이 목표 품질이다.
- 그림은 **사용자가 PixelLab 웹사이트(Tier1, 월 2000 generations)에서 직접 뽑는다**.
  - Claude 는 문장(프롬프트)을 써 주고, 받은 zip 을 PIL/numpy 로 가공한다(색 바꾸기, 자르기, 합치기, 테이블 미리보기).
  - Claude 는 PixelLab 에 직접 접속하지 못한다. 네트워크가 막혀 있고, 사용자가 API 토큰 입력을 거절했다.
  - Gemini 이미지 생성도 안 된다. 무료 키라 이미지 할당량이 0이다.
- 사용자가 컴퓨터를 연결해 줄 수도 있다. 연결되면 PixelLab 화면 조작은 Claude in Chrome(브라우저 도구)으로 한다.
  - 생성 버튼처럼 generations 를 쓰는 동작은 누르기 전에 사용자에게 묻는다.

## 지금까지 정해진 것 (요약, 자세한 건 DECISIONS.md)

- 캐릭터는 **귀엽게** 간다. 근육질이나 늙은 느낌은 피한다.
  - 인간형은 **20살 성인 미소년·미소녀**이고, 프롬프트에 "20 years old adult" 를 넣는다.
  - 얼굴은 눈·코 등을 옵션 목록에서 골라 붙인다.
- **Paperdoll 방식**: 맨몸 기본 캐릭터를 먼저 만들고, 머리·옷은 아이템 레이어로 따로 입힌다.
  - 주인공도 나중에 후드티 같은 옷을 입히므로 Paperdoll 을 쓴다.
  - 기본 몸은 최대한 살색으로 뽑는다. 사용자가 패치 수준을 요구했고, PixelLab 이 알아서 크롭톱+속바지로 바꿔 그렸다.
- 작은 전신(4.5등신, 머리 약 22px)은 아이템 질이 싸 보였다(사용자 표현 "밤티"). **효과·라운지용**으로 돌린다.
- **테이블 캐릭터는 상반신과 하반신을 따로 만들어 Claude 가 허리선에서 붙인다(C안).**
  - 상반신은 머리 약 32px 로 예쁘게 나온다.
  - 하반신은 "상태 추가(Create State)" 로 만든다.
  - 동작 애니메이션은 상반신에만 만든다.
- 테이블 배치:
  - 타원형 테이블에 8자리가 가운데를 본다. 아래 가운데는 주인공 자리라 비운다.
  - E, SE, NE, N(필요하면 S)만 생성하고 W, SW, NW 는 좌우 반전으로 만든다.
  - 칩과 카드는 게임이 그리고, 애니메이션은 "손을 놓는 프레임" 번호만 기록한다.
- 이모티콘은 더 예뻐야 한다(사용자가 걱정함).
  - 얼굴만 128 캔버스(머리 약 80px)로 그리는 안이 있다.
  - 캐릭터 페이지의 "Portrait & Vocal Animation" 메뉴도 확인 예정이다.

## 바로 다음 단계

**기사(Valen) 상반신 + 하반신 붙이기 시험**

- 기사 상반신: 128 캔버스, 허리 위, 두 손을 앞으로 둔 모습. 원래 카드를 들고 있었는데 카드를 뺀 버전이 있다.
- 지난번에 128 캔버스 그대로 하반신 상태를 추가했더니 캐릭터가 줄었다(머리 40px → 28px). 그래서 이번에는 **Create State 에서 캔버스를 180 이상으로 키우고**, 원래 그림을 위쪽에 둔다.
- 사용자에게 준 문장:

```
Keep the upper body exactly the same: same head size, same pixel scale, same face, armor, arms and hands, same position on the canvas. Do not shrink or move the character. Only extend the body downward and add the lower body: he is sitting on a simple wooden chair, belt in the same place, blue trousers, silver knee guards and greaves with gold trim, brown leather boots, feet flat on the floor, knees slightly apart. Hands stay exactly where they are, resting forward. No table, no cards, no other objects.
```

- zip 을 받으면 할 일:
  1. 벨트 아래만 자른다.
  2. 상반신 원본(카드 뺀 버전)에 픽셀 단위로 맞춰 붙인다.
  3. 테이블에 앉힌 미리보기를 만든다.
  - 크기나 색이 어긋나면 바지만 다시 칠한다.
- 이게 되면 이어서 할 일:
  1. Pro + Paperdoll 상반신 기본 몸 문장을 쓴다. Valen metadata 형식(Face / Hair / Outfit / Pose / Style / Lighting / Background 줄)을 따르고, 옷은 없고, 팔은 테이블 위에 둔다.
  2. 그 위에 아이템을 입힌다.
  3. 몸 종류마다 하반신을 하나씩 만든다.
  4. TABLE_MOTIONS.md 대로 동작을 만든다.

## 알아 둘 PixelLab 사실 (자세한 건 PIXELLAB.md)

- 캐릭터 생성 버전별 차이:
  - v3: 128까지, 8방향, 2 generations.
  - Pro: 128까지. 8방향이 Pro 모드로 25, Pro Flash 로 약 6 generations.
  - Pro 에서는 Paperdoll base, Style Character, 참고 이미지(최대 4장)를 쓸 수 있다.
- 아이템: 칸은 머리장식, 머리카락, 상의, 하의, 신발, 어깨, 등, 팔, 손, 허리이다. 하나에 약 6 generations 이고 Tier1 이 필요하다.
- Create State: Idle 을 글로 고쳐 8방향에 적용한다. 캔버스 크기를 바꿀 수 있다. 상태마다 옷 레이어가 다시 그려지고 따로 export 된다.
- Custom Animation:
  - 프레임 4~16, 시작·끝 프레임 지정, 방향 하나에 약 4 generations.
  - 프롬프트에 칩·테이블 같은 물건 단어를 넣으면 이상한 물건이 생긴다.
  - 정면(S)에서는 앞으로 뻗는 동작이 거의 안 보이고, **옆(E)에서는 잘 나온다**.
- 비율 숫자("4.5 heads" 등)는 무시된다. 비율을 맞추려면 참고 이미지를 넣어야 한다.
- 사용량: 12-06 기준 2000 중 239를 넘게 썼다(그 뒤에도 더 씀). 단계마다 쓴 양을 사용자에게 물어본다.

## 사용자와 일하는 규칙 (꼭 지킬 것)

- 답은 **한국어로, 짧고 쉽게** 한다.
- 그림 요청은 **토 달지 말고 요청 그대로 한 번에** 문장으로 써 준다. 노출 정도 같은 것도 마찬가지이고, 거를 것은 PixelLab 이 거른다. 훈계하거나 일부러 줄이면 크게 화낸다.
- **크레딧은 사용자 돈이다.** 시험도 결과물을 그대로 쓸 수 있게 설계한다.
- **사용자의 참고 이미지(목업, 레퍼런스 시트)는 잘라 쓰거나 스타일 이미지로 넣지 않는다.** 풍만 참고한다.
- 프롬프트는 칸마다 **복사해서 바로 붙일 수 있는 완성 블록 하나**로 준다. "몸 줄 + 공통 꼬리말" 식으로 나눠 주면 사용자가 헷갈린다.
- 모르는 메뉴는 "모른다"로 끝내지 말고 공식 문서를 찾아보고 온다(api.pixellab.ai 문서, WebSearch).
- 사용자가 정한 것은 그 턴 안에 `docs/DECISIONS.md` 에 적고 커밋·푸시한다. 푸시는 `ccr-a2aedd33-2ramti` 와 `test3` 에만 한다.
- 비밀값을 채팅으로 받지 않는다. 사용자 이메일은 외부에 쓰지 않는다.

## 이전 세션의 작업 파일

이전 세션의 임시 폴더에 있던 zip 과 미리보기는 새 세션에 없다. 필요하면 사용자에게 다시 보내 달라고 한다.

- Idle-1, Idle-2: v3 Paperdoll 64·128.
- Idle-3: Pro Paperdoll 남자 + 아이템 6개.
- Sitting_down: Paperdoll 앉은 상태, 180 캔버스.
- 기사 관련: 상반신(카드 뺀 것), 의자에 앉은 것, 팔 뻗은 것, 팔꿈치 굽힌 것(테이블 기본 자세로 고른 것), 동쪽(E) 베팅 애니메이션 9프레임(쓸 만함).

## 그림 말고 남은 일 (참고)

- GTO: 연구실은 60·100bb, GHA 는 30·40bb 를 돌린다.
  - 60bb 일꾼 B10~B13 이 남아 있다.
  - 보드 61의 오래된 claim 은 승인을 받아야 지운다.
  - `docs/GTO_FULLTREE_STATUS.md` 참고.
- 엔진: 상대 레인지 들고 가기가 기본으로 켜져 있다(`T2_RANGE_CARRY=0` 이면 끔).
  - 사용자의 `[엔진구분]`, `[지난핸드]` 로그를 기다리는 중이다.
  - 재생 제거와 "결과 먼저 보내기"는 제안만 했고 확정되지 않았다.
- 입장 화면 개편 2단계: `admission_table` 로 관전 화면 만들기.
- 12-10 09:00 KST 예약 알림: 저장소 둘로 나누기와 연구실 GPU 확인.
- 브랜치 18개는 사용자가 Termux 에서 직접 지운다(`docs/BRANCH_CLEANUP_20261205.md`).
