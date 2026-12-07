# PixelLab 사용 노트 (12-06, 직접 확인 + 문서 조사)

## 직접 확인한 것 (사용자 화면·zip)
- 캐릭터 만들기: Humanoid / v3 / Pro(Pro, Pro Flash) / Standard. Tier1 필요 기능 있음(아이템).
- v3: 최대 128(Tier1), 정면 1장 → 8방향 자동, 2 generations. Paperdoll base 있음.
- Pro: 최대 128(168은 잠김), 8방향 25 generations(Pro), 약 6(Pro Flash). 참고 이미지 4장, Style Character, Style Image, 색 팔레트, Paperdoll base.
- 품질: Pro 128 기사 상반신이 목업 수준에 근접(갑옷 광택·천 주름 좋음). 얼굴은 설명 따라 나이 들어 보일 수 있음.
- Paperdoll 아이템 칸: HEADWEAR, HAIR, CHEST, PANTS, SHOES, SHOULDERS, BACK, ARMS, HANDS, WAIST. 하나 약 6 generations.
- 내보내기 zip: `layers/poses/base/<방향>.png`(몸), `layers/layers/<칸>/<이름>/base/<방향>.png`(옷), `paperdoll.json`(칸 순서). 몸과 픽셀 단위로 맞음.
- Create State: 바탕은 기본이 "Idle" — 다른 상태를 먼저 클릭해 고르면 그 상태가 바탕이 됨. 비용 10~25. 캔버스 키우면 머리 크기는 유지되지만 위치가 아래로 밀리고 손 자세가 바뀔 수 있음(12-06 기사).
- Create State: "Idle"을 문장으로 고치면 8방향에 같게 적용(앉기, 옷, 자세 등). 캔버스 크기 조절 가능.
- 생성 도구가 노출을 스스로 거름(패치 요청 → 크롭톱+속바지).
- 색 바꾸기(Claude, 레이어별 색상 회전): 옷은 자연스러움. 밝은 머리색은 얼룩 → 다듬어야 함. 모양을 새로 그리는 것(부츠 등)은 코드로는 품질 안 나옴.

## 문서 조사 (공식 MCP 문서 요약 + 제3자, 수치는 확인 필요)
- 템플릿 애니메이션(걷기, breathing-idle 등): 방향당 1 generation(약 92px까지, 크면 더).
- 텍스트/스켈레톤 애니메이션(skeleton-v3, 사람형): 방향당 2~4 generations(1~3프레임 2, 4~14프레임 3, 15프레임 4), 방향당 3~5분.
- 캐릭터 상태 변경 = create_character_state(설명 문장). 아이템 = character_equipment(make_item, 칸).
- 공식 MCP 서버가 있음(api.pixellab.ai/mcp). API 토큰이 있으면 Claude 가 직접 생성·내려받기 가능.

## 테이블에 필요한 것 (계획)
- 8자리 → 방향 S, SE, E, NE, N(좌우 대칭으로 SW, W, NW). 상반신·손을 테이블에 올린 상태(Create State).
- 동작은 벳(밀기), 폴드(던지기) 2개 우선. 숨쉬기·체크는 Claude 가 코드로 만듦.
- 비용 추정: 캐릭터 1명 × 5방향 × 2동작 × 3 = 약 30 generations(동작 4~14프레임 기준).
