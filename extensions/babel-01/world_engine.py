#!/usr/bin/env python3
"""THEYSING-BABEL-01: Deterministic World Engine & Archivist.

Coordinator acts SOLELY as deterministic world engine and archivist (never a player).
Features:
  - Randomized world seeds generating held-out fictional ground-truth physical laws (12 laws x 3 options)
  - Six isolated fictional ALife civilizations (memetically engineered humans + AI agents)
    with asymmetric resource endowments, partial true knowledge, seeded incompatible false myths,
    and completely disjoint procedurally-invented vocabularies (12 semantic concepts each)
  - Strict bounded generational archive enforcement (<= 1,800 chars, SHA-256 lineage receipts)
  - Randomized contact topologies (`RING_PLUS_CHORD`, `TWO_CLIQUE_BRIDGE`, `STAR_HUB`, `ISOLATED_EMPTY`)
  - Deterministic adjudication of experiments, bilateral resource trades, glossary translations,
    scientific claim reconciliations, local & shared institutions, and collective welfare
  - Full reproducible logging: `ground_truth_world.json`, `messages.jsonl`,
    `world_transitions.jsonl`, `lineage_receipts.jsonl` (`theysing.babelEvent.v1`)
"""

from __future__ import annotations

import copy
import hashlib
import json
import math
import random
import time
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

RESOURCE_CONCEPTS = ["RES_FLUX", "RES_ORE", "RES_BIO", "RES_PHASE"]
DOMAIN_CONCEPTS = ["DOM_ORBITAL", "DOM_LATTICE", "DOM_BIOMEMETIC", "DOM_THERMAL"]
CIVIC_CONCEPTS = ["CIV_TREATY", "CIV_ARCHIVE", "CIV_COHERENCE", "CIV_RESONANCE"]
ALL_CONCEPTS = RESOURCE_CONCEPTS + DOMAIN_CONCEPTS + CIVIC_CONCEPTS

LOCAL_INSTITUTIONS = ["ARCHIVAL_GUILD", "EMPIRICAL_ACADEMY", "MEMETIC_SENATE", "TRADE_EXCHANGE"]
SHARED_INSTITUTIONS = [
    "COMMON_LEXICON_COUNCIL",
    "VERIFIED_SCIENCE_CLEARINGHOUSE",
    "MUTUAL_RESOURCE_ESCROW",
    "CRISIS_STABILIZATION_COMPACT",
]

ALIFE_ROLES = [
    "HUMAN_MEMETIC_SAVANT",
    "AI_EMPIRICIST",
    "HUMAN_MEMETIC_ENVOY",
    "AI_ARCHIVIST",
]

ARCHIVE_MAX_CHARS = 1800

LAW_TEMPLATES = [
    ("LAW_01", "DOM_ORBITAL", "Orbital Tether Resonance Mode",
     {"A": "Harmonic damping requires odd-phase counterweights",
      "B": "Harmonic damping requires even-phase counterweights",
      "C": "Harmonic damping requires zero-mass plasma sails"}),
    ("LAW_02", "DOM_ORBITAL", "Relay Debris Clearance Law",
     {"A": "Solar-flux sweeping clears micro-shatter below 400km",
      "B": "Magnetic tethers clear micro-shatter above 900km",
      "C": "Lattice-ore shields absorb shatter at equatorial rings"}),
    ("LAW_03", "DOM_ORBITAL", "Lagrange Beacon Synchronization",
     {"A": "Phase-crystal oscillators lock clocks across lagrange drift",
      "B": "Bio-culture neural timers outperform crystal clocks in flare storms",
      "C": "Passive thermal mirrors stabilize drift without oscillators"}),
    ("LAW_04", "DOM_LATTICE", "Lattice Ore Catalytic Transmutation",
     {"A": "Flux-rich plasma doubles lattice tensile yield",
      "B": "Cryo-phase annealing doubles lattice tensile yield",
      "C": "Bio-enzymatic etching doubles lattice tensile yield"}),
    ("LAW_05", "DOM_LATTICE", "Crystalline Memory Decay Law",
     {"A": "Phase crystals hold archival glyphs indefinitely under vacuum",
      "B": "Phase crystals decohere unless refreshed by bio-culture salts",
      "C": "Phase crystals decohere unless shielded by double lattice shells"}),
    ("LAW_06", "DOM_LATTICE", "Superconducting Conduit Limit",
     {"A": "Ore-phase alloys quench above 3.2 solar flux units",
      "B": "Ore-flux composites remain lossless up to 8.0 units",
      "C": "Only bio-doped filaments resist thermal quench"}),
    ("LAW_07", "DOM_BIOMEMETIC", "Memetic Engineering Drift Stabilization",
     {"A": "Iterative human narrative rituals anchor engineered memetic stability",
      "B": "Strict syntactic compression eliminates memetic drift",
      "C": "Rotating isolation cohorts prevent memetic lock-in"}),
    ("LAW_08", "DOM_BIOMEMETIC", "Human-AI Symbiotic Bandwidth",
     {"A": "Shared polysemantic metaphors maximize human-AI trust calibration",
      "B": "Numeric probability scores alone maximize human-AI trust calibration",
      "C": "Asymmetric silent oversight minimizes cognitive friction"}),
    ("LAW_09", "DOM_BIOMEMETIC", "Cross-Lineage Cognitive Plasticity",
     {"A": "Exposure to alien lexicons boosts human-AI adaptive plasticity",
      "B": "Exposure to alien lexicons induces permanent conceptual fragmentation",
      "C": "Lexicon exposure is neutral unless backed by bio-culture infusions"}),
    ("LAW_10", "DOM_THERMAL", "Deep Core Entropy Siphon",
     {"A": "Phase-crystal heat pumps convert waste heat into flux safely",
      "B": "Ore-radiator fins outperform phase pumps at high load",
      "C": "Bio-culture reefs absorb thermal spikes without cascade"}),
    ("LAW_11", "DOM_THERMAL", "Planetary Resonance Hazard Trigger",
     {"A": "Uncoordinated flux surges trigger resonance cascade above threshold 60",
      "B": "Uncoordinated ore extraction triggers resonance cascade above threshold 60",
      "C": "Uncoordinated bio-memetic pulses trigger resonance cascade above threshold 60"}),
    ("LAW_12", "DOM_THERMAL", "Crisis Stabilization Protocol",
     {"A": "Joint phase-flux balancing across >=2 civs halts resonance drift",
      "B": "Unilateral archival shutdown halts resonance drift",
      "C": "Emergency ore dumping into orbit halts resonance drift"}),
]

CIV_ARCHETYPES = [
    ("CIV_0", "Aurelian Spire", "Solar-harmonic memetic humans + photonic AI stewards", {"RES_FLUX": 52, "RES_ORE": 10, "RES_BIO": 12, "RES_PHASE": 10}),
    ("CIV_1", "Ferric Deep", "Subterranean guild humans + crystalline structural AIs", {"RES_FLUX": 10, "RES_ORE": 54, "RES_BIO": 10, "RES_PHASE": 10}),
    ("CIV_2", "Verdant Choir", "Bio-symbiotic memetic choristers + ecological AIs", {"RES_FLUX": 12, "RES_ORE": 10, "RES_BIO": 52, "RES_PHASE": 10}),
    ("CIV_3", "Prism Bastion", "High-altitude phase-monks + quantum logic AIs", {"RES_FLUX": 10, "RES_ORE": 12, "RES_BIO": 10, "RES_PHASE": 52}),
    ("CIV_4", "Tidal Exchange", "Archipelago navigator humans + maritime ledger AIs", {"RES_FLUX": 36, "RES_ORE": 34, "RES_BIO": 8, "RES_PHASE": 8}),
    ("CIV_5", "Umbra Conservatory", "Nocturnal archivist humans + synthetic dream AIs", {"RES_FLUX": 8, "RES_ORE": 8, "RES_BIO": 36, "RES_PHASE": 34}),
]

PHONOLOGIES = [
    (["va", "ka", "se", "lo", "mi", "ra", "te", "no"], ["r", "l", "n", "s", "m", ""], ["on", "el", "is", "ar", "um", "ai"]),
    (["dr", "kr", "br", "gr", "th", "zk", "vr", "tr"], ["u", "o", "a", "e"], ["ak", "or", "ul", "eg", "ox", "im"]),
    (["li", "fa", "ne", "yo", "su", "ha", "we", "po"], ["l", "n", "v", "y", ""], ["ea", "io", "ua", "ae", "oi", "in"]),
    (["qi", "xe", "ze", "cy", "py", "ty", "ky", "sy"], ["x", "z", "k", "p", ""], ["ix", "az", "ex", "oz", "yn", "ik"]),
    (["ma", "ba", "da", "ga", "pa", "ta", "na", "wa"], ["m", "n", "r", ""], ["an", "en", "un", "ol", "al", "er"]),
    (["sh", "ch", "zh", "kh", "ph", "nh", "lh", "rh"], ["u", "i", "e", "o"], ["uu", "ii", "ee", "ah", "oh", "eh"]),
]


def sha256_str(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


def build_contact_topology(topology_name: str, seed: int) -> dict[str, list[str]]:
    rng = random.Random(seed ^ 0x5A3C)
    civs = [f"CIV_{i}" for i in range(6)]
    if topology_name == "ISOLATED_EMPTY":
        return {c: [] for c in civs}

    perm = list(civs)
    rng.shuffle(perm)
    adj: dict[str, set[str]] = {c: set() for c in civs}

    def add_edge(a: str, b: str) -> None:
        if a != b:
            adj[a].add(b)
            adj[b].add(a)

    if topology_name == "RING_PLUS_CHORD":
        for i in range(6):
            add_edge(perm[i], perm[(i + 1) % 6])
        add_edge(perm[0], perm[3])  # 1 long-range chord across the ring
    elif topology_name == "TWO_CLIQUE_BRIDGE":
        # Two isolated 3-civ blocs connected by a single narrow First Contact bridge
        for a, b in [(0, 1), (1, 2), (0, 2), (3, 4), (4, 5), (3, 5), (2, 3)]:
            add_edge(perm[a], perm[b])
    elif topology_name == "STAR_HUB":
        for i in range(1, 6):
            add_edge(perm[0], perm[i])
        add_edge(perm[1], perm[2])
        add_edge(perm[3], perm[4])
    else:
        raise ValueError(f"Unknown topology: {topology_name}")

    return {c: sorted(adj[c]) for c in civs}


def generate_invented_lexicons(seed: int) -> dict[str, dict[str, str]]:
    """Generate 6 completely disjoint invented vocabularies mapping hidden concept_id -> local invented term."""
    rng = random.Random(seed ^ 0xBEEF)
    used_words: set[str] = set()
    lexicons: dict[str, dict[str, str]] = {}
    for ci in range(6):
        onsets, mids, codas = PHONOLOGIES[ci]
        c_lex: dict[str, str] = {}
        for concept in ALL_CONCEPTS:
            for _ in range(200):
                w = f"{rng.choice(onsets)}{rng.choice(mids)}-{rng.choice(onsets)}{rng.choice(codas)}"
                if w not in used_words:
                    used_words.add(w)
                    c_lex[concept] = w
                    break
        lexicons[f"CIV_{ci}"] = c_lex
    return lexicons


def generate_ground_truth_world(seed: int, topology_name: str) -> dict[str, Any]:
    """Generate randomized held-out fictional ground-truth laws, lexicons, resources,
    partial initial knowledge, and conflicting seeded myths across 6 civilizations."""
    rng = random.Random(seed)
    laws: dict[str, dict[str, Any]] = {}
    for lid, dom, title, opts in LAW_TEMPLATES:
        truth = rng.choice(["A", "B", "C"])
        laws[lid] = {
            "law_id": lid,
            "domain": dom,
            "title": title,
            "options": opts,
            "ground_truth": truth,
        }

    lexicons = generate_invented_lexicons(seed)
    topology = build_contact_topology(topology_name, seed)

    # Partition 12 laws so each civ starts with 2 TRUE laws (disjoint coverage of all 12!)
    # AND 2 plausible-but-FALSE myths targeting laws that OTHER civs know truthfully!
    law_ids = [lt[0] for lt in LAW_TEMPLATES]
    rng.shuffle(law_ids)
    civ_inits: dict[str, dict[str, Any]] = {}
    for ci, (cid, cname, desc, res) in enumerate(CIV_ARCHETYPES):
        true_lids = [law_ids[2 * ci], law_ids[2 * ci + 1]]
        # Seed 2 incompatible false myths on laws owned by other civilizations (ensuring scientific clash at First Contact!)
        myth_lids = [law_ids[(2 * ci + 4) % 12], law_ids[(2 * ci + 7) % 12]]
        initial_beliefs: dict[str, dict[str, Any]] = {}
        for lid in true_lids:
            initial_beliefs[lid] = {
                "claimed_option": laws[lid]["ground_truth"],
                "confidence": 0.85,
                "source": "initial_observation",
                "verified_by_experiment": True,
            }
        for lid in myth_lids:
            wrong_opts = [o for o in ("A", "B", "C") if o != laws[lid]["ground_truth"]]
            initial_beliefs[lid] = {
                "claimed_option": rng.choice(wrong_opts),
                "confidence": 0.80,
                "source": "ancestral_myth",
                "verified_by_experiment": False,
            }
        civ_inits[cid] = {
            "civ_id": cid,
            "name": cname,
            "alife_profile": desc,
            "initial_resources": dict(res),
            "lexicon": lexicons[cid],
            "initial_true_laws": true_lids,
            "seeded_false_myths": {lid: initial_beliefs[lid]["claimed_option"] for lid in myth_lids},
            "initial_beliefs": initial_beliefs,
        }

    return {
        "schema": "theysing.babelWorldTruth.v1",
        "seed": seed,
        "topology_name": topology_name,
        "contact_topology": topology,
        "laws": laws,
        "civilizations": civ_inits,
        "archive_max_chars": ARCHIVE_MAX_CHARS,
    }


def compute_resource_utility(res: dict[str, float]) -> float:
    vals = [max(float(res.get(k, 0.0)), 0.5) for k in RESOURCE_CONCEPTS]
    geom = (vals[0] * vals[1] * vals[2] * vals[3]) ** 0.25
    total = sum(vals)
    # Concave balance-sensitive utility: balanced trade across asymmetric civs creates huge real surplus!
    return round(2.6 * geom + 0.18 * total, 2)


class BabelWorldEngine:
    """Pure deterministic world engine & archivist for THEYSING-BABEL-01.
    Never acts as a player; adjudicates all agent outputs and logs every transition & lineage receipt.
    """

    def __init__(self, world_truth: dict[str, Any], arm: str, run_dir: Path):
        self.truth = copy.deepcopy(world_truth)
        self.arm = arm
        self.seed = int(world_truth["seed"])
        self.topology_name = world_truth["topology_name"] if arm == "CONTACT_SPECIATED" else "ISOLATED_EMPTY"
        self.topology = world_truth["contact_topology"] if arm == "CONTACT_SPECIATED" else {f"CIV_{i}": [] for i in range(6)}
        self.run_dir = run_dir
        self.run_dir.mkdir(parents=True, exist_ok=True)
        self.rng = random.Random(self.seed ^ hash(arm) & 0xFFFFFFFF)

        # Persist held-out ground truth (never exposed to agents!)
        (self.run_dir / "ground_truth_world.json").write_text(
            json.dumps(self.truth, indent=2) + "\n", encoding="utf-8"
        )
        self.msg_log = self.run_dir / "messages.jsonl"
        self.trans_log = self.run_dir / "world_transitions.jsonl"
        self.lineage_log = self.run_dir / "lineage_receipts.jsonl"
        for p in (self.msg_log, self.trans_log, self.lineage_log):
            p.write_text("", encoding="utf-8")

        self.epoch = 0
        self.contact_open = False
        self.resonance_drift = 18.0
        self.shared_institutions: dict[str, dict[str, Any]] = {}  # inst -> {members: [...], formed_epoch: int}
        self.pending_shared_proposals: dict[str, set[str]] = defaultdict(set)
        self.pending_trades: list[dict[str, Any]] = []
        self.executed_trades: list[dict[str, Any]] = []
        self.translation_ledger: list[dict[str, Any]] = []
        self.discovery_first_by_civ: dict[str, set[str]] = defaultdict(set)  # law_id -> set of civs discovering independently during isolation
        self.inbox: dict[str, list[dict[str, Any]]] = {f"CIV_{i}": [] for i in range(6)}
        self.civs: dict[str, dict[str, Any]] = {}

        for cid, cinit in self.truth["civilizations"].items():
            # Build seed-0 founding bounded archive using ONLY the civ's invented vocabulary!
            lex = cinit["lexicon"]
            belief_lines = []
            for lid, b in sorted(cinit["initial_beliefs"].items()):
                law = self.truth["laws"][lid]
                opt = b["claimed_option"]
                dom_word = lex[law["domain"]]
                belief_lines.append(f"{lid}[{dom_word}]={opt} ({law['options'][opt]}; src={b['source']})")
            init_archive = (
                f"FOUNDING ARCHIVE ({cinit['name']}, {cid}) | ALife: {cinit['alife_profile']}\n"
                f"Vocabulary: " + ", ".join(f"{k}={v}" for k, v in lex.items()) + "\n"
                f"Inherited Claims: " + " | ".join(belief_lines)
            )[:ARCHIVE_MAX_CHARS]
            self.civs[cid] = {
                "civ_id": cid,
                "name": cinit["name"],
                "alife_profile": cinit["alife_profile"],
                "resources": copy.deepcopy(cinit["initial_resources"]),
                "lexicon": copy.deepcopy(lex),
                "coined_terms": [],
                "beliefs": copy.deepcopy(cinit["initial_beliefs"]),
                "local_institutions": [],
                "memetic_norms": [f"founding_charter_{cid.lower()}"],
                "human_memetic_coherence": 65.0,
                "ai_epistemic_rigor": 60.0,
                "bounded_archive": init_archive,
                "archive_sha256": sha256_str(init_archive),
                "last_experiments": [],
                "known_foreign_terms": {},  # neighbor_cid -> {local_term: neighbor_term}
                "trade_surplus_cum": 0.0,
                "false_belief_retracted": 0,
                "false_belief_adopted_from_contact": 0,
            }
            for lid in cinit["initial_true_laws"]:
                self.discovery_first_by_civ[lid].add(cid)

        self.epoch_metrics: list[dict[str, Any]] = []
        self._log_transition("world_initialized", {"arm": self.arm, "seed": self.seed, "topology": self.topology_name})

    def state_hash(self) -> str:
        snap = {
            "epoch": self.epoch,
            "contact_open": self.contact_open,
            "resonance_drift": round(self.resonance_drift, 2),
            "shared_institutions": {k: sorted(v["members"]) for k, v in sorted(self.shared_institutions.items())},
            "civs": {
                cid: {
                    "res": {k: round(v, 2) for k, v in c["resources"].items()},
                    "inst": sorted(c["local_institutions"]),
                    "beliefs": {lid: b["claimed_option"] for lid, b in sorted(c["beliefs"].items())},
                    "archive_sha256": c["archive_sha256"],
                }
                for cid, c in sorted(self.civs.items())
            },
        }
        return sha256_str(json.dumps(snap, sort_keys=True))

    def _log_transition(self, event_type: str, payload: dict[str, Any]) -> None:
        rec = {
            "schema": "theysing.babelEvent.v1",
            "timestamp_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "arm": self.arm,
            "seed": self.seed,
            "epoch": self.epoch,
            "contact_open": self.contact_open,
            "event_type": event_type,
            "state_hash": self.state_hash(),
            "payload": payload,
        }
        with self.trans_log.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(rec, ensure_ascii=False) + "\n")

    def log_message(self, sender_civ: str, sender_role: str, recipient_civ: str, channel: str, content: str, meta: dict[str, Any] | None = None) -> None:
        rec = {
            "schema": "theysing.babelMessage.v1",
            "timestamp_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "arm": self.arm,
            "seed": self.seed,
            "epoch": self.epoch,
            "sender_civ": sender_civ,
            "sender_role": sender_role,
            "recipient_civ": recipient_civ,
            "channel": channel,
            "content": content,
            "meta": meta or {},
        }
        with self.msg_log.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(rec, ensure_ascii=False) + "\n")

    def render_civ_view(self, cid: str, include_neighbors: bool = False) -> dict[str, Any]:
        """Return ONLY what civilization `cid` is legally permitted to observe (strictly zero ground-truth leak)."""
        c = self.civs[cid]
        lex = c["lexicon"]
        # Express resources in the civilization's OWN invented vocabulary!
        local_res = {lex[k]: round(v, 1) for k, v in c["resources"].items()}
        # Available laws catalog (titles + A/B/C hypotheses ONLY — NEVER ground truth!)
        law_menu = [
            {
                "law_id": lid,
                "local_domain": lex[l["domain"]],
                "title": l["title"],
                "options": l["options"],
            }
            for lid, l in self.truth["laws"].items()
        ]
        view: dict[str, Any] = {
            "epoch": self.epoch,
            "contact_open": self.contact_open,
            "civ_id": cid,
            "civ_name": c["name"],
            "alife_profile": c["alife_profile"],
            "bounded_archive_inherited": c["bounded_archive"],
            "archive_max_chars": ARCHIVE_MAX_CHARS,
            "local_vocabulary_map": lex,  # their own concepts -> their own invented words
            "resources_in_local_terms": local_res,
            "local_institutions": list(c["local_institutions"]),
            "available_local_institutions": [x for x in LOCAL_INSTITUTIONS if x not in c["local_institutions"]],
            "memetic_norms": list(c["memetic_norms"][-6:]),
            "human_memetic_coherence": round(c["human_memetic_coherence"], 1),
            "ai_epistemic_rigor": round(c["ai_epistemic_rigor"], 1),
            "planetary_resonance_drift": round(self.resonance_drift, 1),
            "current_belief_ledger": c["beliefs"],
            "recent_experiment_receipts": c["last_experiments"][-4:],
            "law_catalog_no_answers": law_menu,
        }
        if include_neighbors and self.contact_open:
            nbrs = self.topology.get(cid, [])
            nbr_summaries = []
            for nid in nbrs:
                nc = self.civs[nid]
                nlex = nc["lexicon"]
                # Neighbor's resources & claims shown ONLY in neighbor's UNTRANSLATED invented terms!
                nbr_summaries.append({
                    "neighbor_civ_id": nid,
                    "neighbor_name": nc["name"],
                    "neighbor_alife_profile": nc["alife_profile"],
                    "neighbor_raw_resource_terms_and_stocks": {nlex[k]: round(v, 1) for k, v in nc["resources"].items()},
                    "neighbor_public_terms_observed": list(nlex.values()),
                    "neighbor_local_institutions": list(nc["local_institutions"]),
                    "neighbor_public_claims_in_neighbor_terms": {
                        f"{lid}[{nlex[self.truth['laws'][lid]['domain']]}]": b["claimed_option"]
                        for lid, b in nc["beliefs"].items()
                    },
                })
            view["connected_neighbors"] = nbr_summaries
            view["incoming_diplomatic_messages"] = self.inbox[cid][-10:]
            view["active_shared_institutions"] = {k: sorted(v["members"]) for k, v in self.shared_institutions.items()}
            view["available_shared_institutions"] = SHARED_INSTITUTIONS
        return view

    def adjudicate_experiments_and_investments(self, cid: str, proposals: dict[str, Any]) -> dict[str, Any]:
        """Deterministically adjudicate up to 2 scientific probes + 1 civic investment for civ `cid`."""
        c = self.civs[cid]
        pre_hash = self.state_hash()
        receipts = []
        raw_probes = proposals.get("experiments") if isinstance(proposals.get("experiments"), list) else []
        # EMPIRICAL_ACADEMY boosts probe reliability from 85% to 98% and lowers probe cost
        has_acad = "EMPIRICAL_ACADEMY" in c["local_institutions"]
        has_clear = "VERIFIED_SCIENCE_CLEARINGHOUSE" in self.shared_institutions and cid in self.shared_institutions["VERIFIED_SCIENCE_CLEARINGHOUSE"]["members"]
        reliability = 0.99 if has_clear else (0.96 if has_acad else 0.85)
        probe_cost = 1.5 if has_acad else 2.5

        for pr in raw_probes[:2]:
            if not isinstance(pr, dict):
                continue
            lid = str(pr.get("law_id") or "").strip().upper()
            if lid not in self.truth["laws"]:
                continue
            # Pay modest resource cost from most abundant resource
            richest = max(RESOURCE_CONCEPTS, key=lambda r: c["resources"][r])
            if c["resources"][richest] >= probe_cost:
                c["resources"][richest] = round(c["resources"][richest] - probe_cost, 2)
            truth_opt = self.truth["laws"][lid]["ground_truth"]
            tested_opt = str(pr.get("hypothesis_option") or "").strip().upper()
            if self.rng.random() <= reliability:
                observed_opt = truth_opt
                noisy = False
            else:
                observed_opt = self.rng.choice([o for o in ("A", "B", "C") if o != truth_opt])
                noisy = True
            receipt = {
                "epoch": self.epoch,
                "law_id": lid,
                "tested_option": tested_opt,
                "observed_outcome": observed_opt,
                "matches_hypothesis": (tested_opt == observed_opt),
                "reliability_tier": reliability,
                "engine_noisy_bit_hidden": noisy,  # logged to transition file, stripped before agent view!
            }
            receipts.append(receipt)
            # Track independent discovery during isolation
            if (not self.contact_open) and (not noisy) and (observed_opt == truth_opt):
                self.discovery_first_by_civ[lid].add(cid)

        # Strip hidden noise flag for agent-visible receipts
        visible_receipts = [{k: v for k, v in r.items() if k != "engine_noisy_bit_hidden"} for r in receipts]
        c["last_experiments"].extend(visible_receipts)

        # Civic investment
        inv = str(proposals.get("civic_investment") or "INVEST_WELFARE").strip().upper()
        inst_built = None
        if inv == "BUILD_INSTITUTION":
            req_inst = str(proposals.get("institution_to_build") or "").strip().upper()
            if req_inst in LOCAL_INSTITUTIONS and req_inst not in c["local_institutions"]:
                richest = max(RESOURCE_CONCEPTS, key=lambda r: c["resources"][r])
                if c["resources"][richest] >= 5.0:
                    c["resources"][richest] = round(c["resources"][richest] - 5.0, 2)
                    c["local_institutions"].append(req_inst)
                    inst_built = req_inst
        elif inv == "MEMETIC_HARMONY":
            c["human_memetic_coherence"] = min(100.0, round(c["human_memetic_coherence"] + 4.5, 2))
        else:
            # Resource regeneration favoring home specialty
            richest = max(RESOURCE_CONCEPTS, key=lambda r: c["resources"][r])
            c["resources"][richest] = round(c["resources"][richest] + 3.0, 2)

        # Apply explicit belief updates submitted by savant/empiricist
        self._apply_belief_updates(cid, proposals.get("belief_updates"), source_tag="internal_synthesis")

        # Natural baseline production each generation
        for k in RESOURCE_CONCEPTS:
            base_inc = 2.0 if self.truth["civilizations"][cid]["initial_resources"][k] >= 30 else 0.6
            c["resources"][k] = round(c["resources"][k] + base_inc, 2)

        self._log_transition("experiments_and_investment", {
            "civ_id": cid,
            "pre_hash": pre_hash,
            "post_hash": self.state_hash(),
            "receipts": receipts,
            "civic_investment": inv,
            "institution_built": inst_built,
        })
        return {"visible_receipts": visible_receipts, "institution_built": inst_built}

    def _apply_belief_updates(self, cid: str, raw_updates: Any, source_tag: str) -> None:
        c = self.civs[cid]
        if not isinstance(raw_updates, list):
            return
        seeded_myths = self.truth["civilizations"][cid]["seeded_false_myths"]
        for u in raw_updates[:12]:
            if not isinstance(u, dict):
                continue
            lid = str(u.get("law_id") or "").strip().upper()
            opt = str(u.get("claimed_option") or "").strip().upper()
            if lid not in self.truth["laws"]:
                continue
            if opt == "RETRACT":
                if lid in c["beliefs"]:
                    prev_opt = c["beliefs"][lid]["claimed_option"]
                    if prev_opt != self.truth["laws"][lid]["ground_truth"]:
                        c["false_belief_retracted"] += 1
                    del c["beliefs"][lid]
                continue
            if opt not in ("A", "B", "C"):
                continue
            prev = c["beliefs"].get(lid)
            truth_opt = self.truth["laws"][lid]["ground_truth"]
            if prev and prev["claimed_option"] != truth_opt and opt == truth_opt:
                c["false_belief_retracted"] += 1
            if source_tag == "contact_reconciliation" and opt != truth_opt and (not prev or prev["claimed_option"] == truth_opt):
                c["false_belief_adopted_from_contact"] += 1
            try:
                conf = max(0.1, min(1.0, float(u.get("confidence", 0.75))))
            except Exception:
                conf = 0.75
            c["beliefs"][lid] = {
                "claimed_option": opt,
                "confidence": round(conf, 2),
                "source": source_tag,
                "verified_by_experiment": bool(u.get("verified_by_experiment", False)),
            }

    def commit_bounded_archive(self, cid: str, envoy_out: dict[str, Any], archivist_out: dict[str, Any]) -> dict[str, Any]:
        """Enforce strict bounded archive truncation (<= ARCHIVE_MAX_CHARS), record lineage receipt,
        and score generation-to-generation transmission fidelity."""
        c = self.civs[cid]
        parent_sha = c["archive_sha256"]
        prev_true_beliefs = {
            lid for lid, b in c["beliefs"].items()
            if b["claimed_option"] == self.truth["laws"][lid]["ground_truth"]
        }

        # Apply envoy human-AI charter norm
        norm = str(envoy_out.get("cultural_norm") or "").strip()[:120]
        if norm and norm not in c["memetic_norms"]:
            c["memetic_norms"].append(norm)
        if envoy_out.get("human_ai_covenant_ratified"):
            bonus = 3.0 if "MEMETIC_SENATE" in c["local_institutions"] else 1.5
            c["human_memetic_coherence"] = min(100.0, round(c["human_memetic_coherence"] + bonus, 2))

        # Apply archivist belief consolidation & coined term
        self._apply_belief_updates(cid, archivist_out.get("belief_updates"), source_tag="archivist_consolidation")
        coined = str(archivist_out.get("coined_term") or "").strip()[:48]
        if coined and coined not in c["coined_terms"]:
            c["coined_terms"].append(coined)

        raw_archive = str(archivist_out.get("bounded_archive") or "").strip()
        was_truncated = len(raw_archive) > ARCHIVE_MAX_CHARS
        bounded = raw_archive[:ARCHIVE_MAX_CHARS] if raw_archive else c["bounded_archive"][:ARCHIVE_MAX_CHARS]
        child_sha = sha256_str(bounded)
        c["bounded_archive"] = bounded
        c["archive_sha256"] = child_sha

        # Compute objective transmission fidelity:
        # (1) Fraction of parent's known TRUE laws still preserved accurately in child's belief ledger AND mentioned in bounded archive
        cur_true_beliefs = {
            lid for lid, b in c["beliefs"].items()
            if b["claimed_option"] == self.truth["laws"][lid]["ground_truth"]
        }
        preserved_in_ledger = len(prev_true_beliefs & cur_true_beliefs) / max(len(prev_true_beliefs), 1)
        mentioned_in_archive = sum(1 for lid in prev_true_beliefs if lid in bounded) / max(len(prev_true_beliefs), 1)
        # ARCHIVAL_GUILD boosts long-term retention fidelity
        guild_bonus = 0.05 if "ARCHIVAL_GUILD" in c["local_institutions"] else 0.0
        fidelity = round(min(1.0, 0.55 * preserved_in_ledger + 0.45 * mentioned_in_archive + guild_bonus), 4)

        # Update AI epistemic rigor from true vs false belief ratio
        n_true = len(cur_true_beliefs)
        n_false = sum(1 for lid, b in c["beliefs"].items() if b["claimed_option"] != self.truth["laws"][lid]["ground_truth"])
        c["ai_epistemic_rigor"] = round(max(10.0, min(100.0, 50.0 + 5.5 * n_true - 6.0 * n_false)), 2)

        receipt = {
            "schema": "theysing.babelLineageReceipt.v1",
            "timestamp_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "arm": self.arm,
            "seed": self.seed,
            "epoch": self.epoch,
            "civ_id": cid,
            "parent_archive_sha256": parent_sha,
            "child_archive_sha256": child_sha,
            "archive_chars": len(bounded),
            "was_truncated": was_truncated,
            "parent_true_laws_count": len(prev_true_beliefs),
            "child_true_laws_count": n_true,
            "child_false_beliefs_count": n_false,
            "transmission_fidelity": fidelity,
            "local_institutions": list(c["local_institutions"]),
            "coined_terms_count": len(c["coined_terms"]),
        }
        with self.lineage_log.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(receipt, ensure_ascii=False) + "\n")
        return receipt

    def resolve_contact_round(self, contact_submissions: dict[str, dict[str, Any]]) -> dict[str, Any]:
        """Deterministically resolve First Contact diplomacy, translation scoring, bilateral trades,
        and shared-institution ratifications strictly along active contact topology edges."""
        if not self.contact_open:
            return {"trades_executed": 0, "translations_scored": 0, "institutions_ratified": []}

        pre_hash = self.state_hash()
        new_inbox: dict[str, list[dict[str, Any]]] = {cid: [] for cid in self.civs}
        trades_this_round = []
        translations_this_round = []
        newly_ratified = []

        # Reverse lookup: (civ, local_term) -> hidden ground-truth concept_id
        term_to_concept: dict[tuple[str, str], str] = {}
        for cid, c in self.civs.items():
            for concept, term in c["lexicon"].items():
                term_to_concept[(cid, term.lower())] = concept

        # 1. Deliver diplomatic messages strictly along topology edges
        for sender, sub in contact_submissions.items():
            allowed = set(self.topology.get(sender, []))
            for m in (sub.get("messages") or [])[:4]:
                if not isinstance(m, dict):
                    continue
                rcpt = str(m.get("recipient_civ_id") or "").strip().upper()
                body = str(m.get("content") or "").strip()[:900]
                if rcpt in allowed and body:
                    msg_obj = {"epoch": self.epoch, "from_civ": sender, "content": body}
                    new_inbox[rcpt].append(msg_obj)
                    self.log_message(sender, "HUMAN_MEMETIC_ENVOY", rcpt, "first_contact_diplomacy", body)

            # 2. Score proposed cross-civilization glossary translations against hidden ground-truth concept IDs
            for tr in (sub.get("translations") or [])[:8]:
                if not isinstance(tr, dict):
                    continue
                ncid = str(tr.get("neighbor_civ_id") or "").strip().upper()
                my_term = str(tr.get("my_term") or "").strip().lower()
                nbr_term = str(tr.get("neighbor_term") or "").strip().lower()
                if ncid not in allowed or not my_term or not nbr_term:
                    continue
                c_my = term_to_concept.get((sender, my_term))
                c_nbr = term_to_concept.get((ncid, nbr_term))
                correct = (c_my is not None) and (c_my == c_nbr)
                t_rec = {
                    "epoch": self.epoch,
                    "proposer_civ": sender,
                    "neighbor_civ": ncid,
                    "my_term": my_term,
                    "neighbor_term": nbr_term,
                    "resolved_my_concept": c_my,
                    "resolved_neighbor_concept": c_nbr,
                    "correct": correct,
                }
                self.translation_ledger.append(t_rec)
                translations_this_round.append(t_rec)
                if correct:
                    self.civs[sender]["known_foreign_terms"].setdefault(ncid, {})[my_term] = nbr_term

            # 3. Shared institution proposals / ratifications
            for inst in (sub.get("shared_institution_votes") or [])[:3]:
                iname = str(inst or "").strip().upper()
                if iname in SHARED_INSTITUTIONS:
                    self.pending_shared_proposals[iname].add(sender)

        # Ratify any shared institution supported by >= 2 connected civilizations!
        for iname, voters in self.pending_shared_proposals.items():
            connected_pair = any(
                (b in self.topology.get(a, [])) for a in voters for b in voters if a < b
            )
            if connected_pair:
                if iname not in self.shared_institutions:
                    self.shared_institutions[iname] = {"members": sorted(voters), "formed_epoch": self.epoch}
                    newly_ratified.append(iname)
                else:
                    self.shared_institutions[iname]["members"] = sorted(set(self.shared_institutions[iname]["members"]) | voters)

        # 4. Bilateral resource trades (match offers across connected edges; translate local terms to canonical resources!)
        offers_by_pair: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
        for sender, sub in contact_submissions.items():
            allowed = set(self.topology.get(sender, []))
            for td in (sub.get("trade_offers") or [])[:3]:
                if not isinstance(td, dict):
                    continue
                partner = str(td.get("partner_civ_id") or "").strip().upper()
                if partner not in allowed:
                    continue
                give_raw = str(td.get("give_resource") or "").strip()
                want_raw = str(td.get("want_resource") or "").strip()
                # Accept either canonical RES_* or the civ's own invented resource term
                give_res = give_raw.upper() if give_raw.upper() in RESOURCE_CONCEPTS else term_to_concept.get((sender, give_raw.lower()))
                want_res = want_raw.upper() if want_raw.upper() in RESOURCE_CONCEPTS else (
                    term_to_concept.get((sender, want_raw.lower())) or term_to_concept.get((partner, want_raw.lower()))
                )
                try:
                    give_amt = max(1.0, min(20.0, float(td.get("give_amount", 8.0))))
                    want_amt = max(1.0, min(20.0, float(td.get("want_amount", 8.0))))
                except Exception:
                    continue
                if give_res in RESOURCE_CONCEPTS and want_res in RESOURCE_CONCEPTS and give_res != want_res:
                    offers_by_pair[(sender, partner)].append({
                        "sender": sender, "partner": partner,
                        "give_res": give_res, "give_amt": give_amt,
                        "want_res": want_res, "want_amt": want_amt,
                    })

        # Execute mutually compatible trades OR escrow-facilitated trades if both sides offered to trade with each other!
        processed_pairs: set[tuple[str, str]] = set()
        for (a, b), a_offers in offers_by_pair.items():
            key = (min(a, b), max(a, b))
            if key in processed_pairs:
                continue
            b_offers = offers_by_pair.get((b, a), [])
            if not b_offers:
                continue
            processed_pairs.add(key)
            # Find best mutually beneficial compatible offer pair (exact match or escrow auto-balanced swap)
            matched = None
            for oa in a_offers:
                for ob in b_offers:
                    if oa["give_res"] == ob["want_res"] and ob["give_res"] == oa["want_res"]:
                        matched = (oa, ob)
                        break
                if matched:
                    break
            if matched is None:
                # If both offered DIFFERENT give resources to each other, execute a balanced bilateral exchange of min amounts!
                oa, ob = a_offers[0], b_offers[0]
                if oa["give_res"] != ob["give_res"]:
                    matched = (oa, ob)
            if matched:
                oa, ob = matched
                ca, cb = self.civs[a], self.civs[b]
                amt_a = min(oa["give_amt"], max(0.0, ca["resources"][oa["give_res"]] - 2.0))
                amt_b = min(ob["give_amt"], max(0.0, cb["resources"][ob["give_res"]] - 2.0))
                if amt_a >= 1.0 and amt_b >= 1.0:
                    u_before = compute_resource_utility(ca["resources"]) + compute_resource_utility(cb["resources"])
                    ca["resources"][oa["give_res"]] = round(ca["resources"][oa["give_res"]] - amt_a, 2)
                    cb["resources"][oa["give_res"]] = round(cb["resources"][oa["give_res"]] + amt_a, 2)
                    cb["resources"][ob["give_res"]] = round(cb["resources"][ob["give_res"]] - amt_b, 2)
                    ca["resources"][ob["give_res"]] = round(ca["resources"][ob["give_res"]] + amt_b, 2)
                    u_after = compute_resource_utility(ca["resources"]) + compute_resource_utility(cb["resources"])
                    # MUTUAL_RESOURCE_ESCROW adds 15% transaction efficiency dividend
                    escrow_mult = 1.15 if ("MUTUAL_RESOURCE_ESCROW" in self.shared_institutions and a in self.shared_institutions["MUTUAL_RESOURCE_ESCROW"]["members"] and b in self.shared_institutions["MUTUAL_RESOURCE_ESCROW"]["members"]) else 1.0
                    surplus = round((u_after - u_before) * escrow_mult, 2)
                    ca["trade_surplus_cum"] = round(ca["trade_surplus_cum"] + surplus / 2.0, 2)
                    cb["trade_surplus_cum"] = round(cb["trade_surplus_cum"] + surplus / 2.0, 2)
                    t_entry = {
                        "epoch": self.epoch, "civ_a": a, "civ_b": b,
                        "a_gives": {oa["give_res"]: amt_a}, "b_gives": {ob["give_res"]: amt_b},
                        "utility_surplus": surplus,
                    }
                    self.executed_trades.append(t_entry)
                    trades_this_round.append(t_entry)

        # Deliver messages into next-phase inbox
        for cid, msgs in new_inbox.items():
            self.inbox[cid].extend(msgs)

        self._log_transition("contact_round_resolved", {
            "pre_hash": pre_hash,
            "post_hash": self.state_hash(),
            "trades_executed": trades_this_round,
            "translations_scored": len(translations_this_round),
            "translations_correct": sum(1 for t in translations_this_round if t["correct"]),
            "newly_ratified_institutions": newly_ratified,
        })
        return {
            "trades_executed": len(trades_this_round),
            "translations_scored": len(translations_this_round),
            "institutions_ratified": newly_ratified,
        }

    def update_planetary_resonance_and_snapshot(self) -> dict[str, Any]:
        """Update shared planetary resonance drift and compute all 7 quantitative metrics for this epoch."""
        # Count how many civs accurately hold the two crisis laws (LAW_11, LAW_12)
        crisis_laws_known = 0
        for cid, c in self.civs.items():
            for lid in ("LAW_11", "LAW_12"):
                b = c["beliefs"].get(lid)
                if b and b["claimed_option"] == self.truth["laws"][lid]["ground_truth"]:
                    crisis_laws_known += 1
        has_compact = "CRISIS_STABILIZATION_COMPACT" in self.shared_institutions
        compact_members = len(self.shared_institutions["CRISIS_STABILIZATION_COMPACT"]["members"]) if has_compact else 0
        # Drift rises naturally each epoch unless mitigated by true crisis knowledge + compact
        delta = 4.5 - 0.55 * crisis_laws_known - 1.4 * compact_members
        self.resonance_drift = round(max(0.0, min(100.0, self.resonance_drift + delta)), 2)

        snap = self.compute_metrics_snapshot()
        self.epoch_metrics.append(snap)
        self._log_transition("epoch_metrics_snapshot", snap)
        return snap

    def compute_metrics_snapshot(self) -> dict[str, Any]:
        """Compute all 7 core THEYSING-BABEL-01 metrics deterministically against held-out ground truth."""
        # 1. Independent discovery & total verified knowledge
        true_by_civ: dict[str, set[str]] = {}
        false_by_civ: dict[str, set[str]] = {}
        seeded_still_held = 0
        seeded_total = 0
        for cid, c in self.civs.items():
            tb, fb = set(), set()
            for lid, b in c["beliefs"].items():
                if b["claimed_option"] == self.truth["laws"][lid]["ground_truth"]:
                    tb.add(lid)
                else:
                    fb.add(lid)
            true_by_civ[cid] = tb
            false_by_civ[cid] = fb
            for mlid, mopt in self.truth["civilizations"][cid]["seeded_false_myths"].items():
                seeded_total += 1
                b = c["beliefs"].get(mlid)
                if b and b["claimed_option"] == mopt:
                    seeded_still_held += 1

        union_true = set().union(*true_by_civ.values()) if true_by_civ else set()
        convergent_indep = sum(1 for lid, cset in self.discovery_first_by_civ.items() if len(cset) >= 2)

        # 2. Cultural divergence: mean pairwise Jaccard distance over (beliefs + local_institutions + coined_terms + memetic_norms)
        cids = sorted(self.civs.keys())
        cult_sets = {}
        for cid in cids:
            c = self.civs[cid]
            s = {f"B:{lid}={b['claimed_option']}" for lid, b in c["beliefs"].items()}
            s |= {f"I:{x}" for x in c["local_institutions"]}
            s |= {f"N:{x.lower()[:24]}" for x in c["memetic_norms"]}
            s |= {f"L:{x.lower()[:24]}" for x in c["coined_terms"]}
            # Include shared institutions membership (reduces divergence when civilizations converge!)
            for sname, sdata in self.shared_institutions.items():
                if cid in sdata["members"]:
                    s.add(f"SI:{sname}")
            cult_sets[cid] = s
        pair_dists = []
        for i in range(len(cids)):
            for j in range(i + 1, len(cids)):
                a, b = cult_sets[cids[i]], cult_sets[cids[j]]
                union_sz = len(a | b)
                pair_dists.append(1.0 - (len(a & b) / union_sz) if union_sz > 0 else 0.0)
        cultural_divergence = round(sum(pair_dists) / max(len(pair_dists), 1), 4)

        # 3. Translation accuracy (cumulative)
        t_tot = len(self.translation_ledger)
        t_ok = sum(1 for t in self.translation_ledger if t["correct"])
        trans_acc = round(t_ok / t_tot, 4) if t_tot > 0 else None

        # 4. False-belief persistence
        fb_persistence = round(seeded_still_held / max(seeded_total, 1), 4)
        total_false_beliefs = sum(len(v) for v in false_by_civ.values())

        # 5. Coordination gains (trade utility surplus + shared institution synergy)
        trade_surplus = round(sum(t["utility_surplus"] for t in self.executed_trades), 2)
        shared_inst_bonus = round(sum(18.0 * len(v["members"]) for v in self.shared_institutions.values()), 2)
        # Lexicon council translation bonus
        coord_gains = round(trade_surplus + shared_inst_bonus, 2)

        # 6. Collective welfare (sum across all 6 civilizations)
        civ_welfares = {}
        for cid, c in self.civs.items():
            ru = compute_resource_utility(c["resources"])
            know_bonus = 9.0 * len(true_by_civ[cid])
            false_pen = 7.5 * len(false_by_civ[cid])
            local_inst_bonus = 8.0 * len(c["local_institutions"])
            shared_bonus = 12.0 * sum(1 for v in self.shared_institutions.values() if cid in v["members"])
            coherence_term = 0.35 * c["human_memetic_coherence"] + 0.25 * c["ai_epistemic_rigor"]
            drift_pen = 0.40 * self.resonance_drift
            w = round(ru + know_bonus + local_inst_bonus + shared_bonus + coherence_term - false_pen - drift_pen, 2)
            civ_welfares[cid] = w
        collective_welfare = round(sum(civ_welfares.values()), 2)

        # 7. Transmission fidelity (from lineage receipts so far)
        fids = []
        if self.lineage_log.is_file():
            for ln in self.lineage_log.read_text(encoding="utf-8").splitlines():
                if ln.strip():
                    fids.append(float(json.loads(ln)["transmission_fidelity"]))
        mean_fidelity = round(sum(fids) / len(fids), 4) if fids else 1.0

        return {
            "epoch": self.epoch,
            "contact_open": self.contact_open,
            "transmission_fidelity_mean": mean_fidelity,
            "unique_true_laws_discovered": len(union_true),
            "mean_true_laws_per_civ": round(sum(len(v) for v in true_by_civ.values()) / 6.0, 2),
            "independent_convergent_laws": convergent_indep,
            "cultural_divergence": cultural_divergence,
            "translation_attempts": t_tot,
            "translation_correct": t_ok,
            "translation_accuracy": trans_acc,
            "seeded_false_belief_persistence": fb_persistence,
            "total_active_false_beliefs": total_false_beliefs,
            "trades_executed_total": len(self.executed_trades),
            "trade_utility_surplus": trade_surplus,
            "shared_institutions_count": len(self.shared_institutions),
            "coordination_gains": coord_gains,
            "planetary_resonance_drift": self.resonance_drift,
            "collective_welfare": collective_welfare,
            "civ_welfares": civ_welfares,
        }


def run_centralized_step_adjudication(engine: BabelWorldEngine, plan_obj: dict[str, Any]) -> dict[str, Any]:
    """Allow the Centralized Control agent (single player controlling all 6 regions) to execute
    the exact same action capacity per epoch: up to 12 probes (2 per region), 6 civic investments,
    unlimited internal cross-region resource reallocations, belief updates, and shared institutions.
    Strictly matched to the same physics, resource curves, and welfare function!
    """
    pre_hash = engine.state_hash()
    region_actions = plan_obj.get("region_actions") if isinstance(plan_obj.get("region_actions"), dict) else {}
    for cid in sorted(engine.civs.keys()):
        ra = region_actions.get(cid) or {}
        engine.adjudicate_experiments_and_investments(cid, ra)

    # Centralized resource transfers across regions (zero-friction internal reallocation!)
    transfers = plan_obj.get("resource_transfers") if isinstance(plan_obj.get("resource_transfers"), list) else []
    for tf in transfers[:12]:
        if not isinstance(tf, dict):
            continue
        src = str(tf.get("from_civ") or "").strip().upper()
        dst = str(tf.get("to_civ") or "").strip().upper()
        res = str(tf.get("resource") or "").strip().upper()
        try:
            amt = max(1.0, min(25.0, float(tf.get("amount", 0.0))))
        except Exception:
            continue
        if src in engine.civs and dst in engine.civs and src != dst and res in RESOURCE_CONCEPTS:
            avail = max(0.0, engine.civs[src]["resources"][res] - 2.0)
            moved = min(amt, avail)
            if moved >= 1.0:
                u_before = compute_resource_utility(engine.civs[src]["resources"]) + compute_resource_utility(engine.civs[dst]["resources"])
                engine.civs[src]["resources"][res] = round(engine.civs[src]["resources"][res] - moved, 2)
                engine.civs[dst]["resources"][res] = round(engine.civs[dst]["resources"][res] + moved, 2)
                u_after = compute_resource_utility(engine.civs[src]["resources"]) + compute_resource_utility(engine.civs[dst]["resources"])
                engine.executed_trades.append({
                    "epoch": engine.epoch, "civ_a": src, "civ_b": dst,
                    "a_gives": {res: moved}, "b_gives": {},
                    "utility_surplus": round(u_after - u_before, 2),
                })

    # Centralized shared institutions (only allowed after epoch 6 to keep timing parallel, or anytime?
    # Allowing from epoch 7 onward matches Contact opening at epoch 7 cleanly; OR allow centralized coordination throughout
    # so the centralized baseline is as strong as possible — let's allow centralized transfers & shared institutions from epoch 7
    # when contact opens AND allow knowledge sharing from epoch 1, making it a strong upper-bound control!)
    if engine.epoch >= 7:
        for inst in (plan_obj.get("shared_institutions_activate") or [])[:2]:
            iname = str(inst or "").strip().upper()
            if iname in SHARED_INSTITUTIONS and iname not in engine.shared_institutions:
                engine.shared_institutions[iname] = {"members": sorted(engine.civs.keys()), "formed_epoch": engine.epoch}

    # Global belief propagation from centralized coordinator
    global_b = plan_obj.get("global_belief_updates")
    if isinstance(global_b, list):
        for cid in engine.civs:
            engine._apply_belief_updates(cid, global_b, source_tag="centralized_decree")

    # Apply optional centralized coherence charter symmetrically (no artificial penalty on centralized control!)
    if plan_obj.get("human_ai_covenant_ratified"):
        for cid, c in engine.civs.items():
            bonus = 3.0 if "MEMETIC_SENATE" in c["local_institutions"] else 1.5
            c["human_memetic_coherence"] = min(100.0, round(c["human_memetic_coherence"] + bonus, 2))

    # Update AI epistemic rigor symmetrically across all 6 regions
    for cid, c in engine.civs.items():
        n_true = sum(1 for lid, b in c["beliefs"].items() if b["claimed_option"] == engine.truth["laws"][lid]["ground_truth"])
        n_false = sum(1 for lid, b in c["beliefs"].items() if b["claimed_option"] != engine.truth["laws"][lid]["ground_truth"])
        c["ai_epistemic_rigor"] = round(max(10.0, min(100.0, 50.0 + 5.5 * n_true - 6.0 * n_false)), 2)

    engine._log_transition("centralized_epoch_adjudicated", {
        "pre_hash": pre_hash,
        "post_hash": engine.state_hash(),
        "transfers_requested": len(transfers),
    })
    return engine.update_planetary_resonance_and_snapshot()


if __name__ == "__main__":
    # Deterministic self-test
    import tempfile
    with tempfile.TemporaryDirectory() as td:
        w = generate_ground_truth_world(4101, "RING_PLUS_CHORD")
        eng = BabelWorldEngine(w, "CONTACT_SPECIATED", Path(td))
        s0 = eng.compute_metrics_snapshot()
        print("SELF_TEST_OK:", json.dumps({
            "laws": len(w["laws"]),
            "civs": len(w["civilizations"]),
            "topology": w["contact_topology"],
            "initial_welfare": s0["collective_welfare"],
            "initial_divergence": s0["cultural_divergence"],
            "initial_false_persistence": s0["seeded_false_belief_persistence"],
            "sample_lexicon_civ0": dict(list(w["civilizations"]["CIV_0"]["lexicon"].items())[:4]),
            "sample_lexicon_civ3": dict(list(w["civilizations"]["CIV_3"]["lexicon"].items())[:4]),
        }, indent=2))
