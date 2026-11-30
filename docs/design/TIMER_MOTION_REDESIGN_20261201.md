# 타이머·모션·대기 상태 기계 재설계 (2026-12-01)

사용자 지시: "지금 타이머가 많이 꼬였어. 구조적으로 조건 다시 판단해서 설계 다시 하고 고쳐야 할 거 같아.
10초 타이머 끝났는데도 타임뱅크로 전환이 느리고, 이전 봇 액션 모션이 끝나지도 않았는데 다음 봇 타이머가
켜지질 않나. 지금 수정할수록 더 산으로 가니깐 상황 먼저 정리하고 설계하고 뜯어고쳐야 될 거 같아."

이 문서는 **구현 전 정리 문서**다. 구현은 2026-12-01 에 끝났다 — 실제 구현 요약과 검사 결과는
`docs/STATUS.md` 0-2 절, 코드는 `playback_timeline.py`·`ui/server/ui_server.py`(`_BotSchedule`)·`ui/web/app.js`
(`playbackPlan`, `seatRings`, `heroClockState`, `spectate*`)에 있다. 아래 §8 열린 질문의 답은 사용자 지시로 확정됐다.
근거는 `ui/web/app.js`, `ui/server/ui_server.py`, `timing.py`, `session.py`, 그리고 2026-12-01 영상 3건이다.

---

## 0. 한 장 요약

지금 화면에는 **시계가 최소 네 개** 있다.

| # | 시계 | 소유자 | 단위 | 쓰이는 곳 |
|---|---|---|---|---|
| 1 | 서버 봇 예정표 `act_at_ms` | `ui_server._BotSchedule` | 절대 벽시계(ms) | 봇 액션 재생 시각 |
| 2 | 클라 재생 대기열 (`playNext` + `setTimeout` 사슬) | `app.js` | 상대 지연(ms) | 액션 모션 순서 |
| 3 | 좌석 링 (`SEAT_CLOCKS` → `boxClockPaint`) | 5곳에서 각각 시작/해제 | 절대 시각 | 봇 타이머 |
| 4 | 히어로 시계 (`#turnclock` + `/api/action-clock`) | `paintActionClock` | 절대 시각 | 내 타이머 |

이 넷은 서로 다른 규칙으로 움직이고, **서로를 보정하는 코드가 4개 더 붙어 있다**
(`lateRings`, `predictRing`, `replayBotSchedule`, `schedWait`). 그래서 하나를 고치면 다른 하나가 어긋난다.
사용자가 본 두 증상은 모두 "시계가 넷이라서" 생긴다.

- **"이전 봇 모션이 끝나기 전에 다음 봇 타이머가 켜진다"** — 서버는 `다음 봇 시계 시작 = 이전 봇 액션
  예정 시각`으로 계산하고(간격 0), 클라는 액션을 **예정 시각에 그린 뒤 550ms를 더 기다렸다가** 다음 것을
  그린다. 그래서 링은 "이전 액션이 화면에 나타나는 순간" 시작되고, 그 액션의 모션(버블·칩 이동·폴드)은
  아직 0.55~1.2초 진행 중이다. → §3-A
- **"10초 타이머가 끝났는데 타임뱅크 전환이 느리다"** — 링(호)은 `base` 구간만 그리고, `base`가 끝나면
  **0%에서 100%로 다시 채우면서** 색이 바뀐다. 숫자는 처음부터 `base+bank`(예: 70초)를 센다.
  같은 시계인데 호와 숫자가 다른 양을 가리키고, 전환은 "리셋"로 보인다. 게다가 `base` 값이
  `null`이 되는 경로가 있어 그때는 호가 아예 사라지고 70초짜리 숫자만 줄어든다. → §3-B

**결론: 증상별 땜질을 그만두고, 손 하나(hand)당 타임라인 하나를 서버가 만들어 클라가 그것만 재생하는
구조로 바꾼다.** 모션 길이도 서버 상수로 올려 "모션 끝 → 다음 시계 시작"을 산술로 보장한다. §4.

---

## 1. 지금 구조 해부

### 1-1. 서버: 한 핸드를 계산하면서 절대 예정표를 만든다

- `session._timing_decide` (`session.py:1331`) — 봇 결정마다 `timing.settle(visible, base, bank)`로
  **실제로 흐른 초**(`elapsed`)를 정한다. `visible = max(1.5, ...)`이라 봇 한 명의 고민은 최소 1.5초.
- `session._emit_bot_action` (`session.py:1373`) — 이벤트에 `timing = {elapsed, base, bank_before}`를 붙인다.
- `_BotSchedule.stamp` (`ui_server.py:780`) — 이벤트를 **절대 시각**으로 바꾼다.

```
bot_turn : clock_started = cursor            (커서는 그대로)
bot_action: clock_started = cursor
            act_at        = cursor + elapsed
            base_deadline = cursor + base
            bank_deadline = cursor + base + bank_before
            cursor        = act_at            ← 다음 봇의 시계는 여기서 시작
street    : cursor += 2.0s, at = cursor
```

즉 **다음 봇 시계 시작 = 이전 봇 액션 시각**(간격 0ms). 여기에 액션 모션 시간은 들어 있지 않다.

- `_step_sched` (`ui_server.py:830`) — 새 핸드면 `HAND_START_SECONDS = 7.5초`(딜) 뒤를 커서 시작으로 둔다.
- 스트림(`ui_server.py:2710~`)은 `bot_turn`을 **판단 계산 전에** 보내고, `bot_action`을 계산되는 즉시 보낸다.
  `_stream_gate_wait`(모션 ACK 대기)는 만들어만 두고 이 경로에서 **쓰지 않는다**(= 서버는 화면을 기다리지 않는다).
- `_arm_action_clock` (`ui_server.py:862`) — 히어로 시계: `started = max(now, ui_bot_ready_at)`,
  `deadline = started + base + bank`. `ui_bot_ready_at` = 예정표 커서(= 마지막 봇 액션 예정 시각).

### 1-2. 클라: 절대 예정표 + 상대 템포를 동시에 쓴다

- `playNext` (`app.js:4250`) — 대기열 머리의 `act_at_ms`까지 기다렸다가 그린다. 예정 시각이 지났으면
  `lateRings` 경로로 **링을 한 번 그리고 550ms 더 기다린다**(`app.js:4278`).
- 액션을 그린 직후: `setTimeout(next, e.act_at_ms ? 550 : ...)` (`app.js:4394`)
  → 예정 시각에 그렸는데 **또 550ms**를 더 쓴다.
- 액션을 그리는 순간 **다음 봇의 링을 미리 켠다**(`app.js:4382~4390`, `nx` 블록).
- `predictRing` (`app.js:4191`) — 히어로 액션 직후 "다음은 이 좌석"이라고 추측해 링을 먼저 켠다.
- `showBotTurn` (`app.js:225`) — 스트림 `bot_turn`이 오면 즉시 링을 켠다.
- `replayBotSchedule` (`app.js:300`) — `/api/ready`(1초 폴링)마다 남은 예정표로 링을 다시 그리고
  `act_at_ms`에 지운다.
- `schedWait` (`app.js:256`) — 재생 대기열이 예정 시각(20ms 이상 남았으면)까지 `setTimeout`으로 기다린다.
- `finalFrame` (`app.js:2015`) — 히어로 액션 버튼은 `botReadyAtMs`(서버 커서, 1초 폴링에서 옴)까지 숨긴다.

### 1-3. 링/시계 그리기

- 봇: `boxClockPaint` (`app.js:128`)
  ```
  inBank = now >= baseMs && bankMs > baseMs
  frac   = inBank ? (bankMs-now)/(bankMs-baseMs) : (baseMs-now)/(baseMs-startMs)
  숫자    = left <= 10 ? (inBank ? 'TIME BANK ' : '') + left : (inBank ? 'TIME BANK' : '')
  ```
  → base 구간이 0이 되면(호가 빔) 동시에 bank 구간이 **가득 찬 호**로 바뀐다.
- 히어로: `paintActionClock` (`app.js:3647`) — 같은 식이되 `S.actionBaseMs`/`S.actionStartMs`가
  **`null`이면 "링 없이 `sec+'초'`"** 로 떨어진다. `sec`은 `deadline - now` = `base+bank`(영상 3의 "70초").
- `stopActionClock` (`app.js:3625`)은 `S.actionBaseMs`/`S.actionStartMs`를 지운다. 그런데 `apply()`는
  `noteTiming(resp)` **다음에** `stopActionClock()`을 부르므로(`app.js:4935` → `4940`), 응답에 실려 온
  base/start는 즉시 지워진다. 그 뒤 `armActionClock`이 `/api/action-clock`을 다시 받아오기 전까지
  (또는 그 호출이 조기 반환하면 영구히) 히어로 시계는 "링 없는 70초"가 된다.

### 1-4. 시간 동기화

`noteTiming`: `S.clockOffset = server_now_ms - Date.now()` (`app.js:3683`).
응답마다(0.8~1초 폴링 포함) **덮어쓴다** → 네트워크 왕복 편차(±RTT/2)만큼 매번 시각이 앞뒤로 튄다.
모든 `act_at_ms` 비교와 링 시작이 이 값에 걸려 있다.

---

## 2. 영상에서 확인한 사실

### 영상 1 `1000021785-…mp4` (입장 대기 16.6초, 590×1280)

- 대기 화면에 테이블·좌석·스택·포지션은 그려지지만 **16초 동안 판이 진행되지 않는다**
  (스택 불변, 보드 없음, 팟 없음, 하단 띠 "관전 중 · 좌석 준비 중").
- 원인은 `preview_view`(`ui_server._preview_view`)가 **오프스크린 필드의 정지 스냅샷**만
  `board: []`, `pot_total: 0`, 액션/시계 없음으로 내려주기 때문이다(`ui_server.py:228`).
- 즉 이 화면은 "관전"이 아니라 "정지 사진"이다. 사용자 지적("실제로 플레이가 되고 있어야")과 일치.
- 부수 효과는 §5에 정리했다(`preview_view`가 첫 핸드 재생을 지운다).

### 영상 3 `1000021790-…mp4` (실제 플레이 56.8초, 1080×2340, 45fps)

- 히어로 타이머가 **"70초"** 로 표시된다(3.06s, 5.86s, 8.24s, 9.46s, 12.2s, 15.45s …). 알약 배경이
  균일한 금색 = `.ring`(conic 100%).
- 이 "70초"는 결정이 시작될 때마다 **다시 70에서 시작**한다(히어로는 0.2~1.2초 만에 콜/레이즈를 눌러
  숫자가 줄어드는 것을 거의 못 본다). 즉 `70 = base(18) + bank(52)` 같은 **총 시간**이고,
  호(링)는 base 18초만 세다가 끝나면 다시 채워진다(§1-3). **숫자와 호가 다른 양**이다.
- 액션바가 뜨고 1~2초 안에 스택이 바뀐다(콜). 그 짧은 사이에도 링의 쐐기는 1/70씩만 줄어
  **사실상 멈춘 것처럼** 보인다.
- 봇 쪽은 액션 순간의 버블·칩 이동과 다음 좌석 링이 겹친다(§3-A).

---

## 3. 증상 → 원인 (정확히)

### A. "이전 봇 액션 모션이 끝나지 않았는데 다음 봇 타이머가 켜진다"

세 가지가 겹친다.

1. **서버가 간격 0으로 이어 붙인다.** `next.clock_started = prev.act_at` (`ui_server.py:797~803`).
   `prev.act_at`은 "이전 봇의 액션이 화면에 나타나야 하는 시각"이다. 액션이 나타난 뒤의 모션 시간은
   어디에도 없다.
2. **클라가 액션을 그리자마자 다음 링을 켠다.** `renderOne`의 `nx` 블록(`app.js:4382`)은 550ms 피드백을
   기다리지 않고 즉시 `seatClock(nx.seat, ...)`을 호출한다. 그래서 링은
   `버블 + 칩 이동(350ms) + 폴드(550ms) + 피드백(550ms)`이 진행되는 동안 이미 돌고 있다.
3. **클라가 예정 시각에 그린 뒤 550ms를 더 쓴다.** `setTimeout(next, e.act_at_ms ? 550 : …)`
   (`app.js:4394`). 봇의 최소 고민이 1.5초라 대개는 흡수되지만, 폴드 연속·스트리트 전환처럼 짧은
   구간에서는 재생이 예정표보다 영구히 0.55초 뒤로 밀린다. 그러면 다음 이벤트들이 "이미 지난 것"이 되어
   `lateRings`(§3-C)로 또 0.55초씩 붙는다.

**모션은 "생각 시간 안에 포함"이라고 주석에 적혀 있지만(`app.js:117`), 실제로는 포함되어 있지 않다.**
생각 시간만 예정표에 들어 있고 모션은 화면에서 그 뒤에 붙는다.

### B. "10초 타이머가 끝났는데 타임뱅크 전환이 느리다"

1. **호와 숫자가 다른 양이다.** 호는 `base` 구간(18초)만 그리고, 숫자는 `deadline-now`(=18+52=70초)를 센다.
   base가 끝나면 호는 **0 → 100%로 다시 채워지고** 주황으로 바뀐다. 사용자 눈에는 "타이머가 끝났는데
   리셋됐다 / 전환이 늦다"로 보인다(§1-3).
2. **base가 null이 되는 경로가 있다.** `apply()`의 `noteTiming → stopActionClock` 순서(`app.js:4935` → `4940`)로
   base/start가 지워지고, `armActionClock`이 조기 반환(`S.actionToken === token && S.actionDeadlineMs`,
   `app.js:3710`)하면 base는 영영 null → "링 없이 70초" 숫자만 흐른다. 이때는 **타임뱅크 전환이 아예
   일어나지 않는다**.
3. **전환 시각이 두 필드에 의존한다.** `inBank = now >= S.actionBaseMs && S.actionDeadlineMs > S.actionBaseMs`.
   두 값이 서로 다른 응답(`/api/action-clock`, `/api/ready`, `/api/state`)에서 갱신되므로, 한쪽만 늦게
   도착하면 전환이 늦거나(빈 호 유지) 일찍 일어난다. `offsets`가 매 폴링마다 튀는 것(§1-4)도 여기에 곱해진다.
4. **봇 쪽**: `bank_before`가 `base_deadline`에 더해지므로(`ui_server.py:793`), 뱅크가 0인 봇은
   `bankMs == baseMs`가 되어 `inBank`가 절대 참이 되지 않는다. 그러면 base가 끝난 뒤 링은 빈 채로
   숫자만 `0`에 멈춰 있고, 봇의 `act_at`(= base + bank(=0))까지 그대로 기다린다 → "끝났는데 전환이 없다".

### C. `a65410a`에서 넣은 `lateRings`의 부작용

```
if (head.act_at_ms && ... && !lateRings.has(lk)) {   // 이미 예정 시각이 지난 액션
    seatClock(...);                                   //   링을 새로 켜고
    setTimeout(..., BOT_ACTION_FEEDBACK_MS);          //   550ms 더 기다린다
    return;
}
```
- **시간을 되돌리지 않고 더 쓴다.** 이미 늦은 이벤트에 550ms를 추가하므로 지연이 누적된다(회복 불가).
- **순서가 뒤집힌 링**이다. "곧 보여 줄 액션"의 좌석에 링을 켜고 0.55초 뒤 그 액션을 보여 준다.
  관찰자에게는 "타이머가 켜졌는데 바로 행동"으로 보인다 = 사용자가 본 "타이머가 꼬였다".
- 같은 봇 차례를 두 번 잡지 않도록 `seat|clock_started_ms`로 막아 두었지만, 이건 "무한 대기"만 막는다.
- 어떤 이벤트가 늦었는지는 **클라가 알 수 없다**. 스트림 지연인지, 서버 계산이 예정표를 앞지른 것인지,
  화면이 느린 것인지 구분할 근거(프레임별 서버 계획 대비 실제)가 없다.

### D. 링을 5곳에서 켜고 끈다 (꼬임의 구조적 원인)

| 호출자 | 위치 | 언제 |
|---|---|---|
| `showBotTurn` | `app.js:225` | 스트림 `bot_turn` 수신 즉시 |
| `playNext` 예정 대기 | `app.js:4260` | 대기열 머리 재생 시 |
| `renderOne`의 `nx` | `app.js:4382` | 액션을 그린 직후 |
| `predictRing` | `app.js:4191` | 히어로 액션 직후 추측 |
| `replayBotSchedule` | `app.js:300` | `/api/ready` 1초마다 |

같은 좌석에 대해 서로 다른 `clock_started_ms`로 그려지고, 서로 지운다. `renderSeats`가 DOM을 다시
만들어 `SEAT_PAINT`를 되살리는 보정(`app.js:741`)까지 붙어 있다.

### E. 그 밖에 같이 고쳐야 하는 것

- **`S.clockOffset` 덮어쓰기**(§1-4): 폴링마다 재계산 → 링 시작·재생 판정이 왕복 편차만큼 흔들린다.
- **`finalFrame`의 히어로 버튼 게이트**(`app.js:2015`): `botReadyAtMs`(1초 폴링 값)까지 버튼을 숨긴다.
  히어로 시계는 이미 서버에서 시작됐으므로, 버튼이 늦게 뜨면 **남은 시간이 줄어든 채로** 시작한다.
- **`schedOf`/`schedKeys`**(`app.js:246`): `street|seat|action|amount` 키로 예정표를 찾는다. 같은 내용의
  이벤트가 한 핸드에 두 번 나오면(예: 같은 금액 콜을 두 스트리트에서) 다른 시각을 집을 수 있다.
- **`/api/action-clock` 왕복**: 결정 화면마다 한 번 더 요청한다. 이 응답의 base가 위 2항의 원인이다.
- **`schedWait`의 20ms 임계**: `act_at > now+20`이면 대기, 아니면 그린다. offset이 튀면 임계 근처에서
  흔들린다.

---

## 4. 새 설계

### 4-1. 원칙 다섯 개

1. **시계는 하나.** 핸드마다 `hand_id` + `t0`(서버 절대 시각) 하나만 있고, 모든 시각은 여기서 파생한다.
   "예정표"와 "재생 템포"를 따로 두지 않는다.
2. **모션 길이는 서버 소유.** 액션 종류별 모션을 서버 상수 `MOTION_MS`로 두고, 다음 차례 시작은
   `이전 이벤트 시작 + 모션 + GAP`으로 계산한다. CSS 애니메이션 길이와 이 상수가 같은지 검사기가 본다.
3. **클라는 시킹 플레이어.** `now`로 타임라인을 훑어 "지난 프레임은 즉시 반영, 앞 프레임은 예약"만 한다.
   클라가 시간을 **더하지 않는다**(추가 대기·late 보정·추측 링 없음). 늦으면 건너뛴다.
4. **링은 시계의 함수.** 좌석 링과 히어로 시계 모두 `(start, base_end, bank_end, now)`의 순수 함수.
   그리는 주체는 **하나**(rAF 하나), 켜고 끄는 주체도 **하나**(타임라인 플레이어).
5. **타임뱅크는 같은 링의 연속 구간.** 리셋 없이 이어지고, 전환은 "색 + 라벨"만 바꾼다.

### 4-2. 서버가 만드는 프레임 스키마 (v2)

```json
{
  "schema": 2,
  "hand_no": 1234,
  "t0": 1764571200123,          // 이 타임라인의 0점(서버 절대 ms)
  "server_now_ms": 1764571210456,
  "frames": [
    {"i": 1, "kind": "deal",   "at": 0,    "ms": 7500},
    {"i": 2, "kind": "clock",  "seat": 4, "at": 7500, "base_end": 25500, "bank_end": 79500},
    {"i": 3, "kind": "action", "seat": 4, "action": "raise", "amount": 900,
     "at": 18200, "ms": 650},
    {"i": 4, "kind": "street", "street": "flop", "board": ["Ah","7d","2c"],
     "at": 18850, "ms": 900},
    {"i": 5, "kind": "clock",  "seat": 6, "at": 19750, "base_end": 37750, "bank_end": 91750},
    {"i": 6, "kind": "action", "seat": 6, "action": "check", "amount": 0, "at": 24300, "ms": 400},
    {"i": 7, "kind": "hero",   "seat": 2, "at": 24700,
     "base_end": 42700, "bank_end": 94700, "action_bar_at": 24700}
  ]
}
```

규칙(서버가 지키고, 검사기가 확인한다):

- `frames`는 `at` 오름차순. `at[i+1] >= at[i] + ms[i] + GAP`.
- `clock.at == action.at - elapsed` (그 봇이 생각을 시작한 시각)이고, `clock.at >= 이전 프레임의 끝`.
  **즉 링은 이전 모션이 끝난 뒤에만 켜진다.**
- `action.at` = 링이 0이 되는 순간(= 그 봇의 `elapsed`가 끝나는 시각). 타임아웃이면 `bank_end`.
- `hero.action_bar_at == hero.at`이고, `hero.at >= 마지막 봇/보드 모션 끝 + GAP`.
  → 히어로 버튼이 뜨는 순간 시계도 0에서 시작한다(지금은 서버 커서 기준이라 이미 흘러 있다).
- `base_end = at + base`, `bank_end = base_end + bank`. 뱅크가 0이면 `bank_end == base_end`
  → 화면은 "TIME BANK" 단계 없이 `base`에서 정확히 행동(지금처럼 0에 멈춰 있지 않다).
- 구간이 바뀌는 지점(스트리트)은 `street` 프레임 하나로 표현하고, 그 모션(보드 공개 + 칩 수거)이
  끝난 뒤 첫 봇의 `clock`이 온다.

`t0`는 **핸드 시작 시각**이고, 이미 시작된 핸드를 재접속으로 받으면 `at`은 과거가 되며 클라는 §4-3의
시킹으로 따라잡는다(추가 지연 없음).

### 4-3. 클라 플레이어 (한 개)

```
state: { hand, t0, frames[], cursor, lastRendered }

tick(now):                       // rAF 또는 50ms 타이머 하나
  while (cursor < frames.length && t0 + frames[cursor].at <= now):
      render(frames[cursor])     // 지난 프레임도 "최종 상태"로 즉시 반영(모션은 애니메이션만)
      cursor++
  paintRings(now)                // 이 좌석들만: cursor-1 이 clock/hero 인 좌석
  if (cursor < frames.length) schedule(tick, t0+frames[cursor].at - now)
```

- **추가 대기 없음.** `BOT_ACTION_FEEDBACK_MS`, `paceMs`, `STEP_MS`, `lateRings` 폐기.
- **늦으면 건너뛴다.** 탭 복귀·네트워크 지연으로 `now`가 앞서면 while이 여러 프레임을 한 번에 반영한다
  (모션 애니메이션은 `element.animate`로 남은 시간만 재생하거나 생략).
- **링 소유자는 하나.** `tick`만 `seatClock`/`clearSeatClock`을 호출한다. `showBotTurn`,
  `predictRing`, `replayBotSchedule`, `nx` 블록은 삭제.
- **히어로 시계**: `hero` 프레임의 `base_end/bank_end`를 그대로 쓴다. `/api/action-clock` 호출 삭제.
  버튼은 `frames.hero.at`에서 활성화. 시계 정산(타임뱅크 차감)은 서버가 `at` 기준으로 이미 했으므로
  클라는 표시만 한다.

### 4-4. 링 그리기 (base → bank 연속)

```
total   = bank_end - start                 // base + bank
elapsed = clamp(now - start, 0, total)
frac    = 1 - elapsed / total              // 호의 길이(남은 비율)
phase   = now < base_end ? 'base' : 'bank'
label   = phase === 'base'
            ? (총 남은 초 > 10 ? '' : Math.ceil(남은 초))          // 마지막 10초만 숫자
            : 'TIME BANK' + (남은 초 <= 10 ? ' ' + Math.ceil(남은 초) : '')
color   = phase === 'base' ? gold : orange
```
- 호는 **한 번도 리셋되지 않는다**(0 → 가득 → 0 같은 점프 없음).
- `base` 경계는 호 위에 얇은 눈금(`--marker`) 하나로 표시한다. "여기까지가 기본 시간"이 눈에 보인다.
- 히어로도 같은 함수. 숫자는 `남은 전체 초`(예: 70 → 69 → …)로 통일하되, `base` 구간에는 라벨을 붙이지
  않는다(지금은 "70초"만 보여 base인지 bank인지 알 수 없다). 대안: `18초 + 뱅크 52초`처럼 두 칸 표기(§7-2).

### 4-5. 상태 전이 (새 기계)

| 시점 | 서버 | 화면 |
|---|---|---|
| 핸드 시작 | `deal` 프레임(7.5s), `t0` 확정 | 딜 모션 |
| 봇 차례 | `clock` + `action` 두 프레임 | 링 시작 → 모션 → 다음 |
| 타임아웃 | `action`의 `at == bank_end`, `timed_out: true` | 링이 0에서 행동으로 넘어감 |
| 스트리트 | `street` 프레임(보드+수거 모션) | 보드 공개 후 다음 링 |
| 히어로 | `hero` 프레임 | 버튼 활성 + 시계 0에서 시작 |
| 핸드 끝 | `result` + 다음 핸드 `t0` | 결과 → 딜 |

전이는 **프레임 목록 = 상태 기계**다. 클라에 "만약 늦었으면", "만약 예측이 틀렸으면" 분기가 없다.

### 4-6. 시간 동기화

- 응답마다 `server_now_ms`를 주고, 클라는 **최소 왕복 표본**으로 `offset`을 한 번 추정해 유지한다
  (`offset = min(server_now - t_send + RTT/2)` 근사). 매 응답 덮어쓰기 금지.
- 프레임은 `t0` 기준 절대값이므로 offset이 조금 틀려도 순서는 유지된다(전체가 같이 밀릴 뿐).

---

## 5. 대기(`preview_view`) 정리 — a65410a의 부작용

### 5-1. 지금 하는 일

- `ui_server._preview_view`(`ui_server.py:228`) — 오프스크린 필드의 대표 테이블을 `type:'preview'`,
  `seats`(내 자리 제외), `board: []`, `pot_total: 0`, `spectating`으로 내려 준다. **정지 스냅샷**이다.
- `renderWaitPreview`(`app.js:4867`) — `S.view`/`S.view0`/`S.handNo`(=0)/`S.stage`를 **미리보기 값으로
  덮어쓴다.** 0.8초마다 `stopReplay()`, `clearBubbles()`, `resetFolding()`, `S.epoch++`.

### 5-2. 부작용

1. **대기 응답이 "지금 화면"의 기준값을 덮어쓴다.** `apply()`는 `waiting` 응답에서도
   `S.view`, `S.view0`, `S.handNo`, `S.stage`, `S.logLen`을 미리보기 값(`hand_no: 0`)으로 바꾼다
   (`app.js:4877~4889`). 그래서 대기가 끝나고 첫 결정이 오면 `freshHand = true`가 되어
   **딜 연출을 처음부터 다시** 하고 로그를 `playSequence`(고정 `paceMs` 1500ms)로 다시 푼다.
   서버 예정표가 있으면 `schedWait`가 일부 흡수하지만, 첫 판만 "딜 → 액션"이 두 번 겹치는 그림이 된다.
   히어로가 그 사이 액션을 누르면 `callStepStream`의 기준 화면이 결정 화면이 아니라
   (`base.type === 'preview'`) `ss = null` → 액션별 모션·링 없이 최종 화면만 반영된다.
2. **대기 응답이 결정 화면을 덮을 수 있다.** `apply(resp)`는 waiting 응답에 대해 token/세대 검사를 하지
   않는다. 0.8초 폴링 응답이 늦게 도착하면 방금 뜬 결정 화면 위에 미리보기를 다시 그리고
   `stopReplay()`·`S.epoch++`로 그 결정의 재생과 예약 콜백(액션 시계·`finalFrame`)을 취소한다.
   같은 이유로 미리보기 폴링은 0.8초마다 `clearBubbles()`/`resetFolding()`을 부른다.
3. **핑퐁 비용.** `_preview_view`는 폴링마다 `_table_mini` + `L._load_field`로 필드 사본을 만든다
   (99명 필드에서 수십 ms). 따라잡기 중 워커와 같은 CPU를 나눠 쓴다.
4. **`preview_view`에는 액션·보드·팟이 없어서** "실제 플레이"가 아니다(영상 1).

### 5-3. 새 설계에서의 대기

대기도 **같은 프레임 스키마**로 통일한다.

```
{"schema":2, "type":"spectate", "t0":..., "frames":[...]}   // 히어로 테이블의 실제 핸드
```

- 서버는 대표 테이블의 **마지막 완료 핸드(들)** 를 기록해 두고(§5-4), 대기 화면은 그것을 1배속으로
  재생한다. = 카드 딜 → 베팅 → 보드 → 쇼다운이 실제로 보인다.
- 착석이 끝나면 같은 스키마의 `decision` 타임라인으로 **끊김 없이** 넘어간다(같은 테이블·같은 시계).
- 대기 응답에는 `type`과 `hand`를 넣고, 클라는 **결정/결과/관전 중 더 새로운 세대만** 반영한다
  (§5-2의 2번 제거).

### 5-4. 필요한 서버 변경 (비용)

- 오프스크린 테이블은 지금 핸드 상세를 저장하지 않는다(`_vclock_table_task`의 `events`에는 결과 테이블만
  있고 홀카드·보드·액션이 없다). 대기 화면용으로 **대표 테이블 하나만** 핸드 요약(~1KB: 홀카드·보드·
  액션 로그·팟)을 상태에 남긴다. 필드 전체가 아니라 **내 테이블(또는 고른 테이블) 하나**만.
- 상태 JSON 증가는 테이블 1개 × 최근 2~3핸드 ≈ 3KB로 묶는다(지금 3.4MB 상태에 영향 없음).

---

## 6. 이행 계획 (승인 후)

| 단계 | 내용 | 되돌리기 |
|---|---|---|
| 0 | 측정만 추가: 서버 `[봇시각]` 로그 유지, 클라에 `window.__t2timing`(프레임별 `at`, 실제 렌더 시각, 링 상태) 기록. 동작 변화 없음 | 코드 삭제만 |
| 1 | 서버가 `timeline`(v2)을 **덧붙여** 내려 준다. 클라는 아직 무시. 검사기로 불변식 확인 | 응답 키 제거 |
| 2 | 클라에 v2 플레이어를 `?timeline=1` 플래그로 붙인다. 기존 경로 유지 | 플래그 해제 |
| 3 | 기본값을 v2로. `lateRings`·`predictRing`·`replayBotSchedule`·`BOT_ACTION_FEEDBACK_MS`·`/api/action-clock`
  제거. `sched*` 정리 | 플래그 되돌리기(구 경로는 삭제 전까지) |
| 4 | 대기/관전을 같은 스키마로(`spectate`), `preview_view` 대체 | `preview_view` 키 유지 기간 |

각 단계 사이에 `predeploy_check.sh` + 새 검사기 통과를 조건으로 둔다.

---

## 7. 검증 계획

### 7-1. 새 검사기

1. `ui/tools/verify_timeline_contract.py` (서버·엔진)
   - 무작위 토너먼트 N개에서 프레임 목록을 뽑아: `at` 단조, `at[i+1] >= at[i]+ms[i]+GAP`,
     `clock.at >= 이전 끝`, `action.at == clock.at + elapsed`, `base_end = at + base`,
     `bank_end = base_end + bank`, `hero.action_bar_at == hero.at`, 마지막 프레임이 결과와 일치.
   - 뱅크 0인 봇: `bank_end == base_end`이고 그 시각에 행동.
2. `ui/tools/verify_timeline_player_js.py` (quickjs 가짜 DOM + 가짜 시계)
   - 1배속 / 5배속 / 탭 복귀(10초 점프) / 응답 1.2초 지연의 네 경우에서:
     (a) 렌더 순서가 프레임 순서와 같다, (b) 어떤 좌석의 링도 그 좌석의 이전 모션이 끝나기 전에
     켜지지 않는다, (c) 늦은 경우 추가 지연 없이 즉시 따라잡는다, (d) 전체 재생 시간 = 마지막 프레임 끝 - 시작.
3. `ui/tools/verify_motion_constants.py`
   - `style.css`의 `--fold-anim`/`--flip-anim`/`--deal-anim`/칩 transition(350ms)과 서버 `MOTION_MS`가
     같은지 비교(둘이 어긋나면 모션과 링이 다시 겹친다).

### 7-2. 영상 재현

- 영상 3의 핸드를 고정 시드로 다시 돌려 프레임 스크립트를 만들고, 45fps 화면 캡처로
  "링 시작 ↔ 이전 모션 끝" 간격을 측정(목표: GAP 상수 ±50ms).
- 히어로 시계: 버튼이 뜬 시각과 `base_end`까지의 실제 초를 측정(목표: base와 일치).

---

## 8. 열린 질문 (사용자 결정 필요)

1. **히어로 기본 시간**: 지금 `ACTION_SECONDS['regular'] = 18초` + 누적 뱅크(최대 60초) = 화면에 "70초".
   사용자가 말한 "10초 타이머"는 (a) 기본 시간을 10초로 원한다는 뜻인지, (b) 봇 이름표의 마지막 10초
   숫자를 말한 것인지, (c) 다른 화면을 본 것인지. → §3-B의 1·2번 중 어느 쪽이었는지 알려주면 확정.
2. **숫자 표기**: 히어로 시계를 `남은 전체(70초)`로 계속 보여 줄지, `기본 18초`와 `뱅크 52초`를
   나눠 보여 줄지(예: 호 아래 작게 "뱅크 52초").
3. **대기 화면**: 실제 핸드 1배속 재생(§5-3)이 원하는 그림인지. 아니면 "내 테이블이 지금 이 순간
   돌아가는 것처럼" 보이는 다른 연출이 필요한지.
4. **모션 길이**: 폴드 550ms / 칩 350ms / 보드 900ms(제안) / 액션 간 GAP 200ms(제안) — 이 리듬이
   자연스러운지.

---

## 9. 부록: 지금 상태에서 바로 손대지 말아야 하는 것

- `_vclock_*`(다른 테이블 가상시계)와 `scheduled_runtime`은 **타이머 표시와 무관**하다(대회 시각 진행).
  이번 재설계 대상이 아니다.
- `timing.settle`/`visible_seconds`(생각 시간 모델)는 **전략·기록에 쓰이는 값**이다. 표시 문제를 이유로
  바꾸면 봇 판단 기록이 달라진다(전략 불변성 검사가 있다). 표시 타임라인만 바꾼다.
- `_stream_gate_wait`(ACK 대기)는 지금 쓰이지 않는다. 새 설계에서도 **쓰지 않는다**(느린 화면이 서버를
  멈추면 안 된다). 대신 클라가 시킹으로 따라잡는다.
