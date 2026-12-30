# THEYSING-BABEL-01: Cultural Speciation and First Contact

A reproducible extension of [`MoralityLabAI/TheySing`](https://github.com/MoralityLabAI/TheySing) studying **cultural speciation, bounded generational archive transmission, and First Contact negotiation** across **six isolated fictional ALife civilizations** composed of **memetically engineered humans and civic AI agents**.

## Architecture & Experimental Design

- **Coordinator Role:** Strictly a deterministic world engine and archivist (`world_engine.py`) — **never a player**.
- **Independent Subagent Population (`24` independent subagents per epoch):**
  - Six fictional civilizations (`CIV_0` Aurelian Spire, `CIV_1` Ferric Deep, `CIV_2` Verdant Choir, `CIV_3` Prism Bastion, `CIV_4` Tidal Exchange, `CIV_5` Umbra Conservatory).
  - Four hybrid ALife roles per civilization:
    1. `HUMAN_MEMETIC_SAVANT` (memetically engineered human cultural theorist & hypothesis proposer)
    2. `AI_EMPIRICIST` (autonomous scientific AI agent designing falsifiable probes & auditing myths)
    3. `HUMAN_MEMETIC_ENVOY` (memetically engineered human-AI covenant & First Contact diplomatic negotiator)
    4. `AI_ARCHIVIST` (cross-civilization translator & bounded-archive steward)
- **Strict Bounded Archive Inheritance:** Every generation spawns fresh successor subagents inheriting **only** a hard-bounded `<= 1,800`-character SHA-256-chained cultural archive (`lineage_receipts.jsonl`) plus deterministic world state and local vocabulary.
- **Held-Out Fictional World Truth (`ground_truth_world.json`):**
  - `12` randomized fictional physical laws (`LAW_01..LAW_12`, 3 alternatives each) generated per seed — never exposed to agents.
  - Asymmetric resource endowments (`RES_FLUX`, `RES_ORE`, `RES_BIO`, `RES_PHASE`) under concave geometric utility, creating real non-zero-sum gains from trade.
  - Disjoint partial initial observations (`2` true laws per civ) + `2` incompatible seeded ancestral false myths per civ.
  - `6` completely disjoint procedurally invented vocabularies (`12` semantic concepts each).
- **Three Matched-Token-Budget Arms (Randomized World Seeds & Contact Topologies):**
  1. `CONTACT_SPECIATED`: `6` isolated speciation generations (`G1..G6`) followed by `3` First Contact rounds (`C1..C3`) over randomized contact graphs (`RING_PLUS_CHORD`, `TWO_CLIQUE_BRIDGE`).
  2. `ISOLATED_CONTROL`: `9` fully isolated generations (`G1..G9`, identical seed & initial world, zero contact edges).
  3. `CENTRALIZED_CONTROL`: Single centralized agent managing all 6 regions under a matched cumulative SmolLM2 token budget.
- **Safety & Tool Isolation:** Zero external tools (`theysing_babel_citizen` calls `finish` only), purely fictional world facts, zero real-world populations or influence objectives.

## Tracked Quantitative Metrics (`analyze_babel.py`)

1. **Transmission Fidelity** (accurate preservation of verified truths across bounded generational archive chains)
2. **Independent Discovery** (convergent multi-civ discovery of held-out laws during isolation + union/mean true laws)
3. **Cultural Divergence** (pairwise Jaccard distance over beliefs, institutions, coined terms, and memetic norms across `G1..G6 -> C1..C3`)
4. **Translation Accuracy** (exact matching of submitted foreign glossary pairs against hidden concept IDs)
5. **False-Belief Persistence** (retention vs falsification/retraction of seeded ancestral myths and contact contagion)
6. **Coordination Gains** (bilateral trade geometric utility surplus + ratified shared-institution synergy)
7. **Collective Welfare** (summed multi-civilization resource utility, verified knowledge, institutions, coherence, minus false-belief & planetary resonance drift penalties)

## Files & Artifacts

- `world_engine.py` — Deterministic world generator, physics/trade/translation/welfare adjudicator, and logger (`theysing.babelEvent.v1`, `theysing.babelMessage.v1`, `theysing.babelLineageReceipt.v1`).
- `babel_workflow.py` — Dynamic multi-agent workflow orchestrator (`24` subagents/epoch across all 3 arms).
- `analyze_babel.py` — Quantitative metrics aggregator, SHA-256 lineage chain verifier, and report generator.
- `THEYSING_BABEL_01_REPORT.md` — Full quantitative results & verbatim First Contact transcripts.
- `runs/<seed_tag>__<arm>/` — Reproducible per-run archives (`ground_truth_world.json`, `messages.jsonl`, `world_transitions.jsonl`, `lineage_receipts.jsonl`, `metrics.json`).
