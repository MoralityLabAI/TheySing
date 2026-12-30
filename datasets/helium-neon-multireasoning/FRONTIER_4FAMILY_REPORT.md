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
