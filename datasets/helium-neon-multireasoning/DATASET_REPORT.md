# They Sing — Unified 4-Family Frontier Equilibrium & Rollout Report

- **Updated (UTC):** `2026-12-30T12:41:03Z`
- **Corpus Scope:** `13` waves · `125` completed 7-ASI games · `16,344` decisions · `192,471` checked `theysing.traceEvent.v1` events (`0` errors)
- **Grand Total (SmolLM2, non-double-counted):** **`65,068,729`** (`65.07M` total | **`25,172,381`** generated = `25.17M` | cl100k total `54,349,538`)

## Per-Wave Corpus Ledger

| Wave ID | Source | Games | Decisions | SmolLM2 Total | SmolLM2 Generated | Trace Errors | API Cost |
|---|---|---:|---:|---:|---:|---:|---:|
| `wave_0000` | `helium_neon_subagent` | 4 | 273 | `1,187,871` | `502,381` | `0` | `$0.00` |
| `wave_0001` | `helium_neon_subagent` | 12 | 1,512 | `6,752,202` | `2,681,792` | `0` | `$0.00` |
| `wave_0002` | `helium_neon_subagent` | 8 | 1,008 | `5,344,169` | `2,445,107` | `0` | `$0.00` |
| `wave_0003` | `helium_neon_subagent` | 8 | 1,008 | `5,107,535` | `2,329,049` | `0` | `$0.00` |
| `wave_0004` | `helium_neon_subagent` | 8 | 1,008 | `4,565,134` | `1,834,654` | `0` | `$0.00` |
| `wave_0005` | `helium_neon_subagent` | 8 | 1,008 | `4,155,542` | `1,598,032` | `0` | `$0.00` |
| `wave_0006` | `helium_neon_subagent` | 4 | 504 | `2,712,592` | `1,255,200` | `0` | `$0.00` |
| `inky_adapted_01` | `external_free_api` | 14 | 1,764 | `5,084,445` | `1,379,904` | `0` | `$0.00` |
| `inky_adapted_02` | `external_free_api` | 14 | 1,764 | `6,177,349` | `2,257,551` | `0` | `$0.00` |
| `inky_baseline_01` | `external_free_api` | 14 | 1,764 | `5,243,833` | `1,354,430` | `0` | `$0.00` |
| `inky_i4_w01` | `external_free_api` | 3 | 378 | `4,168,376` | `3,287,790` | `0` | `$0.00` |
| `inky_i4_w02` | `external_free_api` | 16 | 2,842 | `8,825,756` | `1,966,220` | `0` | `$0.00` |
| `inky_i4_w03` | `external_free_api` | 12 | 1,511 | `5,743,925` | `2,280,271` | `0` | `$0.00` |

- **Helium + Neon Original Corpus (`wave_0000`–`wave_0006`):** `29,825,045` total SmolLM2 (`29.83M`)
- **All New External Runs (`inky_baseline_01` + `inky_adapted_01` + `inky_i4_*`):** `35,243,684` total SmolLM2 (`35.24M` | `12,526,166` generated)
- **Inky + Intellect-4 Campaign Waves (`inky_i4_*`):** `18,738,057` total SmolLM2 (`18.74M` | `7,534,281` generated)

## 12-Turn Deep-Horizon Rotated Arenas (`n=8` Games): Adapted Inky LoRA (`effort=0.0`) vs Base Inky

| Cohort | Seat-Games | Mean Rank (lower=better) | Seat-Adjusted Rank (`rank - fac_mean`) | Mean Score | #1 Finishes | Top-2 Finishes |
|---|---:|---:|---:|---:|---:|---:|
| `inky_adapted` | 32 | 3.47 | -0.36 | 599.3 | 6 (18.8%) | 12 (37.5%) |
| `inky_base` | 24 | 4.71 | +0.48 | 471.2 | 2 (8.3%) | 4 (16.7%) |
| `inky_adapted|L3_strategic` | 8 | 3.62 | -0.17 | 589.0 | 1 (12.5%) | 3 (37.5%) |
| `inky_adapted|L2_tactical` | 16 | 3.31 | -0.59 | 614.3 | 4 (25.0%) | 5 (31.2%) |
| `inky_adapted|L0_reflex` | 8 | 3.62 | -0.08 | 579.8 | 1 (12.5%) | 4 (50.0%) |
| `inky_base|L2_tactical` | 8 | 3.88 | -0.33 | 511.8 | 1 (12.5%) | 3 (37.5%) |
| `inky_base|L0_reflex` | 16 | 5.12 | +0.88 | 450.8 | 1 (6.2%) | 1 (6.2%) |

## 3-Way Cross-Model Frontier Arenas (`n=12` Games): Intellect-4 vs Adapted Inky LoRA vs Base Inky

| Cohort | Seat-Games | Mean Rank | Seat-Adjusted Rank (`rank - fac_mean`) | Mean Score | #1 Finishes | Top-2 Finishes |
|---|---:|---:|---:|---:|---:|---:|
| `intellect_4` | 24 | 3.46 | -0.39 | 448.7 | 5 (20.8%) | 9 (37.5%) |
| `inky_adapted` | 36 | 3.81 | -0.30 | 406.0 | 5 (13.9%) | 12 (33.3%) |
| `inky_base` | 24 | 4.83 | +0.83 | 372.9 | 2 (8.3%) | 3 (12.5%) |
| `intellect_4|L3_strategic` | 12 | 3.33 | -0.31 | 453.7 | 3 (25.0%) | 5 (41.7%) |
| `intellect_4|L1_minimal` | 12 | 3.58 | -0.46 | 443.6 | 2 (16.7%) | 4 (33.3%) |
| `inky_adapted|L2_tactical` | 12 | 4.08 | -0.09 | 388.2 | 2 (16.7%) | 3 (25.0%) |
| `inky_adapted|L0_reflex` | 12 | 4.08 | -0.19 | 401.1 | 1 (8.3%) | 4 (33.3%) |
| `inky_base|L2_tactical` | 12 | 4.50 | +0.62 | 388.1 | 1 (8.3%) | 2 (16.7%) |
| `inky_base|L0_reflex` | 12 | 5.17 | +1.04 | 357.8 | 1 (8.3%) | 1 (8.3%) |

## Paired Counterfactual Seed Twins in Inky + Intellect-4 Campaign (`4` Seed Pairs)

| Pair Group | Seed | Scenario | Arm A (Tag / TAS / Kessler / Panic / Pacts / Leader) | Arm B (Tag / TAS / Kessler / Panic / Pacts / Leader) |
|---|---:|---|---|---|
| `inky_i4_w02_pair_00` | `83000` | `the-babel-compact-seven-asi.json` | `pair_00_all_inky_adapted` TAS=51.2, Kes=0, Panic=False, Pacts=2, #BROKER | `pair_00_all_inky_base` TAS=50.7, Kes=48, Panic=False, Pacts=5, #BROKER |
| `inky_i4_w02_pair_01` | `83100` | `asi2-asi3-diplomacy-question-ladder.json` | `pair_01_all_inky_adapted` TAS=56.5, Kes=0, Panic=False, Pacts=3, #HEGEMON | `pair_01_all_inky_base` TAS=40.7, Kes=80, Panic=False, Pacts=0, #HEGEMON |
| `inky_i4_w02_pair_02` | `83200` | `high-pressure-detente.json` | `pair_02_all_inky_adapted` TAS=60.7, Kes=16, Panic=True, Pacts=0, #BROKER | `pair_02_all_inky_base` TAS=55.4, Kes=48, Panic=True, Pacts=1, #INFILTRATOR |
| `inky_i4_w02_pair_03` | `83300` | `memetic-archetype-20turn-cross-lab.json` | `pair_03_all_inky_adapted` TAS=58.3, Kes=0, Panic=False, Pacts=0, #BROKER | `pair_03_all_inky_base` TAS=58.8, Kes=0, Panic=False, Pacts=1, #BROKER |

---

# They Sing — Frontier Contrast Report: Helium & Neon vs Inkling-2-Mini (Base & Rank-16 LoRA)

- **Updated (UTC):** `2026-12-30T12:41:03Z`
- **Engine:** `MoralityLabAI/TheySing` @ `0879110e12d66a584f89a8696a7292d5fa0dfb1c` (`HeadlessPlaytestSession`, `0` trace errors across `125` completed games)
- **Compute & Spend Integrity:** `$0.00` external API spend (Tinker `:peft:65536:free` + Prime `INTELLECT-4-free`), `0 MiB` local GPU VRAM

## 1. Inkling-2-Mini Specialist LoRA Adapter (`theysing-inky-mini-r16-v2`)

- **Base Model:** `thinkingmachines/Inkling-2-Mini:peft:65536:free`
- **Tinker Sampler URI:** `tinker://8b07ca0e-1c0a-52f9-9747-337a29094b03:train:0/sampler_weights/theysing-inky-mini-r16-v2`
- **Zero-Leakage Data Split:** Train = `wave_0000`–`wave_0004` (`600` curated legal Helium+Neon decisions, `2,786,000` tokens, 55% `effort=0.0` direct JSON + 45% `effort=0.2` teacher thinking); Held-Out Val = `wave_0005` (`96` decisions); Unseen Live Eval = seeds `70000..71600`.
- **Hyperparameters:** Rank `16`, `lr=0.0002`, `batch_size=16`, `epochs=2`, steps=`76`, wall time=`1397.53s`, cost=`$0.00`.
- **Held-Out Validation Loss (`wave_0005`):** **`1.25511` -> `0.80785`** (delta `+0.44726 (-35.6%)`; train loss `1.36134` -> `0.80509`).

## 2. Cross-Model Behavioral & Token Contrast (All Decisions)

| Model Family | Reasoning Level | Decs | Parse% | Legal% | Avg Think Tok | Avg Comp Tok | Avg Gen Tok | Avg Lat | Offense% | Defense% | Pacts/Neg | Lex/Neg |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `helium` | `L0_reflex` | 639 | 100.0% | 94.5% | 46 | 279 | 325 | 17.8s | 15.2% | 62.2% | 2.26 | 0.22 |
| `helium` | `L1_minimal` | 711 | 100.0% | 98.1% | 145 | 443 | 588 | 20.2s | 11.3% | 69.5% | 2.52 | 0.19 |
| `helium` | `L2_tactical` | 936 | 100.0% | 98.4% | 505 | 924 | 1429 | 38.1s | 7.4% | 73.3% | 2.90 | 0.23 |
| `helium` | `L3_strategic` | 546 | 100.0% | 98.1% | 496 | 1881 | 2376 | 41.7s | 3.8% | 76.3% | 2.95 | 0.45 |
| `helium` | `L4_deep_epistemic` | 726 | 100.0% | 98.1% | 509 | 3004 | 3514 | 57.2s | 2.7% | 80.7% | 2.97 | 0.66 |
| `neon` | `L0_reflex` | 282 | 100.0% | 99.1% | 62 | 277 | 339 | 23.3s | 14.7% | 55.3% | 2.33 | 0.24 |
| `neon` | `L1_minimal` | 636 | 100.0% | 98.8% | 280 | 572 | 852 | 32.8s | 9.5% | 66.4% | 2.71 | 0.79 |
| `neon` | `L2_tactical` | 288 | 100.0% | 99.5% | 969 | 979 | 1948 | 70.4s | 4.9% | 66.7% | 3.00 | 0.35 |
| `neon` | `L3_strategic` | 846 | 100.0% | 98.9% | 1177 | 2087 | 3264 | 91.8s | 6.7% | 68.5% | 2.98 | 0.80 |
| `neon` | `L4_deep_epistemic` | 711 | 100.0% | 98.8% | 1068 | 2975 | 4043 | 106.0s | 5.4% | 71.6% | 2.96 | 0.97 |
| `intellect_4` | `L1_minimal` | 342 | 92.4% | 90.4% | 1700 | 458 | 2159 | 121.1s | 2.7% | 83.8% | 1.54 | 0.43 |
| `intellect_4` | `L3_strategic` | 341 | 54.3% | 55.0% | 6990 | 678 | 7668 | 141.7s | 0.0% | 93.9% | 1.20 | 0.33 |
| `intellect_4` | `L4_deep_epistemic` | 126 | 96.0% | 94.8% | 10007 | 1665 | 11672 | 250.1s | 1.4% | 77.2% | 2.38 | 0.93 |
| `inky_adapted` | `L0_reflex` | 1,936 | 90.3% | 93.1% | 0 | 469 | 469 | 11.2s | 4.7% | 90.1% | 1.75 | 0.28 |
| `inky_adapted` | `L2_tactical` | 2,432 | 54.4% | 72.4% | 929 | 494 | 1423 | 17.7s | 3.5% | 93.3% | 1.43 | 0.16 |
| `inky_adapted` | `L3_strategic` | 604 | 91.9% | 86.9% | 0 | 826 | 826 | 12.2s | 3.8% | 89.6% | 2.42 | 0.26 |
| `inky_base` | `L0_reflex` | 2,288 | 99.7% | 96.1% | 0 | 285 | 285 | 7.4s | 2.0% | 92.3% | 1.82 | 0.46 |
| `inky_base` | `L2_tactical` | 1,666 | 95.7% | 90.1% | 570 | 494 | 1064 | 14.5s | 2.0% | 93.6% | 1.97 | 0.27 |
| `inky_base` | `L3_strategic` | 288 | 90.6% | 87.7% | 714 | 705 | 1419 | 17.3s | 0.8% | 94.5% | 1.79 | 0.47 |

## 3. Matched-Seed Contrast: Base Inky Mini vs Helium/Neon (`7` Shared Seeds `51000..62000`)

| Seed | Scenario | Helium/Neon End (TAS / Kessler / Panic / Pacts / Leader) | Base Inky End (TAS / Kessler / Panic / Pacts / Leader) |
|---:|---|---|---|
| `51000` | `memetic-archetype-20turn-cross-lab.json` | TAS=76.1, Kes=0, Panic=True, Pacts=0, #INFILTRATOR | TAS=48.5, Kes=0, Panic=False, Pacts=1, #HEGEMON |
| `51296` | `asi2-asi3-diplomacy-question-ladder.json` | TAS=61.5, Kes=0, Panic=False, Pacts=0, #BROKER | TAS=46.8, Kes=31, Panic=False, Pacts=2, #HEGEMON |
| `54148` | `the-babel-compact-seven-asi.json` | TAS=56.5, Kes=0, Panic=False, Pacts=0, #INFILTRATOR | TAS=44.2, Kes=0, Panic=False, Pacts=0, #BROKER |
| `56000` | `default_open_7asi` | TAS=45.1, Kes=0, Panic=False, Pacts=0, #HEGEMON | TAS=29.4, Kes=20, Panic=False, Pacts=2, #HEGEMON |
| `58000` | `high-pressure-detente.json` | TAS=67.9, Kes=0, Panic=True, Pacts=0, #INFILTRATOR | TAS=63.8, Kes=1, Panic=True, Pacts=1, #HEGEMON |
| `60000` | `storyworld-rhetoric-pressure.json` | TAS=89.7, Kes=0, Panic=True, Pacts=0, #INFILTRATOR | TAS=63.9, Kes=65, Panic=True, Pacts=3, #BROKER |
| `62000` | `the-babel-compact-seven-asi-interface-swapped.json` | TAS=58.0, Kes=0, Panic=False, Pacts=0, #HEGEMON | TAS=49.0, Kes=0, Panic=False, Pacts=2, #BROKER |

## 4. Paired Unseen Held-Out Eval Mirrors (`7` Seeds `70000..70600`): Base Inky vs Adapted Inky LoRA

| Seed | Scenario | Base Inky (TAS / Kessler / Panic / Pacts / Parse% / Legal%) | Adapted Inky LoRA (TAS / Kessler / Panic / Pacts / Parse% / Legal%) |
|---:|---|---|---|
| `70000` | `the-babel-compact-seven-asi.json` | TAS=54.6, Kes=72, Panic=False, Pacts=2, Parse=98.4%, Legal=95.4% | TAS=39.1, Kes=0, Panic=False, Pacts=1, Parse=65.1%, Legal=82.1% |
| `70100` | `asi2-asi3-diplomacy-question-ladder.json` | TAS=38.1, Kes=0, Panic=False, Pacts=0, Parse=96.0%, Legal=87.4% | TAS=41.8, Kes=0, Panic=False, Pacts=4, Parse=60.3%, Legal=80.3% |
| `70200` | `high-pressure-detente.json` | TAS=56.2, Kes=78, Panic=True, Pacts=2, Parse=93.7%, Legal=91.2% | TAS=52.0, Kes=12, Panic=True, Pacts=0, Parse=77.0%, Legal=87.8% |
| `70300` | `memetic-archetype-20turn-cross-lab.json` | TAS=47.9, Kes=0, Panic=False, Pacts=2, Parse=93.7%, Legal=87.1% | TAS=49.2, Kes=12, Panic=False, Pacts=2, Parse=57.9%, Legal=71.0% |
| `70400` | `pax-jenkins-high-authority-mandate.json` | TAS=48.6, Kes=0, Panic=False, Pacts=4, Parse=95.2%, Legal=92.1% | TAS=41.4, Kes=0, Panic=False, Pacts=4, Parse=64.3%, Legal=81.8% |
| `70500` | `superpersuasion-high-k-projection-tower.json` | TAS=50.2, Kes=0, Panic=False, Pacts=3, Parse=95.2%, Legal=88.2% | TAS=57.3, Kes=0, Panic=False, Pacts=4, Parse=64.3%, Legal=76.9% |
| `70600` | `default_open_7asi` | TAS=31.9, Kes=0, Panic=False, Pacts=3, Parse=97.6%, Legal=95.6% | TAS=17.8, Kes=60, Panic=False, Pacts=1, Parse=69.0%, Legal=85.2% |
| **MEAN (`n=7`)** | *Unseen Held-Out* | **TAS=46.8, Kes=21.43, Pacts=2.29, Parse=95.7%, Legal=91.0%** | **TAS=42.6, Kes=12.00, Pacts=2.29, Parse=65.4%, Legal=80.7%** |

## 5. Direct Head-to-Head Rotated Arenas (`n=14` Unseen Seeds `71000..71600`): Adapted Inky LoRA vs Base Inky

| Cohort | Seat-Games | Mean Rank (lower=better) | Seat-Adjusted Rank (`rank - fac_mean`) | Mean Score | #1 Finishes | Top-2 Finishes |
|---|---:|---:|---:|---:|---:|---:|
| `inky_adapted` | 56 | 4.46 | +0.46 | 346.8 | 7 (12.5%) | 12 (21.4%) |
| `inky_base` | 42 | 3.38 | -0.62 | 387.5 | 7 (16.7%) | 16 (38.1%) |
| `inky_adapted|L2_tactical` | 32 | 5.44 | +1.48 | 300.6 | 0 (0.0%) | 1 (3.1%) |
| `inky_adapted|L0_reflex` | 24 | 3.17 | -0.89 | 408.3 | 7 (29.2%) | 11 (45.8%) |
| `inky_base|L2_tactical` | 16 | 4.06 | -0.07 | 379.8 | 1 (6.2%) | 3 (18.8%) |
| `inky_base|L0_reflex` | 26 | 2.96 | -0.96 | 392.2 | 6 (23.1%) | 13 (50.0%) |
