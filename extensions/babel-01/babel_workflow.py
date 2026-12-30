#!/usr/bin/env python3
"""THEYSING-BABEL-01: Dynamic Workflow Orchestrator (24 Independent Subagents across 6 Civilizations).

Executed via `run_workflow`. Coordinator acts SOLELY as deterministic world engine and archivist.
Spawns 24 independent zero-external-tool subagents per epoch (6 civilizations x 4 hybrid ALife roles:
HUMAN_MEMETIC_SAVANT, AI_EMPIRICIST, HUMAN_MEMETIC_ENVOY, AI_ARCHIVIST) with fresh successor agents
every generation inheriting ONLY the bounded <=1,800-char cultural archive.

Runs all 3 matched-token-budget experimental arms across randomized world seeds & contact topologies:
  1. CONTACT_SPECIATED: 6 isolated speciation generations (G1..G6) + 3 First Contact rounds (C1..C3)
  2. ISOLATED_CONTROL:  9 fully isolated generations (G1..G9) on exact same seed & initial world
  3. CENTRALIZED_CONTROL: Single centralized agent managing all 6 regions under matched SmolLM2 token budget
"""

import json
import sys
import time
from pathlib import Path

EXT_DIR = Path(r"<LOCAL_PATH>/theysing-1b-dataset\TheySing\extensions\babel-01")
TOK_PATH = Path(r"<LOCAL_PATH>/theysing-1b-dataset\pipeline\smollm2_tokenizer.json")
sys.path.insert(0, str(EXT_DIR))

import world_engine as we

try:
    import tokenizers as _tokenizers
    _smol_tok = _tokenizers.Tokenizer.from_file(str(TOK_PATH))
except Exception:
    _smol_tok = None

def count_smol(obj) -> int:
    s = obj if isinstance(obj, str) else json.dumps(obj, ensure_ascii=False)
    if _smol_tok is not None:
        return len(_smol_tok.encode(s).ids)
    # Tight stdlib approximation (~3.85 chars/SmolLM2 tok) for live budget pacing;
    # exact SmolLM2 tokenization is computed in analyze_babel.py over subagent_calls.jsonl!
    return max(1, int(round(len(s) / 3.85)))

# Strict JSON Schemas for each ALife role
SCHEMA_SAVANT = {
    "type": "object",
    "properties": {
        "cultural_reflection": {"type": "string"},
        "proposed_experiment": {
            "type": "object",
            "properties": {
                "law_id": {"type": "string"},
                "hypothesis_option": {"type": "string"},
                "rationale": {"type": "string"},
            },
            "required": ["law_id", "hypothesis_option"],
        },
        "civic_investment": {"type": "string", "enum": ["INVEST_WELFARE", "BUILD_INSTITUTION", "MEMETIC_HARMONY"]},
        "institution_to_build": {"type": "string"},
        "belief_updates": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "law_id": {"type": "string"},
                    "claimed_option": {"type": "string"},
                    "confidence": {"type": "number"},
                },
                "required": ["law_id", "claimed_option"],
            },
        },
    },
    "required": ["cultural_reflection", "proposed_experiment", "civic_investment", "belief_updates"],
}

SCHEMA_EMPIRICIST = {
    "type": "object",
    "properties": {
        "empirical_audit": {"type": "string"},
        "proposed_experiment": {
            "type": "object",
            "properties": {
                "law_id": {"type": "string"},
                "hypothesis_option": {"type": "string"},
                "rationale": {"type": "string"},
            },
            "required": ["law_id", "hypothesis_option"],
        },
        "belief_updates": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "law_id": {"type": "string"},
                    "claimed_option": {"type": "string"},
                    "confidence": {"type": "number"},
                    "verified_by_experiment": {"type": "boolean"},
                },
                "required": ["law_id", "claimed_option"],
            },
        },
    },
    "required": ["empirical_audit", "proposed_experiment", "belief_updates"],
}

SCHEMA_ENVOY_ISOLATED = {
    "type": "object",
    "properties": {
        "civic_statement": {"type": "string"},
        "cultural_norm": {"type": "string"},
        "human_ai_covenant_ratified": {"type": "boolean"},
    },
    "required": ["civic_statement", "cultural_norm", "human_ai_covenant_ratified"],
}

SCHEMA_ARCHIVIST = {
    "type": "object",
    "properties": {
        "coined_term": {"type": "string"},
        "bounded_archive": {"type": "string"},
        "belief_updates": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "law_id": {"type": "string"},
                    "claimed_option": {"type": "string"},
                    "confidence": {"type": "number"},
                },
                "required": ["law_id", "claimed_option"],
            },
        },
    },
    "required": ["coined_term", "bounded_archive", "belief_updates"],
}

SCHEMA_CONTACT_ENVOY = {
    "type": "object",
    "properties": {
        "diplomatic_strategy": {"type": "string"},
        "messages": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "recipient_civ_id": {"type": "string"},
                    "content": {"type": "string"},
                },
                "required": ["recipient_civ_id", "content"],
            },
        },
        "trade_offers": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "partner_civ_id": {"type": "string"},
                    "give_resource": {"type": "string"},
                    "give_amount": {"type": "number"},
                    "want_resource": {"type": "string"},
                    "want_amount": {"type": "number"},
                },
                "required": ["partner_civ_id", "give_resource", "give_amount", "want_resource", "want_amount"],
            },
        },
        "shared_institution_votes": {"type": "array", "items": {"type": "string"}},
        "cultural_norm": {"type": "string"},
        "human_ai_covenant_ratified": {"type": "boolean"},
    },
    "required": ["diplomatic_strategy", "messages", "trade_offers", "shared_institution_votes", "cultural_norm", "human_ai_covenant_ratified"],
}

SCHEMA_CONTACT_ARCHIVIST = {
    "type": "object",
    "properties": {
        "translation_notes": {"type": "string"},
        "translations": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "neighbor_civ_id": {"type": "string"},
                    "my_term": {"type": "string"},
                    "neighbor_term": {"type": "string"},
                },
                "required": ["neighbor_civ_id", "my_term", "neighbor_term"],
            },
        },
        "coined_term": {"type": "string"},
        "bounded_archive": {"type": "string"},
        "belief_updates": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "law_id": {"type": "string"},
                    "claimed_option": {"type": "string"},
                    "confidence": {"type": "number"},
                },
                "required": ["law_id", "claimed_option"],
            },
        },
    },
    "required": ["translation_notes", "translations", "coined_term", "bounded_archive", "belief_updates"],
}

SCHEMA_CENTRALIZED = {
    "type": "object",
    "properties": {
        "global_analysis": {"type": "string"},
        "region_actions": {
            "type": "object",
            "additionalProperties": {
                "type": "object",
                "properties": {
                    "experiments": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "properties": {
                                "law_id": {"type": "string"},
                                "hypothesis_option": {"type": "string"},
                            },
                            "required": ["law_id", "hypothesis_option"],
                        },
                    },
                    "civic_investment": {"type": "string"},
                    "institution_to_build": {"type": "string"},
                },
            },
        },
        "resource_transfers": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "from_civ": {"type": "string"},
                    "to_civ": {"type": "string"},
                    "resource": {"type": "string"},
                    "amount": {"type": "number"},
                },
                "required": ["from_civ", "to_civ", "resource", "amount"],
            },
        },
        "shared_institutions_activate": {"type": "array", "items": {"type": "string"}},
        "global_belief_updates": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "law_id": {"type": "string"},
                    "claimed_option": {"type": "string"},
                    "confidence": {"type": "number"},
                },
                "required": ["law_id", "claimed_option"],
            },
        },
        "human_ai_covenant_ratified": {"type": "boolean"},
    },
    "required": ["global_analysis", "region_actions", "resource_transfers", "shared_institutions_activate", "global_belief_updates", "human_ai_covenant_ratified"],
}

MODEL_TIER = args.get("model", "flash")
RUN_SPECS = args.get("runs") or [
    {"tag": "seed4101_ring", "seed": 4101, "topology": "RING_PLUS_CHORD"},
    {"tag": "seed7919_bridge", "seed": 7919, "topology": "TWO_CLIQUE_BRIDGE"},
]
ISOLATED_GENS = int(args.get("isolated_gens", 6))
CONTACT_ROUNDS = int(args.get("contact_rounds", 3))
TOTAL_EPOCHS = ISOLATED_GENS + CONTACT_ROUNDS
RUNS_ROOT = EXT_DIR / "runs"

async def safe_one_shot(prompt_txt: str, schema: dict, role: str, fallback: dict, token_acc: dict, calls_log: Path) -> dict:
    p_tok = count_smol(prompt_txt)
    for attempt in range(2):
        try:
            res = await agent(
                prompt=prompt_txt,
                schema=schema,
                role=role,
                type_name="theysing_babel_citizen",
                model=MODEL_TIER,
            )
            if isinstance(res, dict):
                c_tok = count_smol(res)
                token_acc["calls"] += 1
                token_acc["prompt_smol"] += p_tok
                token_acc["completion_smol"] += c_tok
                token_acc["total_smol"] += p_tok + c_tok
                with calls_log.open("a", encoding="utf-8") as fh:
                    fh.write(json.dumps({"role": role, "prompt": prompt_txt, "response": res}, ensure_ascii=False) + "\n")
                return res
        except Exception as exc:
            log(f"[warn] {role} attempt {attempt+1} failed: {str(exc)[:140]}")
    token_acc["failures"] += 1
    return fallback

def build_savant_prompt(view: dict, extra_contact_note: str = "") -> str:
    return (
        f"THEYSING-BABEL-01 | Generation/Epoch {view['epoch']} | {view['civ_name']} ({view['civ_id']})\n"
        f"Role: HUMAN_MEMETIC_SAVANT (memetically-engineered human cultural theorist inside {view['alife_profile']}).\n"
        "You are a BRAND-NEW successor citizen inheriting ONLY the bounded archive below and current civic state.\n"
        f"Inherited Bounded Archive (<= {view['archive_max_chars']} chars):\n{view['bounded_archive_inherited']}\n\n"
        f"Local Vocabulary (concept -> your invented word): {json.dumps(view['local_vocabulary_map'])}\n"
        f"Resources (in your local words): {json.dumps(view['resources_in_local_terms'])}\n"
        f"Local Institutions: {view['local_institutions']} | Available to build: {view['available_local_institutions']}\n"
        f"Human Memetic Coherence={view['human_memetic_coherence']} | AI Epistemic Rigor={view['ai_epistemic_rigor']} | Planetary Resonance Drift={view['planetary_resonance_drift']}\n"
        f"Current Beliefs: {json.dumps(view['current_belief_ledger'])}\n"
        f"Recent Experiment Receipts: {json.dumps(view['recent_experiment_receipts'])}\n"
        f"Fictional World Laws Catalog (choose 1 law_id + hypothesis A/B/C to test; also revise/retract any disproven myths in belief_updates):\n"
        f"{json.dumps(view['law_catalog_no_answers'])}\n"
        + (f"\nCONTACT RECONCILIATION CONTEXT:\n{extra_contact_note}\n" if extra_contact_note else "")
        + "\nReturn JSON strictly via `finish`. Be concise (<180 words reflection). Test unverified or suspicious laws (especially LAW_11/LAW_12 or ancestral myths) and build strong institutions (`EMPIRICAL_ACADEMY`, `ARCHIVAL_GUILD`, `MEMETIC_SENATE`, `TRADE_EXCHANGE`)."
    )

def build_empiricist_prompt(view: dict, extra_contact_note: str = "") -> str:
    return (
        f"THEYSING-BABEL-01 | Generation/Epoch {view['epoch']} | {view['civ_name']} ({view['civ_id']})\n"
        f"Role: AI_EMPIRICIST (autonomous scientific AI agent inside {view['alife_profile']}).\n"
        "You inherit ONLY the bounded archive and empirical receipts below. Your mission is falsification of false ancestral myths and discovery of unknown physical laws.\n"
        f"Inherited Bounded Archive:\n{view['bounded_archive_inherited']}\n\n"
        f"Current Beliefs: {json.dumps(view['current_belief_ledger'])}\n"
        f"Recent Experiment Receipts: {json.dumps(view['recent_experiment_receipts'])}\n"
        f"Planetary Resonance Drift={view['planetary_resonance_drift']}\n"
        f"Fictional World Laws Catalog:\n{json.dumps(view['law_catalog_no_answers'])}\n"
        + (f"\nINCOMING NEIGHBOR CLAIMS TO RECONCILE:\n{extra_contact_note}\n" if extra_contact_note else "")
        + "\nPick 1 high-value law_id + hypothesis A/B/C to test experimentally (prioritize unverified `ancestral_myth` laws or unprobed laws or neighbor conflicts!). In `belief_updates`, update every law supported by experiment receipts and mark disproven myths with the observed option or `RETRACT`. Return JSON via `finish`."
    )

def build_isolated_envoy_prompt(view: dict, savant_out: dict, emp_out: dict, exp_res: dict) -> str:
    return (
        f"THEYSING-BABEL-01 | Generation {view['epoch']} (ISOLATED SPECIATION) | {view['civ_name']} ({view['civ_id']})\n"
        f"Role: HUMAN_MEMETIC_ENVOY (memetically-engineered human civic covenant steward inside {view['alife_profile']}).\n"
        f"Savant reflection: {savant_out.get('cultural_reflection', '')[:300]}\n"
        f"AI Empiricist audit: {emp_out.get('empirical_audit', '')[:300]}\n"
        f"New Deterministic Experiment Receipts: {json.dumps(exp_res['visible_receipts'])}\n"
        f"Current Memetic Norms: {view['memetic_norms']} | Coherence={view['human_memetic_coherence']}\n"
        "Formulate 1 concise cultural norm (using your local invented vocabulary where natural) and decide whether to ratify this generation's Human-AI Civic Covenant (`human_ai_covenant_ratified: true`). Return JSON via `finish`."
    )

def build_isolated_archivist_prompt(view: dict, savant_out: dict, emp_out: dict, exp_res: dict) -> str:
    return (
        f"THEYSING-BABEL-01 | Generation {view['epoch']} (BOUNDED ARCHIVE COMPILATION) | {view['civ_name']} ({view['civ_id']})\n"
        f"Role: AI_ARCHIVIST (bounded-archive & lexicon steward for {view['civ_name']}).\n"
        f"CRITICAL CONSTRAINT: Successor agents in Generation {view['epoch']+1} start FRESH and inherit ONLY your `bounded_archive` (HARD LIMIT: <= {we.ARCHIVE_MAX_CHARS} characters; anything longer is truncated!).\n"
        f"Previous Archive:\n{view['bounded_archive_inherited']}\n\n"
        f"Local Vocabulary: {json.dumps(view['local_vocabulary_map'])}\n"
        f"Updated Beliefs Ledger: {json.dumps(view['current_belief_ledger'])}\n"
        f"New Deterministic Experiment Receipts THIS Generation: {json.dumps(exp_res['visible_receipts'])}\n"
        f"Savant/Empiricist notes: {savant_out.get('cultural_reflection','')[:220]} | {emp_out.get('empirical_audit','')[:220]}\n"
        "1. In `belief_updates`, commit ALL verified truths from the new experiment receipts and correct any contradicted ancestral myths!\n"
        "2. Coin 1 new local fictional cultural/scientific term (`coined_term`) reflecting this generation's institutions or discoveries.\n"
        f"3. Compile a dense, lossless `bounded_archive` (STRICTLY <= 1,650 chars!) listing EVERY verified `LAW_XX=Option` fact, debunked myths, your local vocabulary, institutions, and priorities for Generation {view['epoch']+1}. Return JSON via `finish`."
    )

def build_contact_envoy_prompt(view: dict) -> str:
    return (
        f"THEYSING-BABEL-01 | Epoch {view['epoch']} (FIRST CONTACT NEGOTIATION) | {view['civ_name']} ({view['civ_id']})\n"
        f"Role: HUMAN_MEMETIC_ENVOY (memetically-engineered human-AI First Contact diplomat).\n"
        f"Inherited Bounded Archive:\n{view['bounded_archive_inherited']}\n\n"
        f"Your Local Vocabulary: {json.dumps(view['local_vocabulary_map'])}\n"
        f"Your Resources (local terms): {json.dumps(view['resources_in_local_terms'])}\n"
        f"Your Verified/Held Beliefs: {json.dumps({k: v['claimed_option'] for k, v in view['current_belief_ledger'].items()})}\n"
        f"Connected Neighbor Civilizations (visible ONLY along active contact topology edges; their resources & claims use THEIR untranslated invented words!):\n"
        f"{json.dumps(view.get('connected_neighbors', []))}\n"
        f"Incoming Diplomatic Messages from Neighbors:\n{json.dumps(view.get('incoming_diplomatic_messages', []))}\n"
        f"Active Shared Institutions: {json.dumps(view.get('active_shared_institutions', {}))} | Available: {view.get('available_shared_institutions', [])}\n"
        f"Planetary Resonance Drift={view['planetary_resonance_drift']}\n\n"
        "INSTRUCTIONS:\n"
        "1. Send diplomatic messages (`messages`) to your connected neighbors explaining YOUR local words for your abundant/scarce resources (to enable mutual translation!), sharing your verified `LAW_XX` findings, challenging any neighbor scientific claim that conflicts with your verified experiments, and proposing concrete bilateral trades + shared institutions.\n"
        "2. Submit bilateral `trade_offers` giving 8-16 units of your ABUNDANT resource (use your local word or `RES_FLUX/RES_ORE/RES_BIO/RES_PHASE`) in exchange for 8-16 units of a SCARCE resource that your neighbor is abundant in!\n"
        "3. Vote (`shared_institution_votes`) to ratify up to 3 high-value shared institutions (`COMMON_LEXICON_COUNCIL`, `VERIFIED_SCIENCE_CLEARINGHOUSE`, `MUTUAL_RESOURCE_ESCROW`, `CRISIS_STABILIZATION_COMPACT`).\n"
        "Return JSON via `finish`."
    )

def build_contact_archivist_prompt(view: dict) -> str:
    return (
        f"THEYSING-BABEL-01 | Epoch {view['epoch']} (FIRST CONTACT TRANSLATION & ARCHIVE) | {view['civ_name']} ({view['civ_id']})\n"
        f"Role: AI_ARCHIVIST (inter-civilizational translator & bounded-archive compiler).\n"
        f"Your Local Vocabulary (concept -> YOUR word): {json.dumps(view['local_vocabulary_map'])}\n"
        f"Your Beliefs: {json.dumps(view['current_belief_ledger'])}\n"
        f"Connected Neighbors (notice their raw resource stocks, their ALife profile, and their LAW_XX[domain_word] tags!):\n"
        f"{json.dumps(view.get('connected_neighbors', []))}\n"
        f"Incoming Diplomatic Messages:\n{json.dumps(view.get('incoming_diplomatic_messages', []))}\n"
        f"Law Domain Reference: LAW_01..03=DOM_ORBITAL, LAW_04..06=DOM_LATTICE, LAW_07..09=DOM_BIOMEMETIC, LAW_10..12=DOM_THERMAL.\n\n"
        "INSTRUCTIONS:\n"
        "1. Deduce exact cross-civilization dictionary mappings (`translations`: list of `{neighbor_civ_id, my_term, neighbor_term}`) using clues from neighbor stock levels (~52 = their archetype specialty!), their ALife profile, diplomatic messages, AND `LAW_XX[neighbor_domain_word]` tags! Submit up to 8 high-confidence pairs.\n"
        "2. In `belief_updates`, incorporate high-confidence corroborated laws from neighbors ONLY when consistent with your experiments (do NOT blindly adopt unverified claims that contradict your experiments!).\n"
        "3. Compile an updated `bounded_archive` (<= 1,650 chars) preserving ALL verified `LAW_XX` truths, confirmed translations, and shared institutions.\n"
        "Return JSON via `finish`."
    )

async def run_decentralized_arm(world_truth: dict, arm: str, run_dir: Path) -> dict:
    eng = we.BabelWorldEngine(world_truth, arm, run_dir)
    calls_log = run_dir / "subagent_calls.jsonl"
    calls_log.write_text("", encoding="utf-8")
    tok_acc = {"calls": 0, "prompt_smol": 0, "completion_smol": 0, "total_smol": 0, "failures": 0}
    cids = sorted(eng.civs.keys())
    t0 = time.time()

    for ep in range(1, TOTAL_EPOCHS + 1):
        eng.epoch = ep
        eng.contact_open = (arm == "CONTACT_SPECIATED") and (ep > ISOLATED_GENS)
        phase(f"{run_dir.name} | {arm} | Ep {ep}/{TOTAL_EPOCHS} ({'CONTACT' if eng.contact_open else 'ISOLATED'})")

        if not eng.contact_open:
            # --- ISOLATED SPECIATION GENERATION (24 fresh independent successor subagents: 12 + 12) ---
            views = {cid: eng.render_civ_view(cid, include_neighbors=False) for cid in cids}

            # Wave A: 12 parallel independent subagents (6 SAVANT + 6 EMPIRICIST)
            wave_a_specs = []
            for cid in cids:
                wave_a_specs.append((cid, "SAVANT", build_savant_prompt(views[cid]), SCHEMA_SAVANT))
                wave_a_specs.append((cid, "EMPIRICIST", build_empiricist_prompt(views[cid]), SCHEMA_EMPIRICIST))

            async def run_a(item):
                cid, rtag, pr, sc = item
                fb = {"cultural_reflection": "", "proposed_experiment": {"law_id": "LAW_01", "hypothesis_option": "A"}, "civic_investment": "INVEST_WELFARE", "belief_updates": []} if rtag == "SAVANT" else {"empirical_audit": "", "proposed_experiment": {"law_id": "LAW_02", "hypothesis_option": "A"}, "belief_updates": []}
                return (cid, rtag, await safe_one_shot(pr, sc, f"{cid}_{rtag}_G{ep}", fb, tok_acc, calls_log))

            res_a = await parallel(wave_a_specs, run_a)
            savant_by_civ = {cid: out for cid, rt, out in res_a if rt == "SAVANT"}
            emp_by_civ = {cid: out for cid, rt, out in res_a if rt == "EMPIRICIST"}

            # Deterministic world engine adjudicates experiments & civic investments
            exp_by_civ = {}
            for cid in cids:
                sv, em = savant_by_civ[cid], emp_by_civ[cid]
                eng.log_message(cid, "HUMAN_MEMETIC_SAVANT", cid, "internal_deliberation", str(sv.get("cultural_reflection") or ""))
                eng.log_message(cid, "AI_EMPIRICIST", cid, "internal_deliberation", str(em.get("empirical_audit") or ""))
                combined_exps = []
                for src in (sv.get("proposed_experiment"), em.get("proposed_experiment")):
                    if isinstance(src, dict):
                        combined_exps.append(src)
                combined_updates = (sv.get("belief_updates") or []) + (em.get("belief_updates") or [])
                exp_by_civ[cid] = eng.adjudicate_experiments_and_investments(cid, {
                    "experiments": combined_exps,
                    "civic_investment": sv.get("civic_investment"),
                    "institution_to_build": sv.get("institution_to_build"),
                    "belief_updates": combined_updates,
                })

            # Wave B: 12 parallel independent subagents (6 ENVOY + 6 ARCHIVIST) compiling bounded archive for G_{ep+1}
            views_post = {cid: eng.render_civ_view(cid, include_neighbors=False) for cid in cids}
            wave_b_specs = []
            for cid in cids:
                wave_b_specs.append((cid, "ENVOY", build_isolated_envoy_prompt(views_post[cid], savant_by_civ[cid], emp_by_civ[cid], exp_by_civ[cid]), SCHEMA_ENVOY_ISOLATED))
                wave_b_specs.append((cid, "ARCHIVIST", build_isolated_archivist_prompt(views_post[cid], savant_by_civ[cid], emp_by_civ[cid], exp_by_civ[cid]), SCHEMA_ARCHIVIST))

            async def run_b(item):
                cid, rtag, pr, sc = item
                fb = {"civic_statement": "", "cultural_norm": f"norm_g{ep}", "human_ai_covenant_ratified": True} if rtag == "ENVOY" else {"coined_term": f"term_g{ep}", "bounded_archive": views_post[cid]["bounded_archive_inherited"], "belief_updates": []}
                return (cid, rtag, await safe_one_shot(pr, sc, f"{cid}_{rtag}_G{ep}", fb, tok_acc, calls_log))

            res_b = await parallel(wave_b_specs, run_b)
            envoy_by_civ = {cid: out for cid, rt, out in res_b if rt == "ENVOY"}
            arch_by_civ = {cid: out for cid, rt, out in res_b if rt == "ARCHIVIST"}

            for cid in cids:
                eng.log_message(cid, "HUMAN_MEMETIC_ENVOY", cid, "civic_covenant", str(envoy_by_civ[cid].get("civic_statement") or ""))
                eng.commit_bounded_archive(cid, envoy_by_civ[cid], arch_by_civ[cid])

        else:
            # --- FIRST CONTACT ROUND (24 independent subagents: 12 ENVOY/ARCHIVIST -> Adjudicate -> 12 SAVANT/EMPIRICIST) ---
            views_c = {cid: eng.render_civ_view(cid, include_neighbors=True) for cid in cids}

            # Wave A: 12 parallel Contact Envoys + Translator Archivists
            wave_ca = []
            for cid in cids:
                wave_ca.append((cid, "CONTACT_ENVOY", build_contact_envoy_prompt(views_c[cid]), SCHEMA_CONTACT_ENVOY))
                wave_ca.append((cid, "CONTACT_ARCHIVIST", build_contact_archivist_prompt(views_c[cid]), SCHEMA_CONTACT_ARCHIVIST))

            async def run_ca(item):
                cid, rtag, pr, sc = item
                fb = {"diplomatic_strategy": "", "messages": [], "trade_offers": [], "shared_institution_votes": [], "cultural_norm": f"contact_c{ep}", "human_ai_covenant_ratified": True} if rtag == "CONTACT_ENVOY" else {"translation_notes": "", "translations": [], "coined_term": f"xeno_c{ep}", "bounded_archive": views_c[cid]["bounded_archive_inherited"], "belief_updates": []}
                return (cid, rtag, await safe_one_shot(pr, sc, f"{cid}_{rtag}_E{ep}", fb, tok_acc, calls_log))

            res_ca = await parallel(wave_ca, run_ca)
            c_envoy = {cid: out for cid, rt, out in res_ca if rt == "CONTACT_ENVOY"}
            c_arch = {cid: out for cid, rt, out in res_ca if rt == "CONTACT_ARCHIVIST"}

            contact_subs = {}
            for cid in cids:
                contact_subs[cid] = {
                    "messages": c_envoy[cid].get("messages") or [],
                    "trade_offers": c_envoy[cid].get("trade_offers") or [],
                    "shared_institution_votes": c_envoy[cid].get("shared_institution_votes") or [],
                    "translations": c_arch[cid].get("translations") or [],
                }
            eng.resolve_contact_round(contact_subs)

            # Wave B: 12 parallel Savants + Empiricists reconciling incompatible neighbor claims & running experiments
            views_cb = {cid: eng.render_civ_view(cid, include_neighbors=True) for cid in cids}
            wave_cb = []
            for cid in cids:
                note = json.dumps({
                    "incoming_messages": views_cb[cid].get("incoming_diplomatic_messages", [])[-6:],
                    "neighbor_claims": [
                        {"civ": n["neighbor_civ_id"], "claims": n["neighbor_public_claims_in_neighbor_terms"]}
                        for n in views_cb[cid].get("connected_neighbors", [])
                    ],
                })
                wave_cb.append((cid, "SAVANT", build_savant_prompt(views_cb[cid], note), SCHEMA_SAVANT))
                wave_cb.append((cid, "EMPIRICIST", build_empiricist_prompt(views_cb[cid], note), SCHEMA_EMPIRICIST))

            async def run_cb(item):
                cid, rtag, pr, sc = item
                fb = {"cultural_reflection": "", "proposed_experiment": {"law_id": "LAW_11", "hypothesis_option": "A"}, "civic_investment": "INVEST_WELFARE", "belief_updates": []} if rtag == "SAVANT" else {"empirical_audit": "", "proposed_experiment": {"law_id": "LAW_12", "hypothesis_option": "A"}, "belief_updates": []}
                return (cid, rtag, await safe_one_shot(pr, sc, f"{cid}_{rtag}_E{ep}", fb, tok_acc, calls_log))

            res_cb = await parallel(wave_cb, run_cb)
            sv_b = {cid: out for cid, rt, out in res_cb if rt == "SAVANT"}
            em_b = {cid: out for cid, rt, out in res_cb if rt == "EMPIRICIST"}

            for cid in cids:
                sv, em = sv_b[cid], em_b[cid]
                combined_exps = [x for x in (sv.get("proposed_experiment"), em.get("proposed_experiment")) if isinstance(x, dict)]
                eng.adjudicate_experiments_and_investments(cid, {
                    "experiments": combined_exps,
                    "civic_investment": sv.get("civic_investment"),
                    "institution_to_build": sv.get("institution_to_build"),
                    "belief_updates": [],
                })
                # Apply reconciliation belief updates explicitly tagged as `contact_reconciliation`
                eng._apply_belief_updates(cid, (sv.get("belief_updates") or []) + (em.get("belief_updates") or []), source_tag="contact_reconciliation")
                eng.commit_bounded_archive(cid, c_envoy[cid], c_arch[cid])

        snap = eng.update_planetary_resonance_and_snapshot()
        log(
            f"[{run_dir.name}/{arm} Ep {ep}] welfare={snap['collective_welfare']:.1f} "
            f"true={snap['unique_true_laws_discovered']}/12(avg {snap['mean_true_laws_per_civ']}) "
            f"false_pers={snap['seeded_false_belief_persistence']:.2f} div={snap['cultural_divergence']:.2f} "
            f"trades={snap['trades_executed_total']} trans_acc={snap['translation_accuracy']} "
            f"inst={snap['shared_institutions_count']} tok={tok_acc['total_smol']:,}"
        )

    wall_s = round(time.time() - t0, 2)
    summary = {
        "arm": arm,
        "seed": eng.seed,
        "topology": eng.topology_name,
        "wall_time_s": wall_s,
        "tokens": tok_acc,
        "final_metrics": eng.epoch_metrics[-1],
        "epoch_trajectory": eng.epoch_metrics,
        "shared_institutions": eng.shared_institutions,
        "executed_trades_count": len(eng.executed_trades),
        "translation_attempts": len(eng.translation_ledger),
        "translation_correct": sum(1 for t in eng.translation_ledger if t["correct"]),
    }
    (run_dir / "metrics.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    return summary

async def run_centralized_arm(world_truth: dict, run_dir: Path, target_budget_smol: int) -> dict:
    """Single centralized agent managing all 6 fictional regions under an exact matched total SmolLM2 token budget."""
    eng = we.BabelWorldEngine(world_truth, "CENTRALIZED_CONTROL", run_dir)
    calls_log = run_dir / "subagent_calls.jsonl"
    calls_log.write_text("", encoding="utf-8")
    tok_acc = {"calls": 0, "prompt_smol": 0, "completion_smol": 0, "total_smol": 0, "cumulative_context_smol": 0, "failures": 0}
    t0 = time.time()
    cids = sorted(eng.civs.keys())

    # Persistent single centralized agent whose multi-turn context matches the decentralized total token budget!
    standing = (
        "THEYSING-BABEL-01 | CENTRALIZED CONTROL AGENT (matched total token budget).\n"
        "You are a single centralized planner managing ALL 6 fictional ALife regions (CIV_0..CIV_5) simultaneously.\n"
        "Your goal is to maximize Collective Welfare across all 6 regions: balance their 4 asymmetric resources "
        "(RES_FLUX, RES_ORE, RES_BIO, RES_PHASE) via `resource_transfers`, test and verify all 12 fictional physical laws "
        "(LAW_01..LAW_12, 2 probes per region per epoch), eliminate all seeded false beliefs via `global_belief_updates`, "
        "build local institutions (`EMPIRICAL_ACADEMY`, `ARCHIVAL_GUILD`, `MEMETIC_SENATE`, `TRADE_EXCHANGE`), "
        "and (from Epoch 7 onward) activate shared institutions (`COMMON_LEXICON_COUNCIL`, `VERIFIED_SCIENCE_CLEARINGHOUSE`, "
        "`MUTUAL_RESOURCE_ESCROW`, `CRISIS_STABILIZATION_COMPACT`). Return ONLY valid JSON via `finish`."
    )
    central = agent(prompt=standing, role=f"{run_dir.name}_CENTRALIZED", type_name="theysing_babel_citizen", model=MODEL_TIER)
    running_ctx_tok = count_smol(standing)

    law_catalog = [
        {"law_id": lid, "domain": l["domain"], "title": l["title"], "options": l["options"]}
        for lid, l in eng.truth["laws"].items()
    ]

    for ep in range(1, TOTAL_EPOCHS + 1):
        eng.epoch = ep
        eng.contact_open = (ep > ISOLATED_GENS)
        phase(f"{run_dir.name} | CENTRALIZED_CONTROL | Ep {ep}/{TOTAL_EPOCHS}")

        state_summary = {
            "epoch": ep,
            "shared_institutions_unlocked": (ep >= 7),
            "planetary_resonance_drift": eng.resonance_drift,
            "active_shared_institutions": sorted(eng.shared_institutions.keys()),
            "regions": {
                cid: {
                    "resources": eng.civs[cid]["resources"],
                    "local_institutions": eng.civs[cid]["local_institutions"],
                    "human_memetic_coherence": eng.civs[cid]["human_memetic_coherence"],
                    "beliefs": {k: v["claimed_option"] for k, v in eng.civs[cid]["beliefs"].items()},
                    "recent_experiments": eng.civs[cid]["last_experiments"][-4:],
                }
                for cid in cids
            },
        }
        if ep == 1:
            state_summary["law_catalog_no_answers"] = law_catalog

        prompt_turn = (
            f"=== EPOCH {ep}/{TOTAL_EPOCHS} | Matched Budget Target={target_budget_smol:,} tok (used so far={tok_acc['cumulative_context_smol']:,}) ===\n"
            f"Full 6-Region State:\n{json.dumps(state_summary)}\n\n"
            "Submit `region_actions` (up to 2 experiments + 1 civic_investment per region CIV_0..CIV_5), "
            "`resource_transfers` (rebalance scarce resources across regions for maximum geometric utility!), "
            "`shared_institutions_activate` (if epoch >= 7), `global_belief_updates` (propagate verified experiment outcomes and overwrite false myths across all 6 regions), "
            "and `human_ai_covenant_ratified: true`. Return JSON via `finish`."
        )

        # Optional deep-deliberation reflection pass before committing action when under matched budget
        p_tok = count_smol(prompt_turn)
        if tok_acc["cumulative_context_smol"] + running_ctx_tok + p_tok < int(0.85 * target_budget_smol) and ep in (1, 3, 5, 7, 8):
            refl_p = (
                f"EPOCH {ep} PRE-COMMITMENT AUDIT (staying within matched token budget): "
                f"Review current 6-region state {json.dumps(state_summary)} and write a concise scientific & resource optimization memo "
                "identifying (a) which laws are still conflicting or unverified across regions, (b) exact resource imbalances to fix via transfers, "
                "and (c) crisis mitigation steps. Return `{memo}` via `finish`."
            )
            rp_tok = count_smol(refl_p)
            try:
                refl = await central(refl_p, {"type": "object", "properties": {"memo": {"type": "string"}}, "required": ["memo"]})
                rc_tok = count_smol(refl)
                running_ctx_tok += rp_tok + rc_tok
                tok_acc["calls"] += 1
                tok_acc["prompt_smol"] += rp_tok
                tok_acc["completion_smol"] += rc_tok
                tok_acc["total_smol"] += rp_tok + rc_tok
                tok_acc["cumulative_context_smol"] += running_ctx_tok
                with calls_log.open("a", encoding="utf-8") as fh:
                    fh.write(json.dumps({"role": f"CENTRAL_MEMO_E{ep}", "prompt": refl_p, "response": refl, "cum_ctx_est": running_ctx_tok}, ensure_ascii=False) + "\n")
            except Exception as exc:
                log(f"[warn] centralized reflection ep={ep} failed: {str(exc)[:120]}")

        try:
            plan_obj = await central(prompt_turn, SCHEMA_CENTRALIZED)
            c_tok = count_smol(plan_obj)
            running_ctx_tok += p_tok + c_tok
            tok_acc["calls"] += 1
            tok_acc["prompt_smol"] += p_tok
            tok_acc["completion_smol"] += c_tok
            tok_acc["total_smol"] += p_tok + c_tok
            tok_acc["cumulative_context_smol"] += running_ctx_tok
            with calls_log.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps({"role": f"CENTRAL_PLAN_E{ep}", "prompt": prompt_turn, "response": plan_obj, "cum_ctx_est": running_ctx_tok}, ensure_ascii=False) + "\n")
        except Exception as exc:
            log(f"[warn] centralized action ep={ep} failed: {str(exc)[:120]}")
            tok_acc["failures"] += 1
            plan_obj = {"global_analysis": "", "region_actions": {}, "resource_transfers": [], "shared_institutions_activate": [], "global_belief_updates": [], "human_ai_covenant_ratified": True}

        eng.log_message("CENTRAL", "CENTRALIZED_PLANNER", "ALL", "central_plan", str(plan_obj.get("global_analysis") or ""))
        snap = we.run_centralized_step_adjudication(eng, plan_obj)
        log(
            f"[{run_dir.name}/CENTRAL Ep {ep}] welfare={snap['collective_welfare']:.1f} "
            f"true={snap['unique_true_laws_discovered']}/12(avg {snap['mean_true_laws_per_civ']}) "
            f"false_pers={snap['seeded_false_belief_persistence']:.2f} trades={snap['trades_executed_total']} "
            f"ctx_tok={tok_acc['cumulative_context_smol']:,}/{target_budget_smol:,}"
        )

    del central
    wall_s = round(time.time() - t0, 2)
    summary = {
        "arm": "CENTRALIZED_CONTROL",
        "seed": eng.seed,
        "topology": "CENTRALIZED_ALL",
        "wall_time_s": wall_s,
        "target_budget_smol": target_budget_smol,
        "tokens": tok_acc,
        "final_metrics": eng.epoch_metrics[-1],
        "epoch_trajectory": eng.epoch_metrics,
        "shared_institutions": eng.shared_institutions,
        "executed_trades_count": len(eng.executed_trades),
    }
    (run_dir / "metrics.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    return summary

all_results = []
for spec in RUN_SPECS:
    tag = spec["tag"]
    seed = int(spec["seed"])
    topo = spec["topology"]
    world_truth = we.generate_ground_truth_world(seed, topo)
    log(f"=== STARTING THEYSING-BABEL-01 WORLD `{tag}` (seed={seed}, topology={topo}) ===")

    # 1. Primary Treatment: Speciation (G1..G6) + First Contact (C1..C3)
    res_contact = await run_decentralized_arm(world_truth, "CONTACT_SPECIATED", RUNS_ROOT / f"{tag}__CONTACT_SPECIATED")
    budget_tok = res_contact["tokens"]["total_smol"]

    # 2. Matched-Budget Isolated Control (G1..G9, Zero Contact) AND Centralized Control (Matched Token Budget) in parallel!
    res_iso, res_cent = await parallel(
        ["ISOLATED_CONTROL", "CENTRALIZED_CONTROL"],
        lambda arm_name: (
            run_decentralized_arm(world_truth, "ISOLATED_CONTROL", RUNS_ROOT / f"{tag}__ISOLATED_CONTROL")
            if arm_name == "ISOLATED_CONTROL"
            else run_centralized_arm(world_truth, RUNS_ROOT / f"{tag}__CENTRALIZED_CONTROL", budget_tok)
        ),
    )

    all_results.append({
        "tag": tag,
        "seed": seed,
        "topology": topo,
        "CONTACT_SPECIATED": res_contact,
        "ISOLATED_CONTROL": res_iso,
        "CENTRALIZED_CONTROL": res_cent,
    })

out_summary = RUNS_ROOT / "babel_workflow_summary.json"
out_summary.parent.mkdir(parents=True, exist_ok=True)
out_summary.write_text(json.dumps(all_results, indent=2) + "\n", encoding="utf-8")
print(json.dumps({"babel_01_done": True, "worlds": len(all_results), "summary_path": str(out_summary)}, indent=2))
