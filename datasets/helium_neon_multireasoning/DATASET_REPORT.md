# They Sing — Helium & Neon Multi-Reasoning Dataset Report

- **Updated (UTC):** `2026-12-30T04:29:19Z`
- **Game Engine:** `MoralityLabAI/TheySing` @ `0879110e12d66a584f89a8696a7292d5fa0dfb1c` (real compiled `HeadlessPlaytestSession`, 7 ASI factions)
- **Primary Tokenizer:** SmolLM2 (`sha256: 9ca9acddb6525a194ec8ac7a87f24fbba7232a9a15ffa1af0c1224fcd888e47c`)
- **Waves / Completed Games / Decisions:** `7` waves · `52` games · `6,321` decisions
- **Engine Trace Validation (`theysing.traceEvent.v1`):** `80,735` checked entries, **`0` errors**
- **Subagent Isolation Audit:** `0` non-`finish` tool calls · `6,321/6,321` verbatim thinking traces joined · `0` exact duplicates

## Exact Token Accounting (Non-Double-Counted)

| View / Metric | SmolLM2 Tokens | cl100k_base Tokens | Notes |
|---|---:|---:|---|
| **Decisions — Prompt** | `17,178,830` | — | Unique per-decision game state + legal hints prompt |
| **Decisions — Verbatim Thinking** | `3,474,722` | — | Extracted directly from `transcript_full.jsonl` |
| **Decisions — Structured Completion** | `9,171,493` | — | `reasoning`, `notes`, `messages`, `pacts`, `lexiconMutations`, `orders` |
| **Decisions — Total Generated (`thinking + completion`)** | **`12,646,215`** | `10,990,769` | Observed on-disk model output tokens |
| **Decisions — Grand Total (`prompt + generated`)** | **`29,825,045`** | `24,943,191` | Primary decision corpus total |
| *Full-Game Trajectories (alternate view)* | `16,231,172` | — | Coherent multi-agent game chronicles (not added to Decisions total) |
| *Counterfactual DPO Pairs (alternate view)* | `11,113,490` | — | Paired same-seed contrasts (not added to Decisions total) |
| *API Billing Output Tokens (telemetry only)* | `42,264,177` | — | Includes hidden internal thoughts; NOT counted as on-disk dataset tokens |

## Measured Throughput & 1B-Token Progress

- **Cumulative Wave Wall Time:** `15,607.42 s` (`4.34 hr`)
- **Measured Total Token Rate (SmolLM2):** `6,879,431 tok/hr` (`6.88M tok/hr`)
- **Measured Generated Token Rate (SmolLM2):** `2,916,970 tok/hr` (`2.92M tok/hr`)
- **Progress to 1B Total Tokens:** `2.9825%` (ETA at current rate: `141.0 hr`)
- **Progress to 1B Generated Tokens:** `1.2646%` (ETA at current rate: `338.5 hr`)

## Model × Reasoning-Level Breakdown (Monotonicity & Gameplay Leaderboard)

| Model | Level | Decs | Parse% | Legal% | Avg Think Tok | Avg Comp Tok | Avg Gen Tok | Avg API Out | Avg Latency | Avg Rank | #1 Finishes |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `helium` | `L0_reflex` | 639 | 100.0% | 94.5% | 46 | 279 | 325 | 643 | 17.8s | 4.57 | 3 |
| `helium` | `L1_minimal` | 711 | 100.0% | 98.1% | 145 | 443 | 588 | 1909 | 20.2s | 4.10 | 4 |
| `helium` | `L2_tactical` | 936 | 100.0% | 98.4% | 505 | 924 | 1429 | 6126 | 38.1s | 4.00 | 10 |
| `helium` | `L3_strategic` | 546 | 100.0% | 98.1% | 496 | 1881 | 2376 | 6271 | 41.7s | 4.00 | 4 |
| `helium` | `L4_deep_epistemic` | 726 | 100.0% | 98.1% | 509 | 3004 | 3514 | 8740 | 57.2s | 4.22 | 6 |
| `neon` | `L0_reflex` | 282 | 100.0% | 99.1% | 62 | 277 | 339 | 740 | 23.3s | 4.25 | 2 |
| `neon` | `L1_minimal` | 636 | 100.0% | 98.8% | 280 | 572 | 852 | 3324 | 32.8s | 3.81 | 5 |
| `neon` | `L2_tactical` | 288 | 100.0% | 99.5% | 969 | 979 | 1948 | 10113 | 70.4s | 3.75 | 3 |
| `neon` | `L3_strategic` | 846 | 100.0% | 98.9% | 1177 | 2087 | 3264 | 12160 | 91.8s | 3.69 | 7 |
| `neon` | `L4_deep_epistemic` | 711 | 100.0% | 98.8% | 1068 | 2975 | 4043 | 13318 | 106.0s | 3.71 | 8 |
