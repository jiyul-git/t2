# 정리한 파일 색인 (2026-12-01)

실행 시스템(게임 서버·게이트웨이·앱)과 지금 돌리는 검사에 쓰이지 않는 파일을 저장소에서 뺐다. 모두 git 기록에 남아 있다.
되살리기: `git show aad615bdc:<경로> > <경로>` (또는 `git checkout aad615bdc -- <경로>`).

판단 기준: 게임 서버 `ui/server/ui_server.py` 에서 실제 import 를 따라간 모듈, 게이트웨이, `tools/t2_handoff/regress.sh`·`ui_checks.sh` 와 남은 CI 가 실제로 실행·import·읽는 파일만 남겼다(주석·설명문에만 나오는 이름은 쓰임으로 보지 않음). 일회성 조사(진단·반사실·귀속·측정) 스크립트의 결론은 그때 문서(`docs/`)와 커밋 설명에 있다.

## (맨 위) (10개)

| 경로 | 무엇이었나 |
|---|---|
| `audit.py` | 핸드별 전수 감사. 6개 범주. |
| `legacy_dynamics.py` | Tier 3 — 틸트, 히스토리, 히어로 적응, 테이블 브레이크. |
| `live.py` | 디스크 상태 기반 실전 진행기. 매 호출마다 상태를 복원해 이어서 진행한다. |
| `log_before.json` |  |
| `refresh_before.json` |  |
| `review.py` | 세션 후 복기용 — 아카이브 조회. |
| `review_2.jsonl` |  |
| `review_279.jsonl` |  |
| `role_before.json` |  |
| `trap_before.json` |  |

## .github (2개)

| 경로 | 무엇이었나 |
|---|---|
| `.github/workflows/hand130-part2-audit.yml` |  |
| `.github/workflows/p17-test3-integration.yml` |  |

## data (8개)

| 경로 | 무엇이었나 |
|---|---|
| `data/calibration/multiway_5422b7ca_a539bbf5_after_eqfix.json` |  |
| `data/calibration/multiway_5422b7ca_a539bbf5_before_eqfix.json` |  |
| `data/calibration/multiway_9414870b_46834f02.json` |  |
| `data/calibration/multiway_e2faa52f_a539bbf5_after_fix.json` |  |
| `data/calibration/multiway_e2faa52f_a539bbf5_before_fix.json` |  |
| `data/human_model_v2/paired_cf_regress9_20260928.json` |  |
| `data/human_model_v2/paired_cf_turbo8_20260928.json` |  |
| `data/human_model_v2/verify_20260928.json` |  |

## legacy (74개)

| 경로 | 무엇이었나 |
|---|---|
| `legacy/engine.py` |  |
| `legacy/play_dead_loops.py.txt` |  |
| `legacy/players.py` | 포지션별 오픈 레인지 % (8-max, 20~40bb대 기준) |
| `legacy/root_20261107/README.md` | 맨 위 폴더에서 옮긴 파일 (2026-11-07) |
| `legacy/root_20261107/acts.json` |  |
| `legacy/root_20261107/audit_after.json` |  |
| `legacy/root_20261107/audit_after2.json` |  |
| `legacy/root_20261107/auto.py` | Claude 가 히어로로 직접 플레이. 액션은 CLI 로 받고 상태를 보여준다. |
| `legacy/root_20261107/auto_acts.json` |  |
| `legacy/root_20261107/axis_accuracy.png` |  |
| `legacy/root_20261107/axis_freq.png` |  |
| `legacy/root_20261107/axis_structure.png` |  |
| `legacy/root_20261107/baseline_after.json` |  |
| `legacy/root_20261107/baseline_before.json` |  |
| `legacy/root_20261107/cli.py` | 액션만 입력받아 한 스텝씩 진행하는 대화형 래퍼. python cli.py 입력: ㅍ / ㅍㄷ / f 폴드 ㅋ / c 콜 ㅊ / ㅊㅋ / k 체크 숫자 (예 2800) 벳/레이즈 — 총 투입 목표액. 콜비용이 있으면 raise, 없으면 bet ㅇ / … |
| `legacy/root_20261107/cond_calib.png` |  |
| `legacy/root_20261107/game.py` | 히어로 대국 진행기. 액션 목록을 받아 그 지점까지 재생하고 현재 상태를 출력한다. 제너레이터는 피클할 수 없으므로 상태를 저장하지 않고, 고정 시드 + 액션 로그로 매번 재생한다 (재현성이 확보돼 있어 가능한 방식). |
| `legacy/root_20261107/log_after.json` |  |
| `legacy/root_20261107/refresh_after.json` |  |
| `legacy/root_20261107/review_2.png` |  |
| `legacy/root_20261107/river_probe.jsonl` |  |
| `legacy/root_20261107/river_probe.py` | 리버 판단 계측. live2 를 감싸서 봇의 리버 결정을 전부 남긴다. 아카이브가 사라져 원인 확정이 안 됐던 '플러시로 리버 체크' 건을 추적한다. |
| `legacy/root_20261107/role_after.json` |  |
| `legacy/root_20261107/role_after2.json` |  |
| `legacy/root_20261107/sizing_tell.png` |  |
| `legacy/root_20261107/tools_cf_719.py` | STEP 2-A counterfactual — 719 조기 return 을 giveup 에 대해서만 우회했을 때. 생산 코드는 건드리지 않는다. plan.py 의 need_seen 블록을 그대로 복제해 아카이브에 기록된 need_raw / eq 에 적… |
| `legacy/root_20261107/tools_delta_probe.py` | 2번 — made == 0 을 고정하고 delta_eq 가 기존 변수의 재표현인지 본다. eq_decomp.json(계산 결과) + hand_archive2_alt.jsonl(기존 변수) 조인. 구간을 자르지 않는다. 연속값 그대로 본다. 표본이 얕으… |
| `legacy/root_20261107/tools_eq_decompose.py` | ④-A: eq 의 출처를 분해한다. 생산 코드 수정 없음. plan.py 의 eq 는 bot.equity_vs_combos → equity_vs_pools 이고, 남은 보드를 리버까지 **다 돌린 뒤** 쇼다운을 평가한다. 즉 미래 개선분이 전부 포함… |
| `legacy/root_20261107/tools_eq_modes.py` | 1단계 — eq 를 두 모드로 분해해 아카이브 전체에 계산한다. 분석 전용. eq_runout 현재 코드와 같은 계산. 남은 보드를 리버까지 돌린 뒤 쇼다운. eq_current 보드를 돌리지 않는다. 지금 쇼다운했다면. delta_eq eq_runo… |
| `legacy/root_20261107/tools_giveup_decompose.py` | giveup intent 분해 분석. 읽기 전용 — 생산 코드를 수정하지 않는다. |
| `legacy/root_20261107/tools_hassd_variants.py` | ④ has_sd 변형 A/B/C 비교. 생산 코드 수정 없음. `else` 블록(플랜 최종 폴백)에 도달한 intent 만 모집단으로 잡는다. why 문자열로 식별한다 — 이 세 문구는 그 블록에서만 나온다. '쇼다운 가치 있음 → 팟 컨트롤' '쇼다… |
| `legacy/root_20261107/tools_pcz_semibluff.py` | ② eq >= pcz 분기가 semibluff 후보를 가로채는가. 분석 전용. 주의: 아카이브에 opp_est 가 없어 pcz 의 read_opponent 보정 (`pcz += w*0.30*street_gap`)을 복원할 수 없다. 기본값 `pcz =… |
| `legacy/root_20261107/trap_after.json` |  |
| `legacy/workflows/README.md` | 보관한 GitHub Actions 설정 (2026-11-08) |
| `legacy/workflows/a5-blockbet-verify.yml` |  |
| `legacy/workflows/assistant-play-hand.yml` |  |
| `legacy/workflows/audit-t3-preflop.yml` |  |
| `legacy/workflows/canonical-merge-gate.yml` |  |
| `legacy/workflows/concept-learning-verify.yml` |  |
| `legacy/workflows/core-multiway-reads.yml` |  |
| `legacy/workflows/core-p7-cold-reraise.yml` |  |
| `legacy/workflows/core-sizing-ownership.yml` |  |
| `legacy/workflows/diagnose-hand15-ranges.yml` |  |
| `legacy/workflows/difficulty-diagnosis.yml` |  |
| `legacy/workflows/final-table-wiring.yml` |  |
| `legacy/workflows/hand130-calloff-replay.yml` |  |
| `legacy/workflows/hand130-mc-sampling-v1.yml` |  |
| `legacy/workflows/hand130-range-conditional-v1.yml` |  |
| `legacy/workflows/human-model-v3-integration.yml` |  |
| `legacy/workflows/human-model-v3-verify.yml` |  |
| `legacy/workflows/human-v3-behavior-quality.yml` |  |
| `legacy/workflows/human-v3-deviation-audit.yml` |  |
| `legacy/workflows/human-v3-error-rate-audit.yml` |  |
| `legacy/workflows/human-v3-interaction-audit.yml` |  |
| `legacy/workflows/human-v3-live-attribution.yml` |  |
| `legacy/workflows/integration-regression.yml` |  |
| `legacy/workflows/manual-logic-play-current.yml` |  |
| `legacy/workflows/manual-one-hand.yml` |  |
| `legacy/workflows/p10-pr27-postflop-mc-none.yml` |  |
| `legacy/workflows/p11-replan-c4.yml` |  |
| `legacy/workflows/p13-complete-field-bf.yml` |  |
| `legacy/workflows/p13-pr26-epoch-lifecycle.yml` |  |
| `legacy/workflows/p16-fresh-install.yml` |  |
| `legacy/workflows/p17-c4-final.yml` |  |
| `legacy/workflows/p17-final-integration.yml` |  |
| `legacy/workflows/p8-pr24-actor-bf-epoch-integration.yml` |  |
| `legacy/workflows/read-range-semantics.yml` |  |
| `legacy/workflows/scheduled-tournaments.yml` |  |
| `legacy/workflows/semantic-split-verify.yml` |  |
| `legacy/workflows/telemetry-wiring.yml` |  |
| `legacy/workflows/test-ui-smoke.yml` |  |
| `legacy/workflows/verify-f5.yml` |  |
| `legacy/workflows/verify-postflop-events.yml` |  |
| `legacy/workflows/weighted-range-wiring.yml` |  |

## tools (322개)

| 경로 | 무엇이었나 |
|---|---|
| `tools/a5_fingerprint_ab.py` | A5 `else:` 의 행동 영향을 regress 레시피에서 A/B 로 잰다. 읽기 전용. `regress.py check` 가 전 시드 지문 일치를 냈는데, baseline 동결 rev(60e16d8, 9/21)는 A5 수정(951939e, 9/22… |
| `tools/adv_baseline.py` | STEP 1 수정 전/후 비교용 baseline. **production 코드를 수정하지 않는다.** python3 tools/adv_baseline.py [출력파일] update_plan 을 몽키패치로 감싸서, 호출 시점의 실제 입력(board / … |
| `tools/aggr_trace.py` | 공격성 추적 — 모집단 봇의 포스트플랍 소극성이 판단·계획·실행 중 어디서, 어떤 숙련·성향에서 생기는가. python3 tools/aggr_trace.py run <fmt> <seed_day> <out_prefix> [max_active_second… |
| `tools/anomaly_scan.py` | 이상 행동 스캐너 — 확률 실행 모델을 반영한다. **진단 전용.** python3 tools/anomaly_scan.py [아카이브] 이전 스캐너는 `plan=value 인데 action=check` 를 곧바로 이상으로 잡았다. 그런데 실제 실행 로… |
| `tools/arith.py` | ⑩ A5·A6 — DEVIATE 분기의 클램프 발동과 가산 두 축의 S 비. python3 tools/arith.py --axes aggression,bluff,discipline,cbet_flop --seeds 5200-5204 --jobs 4 설계… |
| `tools/assistant_play_hand.py` |  |
| `tools/assistant_play_trigger_20260928.txt` |  |
| `tools/attribute_f7b_empty_range_overlap.py` | F7-B1D5 direct attribution for percentile-bin empty-range fallback. Runs production sequentially to preserve the real baseline trajectory. B… |
| `tools/attribute_f7b_range_adv.py` | Attribute F7-B1B range-advantage behavior against frozen post-B1A baseline. Runs canonical regression twice: current : joint multiway range … |
| `tools/attribute_f7b_rel.py` | Attribute post-F7-B1A regression movement to the joint-rel consumer only. Requires tools/baseline_9max_post_f8.json generated at the post-F8… |
| `tools/attribute_f8_d6d2.py` | Attribute the seed-3005 regression delta to the F8-D6-D2 consumer only. Runs the exact regress.py tournament twice: 1) current D6-D2 behavio… |
| `tools/audit_calc_noise_v3.py` | Audit calc_noise directional effects before changing production behavior. This script asks a narrow causal question: what does the *shared p… |
| `tools/audit_concept_learning_population.py` | Population audit for independent concept difficulty/learning structure. Hard cap: at most 1000 generated players per run. |
| `tools/audit_error_rate_v3.py` | Audit persona.error_rate before deciding whether to wire or remove it. Questions: 1. Does error_rate have any behavioral consumer outside pe… |
| `tools/audit_f7b_multiway.py` | F7-B multiway downstream semantics audit. Diagnostic-only for strategy paths. It documents places where session preserves seat-keyed ranges … |
| `tools/audit_f8_sidepot.py` | F8 diagnostic: reproduce the locked-main / live-side-pot information mismatch. This is an audit tool, not a strategy test. It intentionally … |
| `tools/audit_human_v3_behavior_quality.py` | Human Model V3 behavior-quality gate. Combines integration, semantic-liveness and pairwise-composition audits. It does not claim population … |
| `tools/audit_human_v3_interactions.py` | Pairwise endpoint-interaction audit for Human Model V3 on canonical 9-max. This audit asks whether flag combinations execute cleanly and rep… |
| `tools/audit_human_v3_live_attribution.py` | Semantic attribution for the opponent application weight and READ_RECENCY_V3. Stage 9 B5: EXPLOIT_WEIGHT_V3 and the legacy ``exploit_weight(… |
| `tools/audit_p9_pr30_mc_contract.py` | P9 read-only independent audit of exact PR #30 producer/consumer SHA. No strategy modifications or fitted constants. Prints reproducible obs… |
| `tools/audit_preflop_deviation_shape_v3.py` | Audit probability-space saturation in Human Model v3 preflop deviation. Measurement only. No formula is changed and no public/GTO target is … |
| `tools/audit_t3_preflop.py` |  |
| `tools/axis_accuracy.py` | **인식 정확도 축**이 이름값을 하는가. 읽기 전용이다. python3 tools/axis_accuracy.py python3 tools/axis_accuracy.py --n 600 --axis sizing_tell 성향 축은 성격이 둘로 갈린다. … |
| `tools/axis_analysis.py` | ④ 본 분석 — PRIMARY 7축의 축 → 행동 방향성. python3 tools/axis_analysis.py --seeds 5000-5054 # 본 측정 (55시드) python3 tools/axis_analysis.py --seeds 5000-… |
| `tools/axis_dataflow.py` | 축의 **데이터 흐름** 소비처 지도 — 직접 읽기 + 파생 경유. python3 tools/axis_dataflow.py **문자열 검색으로 소비처를 세면 안 된다.** 두 번 같은 실수를 했다. 1차 aggression → persona.open_… |
| `tools/axis_dispersion.py` | entries 가 축 분산을 압축하는가 — 모집단 분포를 직접 잰다. python3 tools/axis_dispersion.py --entries 24,48,100,250 --n 20000 Spearman 은 순위 기반이라 평균 이동보다 **분산·순위… |
| `tools/axis_freq.py` | 성향 축 검증 ② — **빈도 축**이 층별로 무엇을 바꾸는가. 읽기 전용이다. python3 tools/axis_freq.py --axis aggression --n 250 python3 tools/axis_freq.py --list 지표·경로·고정… |
| `tools/axis_sd.py` | H5-A — 축의 **입력 공간** 실재 분산. python3 tools/axis_sd.py --seeds 5000-5054 --entries 24 L1/L2 본측정과 같은 필드를 그대로 재구성한다. **핸드를 돌리지 않는다** — fieldsim.F… |
| `tools/axis_sites.py` | 성향 축의 **실제 사용처 전수 추적**. 읽기 전용이다. python3 tools/axis_sites.py # 전체 요약 python3 tools/axis_sites.py --axis aggression # 한 축의 모든 줄 `tools/wirech… |
| `tools/b3_integration_attribution.py` | B3 integration: same-state paired attribution of each intentional change. Runs the sealed baseline sim (tools/r2_baseline_sim.py) on the cur… |
| `tools/b4_integration_attribution.py` | B4 integration: same-state paired attribution of the call-bias change. Runs the sealed baseline sim on the current tree. At every final call… |
| `tools/b6_integration_attribution.py` | B6 integration: same-state attribution of the river new-card effect change. At every texture.new_card_effect call during the sealed baseline… |
| `tools/band_count.py` | eq >= pcz 진입 띠의 **건수만** 센다. 손익·수정 효과는 재지 않는다. python3 tools/band_count.py --seeds 7000-7009 --hands 1000 --out band.jsonl python3 tools/band… |
| `tools/baseline.json` |  |
| `tools/baseline_9max_post_b1a.json` |  |
| `tools/baseline_9max_pre_decision_audit.json` |  |
| `tools/belief_diag.py` | belief 파이프라인의 병목을 단계별로 끊어서 본다. python3 tools/belief_diag.py 최종 결과(corr ~= 0)만 보면 어디서 정보가 사라지는지 알 수 없다. 세 단계로 나눈다. ① 행동으로 라벨을 구별할 수 있는가 — 행동 … |
| `tools/benchmark_cold_admission.py` | Isolated real-backend timing/determinism comparison; no user state touched. |
| `tools/beta_report.py` | Beta A report: layer transitions and poker-logic consistency. Input: one or more JSON files from tools/beta_trace.py. No external strategy n… |
| `tools/beta_trace.py` | Beta A: judgment -> plan -> execution trace on the max-skill uniform field. Field = tools/r2_baseline_sim.py conditions (every bot max skill… |
| `tools/block_context_arms.py` | A5 4-A: block context arms, end-to-end funnel. Production code is not modified. We rerun the same fixed tournament fixture four ways and ove… |
| `tools/block_s6_attrib.py` | S5(make_plan 반환 block) → S6(attach_intent 시점 block) 감소의 귀속. 읽기 전용. `tools/block_trace.py` 는 S5 를 make_plan 기록에서, S6 를 attach_intent 기록에서 센다.… |
| `tools/block_trace.py` | `block` 계획 파이프라인 계측 — 선택된 block이 make_plan 밖까지 살아남는지 검증. python3 tools/block_trace.py --seeds 5000-5007 `river_bluff` 0건을 구조 신호로 읽었다가 **세 번 … |
| `tools/blockbet_donk_semantics_audit.py` | Read-only audit of blockbet/donk no-aggressor legacy fallback. |
| `tools/bluff_coherence.py` | 블러프 라인·레인지 일관성. **읽기 전용이다.** python3 tools/bluff_coherence.py python3 tools/bluff_coherence.py --show 8 # 개별 케이스도 찍는다 묻는 것은 "이 핸드로 블러프가 가능한가… |
| `tools/bot_sanity.py` | 봇 행동 점검 — 관찰되지 않는 봇 테이블(실제 진행)이 정상적으로 치는가. 읽기 전용(측정 래퍼만). python3 tools/bot_sanity.py <fmt> <seed_day> <out_json> [max_active_seconds] 실제 서비… |
| `tools/bot_timing_design_sim.py` | Design simulation for bot thinking time (no production code is changed). Reads a beta trace (tools/beta_trace.py output) for real decision p… |
| `tools/bugfix3_attribution.py` | Pre-beta bug fixes: same-state attribution of three corrections. 1. showdown visibility (L163/L194): observers now record only shown hands. … |
| `tools/calc_origin.py` | 계산 호출의 **원인**을 태깅한다. STEP 7 확정용. python3 tools/calc_origin.py 47건이 refresh 낭비인지 make_plan 재생성인지 확정한다. nut_advantage / range_advantage 호출을 스택… |
| `tools/calibrate.py` | 스타일별 개념 사전분포(prior) 캘리브레이션. python3 tools/calibrate.py [샘플수] **게임 중 실제 상대의 concepts 를 읽지 않는다.** 대신 플레이어 생성기를 독립적으로 대량 샘플링해서, 생성 규칙이 만들어내는 라벨… |
| `tools/cf_B.py` | 수정안 B 반사실 평가기 — plan.py 를 수정하지 않는다. B: plan.py:402 의 else 에서 plan 을 확정하지 않고, 아래 semibluff / bluff_2street / 최종 has_sd 체인으로 흘려보냈다면. 기록된 inten… |
| `tools/cf_axis.py` | ⑤ 반사실 개입 — 축만 1↔9 로 바꾸면 행동이 달라지는가. python3 tools/cf_axis.py --axes _rand_A --seeds 5000-5003 # 위약 결정론 검증 python3 tools/cf_axis.py --axes loo… |
| `tools/cf_axis_l2.py` | ⑤ Level 2 반사실 — 축이 계획을 바꿔서 행동을 바꾸는가. python3 tools/cf_axis_l2.py --axes _rand_A --seeds 5000-5001 # 위약 결정론 python3 tools/cf_axis_l2.py --axe… |
| `tools/cf_defend.py` | BB 방어 반사실 — 성향을 바꾸면 폴드/콜/3벳이 뒤집히는가. **읽기 전용이다.** python3 tools/cf_defend.py --n 3000 python3 tools/cf_defend.py --n 3000 --reads python3 too… |
| `tools/cf_ev.py` | 465 라벨 플립의 칩 효과. 같은 핸드를 스냅샷에서 팔별로 재생한다. python3 tools/cf_ev.py --seeds 7000-7019 --hands 1000 설계는 CF_DESIGN_EV.md. 그 설계대로만 낸다. plan.py 는 수정하… |
| `tools/cf_hassd.py` | 최종 has_sd 블록 해부 + 반사실 — plan.py 는 수정하지 않는다. 현재 스트리트에서 실제로 최종 else 블록에 도달해 giveup 이 된 건만 센다. (why 는 스트리트별로 누적되므로 접두사로 거른다.) |
| `tools/cf_joint.py` | pcz x made 결합 반사실 — 12팔 교차 EV. 설계 CF_DESIGN_JOINT_EV.md python3 tools/cf_joint.py --seeds 7000-7099 --hands 10000 plan.py 는 수정하지 않는다. make_p… |
| `tools/cf_joint_scope.py` | pcz × made 결합 반사실의 개입 범위 감사. 설계: CF_DESIGN_JOINT_SCOPE.md 기존 cf_joint.py의 Tournament/snapshot/play/arm 구현을 그대로 재사용한다. plan.py는 수정하지 않는다. 주 질… |
| `tools/cf_made.py` | plan.py:465 의 made >= 1 술어를 기존 술어로 바꿨을 때의 라벨 변화. python3 tools/cf_made.py --seeds 7000-7019 --hands 1000 설계는 CF_DESIGN_MADE.md. 그 설계대로만 낸다. … |
| `tools/cf_mdf.py` | `gto.mdf` 반사실 — 오픈 사이즈 보정이 실제 행동을 얼마나 정하는가. python3 tools/cf_mdf.py --n 3000 python3 tools/cf_mdf.py --table 표와 이론 MDF 대조만 **읽기 전용이다.** gto.… |
| `tools/cf_needpath.py` | `need` 경로의 두 의심점이 실제 행동을 얼마나 바꾸는가. **읽기 전용이다.** python3 tools/cf_needpath.py --n 400 플랍 python3 tools/cf_needpath.py --n 400 --street river … |
| `tools/cf_pcz.py` | pcz 에 rel 페널티를 넣었을 때의 라벨 전이. **EV 는 재지 않는다.** python3 tools/cf_pcz.py --seeds 7000-7019 --hands 1000 설계는 CF_DESIGN_PCZ.md (커밋 0fec146). 그 설계… |
| `tools/cf_potodds.py` | 팟오즈 식 수정(FIX_PLAN 1-A)의 행동 영향. **읽기 전용이다.** python3 tools/cf_potodds.py --n 400 --street flop python3 tools/cf_potodds.py --n 400 --bf 2.2 현… |
| `tools/cf_profile.py` | 반사실 evaluator — 성향을 바꾸면 계획 라벨이 실제로 뒤집히는가. python3 tools/cf_profile.py --n 400 python3 tools/cf_profile.py --n 400 --reads 상대 읽기가 있는 조건 pytho… |
| `tools/cf_refresh.py` | `refresh` / `update_plan` 반사실 — 턴·리버 계획 갱신을 해부한다. python3 tools/cf_refresh.py --n 300 **읽기 전용이다.** plan.py 를 고치지 않는다. `refresh` 를 건너뛴 변종은 실행… |
| `tools/cf_response.py` | 응답 반사실 — 상대 벳에 직면했을 때 성향이 폴드/콜/레이즈를 바꾸는가. python3 tools/cf_response.py --n 300 python3 tools/cf_response.py --n 300 --street turn python3 to… |
| `tools/cf_stell.py` | `sizing_tell` 이 응답 판단에서 실제로 무엇을 하는가. **읽기 전용이다.** python3 tools/cf_stell.py --n 400 --street flop 2-A 재측정(TRACE_SZSEEN.md)에서 `sizing_tell` 의… |
| `tools/cf_szseen.py` | `_sz_seen` 덮어쓰기(FIX_PLAN 2-A) 분해. **읽기 전용이다.** python3 tools/cf_szseen.py --n 400 --street flop python3 tools/cf_szseen.py --n 400 --street … |
| `tools/check_semantic_completeness.py` | Semantic completeness check: every strategy decision site must be owned. Method (reproducible, no judgement at run time): 1. AST-enumerate *… |
| `tools/checkraise_routing_audit.py` | Read-only runtime audit of actual check-raise routing sources. |
| `tools/closeout_a_attribution.py` | Stage 9 B1/B2 closeout (group A) attribution: fallback preflop ordering. At every bot.range_combos call during the sealed baseline sim, also… |
| `tools/coarse_calib_collect.py` | 관찰 기반 필드(test3) — 통계 진행 보정용 실제 진행 데이터 수집. 실제 서비스의 오프스크린 경로(scheduled_runtime.advance, 시간 규칙 기본)로 봇 전용 예약 대회 하나를 끝까지 진행하면서 핸드마다 한 줄씩 기록한다. 봇 … |
| `tools/coarse_validate.py` | 관찰 기반 필드(test3) — 통계 진행(coarse)을 실제 진행과 비교한다(OBSERVED_FIELD_DESIGN §7). python3 tools/coarse_validate.py <fmt> <calib_dir> <lib_days> <test_… |
| `tools/collect.py` | 히어로 없이 봇끼리만 돌려서 계획(intent) 데이터를 모은다. python tools/collect.py 300 # 300핸드 python tools/collect.py 300 out.jsonl 판단 로직은 건드리지 않는다. tourney 의 핸드… |
| `tools/compare_hand130_range_v1.py` | P8 -> P5 B37: paired counterfactual comparison of two observer ranges. These are neutral perceived-profile PROXIES, NOT the archived HAND130… |
| `tools/compare_p17_final_baselines.py` | Trace exact PR27 vs integrated 30-hand frozen seeds; never saves a baseline. |
| `tools/compare_p17_test3_traces.py` | Frozen-seed attribution across preserved test3, approved source, and merged policy. |
| `tools/concept_prior_audit.py` | Read-only audit of realized concept priors/population shape. |
| `tools/concept_prior_sensitivity.py` | Read-only local sensitivity map for persona LOADING/SPREAD. Each profile uses its own deterministic RNG seed so one arm's rejection path can… |
| `tools/concept_wiring_audit.py` | Static inventory of declared poker concepts and their production consumers. Read-only audit. It does not prove reachability or behavioral ma… |
| `tools/concept_wiring_audit_v2.py` | Refined static concept-wiring inventory over core runtime modules. This corrects two limitations of the first audit: - persona.py contains r… |
| `tools/cond_calib.py` | ④ 측정조건 calibration — hpl / entries 를 흔들었을 때 무엇이 같이 변하는가. python3 tools/cond_calib.py --seeds 5000-5003 --grid 24x12,24x40,48x40 --jobs 4 **목… |
| `tools/ctx_bonly.py` | B-only 18건의 행동 맥락을 대조군과 비교한다. plan.py 는 수정하지 않는다. 코드가 실제로 쓰는 변수만 쓴다. 새 지표를 만들지 않는다. oop_field / behind / n_opp / spr / init / blocker / bloc… |
| `tools/ctxcheck.py` | 드라이버가 핸드에 문맥을 빠짐없이 심는지 검사한다. python3 tools/ctxcheck.py 경로가 넷이라(tourney/live/live2/fieldsim) 각자 심는 목록이 어긋나기 쉽고, 빠진 값은 조용히 기본값으로 대체되어 그 경로에서만 … |
| `tools/decision_case_matrix.py` | Print canonical poker decision-event classes. This is a design/audit matrix, not a simulator and not production strategy. It enumerates the … |
| `tools/delta_var.py` | eq_delta 의 몬테카를로 분산을 측정한다. plan.py 는 수정하지 않는다. 아카이브에 opp_range 콤보가 없어 기록된 eq 를 그대로 재현할 수는 없다. 실제 홀카드/보드를 쓰되 레인지는 표준 35% 로 고정해 분산의 스케일만 잰다. 독… |
| `tools/deviate_ev.py` | 계획 이탈 공격이 **나쁜 공격인가**. 읽기 전용이다. python3 tools/deviate_ev.py --files /tmp/bl2/collected.jsonl `TRACE_BLUFF.md` ③-2 에서 봇이 치는 블러프성 공격의 53%가 계획 … |
| `tools/diag_mleak.py` | M 팔의 plan=&act≠ 가 어디서 오는지 — 반환 state 의 필드 차이를 본다. python3 tools/diag_mleak.py --axes discipline,looseness --seeds 5000-5001 읽기 전용 진단. plan.p… |
| `tools/diagnose_field_difficulty.py` | Baseline field/persona difficulty diagnosis using the real HandRun engine. No strategy values are changed here. We run real 100-entry fields… |
| `tools/diagnose_hand15_ranges.py` |  |
| `tools/diverge.py` | ⑧ P1·P3 — 축별 경로 분화 관측. **채점하지 않는다.** python3 tools/diverge.py rows55b.jsonl.gz 설계는 CF_DESIGN_DIVERGE.md (커밋 3b1fea7). 그 설계대로만 낸다. 새 시뮬레이션 없음… |
| `tools/draw_arch.py` | 구조도 v1 — 실제 런타임 경로와 검증 계층을 분리해 PNG 로 그린다. python3 tools/draw_arch.py docs/ARCH_V1.png **진단용 계측 코드를 런타임 구조처럼 그리지 않는다.** 위쪽은 엔진이 실제로 도는 경로이고, … |
| `tools/draw_eqrel.py` | eq / rel 이 make_plan 의 어디에 들어가는지 그린다. → docs/EQREL_V1.png 읽기 전용 도구다. plan.py 를 수정하지 않는다. 근거는 TRACE_EQREL.md. 행번호는 그 문서와 같은 시점(8bc42b3)의 것이다. |
| `tools/edge_probe.py` | STEP 5-B 경계조건 탐침. **수정 없이 관찰만.** python3 tools/edge_probe.py 고쳤지만 실전에서 한 번도 밟지 않은 경로가 있다. 여러 시드를 돌려 각 경로가 실제로 발생하는지 세고, 발생하면 그때의 상태를 남긴다. 1 … |
| `tools/effective_allin_regress_ab.py` | Fresh-process A/B isolating effective-allin v1 from its parent branch semantics. |
| `tools/effective_allin_seed_trace.py` | Trace the first seed-3002 divergence caused by effective-allin v1. Replays the exact tools/regress.py fixture in two fresh processes: - OLD:… |
| `tools/execcheck.py` | 계획 → 실행 일치 검사. **계획이 옳은지는 보지 않는다.** 판단 층이 정한 의도(plan['intents'][street])와 집행부가 실제로 낸 액션(full_log)이 일치하는지만 본다. 계획이 틀렸어도 그대로 집행됐으면 배선은 정상이다. 계… |
| `tools/expression_trace.py` | 개인차가 어디서 압축되는지 추적한다. **수정 없이 측정만.** python3 tools/expression_trace.py 배경: 생성 단계에서는 서로 다른 사람을 만드는데(aggression 2~9), 행동으로 나올 때는 라벨별 aggr 이 2.9… |
| `tools/f_trace.py` | ④ 판단층 f 계측 — 축 → f → 실현 행동을 같은 분모 안에서 본다. python3 tools/f_trace.py --entries 24 --hpl 12 --seeds 5000-5007 python3 tools/f_trace.py --entrie… |
| `tools/f_trace_layers.py` | ④ 판단층 f 계측 — 프리플랍층 [B] 와 응답층 [C]. python3 tools/f_trace_layers.py --entries 24 --hpl 12 --seeds 5000-5007 `f_trace.py` 는 `decide_aggression`… |
| `tools/field_audit.py` | 필드 감사 — 성향이 행동에 닿는가, 분포가 의도대로인가. **읽기 전용이다.** python3 tools/field_audit.py review_2.jsonl --chain 성향 → 계획 → 집행 (3단 분리) python3 tools/field_a… |
| `tools/field_pace.py` | 엔트리 수가 대회 **구조**를 바꾸는지 재는 읽기 전용 측정 드라이버. python3 tools/field_pace.py --entries 45 --seed 1 [--cap 400] [--out x.json] 왜 필요한가 블라인드 레벨은 히어로 핸드… |
| `tools/field_pace_results.json` |  |
| `tools/fieldstats.py` | 필드 지표 측정 — 우리가 만든 필드가 실제 필드 범위 안에 있는가. 주의: 이건 **우리 시뮬레이터가 만든 필드의 통계**지 실제 필드가 아니다. 이 숫자로 LOADING 을 맞추면 자기 출력으로 자기 입력을 맞추는 순환이 된다. 쓸 수 있는 건 '… |
| `tools/fingerprint.py` | 행동 지문. 엔진 변경이 봇의 행동을 바꿨는지 한 숫자로 대조한다. python3 tools/fingerprint.py --seed 3000 # 한 시드 python3 tools/fingerprint.py --seeds 3000-3005 # 합본 지문… |
| `tools/fix1_attribution.py` | Beta A #1: same-state attribution of the odd-size probability rewiring. At every persona.shape_size call in the max-skill baseline sim, the … |
| `tools/fix5_attribution.py` | Beta A #5: same-state attribution of the value_2street promotion fix. At every plan.refresh call in the max-skill baseline sim, the retired … |
| `tools/fixed_bugs.py` | 고친 버그가 다시 살아났는지 검사한다. python3 tools/fixed_bugs.py **regress.py 와 다르다.** regress 는 지문 대조라 동작이 조금이라도 바뀌면 깨진다 — 리팩터용이다. 여기는 '고쳤던 증상이 여전히 안 나오는가… |
| `tools/fixtures/hand19_limp.json` |  |
| `tools/fixtures/hand99_reasoning.json` |  |
| `tools/gto_precision/collect_step_du.py` | 계산 브랜치의 단계별 판정(report.json: 끝점 terminal × 자리별 D, U, pass)을 모은다 — 읽기만. python3 tools/gto_precision/collect_step_du.py <out_json> <branch>... … |
| `tools/gto_precision/money_gate_study.py` | 첫 진입 GTO 관문(머니점프·BF) 측정 — 봇 전용 예약 대회(실제 경로, 고정 시드). python3 tools/gto_precision/money_gate_study.py <fmt> <seed_day> <out_json> [mode] [max_… |
| `tools/gto_precision/money_gate_table.py` | money_gate_study.py 결과를 단계 × 스택 분류 표로 묶는다. python3 tools/gto_precision/money_gate_table.py <json> [<json> ...] |
| `tools/gto_precision/pf_personal_study.py` | 프리플랍 개인 층 측정 — 봇 전용 예약 대회(실제 경로, 표준 프로필, 고정 시드). python3 tools/gto_precision/pf_personal_study.py <fmt> <seed_day> <out_json> [max_active_se… |
| `tools/gto_precision/rank_precision.py` | 정밀 검사 순위 = 실제 사용 빈도 × 불안정 — 세 결과 파일을 합친다(계산기 실행 없음). python3 tools/gto_precision/rank_precision.py <inst.json> <du.json> <out.json> <usage.j… |
| `tools/gto_precision/record_instability.py` | GTO 기록별 불안정·불확실 지표 — 기록 파일만 읽는다(계산기 실행 없음). python3 tools/gto_precision/record_instability.py <기록폴더> <out_json> spot_quick_v1(루프 기록): 연결에 쓰는… |
| `tools/gto_precision/spot_usage_sim.py` | GTO 기록별 실제 사용 빈도 — 봇 전용 예약 대회(고정 시드)에서 프리플랍 GTO 조회가 어느 기록을 썼는지 센다. python3 tools/gto_precision/spot_usage_sim.py <fmt> <seed_day> <out_json>… |
| `tools/heroauto.py` | 히어로 자동 진행 — 내가 쓰던 판단 기준을 그대로 옮긴 것. 핸드마다 손으로 치면 너무 느려서, 지금까지 내린 결정과 같은 원칙을 규칙으로 적었다. 봇 로직을 쓰는 게 아니라 히어로 자리의 내 정책이다. |
| `tools/hm2_paired_cf.py` | Human Model v2 — same-state paired attribution of the GTO_MEMORY_V2 flag. Runs a fixture with the flag OFF (the executed trajectory = curren… |
| `tools/implied.py` | B-only 가 실제로 상대 벳에 직면했을 때의 가격을 잰다. plan.py 는 수정하지 않는다. full_log 로 팟과 콜 비용을 재구성할 뿐이다. eq_delta 와 implied odds 는 다른 개념이므로 직접 연결하지 않는다. 여기서는 '즉… |
| `tools/invariants.py` | 불변식 검사 — '항상 참이어야 하는 것'을 단언한다. tools/regress.py 와 역할이 다르다. regress : 지문 비교. '동작이 바뀌었나'. 원래부터 틀린 것은 못 잡는다. invariants: 속성 단언. '이건 틀렸다'. 처음부터 … |
| `tools/l2_recount.py` | L2 원자료에서 L1 과 **같은 정의**로 flip 을 다시 센다. python3 tools/l2_recount.py rows55.jsonl.gz 읽기 전용. 새 시뮬레이션을 하지 않는다 — cf_axis_l2.py --rows 가 남긴 레코드만 읽… |
| `tools/l_s9_02_measure.py` | L-S9-02 impact measurement: hero-card-incompatible combos in hand-level counts. Read-only observation on the sealed baseline sim (tools/r2_b… |
| `tools/latent_trace.py` | infer_latent 해부 — 행동에서 잠재요인(study/aggro/exp)을 복원하는가. python3 tools/latent_trace.py **production 코드는 수정하지 않는다.** 순수 경로만 본다. 실제 latent → 행동 생성… |
| `tools/leave_behind_state_analyze.py` | Describe tournament-state signals on effective-all-in promotions. Read-only. No leave-behind threshold is chosen here. |
| `tools/log_baseline.py` | STEP 2(기록 계층) 전후 비교. production 코드를 수정하지 않는다. python3 tools/log_baseline.py <출력파일> 확인 대상 intent_src 의 표시 확률이 실제 반환 확률과 일치하는가 저항 상황에서 최초 의도와 … |
| `tools/logkeys.py` | intent 로그 키의 의미별 접근자. 읽기 전용. **OOP 에 단일 canonical key 는 없다.** 세 개가 서로 다른 것을 뜻한다. oop_field 현재 스트리트에서 내 뒤에 **행동 가능한 상대가 남아 있는가** oop_vs_aggr … |
| `tools/manual_following_hand_actions.json` |  |
| `tools/manual_hand4_actions.json` |  |
| `tools/manual_hand_actions.json` |  |
| `tools/manual_more_hands.json` |  |
| `tools/manual_next_hand_actions.json` |  |
| `tools/manual_one_hand.py` | Manual one-hand runner for ChatGPT-driven hero decisions. Reads manual action fixtures. Replays one fixed 100-player tournament hand from sc… |
| `tools/measure_f7b_blocker_consumers.py` | F7-B1C3 blocker consumer decomposition. Diagnostic only. Production behavior is returned unchanged. Source contract says: - blocker_score: a… |
| `tools/measure_f7b_blocker_factor_attribution.py` | F7-B1C5 exact blocker consumer attribution through isolated factors. Requires production helpers: PL._blocker_score_bluff_factor(blk) PL._bl… |
| `tools/measure_f7b_blocker_field.py` | F7-B1C: multiway blocker field-semantics shadow. Production behavior is unchanged. Current production collapses all opponent ranges into a u… |
| `tools/measure_f7b_blocker_joint.py` | F7-B1C6: same-scale joint multiway blocker-effect shadow. Production behavior is unchanged. Unlike the earlier direct field fold-probability… |
| `tools/measure_f7b_blocker_neutral.py` | F7-B1C4: neutralize blocker_score's multiplicative factor exactly. Diagnostic only. Production behavior is always returned. Correction to B1… |
| `tools/measure_f7b_blocker_representation.py` | F7-B blocker representation audit. Diagnostic only. Question: Does the perceived opponent range preserve hero-blocked combos long enough for… |
| `tools/measure_f7b_blocker_stale.py` | F7-B1C7 stale blocker judgment audit. Diagnostic only. Production behavior is unchanged. Current architecture: - make_plan computes blocker/… |
| `tools/measure_f7b_blocker_structure_full.py` | F7-B1C11 full paired replay for the blocker STRUCTURE-ONLY candidate. This is the trajectory companion to B1C10. Both worlds start from iden… |
| `tools/measure_f7b_blocker_structure_only.py` | F7-B1C10 direct attribution for blocker STRUCTURE-ONLY candidate. Production drives the tournament. For every PL.update_plan call, replay th… |
| `tools/measure_f7b_blocker_unified_candidate.py` | F7-B1C8 full paired replay of unified blocker-judgment candidate. Production files are not modified by this tool. Candidate architecture: 1)… |
| `tools/measure_f7b_blocker_unified_direct.py` | F7-B1C9 direct unified-blocker attribution on production states. Production drives the tournament. For every PL.update_plan call we replay t… |
| `tools/measure_f7b_empty_hu_pipeline.py` | F7-B1D3 trace HU empty opponent range to its construction stage. Diagnostic only. Production behavior is returned unchanged. B1D2 confirmed:… |
| `tools/measure_f7b_empty_hu_range.py` | F7-B1D2 HU empty-opponent-range provenance audit. Diagnostic only. Production behavior is always returned unchanged. B1D found every live in… |
| `tools/measure_f7b_empty_range_overlap_candidate.py` |  |
| `tools/measure_f7b_empty_range_posterior.py` | F7-B1D6 stochastic preflop posterior representation audit. Diagnostic only. Production behavior is unchanged. B1D3 showed that live HU empty… |
| `tools/measure_f7b_joint_rel.py` | F7-B1A: measure a joint-seat extension of relative_strength. Diagnostic only. Current production continues to use union relative_strength. F… |
| `tools/measure_f7b_multiway.py` | Measure F7-B1 union-collapse exposure without changing production policy. Wraps plan.update_plan during deterministic tournament fixtures an… |
| `tools/measure_f7b_nut_bluffmode.py` | F7-B1B2: shadow the *actual bluff_mode consumer* with worst-seat nut ownership. Production behavior is preserved exactly: - update_plan wrap… |
| `tools/measure_f7b_nut_consumers.py` | F7-B1B3: shadow every live nut-advantage strategy consumer. Production behavior is preserved. Consumers separated: A) make_plan: union nut a… |
| `tools/measure_f7b_nut_semantics.py` | F7-B1B2 nut-advantage semantics audit. Shadow only. No production strategy changes. Compares three meanings on the same live multiway decisi… |
| `tools/measure_f7b_partial_pools.py` | F7-B1D partial opponent-pool reachability audit. Diagnostic only. Production behavior is always returned unchanged. Current _normalize_opp_p… |
| `tools/measure_f7b_range_nut.py` | F7-B1B shadow measurement for multiway range/nut advantage. No production strategy is changed. Candidate semantics: - range advantage: curre… |
| `tools/measure_prefetch.py` | prefetch 가 실제로 대기 시간을 줄이는지 잰다 (읽기 전용). python3 tools/measure_prefetch.py --hands 8 --pauses 0,3,6,10 **의미 보존 검증(tools/verify_defer.py)이 통과한 … |
| `tools/measure_semantic_parity.py` |  |
| `tools/money_form_check.py` | 머니점프 미오픈 sizing/limp shadow 전용 요약. |
| `tools/money_jump_analyze.py` | 이미 수집한 money_jump_obs.jsonl을 단계/스택/자리/커버관계로 해부한다. 관측값만 읽는다. 전략 임계값을 만들거나 행동을 바꾸지 않는다. |
| `tools/money_jump_observe.py` | 머니점프 자연상태 관측. 행동 로직은 바꾸지 않고 Field를 실제로 진행하면서 session이 남긴 money_jump_obs만 수집한다. 예: python3 tools/money_jump_observe.py --entries 100 --rounds… |
| `tools/money_open_check.py` | 머니점프 미오픈 range intervention 전용 요약. |
| `tools/money_open_shadow_audit.py` | Read-only confirmatory audit for unopened money-jump size/limp shadows. |
| `tools/money_sizing_batch.py` | Interrupt-safe parallel runner for tools/money_sizing_sweep.py. This wrapper does not change the preregistered measurement. It runs the exis… |
| `tools/money_sizing_cf.py` | Paired one-hand counterfactual for money-open sizing. Natural baseline tournaments continue unchanged. For each qualifying unopened near-lad… |
| `tools/money_sizing_cf_batch.py` | Resumable two-worker runner for the preregistered money sizing CF. |
| `tools/money_sizing_sweep.py` | Multi-seed validation for unopened money-jump raise-size shadow. No behavior is changed. The tool runs natural-state tournaments, keeps only… |
| `tools/multiway_betfreq.py` | 멀티웨이 포스트플랍 벳 빈도(봇만, 같은 시드). 판정하지 않고 숫자만 낸다. python3 tools/multiway_betfreq.py [핸드수/시드] [시드...] [--json 파일] 기회(그 스트리트에서 아직 벳이 없을 때 그 자리의 첫 행동… |
| `tools/multiway_calibration.py` | 멀티웨이 벳 빈도 보정 측정(재실행용). 프리플랍 GTO 표가 바뀔 때마다 다시 돌린다. python3 tools/multiway_calibration.py [--hands 300] [--seeds 9100,9101,9102,9103] [--old] … |
| `tools/multiway_passivity_diag.py` | 멀티웨이(3인+) 무저항 첫 행동에서 탑페어·오버페어가 왜 체크하는지 기록(진단 전용, 행동 불변). python3 tools/multiway_passivity_diag.py 핸드수 시드 [--old] --jsonl 파일 multiway_betfreq… |
| `tools/multiway_passivity_report.py` | multiway_passivity_diag.py 기록 요약(진단 전용). python3 tools/multiway_passivity_report.py 파일... 밸류 사다리 구간(band)을 기록된 eq·rel 로 다시 계산한다(상대 읽기 보정 rd … |
| `tools/near_allin_audit.py` | Near-all-in sizing audit (read-only). 목적: 계산된 bet/raise가 올인은 아니지만 스택 대부분을 넣고 작은 잔여만 남기는 사례를 먼저 계측한다. production 행동은 바꾸지 않는다. 예: python3 tool… |
| `tools/near_allin_rows_analyze.py` | Analyze an existing near_allin_audit CSV without rerunning tournaments. Classifies the remaining near-all-in tail by the last sizing mechani… |
| `tools/p17_clock_context.cjs` | Supply the real dependency omitted by the unchanged isolated clock fixture. No mock replaces behavior or assertions; this loads the reposito… |
| `tools/path_test.py` | ⑦ — 축 서열이 경로의 어느 단계에서 생기는가. G1~G4 판별. python3 tools/path_test.py rows55b.jsonl.gz **측정 정의는 CF_DESIGN_PATH.md 2-0-1 ~ 2-0-4 에서 측정 전에 잠갔다** (커… |
| `tools/player_pilot.py` | ④ 파일럿 — fieldsim 으로 플레이어당 관측 표본이 얼마나 나오는지 잰다. python3 tools/player_pilot.py --entries 100 --hpl 12 --stack 30000 --seed 5000 **측정이 아니라 정찰이다.… |
| `tools/playtest_final_table_ui.py` | Play the real UI/API at a 100-entry tournament final table. This is an end-to-end wiring test, not a strategy test: - keep entries=100 / ITM… |
| `tools/postmetrics.py` | 포스트플랍 지표를 스트리트별로 잰다. python3 tools/postmetrics.py [핸드수] [포맷...] 구조를 고친 뒤 값이 실제로 어떻게 나오는지 보기 위한 도구다. 목표치가 정해지지 않았으므로 **판정하지 않고 숫자만 낸다.** |
| `tools/profile_hand.py` | 핸드 1회 처리의 실제 시간 구간을 잰다. 엔진을 수정하지 않고 monkeypatch 로만 건다. **별도 실행 폴더에서** (ui/tools/setup_run_dir.sh) T2_BOT_LOG=0 python3 <경로>/tools/profile_ha… |
| `tools/r2_baseline_sim.py` | Baseline max-skill field sim used to seal the R2 'before' behaviour. Baseline conditions (user rule): tilt 0, exploit / opponent adaptation … |
| `tools/r2_calloff_capture.py` | Read-only capture of all-in-facing preflop decisions on top of tools/r2_baseline_sim.py. Usage: python tools/r2_calloff_capture.py SEED (wri… |
| `tools/r2_calloff_paths.py` | R2 calloff: which quantity answers "call a first-in shove?" — measured on completed 9-max spots. Read-only. For the HoldemMath 9-max call-vs… |
| `tools/r2_compare_defend_reference.py` | R2-B: compare current defend output with the external reference chart summary. Read-only. Inputs: the reference summary JSON written by tool… |
| `tools/r2_gto_db_compare.py` | R2-B: compare current defend-derived values only against completed 9-max GTO DB spots. Read-only. Sources are read straight from the GTO DB … |
| `tools/r2_ordering_fidelity.py` | R2-A: does the pf_rank ordering reproduce each decision family's reference action set? Read-only. For every reference chart node and action … |
| `tools/r2_plot_defend.py` | R2-B figure: reference vs code (8-max / 9-max) realized defend and 3bet share by stack. |
| `tools/r2_reference_charts.py` | R2-B: summarize an external preflop chart set into defend/call/3bet/fold frequencies. Source (default): matthiola0/poker-hand-review gto-pre… |
| `tools/r2_vs3bet_probe.py` | R2-B: what the code does for an opener facing a heads-up 3bet (raise_level=2). Read-only. In production (plan.preflop_plan, single live rang… |
| `tools/reachability.py` | A5 reachability instrumentation. Production 코드를 바꾸지 않고 "있다"와 "실제로 살아 있다"를 분리해 센다. 각 probe는 같은 공용 schema를 낸다. eligible 모집단 entered 해당 함수/계층까지… |
| `tools/refresh_audit.py` | STEP 7 계측기 — 좌석 x 스트리트 단위로 갱신 정당성을 판정한다. python3 tools/refresh_audit.py <출력> 이전 계측기는 update_plan 호출 순서대로 이웃끼리 비교해서, **서로 다른 좌석의 레인지를 비교**하는 … |
| `tools/refresh_baseline.py` | STEP 7 전후 비교 — 같은 스트리트 안에서 레인지가 바뀔 때의 갱신. python3 tools/refresh_baseline.py <출력> 기록 update_plan 호출마다: 스트리트 / 보드 / 내·상대 레인지 해시 / 지표 / 호출 횟수 분… |
| `tools/regress_block_reach.py` | regress.py 의 지문 레시피에서 block 경로가 실제로 도달되는가. 읽기 전용. A5 수정(`plan.py:457` 의 `else:`)은 두 가지를 바꾼다. 1) block 선택이 머징 체인에 덮어써지지 않는다 2) block 선택 시 `sk… |
| `tools/replan_context_3arm.py` | A5 4-B: focused A6 replan provenance re-measurement for three fields. Keeps the original A6 board_changed/replan fixture and original paired… |
| `tools/replan_context_contract_check.py` | Fast post-fix contract check for revise_plan position context. This does not run tournament simulation. It verifies the two production wirin… |
| `tools/replan_provenance.py` | A6 replan input/provenance characterization. Production 코드를 바꾸지 않고, board_changed -> revise_plan -> make_plan 경로가 현재 decision context 대신 기본값… |
| `tools/repro_test.py` | 재현성 검증. **이후 모든 A/B 검증의 전제다.** python3 tools/repro_test.py seed 가 유실되면 실험 조건 자체가 깨진다. 실제로 `_load_field` 가 f.seed 를 복원하지 않아, 첫 step 이후 seed 가… |
| `tools/review.py` | 토너먼트 한 판을 사람이 읽는 형태로 되짚는다. **읽기 전용이다.** python3 tools/review.py review_2.jsonl --list python3 tools/review.py review_2.jsonl --hand 67 pytho… |
| `tools/review_p5_pr27_final.py` | P5 independent PR27 acceptance: frozen/current/partial BF into actual caller. Immutable production base 3c434b28046643ba54c04447951ad148ae6f… |
| `tools/review_p5_pr27_real_27_field.py` | Independent real 27-player 3-table frozen field -> P5 seed provenance test. This complements source-level epoch fixtures with actual HandRun… |
| `tools/river_trace.py` | 리버에서 `semibluff` 를 죽이는 **호출 지점**을 특정한다. 읽기 전용이다. python3 tools/river_trace.py 200 # 200핸드 python3 tools/river_trace.py 200 --seed 7 아카이브에는 중… |
| `tools/riverprobe2.py` | 리버 밸류 라인 계측 — value_2street 의 리버 사이즈 수정 전후 비교용. python3 tools/riverprobe2.py 같은 시드로 두 번 돌려 비교하는 것이 목적이므로 판정하지 않고 숫자만 낸다. |
| `tools/role_baseline.py` | STEP 6 전후 비교 — my_range 역할 매핑. production 미수정. python3 tools/role_baseline.py <출력> A 레인지 생성 pf_role / 사용된 role / my·opp 길이 B 판단 입력 nut_adv /… |
| `tools/run_verifier_manifest.py` | Run verifier scripts and record status (used to build CANONICAL_VERIFIER_MANIFEST). usage: python tools/run_verifier_manifest.py [--root DIR… |
| `tools/seed_power.py` | ④ 본 측정 시드 수 역산 — 이론식 + 클러스터 부트스트랩 교차검증. python3 tools/seed_power.py --seeds 5000-5007 **설계 기준 (결과를 보기 전에 고정한다)** ① 검정 단위 축당 **하나의** 주가설. 한 축… |
| `tools/sidefx.py` | 리버 수정의 부작용 점검 — 핸드 결과 수준의 광역 지표. python3 tools/sidefx.py 계획 층을 건드리면 팟 크기 / 쇼다운 빈도 / 탈락 속도가 같이 움직일 수 있다. 같은 시드로 수정 전후를 돌려 비교하는 것이 목적이라 판정하지 않… |
| `tools/step4_verify.py` | STEP 4 통합 검증 — 관측했던 결함 5종이 구조적으로 사라졌는가. python3 tools/step4_verify.py **같은 핸드를 재현하는 것이 아니다.** 시드를 잃어 #9/#54 등은 복원할 수 없다. '그 결함 조건이 새 코드에서 발생… |
| `tools/street_concept_granularity_audit.py` | Static inventory for street-concept granularity and obvious cross-wire gaps. |
| `tools/table_deviation_samples.py` | Table-baseline ± deviation samples (compute only; nothing consumes them). Plays a mixed-persona tournament with the persistent book, then fo… |
| `tools/tag_draws.py` | 최종 has_sd 블록 giveup 중 의심 48건의 개선 유형을 태깅한다. plan.py 는 수정하지 않는다. 홀카드 + 그 스트리트의 보드로 실제 드로우 구조를 판정할 뿐이다. |
| `tools/threshold_audit.py` | 추정 belief 의 분포와, 그 값에 걸린 절대 문턱을 함께 점검한다. python3 tools/threshold_audit.py 배경: bluff_mode 의 merged/polarized 가 실전에서 0건이었다. 원인은 `sizing_tell >… |
| `tools/timing_live_measure.py` | 사람 포함 테이블 실측(시간 규칙 ON) — 실제 UI 서버를 실시간으로 돌리고 HERO 를 자동으로 친다. 서버는 그대로다(봇 예정표·HERO 시계·타임뱅크·타임아웃 모두 실제 경로). 클라이언트는 브라우저가 하는 기다림만 재현한다: - HERO 액… |
| `tools/timing_runtime_report.py` | T4 측정: 시간 규칙(T2_TIMING_V1=enforce)으로 돌린 완주 trace 의 실제 분포. 목표값을 정하지 않는다(사용자 결정 §9-C). 지금 고정비용 모델과 v2 를 같은 핸드에서 비교만 한다. python tools/timing_ru… |
| `tools/timing_trace.py` | Decision trace for the bot-timing design, with tournament stage per hand. Same per-decision provenance as tools/beta_trace.py (preflop_plan … |
| `tools/trace_p17_final_baselines.py` | Read-only frozen comparison. Never invokes regress.save or changes policy. |
| `tools/trace_pf.py` | 프리플랍 한 핸드를 UTG 부터 좌석 단위로 따라간다. 어느 함수를 지나 어떤 값이 나왔는지만 찍는다. 판단은 안 한다. python3 tools/trace_pf.py [seed] [n_hands] |
| `tools/trap_baseline.py` | STEP 3 전후 비교 — trap 이 어떻게 표현되는가. production 미수정. python3 tools/trap_baseline.py <출력> 액션 해시(불변이어야 함)와, trap 이 등장한 핸드의 계획 표현을 함께 남긴다. |
| `tools/uncalled_regress_ab.py` | Fresh-process A/B for the uncalled-excess accounting change. Both arms include all earlier fixes on the current branch (including planned-al… |
| `tools/vclock_sim.py` | Virtual tournament clock: table-to-table deviation and compute budget (design data). Plays the current round-synchronous field (no hero) and… |
| `tools/verify_9max.py` | Fast structural verification for the 9-max migration. No tournament hands are simulated. This checks position ladders, format-driven field c… |
| `tools/verify_allin_raise_rights.py` | Targeted checks for raise rights once all remaining opponents are all-in. |
| `tools/verify_audit_order.py` | audit.py 의 스트리트 액션 순서 검사 D1~D6. audit 은 그 핸드에 실제로 있었던 포지션 집합의 정규 순서를 써야 한다. 8맥스 상수를 쓰면 9인 핸드의 UTG+2 가 기대 순서에서 빠져 정상 핸드에 거짓 '순서' 경보가 난다. D1 9… |
| `tools/verify_bluffcatch_street_split.py` | Verify semantic split of flop/turn bluffcatch skill with legacy identity. |
| `tools/verify_book_history_compact.py` | Compact recency history (L161 prerequisite): exact equivalence with the old full-snapshot history, legacy-book continuation, and size reduct… |
| `tools/verify_book_save_compact.py` | Tournament book save size / copy speed (UI per-action latency). E2 per-observer history cap (memory + 1) plays the identical tournament and … |
| `tools/verify_bugfix3.py` | Pre-beta bug fixes: showdown visibility, 3bettor role, two-pair contribution. S1 session.HandRun._finish observes showdown hands only after … |
| `tools/verify_button_rotation.py` | Tournament dealer/blind rotation regression. Checks the bug where Table.button was a compressed alive-list index: when a seat disappeared or… |
| `tools/verify_calc_noise_v3.py` | Verify Human Model v3 concept-specific calc error semantics. Stage 9 B4: the V3 semantics are the only production path (flag retired). The l… |
| `tools/verify_checkraise_street_split.py` | Verify semantic split of turn/river checkraise skill with legacy identity. |
| `tools/verify_closeout_a.py` | Stage 9 B1/B2 closeout group A — contract verifiers for A2 and A3. A2 persona.traits_of()['threebet'] skill input is pf_defend (a proxy: no … |
| `tools/verify_concept_prerequisites.py` | Verify concept difficulty, learning-support and hard-prerequisite caps. |
| `tools/verify_decay_profile.py` | 틸트 감쇠가 **자기 프로필**을 쓰는지 직접 검증한다 (읽기 전용). python3 tools/verify_decay_profile.py --entries 100 --hands 12 --seed 777 방법 dynamics.Tilt.on_hand_e… |
| `tools/verify_defend_semantic_cleanup.py` | Compare real pre-checkpoint defend policy with extracted pipeline (9-max first). |
| `tools/verify_defer.py` | 안 A(다른 테이블 진행 지연)가 동작을 보존하는지 검증한다. T2_BOT_LOG=2 python3 tools/verify_defer.py [--entries 100] [--hands 12] 같은 시드로 세 세션을 각각 **별도 임시 폴더**에서 돌려… |
| `tools/verify_effective_allin_v1.py` | Targeted checks for effective-all-in v1 classifier. |
| `tools/verify_exact_evaluator.py` | Compare direct best-five evaluation with the unchanged subset evaluator. |
| `tools/verify_f1_free_action.py` | Targeted structural verifier for F1 no-wager fixes. |
| `tools/verify_f2_checkthrough.py` | Targeted structural verifier for F2 check-through fixes. |
| `tools/verify_f3_checkraise_response.py` | Targeted structural verifier for F3 check-then-face-bet fixes. |
| `tools/verify_f4_facing_bet.py` | Targeted structural verifier for F4 direct facing-bet fixes. |
| `tools/verify_f5_backaction.py` | Targeted structural verifier for F5 postflop aggressor back-action fixes. |
| `tools/verify_f6_caller_backaction.py` | Targeted structural verifier for F6 caller back-action. |
| `tools/verify_f7_street_closure.py` | Targeted verifier for F7 postflop street-closure carry fixes. |
| `tools/verify_f7b_blocker_activation.py` | Verify production matches preregistered F7-B1C11 blocker structure target. |
| `tools/verify_f7b_defend_likelihood.py` | F7-B1D7: verify RNG-free defend likelihoods against live branch semantics. This is a targeted wiring verifier, not a balance test. For repre… |
| `tools/verify_f7b_defend_rewire.py` | F7-B1D7: exact behavior/RNG parity for the defend wiring refactor. Reference: git commit 5eb848c (the user-validated B1D7 likelihood-shadow … |
| `tools/verify_hand130_conditioned_posterior.py` | P8 action-conditional range invariants, replay weights and sampled equity. This compares an existing actor policy, not a solver. Original B3… |
| `tools/verify_hand130_mc_contract.py` | P9 HAND130 MC sample validity, provenance, and P5/P8 consumer contract. No simulated opponent equity is treated as exact population equity. … |
| `tools/verify_hand130_mc_sensitivity.py` | Independent-seed and built-in perceived-range sensitivity for HAND130. Archive stores only 288-combo COUNT/signature, not exact combo weight… |
| `tools/verify_human_model_v2.py` | Human Model v2 targeted verifier — GTO memory confidence + invariants A..G. python3 tools/verify_human_model_v2.py [--data 8max_mtt_matthiol… |
| `tools/verify_icm_fast.py` | Verify the 2..9-player exact-ICM fast path against historical recursion. |
| `tools/verify_limp_entry.py` | Reproduce HAND 19 and guard first-in limp entry without changing RNG count. |
| `tools/verify_limp_iso_split.py` | Verify semantic split of limp theory knowledge and isolation-raise skill. Phase 1: limp_theory - limp_theory_knowledge reads it; falls back … |
| `tools/verify_line_observations.py` | Exploit observations: lead / probe lines, their follow-up and showdown link. C1 session.line_spot_kind classification cases (lead / probe / … |
| `tools/verify_multiway_fix_hu_invariance.py` | 멀티웨이 밸류 문턱 수정 ②①(2026-10-31)이 헤즈업 판단을 바꾸지 않는지 확인. python3 tools/verify_multiway_fix_hu_invariance.py [핸드수] [시드] 1) 식 확인: multiway_value_thre… |
| `tools/verify_multiway_range_preservation.py` | Targeted verifier for per-opponent postflop range preservation. No simulation baseline is modified. This checks wiring/invariants only. |
| `tools/verify_observed_field.py` | 관찰 기반 필드(test3) — 통계 진행 테이블의 상태 불변식 검증(OBSERVED_FIELD_DESIGN §11.1·§11.2). python3 tools/verify_observed_field.py [fmt] [seed_day] [max_acti… |
| `tools/verify_oop_semantics.py` | 포스트플랍 포지션 술어와 그 행동 영향 검증. A1~A10 session.oop_field / oop_vs 의 정의 C1~C2 불변식 B2 line_bluff_prior 의 aggressor_pos_oop B1 옛 절대식 팔 vs 새 팔을 같은 입력에… |
| `tools/verify_p10_postflop_mc_unavailable.py` | P10 decision-consumer regression for PR27 MC None / zero / valid equity. |
| `tools/verify_p10_range_provenance.py` | P10 independent provenance routing: observed/neutral/legacy/empty/MC fallback. |
| `tools/verify_p11_c4_runtime.py` | P11 C4: original A6 fixture, true pre-fix boundary replay, and seeded live parity. No production coefficients, fallbacks, frozen baselines, … |
| `tools/verify_p13_bf_observer_likelihood.py` | P13/P8: impact of complete-field BF on action likelihood ON vs OFF. P8 observes actor decisions through a model, not true private actor skil… |
| `tools/verify_p13_complete_field_bf.py` | P13 exact-vs-empirical field BF: 5 of 8 / 8 of 8 / P5 actor tests. Fixtures are HAND130's stored public stack geometry. Synthetic .61 equity… |
| `tools/verify_p13_field_epoch_freshness.py` | P13/P8 regression: remote-only epoch drift and true frozen batch provenance. No tournament timing, RNG, payout, BF coefficients or card-poli… |
| `tools/verify_p13_parallel_epoch_lifetime.py` | P13/P15 whole-field observation, frozen lifetime, and real live2.finish audit. No policy/RNG/hand scheduling change: only controls and epoch… |
| `tools/verify_p13_runtime_provenance.py` | Runtime P13/P8/P9 integration: verify actual session plan seed provenance. Monkeypatch *only* the entry wrapper to observe the decision cont… |
| `tools/verify_p15_frozen_lifetime.py` | Independent P15 gate: released or clock-expired reference must not be attested. This intentionally fails PR24 75c6ee2d. Rerun unchanged on P… |
| `tools/verify_p15_pr27_origins.py` | PR27 read-only snapshot audit; compare exact PR27 runtime with audit branch. Source labels are independently observed call sites, not inject… |
| `tools/verify_p15_pr27_two_tables.py` | Audit-only: actual >=2 nonhero hands; retain all BF provenance in comparison. |
| `tools/verify_p17_c4_integration.py` |  |
| `tools/verify_p17_final_integration.py` | P17 exact-source integration gates. No production mutation or baseline writes. |
| `tools/verify_p17_late_break.py` | Independent real 99-bot admission across the existing 55-minute break. Keep a 60-second no-progress bound outside an independently verified … |
| `tools/verify_p17_test3_contract.py` | Independent divergent-history merge contract; original audits stay unchanged. |
| `tools/verify_p2_limped_pot.py` | Targeted verifier for P2 limped-pot fixes. No production state or baselines are modified. |
| `tools/verify_p3_first_open.py` | Targeted verifier for P3 first-open audit fixes. |
| `tools/verify_p4_vs_3bet.py` | Targeted structural verifier for P4 opener-facing-3bet fixes. |
| `tools/verify_p5_backaction.py` | Targeted verifier for P5 preflop back-action fixes. |
| `tools/verify_parallel_table_processes.py` | Other tables in parallel processes (UI worker) == sequential simultaneous play. P1 live2.compute_others_parallel on the same round-start dum… |
| `tools/verify_pf_threebet_split.py` | Verify semantic split of preflop 3-bet skill (pf_threebet) with legacy identity. Phase 1: traits_of()['threebet'] reads `pf_threebet`; gener… |
| `tools/verify_postflop_events.py` | Structural verification for canonical postflop action events. |
| `tools/verify_pr16_p5_provenance.py` | P5's independent PR16 blocker contract: verification AFTER P8 corrections. Original witness: P5 review commit 3f17b663; original reviewer sc… |
| `tools/verify_pr21_actor_bf_provenance.py` | P8 PR21 observed-actor BF provenance, isolated from P13 field-epoch work. Checks the value used in actor-policy likelihood matches the exact… |
| `tools/verify_pr24_p8_epoch_evidence_endtoend.py` | P8 / P13 exact epoch-data transport on PR24 + selective PR23 integration. Read real P13 Field/Hand.bf_details sources. Never manufacture epo… |
| `tools/verify_pr27_p8_27player_3table_epoch_range.py` | P8 independent immutable PR27 review: actual 27 players / 3 tables. Do not fabricate a remote observed epoch from a partial worker, convert … |
| `tools/verify_prefetch_determinism.py` | 프리페치 전제 검증: _load_field → step_others(settle=False) → _dump 가 field_dump 만으로 완전히 결정되는가, 그리고 그 결과를 히어로 테이블 결과와 합칠 수 있는가. T2_BOT_LOG=0 python3… |
| `tools/verify_preflop_temper_direction_v3.py` | Verify full-scale preflop temperament direction for Human Model v3. Stage 9 B4: the full-scale /5 direction is the only production path (fla… |
| `tools/verify_prelogic_execution_boundary.py` | Behavior-neutral F7-D judgment -> execution boundary gate. Runs real all-bot final-table hands and verifies that every observed bet/raise ca… |
| `tools/verify_prelogic_profile_boundary.py` | Behavior-neutral F7-C pre-logic profile boundary gate. |
| `tools/verify_range_read_semantics.py` | Compare real checkpoint functions, including RNG and mutated response state. Stage 9 B4 intentional changes (ledger "9단계 B4 통합") are exclude… |
| `tools/verify_range_read_split.py` | Verify phase-1 semantic split of range_read into three roles. range_reconstruction — narrowing the opponent range from actions (ranges.perce… |
| `tools/verify_read_range_semantics.py` | Regression checks for public preflop range reconstruction and read semantics. |
| `tools/verify_read_recency_v3.py` | Verify Human Model v3 opponent-memory recency semantics. No target poker frequency is fitted here. The tests establish that the existing obs… |
| `tools/verify_reaudit_semantic_extraction.py` | Behavior-identity check for the re-audit semantic extractions. Extractions (no numeric/threshold/RNG change intended): icm.players_behind_re… |
| `tools/verify_remaining_read_semantics.py` | Stage4: compare actual old consumers, not duplicated formulas. |
| `tools/verify_replan_contract.py` | make_plan 입력 계약: 최초 수립 경로 vs 보드변화 재계획 경로. plan.update_plan 은 계획을 두 경로로 만든다. first 이거나 state 가 없다 -> make_plan 을 직접 부른다 (플랍) 그 외 -> runner.re… |
| `tools/verify_review_reasoning.py` | Human-reasoning guards: labels, intended sizing, and limp backaction price. This checks model contracts, not whether a handcrafted order is … |
| `tools/verify_river_nuts_value.py` | Run with python3 tools/verify_river_nuts_value.py in the repository. Actual evaluator and response code; deterministic opponent continuation… |
| `tools/verify_scheduled_tournaments.py` | Isolated transaction, real-engine, cutoff, recovery and replay checks. |
| `tools/verify_semantic_cleanup.py` | Compare extracted semantic boundaries to the actual pre-refactor functions. No frozen baseline is updated. Full action/RNG captures are a se… |
| `tools/verify_settle_split.py` | step_others(settle=False) 분리가 동작을 보존하는지 검증한다. T2_BOT_LOG=0 python3 tools/verify_settle_split.py --entries 100 --hands 25 live2.finish 는 이미 s… |
| `tools/verify_showdown_muck_toggle.py` | The test showdown rule reveals survivors without revealing folded hands. |
| `tools/verify_stage9_semantic.py` | Stage 9 behaviour-identity check: pristine BASE checkout vs working tree. Runs one deterministic probe (randomised inputs, fixed seeds) in a… |
| `tools/verify_state_namespace.py` | 상태별 sidecar namespace 격리 검증 (A9-W). 읽기 전용. python3 tools/verify_state_namespace.py **저장소의 sidecar 파일을 만들거나 고치지 않는다.** 실제 실행이 필요한 검사는 `storag… |
| `tools/verify_stepothers_timing.py` | step_others 를 언제 돌리느냐가 결과를 바꾸는지 잰다. T2_BOT_LOG=0 python3 tools/verify_stepothers_timing.py --mode defer [--entries 100] [--hands 12] T2_BOT_… |
| `tools/verify_table_deviation.py` | reads.table_deviation: table-baseline ± deviation (compute only). U1 baseline pools the other table opponents (observer and target excluded)… |
| `tools/verify_tda_dead_button.py` | TDA dead-button / heads-up / table-balance position contract. |
| `tools/verify_tda_live_integration.py` | Integration checks for TDA blind anchors through live2 persistence/HandRun. Uses a temporary namespace and does not read/write the user's li… |
| `tools/verify_telemetry_wiring.py` | Verify whole-tournament telemetry captures real engine provenance without strategy changes. |
| `tools/verify_thin_value_flop_split.py` | Verify semantic split of flop thin value (thin_value_flop) with legacy identity. Phase 1: the meaning `thin_value_flop` is separated from th… |
| `tools/verify_tilt_divergence.py` | Tilt pid 격리 수정의 divergence 측정 드라이버 (읽기 전용). T2_BOT_LOG=2 python3 tools/verify_tilt_divergence.py run --entries 100 --seed 777 --cap 60 --out… |
| `tools/verify_tilt_isolation.py` | Tilt 상태의 소유 단위를 좌석에서 사람(pid)으로 바꾼 변경의 검증. **별도 실행 폴더에서** (ui/tools/setup_run_dir.sh) T2_BOT_LOG=2 python3 <경로>/tools/verify_tilt_isolation.p… |
| `tools/verify_timing_bank_recharge.py` | 타임뱅크 브레이크 충전(사용자 결정 2026-10-05) 검증. - 시작 60초(레이트 레지 동일), 브레이크(55분 플레이 → 5분 브레이크 진입)마다 +15초, 60초 초과 저장 안 함 - 레벨/핸드별 충전 없음(같은 플레이 창 안에서는 그대로) … |
| `tools/verify_timing_calloff_effort.py` | Disposition-aware heuristic calloff timing: strategy/RNG and context controls. |
| `tools/verify_timing_provenance.py` | T2 검증: 엔진이 직접 남긴 시간 모델용 결정 경계가 외부 hook 계측과 결정마다 같은가. 프리플랍: preflop_plan seed 의 pf_timing == timing_trace 의 pf_bound(hook 재계산) 포스트플랍 응답: plan… |
| `tools/verify_timing_strategy_invariance.py` | T3 검증: 시간 규칙은 엔진 결정을 바꾸지 않는다(타임아웃 적용 전 기준). 1. off vs record — R2 기준(시드 11·12, 60라운드) 다이제스트 동일. 2. off vs record — realistic 필드 짧은 완주 trace … |
| `tools/verify_tournament_telemetry.py` | End-to-end verification for whole-tournament telemetry. Runs real HandRun hands on an 18-player / 2-table field, builds one tournament round… |
| `tools/verify_trace_schema.py` | 결정 기록 스키마 계약 검사 (A7). 읽기 전용. python3 tools/verify_trace_schema.py python3 tools/verify_trace_schema.py --archives '*.jsonl' production 을 imp… |
| `tools/verify_uncalled_excess.py` | Targeted verification for contestable-pot / uncalled-excess semantics. |
| `tools/verify_uniform_ante.py` | Verify the equal-share ante and the single forced-bet posting order. Rules (runner.post_forced_bets is the one implementation): * the ante t… |
| `tools/verify_weighted_aggregate_transform.py` | W2/W3 weighted aggregates + transforms. Structural gate: 1) legacy list input remains exactly compatible with the pre-W2/W3 formulas; 2) wei… |
| `tools/verify_weighted_boundaries.py` | W4 weighted range boundaries/signatures/provenance gate. |
| `tools/verify_weighted_range_adapter.py` | W0 weighted-range representation / legacy-adapter contract. |
| `tools/verify_weighted_sampling.py` | W1 weighted sampling consumers: exact legacy parity + weighted direction. |
| `tools/wirecheck.py` | 개념이 **있어야 할 자리에** 배선됐는지 점검한다. python3 tools/wirecheck.py '어딘가에서 읽히는가'만 보면 부족하다. 그건 이미 통과하는데도 정작 그 개념이 필요한 판단에는 안 걸려 있을 수 있다. 그래서 개념마다 **읽혀야 … |

## docs (193개) — 과정 기록

지금 동작을 설명하는 문서는 `docs/design/` 으로 옮겼다(MONEY_GATE_COMPOSE, MULTIWAY_VALUE_THRESHOLD, PF_PERSONAL_LAYER, CALLOFF_TIMING, OBSERVED_FIELD, PUBLIC_CHART_PROVENANCE). 아래는 조사·보고·인계·스크린샷 같은 과정 기록이다. 계속 지켜야 할 결정은 `docs/DECISIONS.md` 에 옮겨 두었다.

| 경로 | 내용 |
|---|---|
| `docs/ARCH_V1.png` | (png, 356 KB) |
| `docs/EQREL_V1.png` | (png, 276 KB) |
| `docs/GTO_CONNECT_QUICK_REPORT_20261024.md` | GTO quick 기록 연결 검사 보고 (2026-10-24) — 작성: 코디네이터 세션(session_012qfUk9MsH6Hp2gBX6Q18sA). 사용자 승인(10-24): "연결성 검사를 제대로 하고 test3 에 반영". |
| `docs/GTO_CONNECT_S100_20261024.md` | 100bb 부모(s100) 연결 — 2026-10-24 — 계산: `claude/p100_parent_20261024` (session_01VrHS, 커밋 b7f32a35). 트리 p100 v1 = 60bb v2b 트리를 스택 99.89bb 로, |
| `docs/GTO_PRECISION_PRIORITY_20261030.md` | GTO 프리플랍 정밀 검사 준비 (2026-10-30) — 작성: session_01JQGBPL (코디네이터 session_012qfUk9 지시, 사용자 승인 10-30). **계산기는 한 번도 돌리지 않았다** — 기록 읽기, 계산 브랜치의 단계 보고 읽기, 봇 전용 대회 시뮬만. |
| `docs/ICM_DISCUSSION_REPLY_20261026.md` | ICM 논의 답변 (T2 → Gto제작1), 2026-10-26 — 이 문서는 docs/GTO_ICM_T2_DISCUSSION_20261026.md 에 대한 답변이다. 결정은 사용자가 내렸다. |
| `docs/MULTIWAY_PASSIVITY_DIAG_20261030.md` | 멀티웨이 소극성 진단 (2026-10-30) — 진단만, 동작 변경 없음 — 기준: test3 a090ddef(GTO 레인지 동기화 직후). 봇만, standard, 시드 9100–9103 × 300핸드. |
| `docs/UI_WORK_GITHUB_BASELINE.md` | UI Work GitHub Baseline — Updated: 2026-10-07 |
| `docs/beta/BETA_A_REPORT.md` | 베타 A 보고서 — 최고 숙련 단일 필드 — 기준 `1ac21231`(버그 수정 3건 후). 시드 11/12, 1,150핸드, 프리플랍 결정 10,196, 포스트플랍 결정 4,243. |
| `docs/beta/beta_a_flags.json` | (json, 62 KB) |
| `docs/beta/bot_timing_closeness_v2.png` | (png, 57 KB) |
| `docs/beta/bot_timing_design_sim.png` | (png, 112 KB) |
| `docs/beta/bot_timing_stage_tb.png` | (png, 118 KB) |
| `docs/beta/bot_timing_stage_tb_v3.png` | (png, 107 KB) |
| `docs/beta/table_deviation_samples.png` | (png, 148 KB) |
| `docs/beta/timing_box_clock.png` | (png, 648 KB) |
| `docs/beta/timing_first_hand_ring.png` | (png, 298 KB) |
| `docs/beta/timing_live_measure.png` | (png, 86 KB) |
| `docs/beta/timing_t4_runtime.png` | (png, 71 KB) |
| `docs/beta/timing_t5_t6_ui.png` | (png, 357 KB) |
| `docs/beta/vclock_break_budget.png` | (png, 55 KB) |
| `docs/handoff/COORDINATOR_HANDOFF_20261031.md` | GTO 코디네이터 인계 (2026-10-31) — 이 문서는 이전 코디네이터 세션(컨텍스트 소진)에서 새 코디네이터 세션으로 넘기는 인계 문서입니다. |
| `docs/handoff/GTO_HANDOFF_20261026.md` | GTO 작업 이어받기 (2026-10-26, 코디네이터 세션 session_012qfUk9 → 다른 계정) — UI(라운지 그림)는 제외. GTO 계산과 T2 연결만. 이 문서 하나로 시작하고, 자세한 건 아래 "읽을 문서"로 간다. |
| `docs/handoff/README.md` | 인계 문서 (기록) — 여기 문서는 **쓴 날짜 기준의 기록**이다. 지금 상태는 `docs/STATUS.md`, GTO 계산 현황은 `docs/GTO_FULLTREE_STATUS.md` 를 본다. |
| `docs/handoff/T2_ONLINE_APP_LOUNGE_HANDOFF_20261018.md` | T2 온라인 계정·안드로이드 앱·라운지 장면 인수인계 — 작성: 2026-10-18 · 작성 시점 저장소: 브랜치 `claude/t2-ui-changes-dobpqd`, 마지막 푸시 커밋 `beeb2f4f` |
| `docs/handoff/T2_T3_HANDOFF_20261010.md` | T2 / T3 포커 프로젝트 인수인계 — 작성: 2026-10-10 KST |
| `docs/handoff/connect_pf_sub10_20261031.json` | (json, 1769 KB) |
| `docs/handoff/connect_quick_20261024.json.gz` | (gz, 26 KB) |
| `docs/handoff/gto_precision_priority_20261030.json` | (json, 38 KB) |
| `docs/handoff/lobby_ui_wip_20261020.patch` | (patch, 17 KB) |
| `docs/lounge/lounge_0300.png` | (png, 580 KB) |
| `docs/lounge/lounge_0640.png` | (png, 582 KB) |
| `docs/lounge/lounge_1200.png` | (png, 549 KB) |
| `docs/lounge/lounge_1840.png` | (png, 588 KB) |
| `docs/lounge/lounge_2100.png` | (png, 583 KB) |
| `docs/lounge/lounge_plane_day.png` | (png, 575 KB) |
| `docs/lounge/lounge_plane_night.png` | (png, 617 KB) |
| `docs/semantic_audit/ACTION_STREAM_RECOVERY_20261009.md` | Action stream delay recovery (UI v85) — The supplied 15.666567-second Samsung Browser recording shows a river board, |
| `docs/semantic_audit/BROWSER_RESUME_REPRO_20261009.md` | Browser resume reproduction, 2026-10-09 KST — Baseline: test3 d1ff356 engine in a disposable preview, real backend, |
| `docs/semantic_audit/CANONICAL_VERIFIER_MANIFEST.json` | (json, 49 KB) |
| `docs/semantic_audit/CANONICAL_VERIFIER_MANIFEST.md` | CANONICAL_VERIFIER_MANIFEST — 검증 스크립트 기준을 하나로 정리한다. 스크립트를 합치지 않고 **무엇을 언제 돌리는지**만 통일한다. |
| `docs/semantic_audit/CONCEPT_FUNCTION_REGISTRY.csv` | (csv, 190 KB) |
| `docs/semantic_audit/CONCEPT_FUNCTION_REGISTRY.json` | (json, 329 KB) |
| `docs/semantic_audit/CONCEPT_FUNCTION_REGISTRY.md` | T2 개념 → 함수 레지스트리 — 감사 기준: `test 4b9d33d5f951fce4b292f6e6e79caaf141b106d2`. 정식 master와 배포 상태는 별도다. |
| `docs/semantic_audit/CONCEPT_GAPS_NEXT.md` | CONCEPT_GAPS_NEXT — 개념 정리에서 드러난, 아직 채우지 않은 개념과 지식 — 기준 Stage 11(`3c5d56d5` 이후). 사용자 요청으로 남기는 다음 단계(전략 지식 개선)의 출발 목록이다. |
| `docs/semantic_audit/CONCEPT_PREREQUISITE_DESIGN.md` | CONCEPT_PREREQUISITE_DESIGN — 기준: 2026-10-05 `test` |
| `docs/semantic_audit/CONCEPT_SPLIT_TODO.md` | CONCEPT_SPLIT_TODO — 기준: 2026-10-05 `test` |
| `docs/semantic_audit/CURRENT_ARCHITECTURE_AUDIT.md` | CURRENT_ARCHITECTURE_AUDIT — 기준은 test `4b9d33d5f951fce4b292f6e6e79caaf141b106d2`. master는 정식 코어 `8614f32d2293ddcc7442447fe569b87ab105c6ea`. “production wiring”은 이 Git tre… |
| `docs/semantic_audit/DOCUMENT_DRIFT.md` | DOCUMENT_DRIFT — 10 canonical 문서를 모두 읽고 실제 test code와 비교했다. MATCH 행도 남겨 검토 누락과 구분한다. 이 표는 감사 기준 checkpoint의 불일치이며 후속 문서 동기화 뒤에도 증거로 보존한다. 문서가 이상적 불변식을 선언한 경우 코드를 옳다고 바꾸어 … |
| `docs/semantic_audit/DUPLICATION_AND_OVERLOAD_LEDGER.md` | DUPLICATION_AND_OVERLOAD_LEDGER — 전략상 문제가 의심된다는 것과 이번에 행동을 바꾸어도 된다는 것은 다르다. 아래 판정은 의미 분리 목적이다. 변경이 필요한 threshold/skill distribution/EV model/visibility/memory lifecycle은 … |
| `docs/semantic_audit/FUNCTION_CALL_CENSUS.json` | (json, 2948 KB) |
| `docs/semantic_audit/HAND130_CALLOFF_P1_ROUTING_20261010.md` |  — HAND130 P1 price/ICM routing — scoped implementation |
| `docs/semantic_audit/HAND130_EXACT_TERMINAL_ICM_20261010.md` | HAND130 B37: terminal heads-up prize ICM at actual call price — The original eight seated stacks, seven-place payout table, antes, blind and |
| `docs/semantic_audit/HAND130_P5_FIX_REPORT_20261010.md` | P5 HAND130 B37 implementation and evidence report — 2026-10-10 — Branch: `chatgpt/hand130-calloff-audit-20261010`. |
| `docs/semantic_audit/HAND130_P5_TO_P8_P13_REVIEW_CONTRACT.md` | HAND130 B37 — P5 → P8/P13 review contract (NOT approved by departments) — Scope: feature branch `chatgpt/hand130-calloff-audit-20261010`. |
| `docs/semantic_audit/HAND130_P8_CONDITIONAL_RANGE_FOLLOWUP_20261010.md` | HAND130 P8 — action-conditioned opponent range follow-up (isolated) — **Branch:** `chatgpt/hand130-range-conditional-v1-20261010` |
| `docs/semantic_audit/HAND130_PART2_DERIVATION_AUDIT.md` | HAND130 / 파트 2 — 방어·콜오프 계산식 및 경험상수 도입 근거 감사 — - 관련 원본: `docs/handoff/T2_T3_HANDOFF_20261010.md` 부록 F (HAND 130) |
| `docs/semantic_audit/HAND130_PART2_VERIFY_RESULTS.md` | HAND130 Part2 후속 재현·회귀 검증 결과 — 2026-10-10 — - 저장소: `jiyul-git/t2`; 브랜치 `test3`. |
| `docs/semantic_audit/HAND130_PART2_W5_FOLLOWUP_CONTRACT.md` | HAND130 B37 — W5 불일치 해결·콜오프 데이터 계약 v1 — 검증 기준: `jiyul-git/t2` 브랜치 `test3`, 기존 분석 출발 HEAD `945758accf095c634e7a543da73d38160f8b00e2`. 대상은 HAND130 B37 LJ A♣K♥ vs BB 7.3442B… |
| `docs/semantic_audit/HAND99_REASONING_FIX_20261009.md` | HAND 99: premium continuation and intended sizing — Review baseline: `e6cc4618657e12853a12d61627ba19562612cb7b` (test3). |
| `docs/semantic_audit/HAND99_REASONING_VERIFICATION_20261009.json` | (json, 7 KB) |
| `docs/semantic_audit/KNOWLEDGE_COVERAGE_MATRIX.md` | KNOWLEDGE_COVERAGE_MATRIX — A=직접 수학·EV, B=learned/solver prior, C=인간 empirical 지식의 출처를 구별한다. 아래 “human”은 **구현된 경험칙**이며 검증된 최상위 플레이어 데이터/학습 파이프라인은 test 생산 경로에서 확인되지 않았다. G… |
| `docs/semantic_audit/LIMP_ADMISSION_FOLLOWUP_20261009.md` | Limp entry and admission follow-up, 2026-10-09 KST — Replayed archive 7595ca32f61c with its exact cards, profiles, stacks, reads, |
| `docs/semantic_audit/P13_COMPLETE_FIELD_BF_REVIEW_20261010.md` | P13 — Complete surviving-field BF guard (PR #16 baseline) — **Base:** `54e879863d7d1ef08a14079289f0822e6995b1e2` (PR #16); branch `chatgpt/p13-complete-field-bf-20261010`… |
| `docs/semantic_audit/P13_P15_PR26_FIELD_EPOCH_LIFETIME_20261010.md` | P13/P15 audit — complete-field BF and parallel worker epoch lifetime — **Base:** P8 PR #26 `0ce4ecd1ecc1e7221ea5a6f00e734aa32100d889`, including approved PR #23 actor BF … |
| `docs/semantic_audit/P16_FRESH_INSTALL_FIX_20261010.md` | 16번 신규 설치 시작 실패 수정 — 기준 생산 SHA: `3c434b28046643ba54c04447951ad148ae6f9c1c`. |
| `docs/semantic_audit/P17_C4_FINAL.md` | P17 C4 final integration review — Base PR31: 3f30cc82540dc6d69fbf22295f49da20194626a4 |
| `docs/semantic_audit/P17_TEST3_INTEGRATION.md` | P17 test3 divergent-history integration — Preserved test3: 2781cd547128a616424facedf60ef8654f99d775 |
| `docs/semantic_audit/P8_PR24_PR23_SELECTIVE_EPOCH_INTEGRATION_20261010.md` | P8 selective integration — PR24 field epoch and PR23 observed actor BF evidence — **Exact integration base:** PR #24 `75c6ee2db50a06a0f3141835f063695c26c6ebc7` (P13 field… |
| `docs/semantic_audit/PLAY_FEEDBACK_20261004.md` | 2026-10-04 플레이 피드백 반영 (test only) — 보고한 실행본: UI_SOURCE origin/master 62abf3f. 이번 변경 출발점: 3de478c5. |
| `docs/semantic_audit/RANGE_READ_CONSUMER_BOUNDARIES.md` | range_read의 소비 경계 — 3차 정리 — 기준 `33df2ee`. 기존 range_read 공급·분포·threshold·확률은 유지한다. 독립 skill 생성이나 학습 지식 추가는 없다. 함수 이름만 바꾼 것이 아니라 다음 계산 본문과 입출력을 분리했다. |
| `docs/semantic_audit/README.md` | T2 semantic audit — - [작업 진행 기록](WORK_STATUS.md) — 감사 브랜치·체크포인트·남은 작업 |
| `docs/semantic_audit/REFACTOR_AND_VERIFICATION.md` | REFACTOR_AND_VERIFICATION — 감사 baseline: `4b9d33d5f951fce4b292f6e6e79caaf141b106d2`. 감사 6종을 먼저 작성·보고한 뒤 아래 변경을 적용했다. 수치·threshold·probability·skill 분포·GTO 빈도 변경 없음. maste… |
| `docs/semantic_audit/SCHEDULED_TOURNAMENTS_V1.md` | 예약 토너먼트와 개인 칩 — V1 — 2026-10-05. 비-GTO 작업선 `test`, 작업 시작 기준 `cd2ee646`. |
| `docs/semantic_audit/SOURCE_MANIFEST.json` | (json, 83 KB) |
| `docs/semantic_audit/STREAM_WRITE_BOUND_20261009.md` | Bounded stream writes and B33 review — The v85 progress mailbox publishes an event before writing it to the stream, |
| `docs/semantic_audit/STREET_SEMANTIC_MATRIX.md` | STREET_SEMANTIC_MATRIX — 수정 전 기준. 모든 registry 행을 포함한다. `same`은 같은 poker question의 수식/데이터 producer 재사용이며 모든 street의 action 정책이 같다는 뜻이 아니다. `overloaded`는 다른 질문이 공용 함수/skill… |
| `docs/semantic_audit/STRUCTURAL_CONCEPT_REVIEW.md` | 기존 개념의 구조 일관성 재검토 — 확인 tree: `339c490f56694fbec80411b368d9ae6f9e5a3e35` (감사 checkpoint `968f10e`). 기존 ledger를 대체하지 않고, 플레이어가 묻는 질문을 기준으로 관련 구현을 비교한다. 아래 개선 이름은 제안이며 구현 완료… |
| `docs/semantic_audit/TIME_SYSTEM_DESIGN.md` | 온라인 토너먼트 시간 시스템 설계 (1차 — 감사 + 설계, 구현 없음) — 기준: 2026-10-05 `test` (`26ce1287`). 이 문서는 production 코드를 바꾸지 않는다. |
| `docs/semantic_audit/TIME_SYSTEM_IMPLEMENTATION_DESIGN.md` | 시간 시스템 구현 설계 — Action Clock · 누적 Time Bank · 봇 real/virtual timing — 기준: `test` `4a7ef517`(2026-10-05). 입력은 확정값만 쓴다. |
| `docs/semantic_audit/TOURNAMENT_STRUCTURE_ISSUES.md` | 토너먼트 구조 이슈 — 시간 모델·인간모델과 별개인 대회 구조 문제를 모은다. 여기 올라간 항목은 아직 고치지 않았다. |
| `docs/semantic_audit/UI_PLAY_REVIEW_20261009.md` | UI play review, 2026-10-09 KST — Reviewed the working-tree version of test3 published as 42f8261 in the actual |
| `docs/semantic_audit/VIRTUAL_CLOCK_DESIGN.md` | 가상 대회 시계 설계 (초안) — 목표: 히어로 핸드가 끝나면(결과·우승자·수거 모션 뒤) 바로 다음 핸드로 넘어간다. |
| `docs/semantic_audit/WORK_STATUS.md` | 감사 작업 진행 기록 — - 감사 전용 브랜치: `chatgpt/semantic-audit-20261002` |
| `docs/semantic_audit/completeness/COMPLETENESS_REPORT.md` | 재감사: 개념 등록부 completeness (2026-10-02) — 기준: `test` `63bd82d` (semantic-audit 4차까지 fast-forward 된 상태) + 이 작업의 semantic-only 추출 3건. |
| `docs/semantic_audit/completeness/SPAN_MAP.json` | (json, 64 KB) |
| `docs/semantic_audit/completeness/build_verifier_manifest.py` | (py, 10 KB) |
| `docs/semantic_audit/completeness/supplement.py` | (py, 116 KB) |
| `docs/semantic_audit/evidence/PERSONAL_INSTALLATION_V1.json` | (json, 4 KB) |
| `docs/semantic_audit/evidence/SCHEDULED_ADMISSION_FIX.json` | (json, 3 KB) |
| `docs/semantic_audit/evidence/SCHEDULED_TOURNAMENTS_V1.json` | (json, 3 KB) |
| `docs/semantic_audit/evidence/TIMING_LIVE_HUMAN_TABLE.json` | (json, 1 KB) |
| `docs/semantic_audit/evidence/TIMING_STAGE_300_REAL_V1.json` | (json, 42 KB) |
| `docs/semantic_audit/evidence/TIMING_STAGE_REAL.json` | (json, 15 KB) |
| `docs/semantic_audit/evidence/TIMING_STAGE_REAL_V2.json` | (json, 15 KB) |
| `docs/semantic_audit/evidence/TIMING_STAGE_REAL_V3.json` | (json, 15 KB) |
| `docs/semantic_audit/evidence/TIMING_STAGE_UNIFORM.json` | (json, 14 KB) |
| `docs/semantic_audit/evidence/TIMING_STAGE_UNIFORM_V2.json` | (json, 14 KB) |
| `docs/semantic_audit/evidence/TIMING_STAGE_UNIFORM_V3.json` | (json, 14 KB) |
| `docs/semantic_audit/evidence/TIMING_T4_RUNTIME.json` | (json, 3 KB) |
| `docs/semantic_audit/evidence/TIMING_T4_RUNTIME_300.json` | (json, 3 KB) |
| `docs/semantic_audit/evidence/TIMING_UI_MECH_ALIGNMENT.json` | (json, 0 KB) |
| `docs/semantic_audit/evidence/TOURNAMENT_DURATION_20261006.json` | (json, 21 KB) |
| `docs/semantic_audit/evidence/after_3000.json` | (json, 0 KB) |
| `docs/semantic_audit/evidence/after_3001.json` | (json, 0 KB) |
| `docs/semantic_audit/evidence/after_3002.json` | (json, 0 KB) |
| `docs/semantic_audit/evidence/after_3003.json` | (json, 0 KB) |
| `docs/semantic_audit/evidence/after_3004.json` | (json, 0 KB) |
| `docs/semantic_audit/evidence/after_3005.json` | (json, 0 KB) |
| `docs/semantic_audit/evidence/before_3000.json` | (json, 0 KB) |
| `docs/semantic_audit/evidence/before_3001.json` | (json, 0 KB) |
| `docs/semantic_audit/evidence/before_3002.json` | (json, 0 KB) |
| `docs/semantic_audit/evidence/before_3003.json` | (json, 0 KB) |
| `docs/semantic_audit/evidence/before_3004.json` | (json, 0 KB) |
| `docs/semantic_audit/evidence/before_3005.json` | (json, 0 KB) |
| `docs/semantic_audit/evidence/defend_stage2_3000.json` | (json, 0 KB) |
| `docs/semantic_audit/evidence/defend_stage2_3001.json` | (json, 0 KB) |
| `docs/semantic_audit/evidence/defend_stage2_3002.json` | (json, 0 KB) |
| `docs/semantic_audit/evidence/defend_stage2_3003.json` | (json, 0 KB) |
| `docs/semantic_audit/evidence/defend_stage2_3004.json` | (json, 0 KB) |
| `docs/semantic_audit/evidence/defend_stage2_3005.json` | (json, 0 KB) |
| `docs/semantic_audit/evidence/defend_stage2_parity.json` | (json, 2 KB) |
| `docs/semantic_audit/evidence/defend_stage2_targeted.json` | (json, 0 KB) |
| `docs/semantic_audit/evidence/existing_regression_before.txt` | (txt, 0 KB) |
| `docs/semantic_audit/evidence/f5_fixed_seed.json` | (json, 1 KB) |
| `docs/semantic_audit/evidence/live_after.json` | (json, 0 KB) |
| `docs/semantic_audit/evidence/live_before.json` | (json, 0 KB) |
| `docs/semantic_audit/evidence/master_test_code.diff` | (diff, 468 KB) |
| `docs/semantic_audit/evidence/master_test_diff_stat.txt` | (txt, 4 KB) |
| `docs/semantic_audit/evidence/range_read_stage3_3000.json` | (json, 0 KB) |
| `docs/semantic_audit/evidence/range_read_stage3_3001.json` | (json, 0 KB) |
| `docs/semantic_audit/evidence/range_read_stage3_3002.json` | (json, 0 KB) |
| `docs/semantic_audit/evidence/range_read_stage3_3003.json` | (json, 0 KB) |
| `docs/semantic_audit/evidence/range_read_stage3_3004.json` | (json, 0 KB) |
| `docs/semantic_audit/evidence/range_read_stage3_3005.json` | (json, 0 KB) |
| `docs/semantic_audit/evidence/range_read_stage3_parity.json` | (json, 1 KB) |
| `docs/semantic_audit/evidence/range_read_stage3_previous_defend.json` | (json, 0 KB) |
| `docs/semantic_audit/evidence/range_read_stage3_previous_semantic.json` | (json, 0 KB) |
| `docs/semantic_audit/evidence/range_read_stage3_targeted.json` | (json, 0 KB) |
| `docs/semantic_audit/evidence/read_stage4_3000.json` | (json, 0 KB) |
| `docs/semantic_audit/evidence/read_stage4_3001.json` | (json, 0 KB) |
| `docs/semantic_audit/evidence/read_stage4_3002.json` | (json, 0 KB) |
| `docs/semantic_audit/evidence/read_stage4_3003.json` | (json, 0 KB) |
| `docs/semantic_audit/evidence/read_stage4_3004.json` | (json, 0 KB) |
| `docs/semantic_audit/evidence/read_stage4_3005.json` | (json, 0 KB) |
| `docs/semantic_audit/evidence/read_stage4_functions.json` | (json, 0 KB) |
| `docs/semantic_audit/evidence/read_stage4_parity.json` | (json, 1 KB) |
| `docs/semantic_audit/evidence/read_stage4_verify_defend_semantic_cleanup.json` | (json, 0 KB) |
| `docs/semantic_audit/evidence/read_stage4_verify_range_read_semantics.json` | (json, 0 KB) |
| `docs/semantic_audit/evidence/read_stage4_verify_remaining_read_semantics.json` | (json, 0 KB) |
| `docs/semantic_audit/evidence/read_stage4_verify_semantic_cleanup.json` | (json, 0 KB) |
| `docs/semantic_audit/evidence/remote_refs_recheck.txt` | (txt, 0 KB) |
| `docs/semantic_audit/evidence/targeted.json` | (json, 0 KB) |
| `docs/semantic_audit/evidence/verifiers_after.json` | (json, 27 KB) |
| `docs/semantic_audit/evidence/verifiers_before.json` | (json, 27 KB) |
| `docs/semantic_audit/evidence/verifiers_reaudit_head.json` | (json, 11 KB) |
| `docs/semantic_audit/evidence/verifiers_reaudit_work.json` | (json, 11 KB) |
| `docs/semantic_audit/p16-install-evidence/baseline_py.log` | (log, 1 KB) |
| `docs/semantic_audit/p16-install-evidence/baseline_sh.log` | (log, 1 KB) |
| `docs/semantic_audit/p16-install-evidence/fresh_install.log` | (log, 10 KB) |
| `docs/semantic_audit/p16-install-evidence/legacy_ref.log` | (log, 1 KB) |
| `docs/semantic_audit/p16-install-evidence/mc.log` | (log, 0 KB) |
| `docs/semantic_audit/p16-install-evidence/paired.log` | (log, 0 KB) |
| `docs/semantic_audit/p16-install-evidence/posterior.log` | (log, 0 KB) |
| `docs/semantic_audit/p16-install-evidence/wallet.log` | (log, 3 KB) |
| `docs/semantic_audit/p17-integration-20261011/LOCAL_REVIEW.md` | P17 isolated final integration — release HOLD — Exact production base: `3c434b28046643ba54c04447951ad148ae6f9c1c`. |
| `docs/semantic_audit/p17-integration-20261011/baseline_action_transition_attribution.json` | (json, 1 KB) |
| `docs/semantic_audit/p17-integration-20261011/baseline_comparison_matrix.json` | (json, 9 KB) |
| `docs/semantic_audit/p17-integration-20261011/baseline_transition_attribution.json` | (json, 3 KB) |
| `docs/semantic_audit/p17-integration-20261011/selected_sources.json` | (json, 3 KB) |
| `docs/semantic_audit/r2/9MAX_DEFEND_BASELINE_TABLE.md` | B. 9MAX_DEFEND_BASELINE_TABLE — 현재 코드가 내는 9-max vs-open 디펜스 값 (동결) — 기준 커밋 `46a2070c1af4d4585c9ef00902de6405d98d4cef`. 생성: `python tools/r2_freeze_defend_baseline.py docs… |
| `docs/semantic_audit/r2/9MAX_DEFEND_REFERENCE_COMPARISON.md` | C. 9MAX_DEFEND_REFERENCE_COMPARISON — 기준 자료 대비 현재 디펜스 지식 (R2-B) — 기준 `test` `46a2070`. 읽기 전용 감사이며 production 숫자는 바꾸지 않았다. |
| `docs/semantic_audit/r2/CALLOFF_PATH_AUDIT.md` | B. CALLOFF_PATH_AUDIT — 올인 대면 콜 판단의 경로별 판단량 — 기준 `test` `d284a9e`. 읽기 전용이며 행동은 바꾸지 않았다. |
| `docs/semantic_audit/r2/PCT_CONSUMER_AUDIT.md` | A. PCT_CONSUMER_AUDIT — pf_rank/PCT 소비처 전수 감사 (R2-A) — 기준 `test` `46a2070`. 이 문서는 판정만 한다. production 숫자, 순서, 행동은 바꾸지 않았다. |
| `docs/semantic_audit/r2/PREFLOP_ORDERING_DUPLICATION.md` | C. PREFLOP_ORDERING_DUPLICATION — `PCT`(pf_rank) vs `bot._pf_score` — 기준 `test` `d284a9e`. 읽기 전용이며, 행동이 바뀌는 통합은 하지 않았다. |
| `docs/semantic_audit/r2/R2_BEFORE_BASELINE.md` | R2 before baseline — 행동 봉인 — R2 행동 변경의 기준점은 `test` **`46a2070c1af4d4585c9ef00902de6405d98d4cef`** 이다. |
| `docs/semantic_audit/r2/R2_CHANGE_PLAN.md` | D. R2_CHANGE_PLAN — 변경 계획 (미적용, 승인 대기) — 이 문서의 어떤 항목도 아직 코드에 반영하지 않았다. 계수, 표, 문턱, 액션 모두 그대로다. |
| `docs/semantic_audit/r2/R2_IMPLEMENTATION_PLAN.md` | D. R2_IMPLEMENTATION_PLAN — 구조 분리 / DB 근거 수정 / 보류 — 기준 `test` `d284a9e`. 이 문서의 어떤 항목도 아직 코드에 반영하지 않았다. 승인을 기다린다. |
| `docs/semantic_audit/r2/R2_QUANTITY_SEPARATION.md` | A. R2_QUANTITY_SEPARATION — PCT 소비처별로 실제 필요한 판단량 — 기준 `test` `d284a9e`. 읽기 전용이며 행동 변화는 없다. |
| `docs/semantic_audit/r2/calloff_path_tally.json` | (json, 49 KB) |
| `docs/semantic_audit/r2/calloff_paths_vs_db.json` | (json, 21 KB) |
| `docs/semantic_audit/r2/covering_stack_vs_shove.json` | (json, 3 KB) |
| `docs/semantic_audit/r2/defend_baseline_46a2070.json` | (json, 200 KB) |
| `docs/semantic_audit/r2/defend_reference_comparison.json` | (json, 62 KB) |
| `docs/semantic_audit/r2/defend_vs_reference.png` | (png, 201 KB) |
| `docs/semantic_audit/r2/eq_vs_random_169.json` | (json, 2 KB) |
| `docs/semantic_audit/r2/gto_db_9max_comparison.json` | (json, 51 KB) |
| `docs/semantic_audit/r2/ordering_fidelity.json` | (json, 53 KB) |
| `docs/semantic_audit/r2/reference_8max_summary.json` | (json, 473 KB) |
| `docs/semantic_audit/r2/vs3bet_probe.json` | (json, 12 KB) |
| `docs/semantic_audit/stage9/L_S9_02_HERO_CARD_COUNTING.md` | L-S9-02 — 복원 상대 레인지의 hero 카드 콤보와 '개수/질량' 소비처 — 기준: 9단계 B3. 이 문서는 추적과 영향 측정이다. **코드는 고치지 않았다.** |
| `docs/semantic_audit/stage9/STAGE9_TRIAGE.md` | STAGE9_TRIAGE — 9단계 semantic-only refactor 잔여 분류 — 원 계획 9단계(행동 보존 SPLIT/MERGE/RENAME)의 잔여를 ledger 전 항목(149)에서 분류했다. 생성: `python docs/semantic_audit/stage9/build_triage.py… |
| `docs/semantic_audit/stage9/build_triage.py` | (py, 15 KB) |

| `docs/design/PROJECT.md` | t2 PROJECT — 2026-10-10 기준 상태·브랜치 계약(이후 `docs/STATUS.md`·`README.md`·`docs/DECISIONS.md` 가 대신함) |
| `ui/tools/verify_installation_paired_behavior.py` | Compare actual field actions/state against the exact production base. (P17 배포 기준 커밋 비교용, 인자 필요) |
| `ui/tools/verify_original_install_failure.py` | Reproduce P17's exact production-base packaging failure, not a simulated import. (P17 배포 기준 커밋 비교용, 인자 필요) |

## 화면(UI) 검사기 (2026-12-01, 사용자 결정: 화면은 자동 검사 대신 스크린샷으로 직접 판단)

| 경로 | 무엇이었나 |
|---|---|
| `ui/tools/verify_lounge_behavior.js` | docs/LOUNGE_SCENE_DESIGN.md 7.5 / 7.7: invariants over 24 simulated hours, several seeds, two clip sets (the old programmatic placeholders, kept as te |
| `ui/tools/verify_lounge_board.js` | docs/LOUNGE_SCENE_DESIGN.md 9 Independent FNV-1a check against known vectors. Status mapping.  |
| `ui/tools/verify_lounge_lighting.js` | docs/LOUNGE_SCENE_DESIGN.md 8.1: exact key values, interpolation, clamping, CSS variables. Table text of the design doc, restated independently of lig |
| `ui/tools/verify_lounge_location.js` | docs/LOUNGE_SCENE_DESIGN.md 5.3 Time zone table: required zones are present and plausible. 1. Start: time zone, no prompt, no permission query.  |
| `ui/tools/verify_lounge_sun.js` | docs/LOUNGE_SCENE_DESIGN.md 5.1 reference values. Scan a local day minute by minute for sunrise/sunset (-0.833 deg) and the maximum. Spot checks, Seou |
| `ui/tools/verify_lounge_weather.js` | docs/LOUNGE_SCENE_DESIGN.md 13-14: weather.js (code mapping, cache, failures, rounding, off switch, polling), the cloud factor of the lighting, the ra |
| `ui/tools/verify_lounge_assets.py` | !/usr/bin/env python3 Self-test for the lounge placeholder generator and asset checker (design doc 6.4-6.5, step 5).   |
| `ui/tools/lounge_check_assets.py` | !/usr/bin/env python3 Asset contract check for the lobby lounge scene (docs/LOUNGE_SCENE_DESIGN.md 6.4).   |
| `ui/tools/lounge_make_placeholders.py` | !/usr/bin/env python3 Placeholder art for the lobby lounge scene (docs/LOUNGE_SCENE_DESIGN.md 6.5).   |
| `ui/tools/lounge_placeholder_manifests.json` |  |
| `ui/tools/verify_menu_rank_swipe.js` | Short slow drag snaps back; fast flick commits; cancellation never commits.  |
| `tools/verify_ui_tournament_panel.py` | !/usr/bin/env python3 UI tournament-info / standings drawer wiring checks.   |
| `.github/workflows/lounge-scene.yml` | Lobby lounge scene (docs/LOUNGE_SCENE_DESIGN.md): sun/lighting/location/board/behaviour tests, asset contract check and the checker's own self-test. R |
