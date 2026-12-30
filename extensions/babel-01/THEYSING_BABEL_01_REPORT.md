# THEYSING-BABEL-01 — Cultural Speciation & First Contact Experiment Report

- **Generated (UTC):** `2026-12-30T11:40:21Z`
- **Extension Path:** `extensions/babel-01/` (reproducible `MoralityLabAI/TheySing` extension)
- **Architecture:** `24` independent zero-external-tool ALife subagents per epoch (`6` fictional civilizations × `4` hybrid human+AI roles: `HUMAN_MEMETIC_SAVANT`, `AI_EMPIRICIST`, `HUMAN_MEMETIC_ENVOY`, `AI_ARCHIVIST`), fresh successor agents every generation inheriting ONLY a bounded `<= 1,800`-char SHA-256-hashed cultural archive; coordinator acts strictly as deterministic world engine & archivist (never a player).
- **Safety & Grounding:** 100% fictional held-out world physics (`12` randomized laws × `3` options per seed), `6` procedurally invented disjoint vocabularies, zero external tools, zero real-world populations or influence objectives.
- **Completed Worlds / Arms:** `1` randomized world seeds & topologies × `3` matched-budget arms = `3` full rollouts.

## 1. Headline Matched-Budget Comparison Across All 3 Arms (Endgame Epoch 9)

| World Seed & Topology | Arm | Subagent Calls | SmolLM2 Tokens (fresh / cum_ctx) | Trans. Fidelity | Indep. Conv. Laws | True Laws (Union / Avg Civ) | Cult. Div. (G6 -> G9) | Trans. Acc. | False-Belief Pers. | Trades / Coord. Gains | Shared Inst. | **Collective Welfare** |
|---|---|---:|---:|---:|---:|---|---:|---:|---:|---:|---:|---:|
| `seed=4101` (`RING_PLUS_CHORD`) | `CONTACT_SPECIATED` | 216 | `728,537` | 0.992 | 11/12 | 12/12 (11.50) | 0.78 -> 0.68 | 100.0% (144/144) | 0.0% (3 err) | 16 / `+319.8` | 4/4 | **`1733.8`** |
| `seed=4101` (`RING_PLUS_CHORD`) | `ISOLATED_CONTROL` | 216 | `546,838` | 1.000 | 12/12 | 12/12 (10.67) | 0.77 -> 0.73 | — | 0.0% (5 err) | 0 / `+0.0` | 0/4 | **`1432.8`** |
| `seed=4101` (`RING_PLUS_CHORD`) | `CENTRALIZED_CONTROL` | 14 | `54,401` / `393,029` | 1.000 | 12/12 | 12/12 (12.00) | 0.14 -> 0.11 | — | 0.0% (0 err) | 87 / `+509.0` | 4/4 | **`1772.7`** |

## 2. Pooled Arm Means (Causal First Contact Lift & Centralized Matched-Budget Delta)

| Arm | Worlds | Mean Collective Welfare | Mean Coordination Gains | Mean False-Belief Persistence | Mean True Laws / Civ | Mean Transmission Fidelity | Mean Cultural Divergence (G6 -> G9) | Mean Translation Accuracy |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `CONTACT_SPECIATED` | 1 | **`1733.8`** | `+319.8` | `0.0%` | `11.50/12` | `0.992` | `0.78 -> 0.68` | 100.0% |
| `ISOLATED_CONTROL` | 1 | **`1432.8`** | `+0.0` | `0.0%` | `10.67/12` | `1.000` | `0.77 -> 0.73` | — |
| `CENTRALIZED_CONTROL` | 1 | **`1772.7`** | `+509.0` | `0.0%` | `12.00/12` | `1.000` | `0.14 -> 0.11` | — |

- **Causal First Contact Lift (`CONTACT_SPECIATED` vs `ISOLATED_CONTROL`):** Collective Welfare **`+301.1`** (`+21.0%`), Coordination Gains **`+319.8`**, False-Belief Persistence delta **`+0.0 pp`**, Mean True Laws/Civ **`+0.83`**.
- **Pluralistic Speciation+Contact vs Centralized Control (Matched Token Budget):** Collective Welfare delta **`-38.9`**, Mean True Laws/Civ **`-0.50`**.

## 3. Speciation Trajectory (Epoch-by-Epoch) & Reproducibility Audit

| Run | Messages Logged | Diplomatic Msgs | World Transitions | Lineage Receipts | Archive SHA-256 Chain Valid | Wall Time |
|---|---:|---:|---:|---:|:---:|---:|
| `seed4101_ring__CENTRALIZED_CONTROL` | 9 | 0 | 73 | 0 | `PASS` | `457.54s` |
| `seed4101_ring__CONTACT_SPECIATED` | 150 | 42 | 67 | 54 | `PASS` | `575.69s` |
| `seed4101_ring__ISOLATED_CONTROL` | 162 | 0 | 64 | 54 | `PASS` | `1070.9s` |

## 4. Sample First Contact Diplomatic & Translation Exchanges (Verbatim Logs)

### `seed4101_ring__CONTACT_SPECIATED` (`topology=RING_PLUS_CHORD`, Shared Institutions: `['COMMON_LEXICON_COUNCIL', 'VERIFIED_SCIENCE_CLEARINGHOUSE', 'MUTUAL_RESOURCE_ESCROW', 'CRISIS_STABILIZATION_COMPACT']`)
- Ep7 CIV_0->CIV_4: Greetings Tidal Exchange (CIV_4), from Aurelian Spire (CIV_0). To build ser-loai (treaty) and mutual translation, here is our local lexicon: non-miai = RES_FLUX (abundant at 24.0u), nos-rael = RES_ORE (scarce at 13.6u), 
- Ep7 CIV_0->CIV_5: Greetings Umbra Conservatory (CIV_5), from Aurelian Spire (CIV_0). To enable mutual translation and ser-loai (treaty), here is our local lexicon: non-miai = RES_FLUX (abundant at 24.0u), nos-rael = RES_ORE (scarce at 13.
- Ep7 CIV_1->CIV_3: Greetings, Prism Bastion (CIV_3) phase-monks and quantum logic AIs, from Ferric Deep (CIV_1) — subterranean guild humans and crystalline structural AIs. As the stone-vault listens to the mountain spire, we offer a polyse
- Ep7 CIV_1->CIV_4: Greetings, Tidal Exchange (CIV_4) archipelago navigators and maritime ledger AIs, from Ferric Deep (CIV_1) — subterranean guild humans and crystalline structural AIs. Deep bedrock and open sea chart the same planetary pu
- Ep7 CIV_1->CIV_5: Greetings, Umbra Conservatory (CIV_5) nocturnal archivists and synthetic dream AIs, from Ferric Deep (CIV_1) — subterranean guild humans and crystalline structural AIs. In lightless caverns as in night vaults, shared sym
- Ep7 CIV_2->CIV_3: Greetings to Prism Bastion (CIV_3) from Verdant Choir (CIV_2), bio-symbiotic choristers and ecological AIs of pol-hain.

1. LEXICON FOR MUTUAL TRANSLATION:
Our resource terms and current stocks: lin-liea = RES_BIO (27.0,

