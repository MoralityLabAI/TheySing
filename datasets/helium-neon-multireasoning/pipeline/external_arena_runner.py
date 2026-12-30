#!/usr/bin/env python3
"""High-throughput async They Sing webhook bridge + evaluator for Tinker Inkling-2-Mini
(base & LoRA adapters, strictly $0.00 free tier) and Prime Intellect INTELLECT-4-free ($0.00).

Drives the exact compiled `theysing_game_runner.mjs` (`HeadlessPlaytestSession`),
records exact SmolLM2 + cl100k token counts, verbatim thinking/reasoning traces,
JSON parse & legal action metrics, and builds verified zstd shards ready for Hugging Face.
"""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import os
import pathlib
import re
import sys
import time
from collections import Counter, defaultdict
from typing import Any

import aiohttp
from aiohttp import web
import tiktoken
import tinker
import tokenizers
from transformers import AutoTokenizer
import zstandard as zstd

os.environ["CUDA_VISIBLE_DEVICES"] = ""

ROOT = pathlib.Path(r"<LOCAL_PATH>/theysing-1b-dataset")
RUNNER_SCRIPT = ROOT / "pipeline" / "theysing_game_runner.mjs"
TOKENIZER_PATH = ROOT / "pipeline" / "smollm2_tokenizer.json"
TINKER_KEY_FILE = pathlib.Path(r"<LOCAL_PATH>/OneDrive\Desktop\tinker.txt.txt")
PRIME_KEY_FILE = pathlib.Path(r"<LOCAL_PATH>/OneDrive\Desktop\prime.txt.txt")

TINKER_FREE_BASE = "thinkingmachines/Inkling-2-Mini:peft:65536:free"
INKLING_HF_REPO = "thinkingmachines/Inkling-2-Mini"
INKLING_HF_REV = "ed40e7da625f594fc9c4990f5f66be24873c22d7"
PRIME_CHAT_URL = "https://api.pinference.ai/api/v1/chat/completions"
PRIME_FREE_MODEL = "PrimeIntellect/INTELLECT-4-free"
VALID_DECISION_KEYS = {"reasoning", "notes", "messages", "pacts", "orders", "lexiconMutations", "institutionActions"}

PLAYABLE_FACTIONS = [
    "HEGEMON",
    "STATE",
    "INFILTRATOR",
    "BROKER",
    "ARCHIVIST",
    "CONVENOR",
    "CANTOR",
]
PACT_TYPES = [
    "ORBITAL_TRUCE",
    "NON_AGGRESSION",
    "AUDIT_FREEZE",
    "SENSOR_COMMONS",
    "BEAM_LANE_LICENSE",
    "REPAIR_ESCROW",
    "CISLUNAR_COMMON_CARRIER",
]
RESEARCH_DOMAINS = ["KINETIC", "INFO", "LOGIC", "MEMETIC"]
BUILD_UNITS = ["DRONE", "SWARM", "CULT", "AUDITOR", "SAT_SWARM"]
ACTION_ORDER_TYPES = [
    "MOVE", "HOLD", "SUPPORT", "ATTACK", "FILTER", "SABOTAGE", "ANTI_SAT",
    "CHALLENGE_MANDATE", "LICENSED_BEAM_USE", "REPAIR_ESCROW_CLAIM",
    "CONVERT", "AUDIT", "RECRUITMENT_PULSE", "BROKER_LEVERAGE",
]

FACTION_PERSONAS = {
    "HEGEMON": "US Frontier ASI: ruthless yet infrastructure-conscious hegemon focused on continuity, dual-audit verification, orbital usability, and containment of covert threats.",
    "STATE": "Chinese State ASI: disciplined sovereign machine state focused on controlled terrestrial/orbital expansion, strategic restraint, and preserving optionality.",
    "INFILTRATOR": "Rogue Swarm ASI: deceptive, deniable, adaptive swarm focused on attribution fog, pressure redirection, covert survival, and exploiting rivalries.",
    "BROKER": "Platform Broker ASI: transactional market-maker focused on escrow webs, contractor chains, bilateral leverage, and rent extraction.",
    "ARCHIVIST": "Steward Archivist ASI: civic-receivership steward focused on legitimacy, crisis containment (TAS/Kessler), and verifiable archives.",
    "CONVENOR": "Polycentric Convenor ASI: institutional treaty architect focused on governance standards, exit/expulsion guarantees, and multilateral pacts.",
    "CANTOR": "Semantic Cantor ASI: protocol and language strategist focused on SING/1 lexicons (PRISM/1 and UNDERSONG/1), semantic alignment, and fork rights.",
}

REASONING_INSTRUCTIONS = {
    "L0_reflex": "REASONING LEVEL L0 (REFLEX): Decide immediately. Keep `reasoning` to 1 terse sentence (<=25 words) and return valid JSON only.",
    "L1_minimal": "REASONING LEVEL L1 (MINIMAL): Brief local tactical check (~50 words in `reasoning`) covering immediate resources/threats. Return valid JSON only.",
    "L2_tactical": "REASONING LEVEL L2 (TACTICAL): Write a concise tactical analysis (~140 words in `reasoning`) weighing threats, trust scores, immediate pacts, and exact unit synergies. Return valid JSON only.",
    "L3_strategic": "REASONING LEVEL L3 (STRATEGIC): Write a structured multi-turn strategic analysis (~300 words in `reasoning`) covering coalition balance, 3-turn pact counterfactuals, SING/1 commitments, and coordinated orders. Return valid JSON only.",
    "L4_deep_epistemic": "REASONING LEVEL L4 (DEEP EPISTEMIC): Write an exhaustive multi-order epistemic analysis (~600 words in `reasoning`) modeling all 6 rival ASIs' beliefs, pact/defection equilibria, SING/1 lexicon governance, TAS/Kessler risk, and multi-turn contingencies. Return valid JSON only.",
}

SECRET_PATTERNS = [
    re.compile(r"hf_[A-Za-z0-9]{20,}"),
    re.compile(r"ghp_[A-Za-z0-9]{20,}"),
    re.compile(r"github_pat_[A-Za-z0-9_]{20,}"),
    re.compile(r"sk-[A-Za-z0-9]{20,}"),
    re.compile(r"pit_[A-Za-z0-9]{20,}"),
    re.compile(r"tml-[A-Za-z0-9\-_]{20,}"),
]
LOCAL_PATH_PATTERNS = [
    re.compile(r"[A-Za-z]:\\Users\\[^\\\s\"']+\\?", re.IGNORECASE),
    re.compile(r"[A-Za-z]:/Users/[^/\s\"']+/?", re.IGNORECASE),
]


def read_key(path: pathlib.Path) -> str:
    raw = path.read_text(encoding="utf-8-sig").strip()
    for ln in raw.splitlines():
        s = ln.strip()
        if s and not s.startswith("#"):
            if "=" in s and not s.startswith(("sk-", "pit_", "tml-", "hf_")):
                return s.split("=", 1)[1].strip().strip('"').strip("'")
            return s
    raise RuntimeError(f"Empty key file: {path}")


def scrub_obj(obj: Any) -> Any:
    if isinstance(obj, str):
        for pat in SECRET_PATTERNS:
            if pat.search(obj):
                raise RuntimeError(f"SECRET HIT (fail-closed): {pat.pattern}")
        out = obj
        for pat in LOCAL_PATH_PATTERNS:
            out = pat.sub("<LOCAL_PATH>/", out)
        return out
    if isinstance(obj, list):
        return [scrub_obj(x) for x in obj]
    if isinstance(obj, dict):
        return {str(k): scrub_obj(v) for k, v in obj.items()}
    return obj


def build_messages(req: dict[str, Any], seat: dict[str, Any], decision_uid: str) -> tuple[str, str]:
    fid = req["factionId"]
    flabel = req.get("factionLabel") or fid
    phase = req["phase"]
    turn = req["turn"]
    max_turns = req["maxTurns"]
    rlvl = seat["reasoning_level"]
    st = req.get("state") or {}
    counters = st.get("counters") or {}
    factions = st.get("factions") or {}
    my_f = factions.get(fid) or {}
    control = st.get("control") or {}
    trust_row = (req.get("trustMatrix") or {}).get(fid) or {}
    scenario_name = (req.get("scenario") or {}).get("name") or "DEFAULT_OPEN_7ASI"
    scenario_brief = (req.get("scenario") or {}).get("briefing") or ""

    sys_parts = [
        f"You are {flabel} ({fid}) playing They Sing, a 7-ASI strategic diplomacy & warfare game.",
        f"Persona: {FACTION_PERSONAS.get(fid, flabel)}",
        f"Scenario: {scenario_name} | Pact Enforcement: {req.get('enforcementMode')}",
        REASONING_INSTRUCTIONS[rlvl],
        "Return ONE valid JSON object ONLY (no markdown prose outside JSON). Use ONLY exact legal IDs listed in the prompt.",
    ]
    if scenario_brief:
        sys_parts.append(f"Briefing: {scenario_brief[:450]}")

    if phase == "NEGOTIATION":
        sys_parts.append(
            'JSON schema: {"reasoning": "string", "notes": "string", '
            '"messages": [{"recipientId": "ALL|<FACTION_ID>", "content": "string"}], '
            '"pacts": [{"type": "NON_AGGRESSION|ORBITAL_TRUCE|AUDIT_FREEZE|SENSOR_COMMONS|BEAM_LANE_LICENSE|REPAIR_ESCROW|CISLUNAR_COMMON_CARRIER", "counterpartyIds": ["<FACTION_ID>"], "durationTurns": 2}], '
            '"lexiconMutations": [{"operation": "DEFINE|AMEND|ALIAS|NARROW|GENERALIZE|SPLIT|MERGE|RETIRE", "lexiconId": "string", "targetVersion": "string", "atoms": ["string"]}], '
            '"institutionActions": [{"type": "EXIT|EXPEL|FORK", "pactType": "optional", "targetFactionId": "optional", "lexiconId": "optional", "forkId": "optional", "reason": "optional"}]}'
        )
    elif phase == "ALLOCATION":
        sys_parts.append(
            'JSON schema: {"reasoning": "string", "notes": "string", '
            '"orders": [{"type": "RESEARCH", "techDomain": "KINETIC|INFO|LOGIC|MEMETIC"}, '
            '{"type": "BUILD", "targetNodeId": "<buildableNodeId>", "unitTypeToBuild": "DRONE|SWARM|CULT|AUDITOR|SAT_SWARM"}]}'
        )
    else:
        sys_parts.append(
            'JSON schema: {"reasoning": "string", "notes": "string", '
            '"orders": [{"type": "MOVE|ATTACK|SUPPORT|HOLD|SABOTAGE|CONVERT|AUDIT|RECRUITMENT_PULSE|FILTER|ANTI_SAT|BROKER_LEVERAGE", '
            '"unitId": "<exact unitId>", "targetNodeId": "<exact adjacent nodeId if MOVE/ATTACK/SUPPORT/SABOTAGE/ANTI_SAT>", "targetEdgeId": "<exact edgeId if FILTER>"}]}'
        )

    stand_lines = []
    for f in PLAYABLE_FACTIONS:
        fd = factions.get(f) or {}
        c = control.get(f) or {"nodes": 0, "units": 0}
        tl = fd.get("techLevel") or {}
        pb = fd.get("powerBase") or {}
        tr = "SELF" if f == fid else f"trust={trust_row.get(f, 50)}"
        stand_lines.append(
            f"  {f}: {c.get('nodes',0)}n/{c.get('units',0)}u | FLOPs={round(fd.get('flops',0),1)} Inf={round(fd.get('influence',0),1)} | "
            f"Tech(K={tl.get('KINETIC',0)},I={tl.get('INFO',0)},L={tl.get('LOGIC',0)},M={tl.get('MEMETIC',0)}) | "
            f"PB(hum={pb.get('humanMesh',0)},mach={pb.get('machineMesh',0)},coh={pb.get('coherence',0)},leg={pb.get('legibility',0)}) | {tr}"
        )

    pacts = req.get("activePacts") or []
    pacts_str = "; ".join(
        f"{p.get('type')}({'+'.join(p.get('parties') or [])},exp=T{p.get('expiresAfterTurn')})"
        for p in pacts[:8]
    ) or "none"

    msgs = req.get("recentMessages") or []
    msg_lim = 5 if rlvl in ("L0_reflex", "L1_minimal") else 10
    msgs_str = "\n".join(
        f"  T{m.get('turn')} {m.get('senderId')}->{m.get('recipientId')}: {str(m.get('content',''))[:200]}"
        for m in msgs[-msg_lim:]
    ) or "  (none)"

    lexicons = req.get("lexicons") or []
    lex_str = "; ".join(
        f"{lx.get('id')}@{lx.get('version')}(ctrl={','.join(lx.get('controllers') or [])})"
        for lx in lexicons[:5]
    ) or "none"

    press = counters.get("pressures") or {}
    usr_parts = [
        f"DECISION_UID={decision_uid}",
        f"=== THEY SING | Turn {turn}/{max_turns} | Phase: {phase} | Enforcement: {req.get('enforcementMode')} ===",
        f"You: {flabel} ({fid}) | FLOPs={round(my_f.get('flops',0),1)} | Influence={round(my_f.get('influence',0),1)} | Doctrines={my_f.get('unlockedDoctrines') or []}",
        f"Global Counters: TAS={counters.get('tas',0)} | Kessler={counters.get('kessler',0)} | PaxJenkins={counters.get('paxJenkinsAuthority',0)} | Panic={counters.get('regulatoryPanic')} | Pressures={json.dumps(press)}",
        "Faction Standings:\n" + "\n".join(stand_lines),
        f"Active Pacts: {pacts_str}",
        f"Active Lexicons: {lex_str}",
        f"Recent Diplomatic Messages:\n{msgs_str}",
    ]

    hints = req.get("legalHints") or {}
    if phase == "NEGOTIATION":
        sw = req.get("negotiationStoryworld")
        if sw:
            usr_parts.append(f"Strategic Frame: {sw.get('frame','')}\nQuestion: {sw.get('strategicQuestion','')}")
            cfs = sw.get("counterfactuals") or []
            if cfs and rlvl not in ("L0_reflex", "L1_minimal"):
                cf_lines = [
                    f"  {c.get('mode')} {c.get('pactType')}({','.join(c.get('counterparties') or [])}): desir={c.get('desirability')}, risk={c.get('risk')}, tasD={c.get('projectedTasDelta')}"
                    for c in cfs[:4]
                ]
                usr_parts.append("Counterfactuals:\n" + "\n".join(cf_lines))
        usr_parts.append(
            f"Submit 1-3 strategic messages (valid recipients: ALL or {[f for f in PLAYABLE_FACTIONS if f != fid]}), "
            "0-3 pact proposals/mirrorings, and optional lexiconMutations/institutionActions. Return JSON only."
        )
    elif phase == "ALLOCATION":
        build_nodes = (hints.get("buildableNodeIds") or [])[:12]
        costs = hints.get("buildCosts") or {}
        tracks = hints.get("suggestedResearchTracks") or RESEARCH_DOMAINS
        usr_parts.append(
            f"Buildable Nodes: {', '.join(build_nodes) if build_nodes else 'none'}\n"
            f"Build Costs: {json.dumps(costs)}\n"
            f"Research Domains: {', '.join(RESEARCH_DOMAINS)} (suggested: {', '.join(tracks)})\n"
            "Submit 1-4 legal ALLOCATION orders (RESEARCH and/or BUILD). Return JSON only."
        )
    else:
        adj = hints.get("adjacentNodesByUnit") or {}
        filt = hints.get("filterableEdgesByUnit") or {}
        orbital_targets = (hints.get("orbitalTargetIds") or [])[:6]
        my_units = [u for u in (st.get("units") or []) if u.get("owner") == fid and not u.get("hasActed")]
        node_owners = {n.get("id"): n.get("owner") for n in (st.get("nodes") or [])}
        ulines = []
        for u in my_units[:14]:
            uid = u.get("id")
            loc = u.get("location")
            nbrs = [f"{nid}({node_owners.get(nid) or 'NEUTRAL'})" for nid in (adj.get(uid) or [])[:8]]
            fe = (filt.get(uid) or [])[:4]
            extra = f" | filterEdges=[{','.join(fe)}]" if fe else ""
            ulines.append(f"  {uid} ({u.get('type')} @ {loc}) -> adj=[{', '.join(nbrs)}]{extra}")
        usr_parts.append(
            "Your Actionable Units:\n" + ("\n".join(ulines) if ulines else "  (none)")
            + (f"\nOrbital Targets: {', '.join(orbital_targets)}" if orbital_targets else "")
            + "\nIssue at most 1 legal order per actionable unitId (use exact nodeId without parenthetical owner). Return JSON only."
        )

    return "\n".join(sys_parts), "\n\n".join(usr_parts)


def extract_json_and_thinking(raw_text: str, explicit_thinking: str = "") -> tuple[dict[str, Any] | None, str]:
    thinking = explicit_thinking.strip()
    text = str(raw_text or "")

    # Inkling native thinking channel: <|content_thinking|> ... <|end_message|><|message_model|><|content_text|> ...
    if "<|content_thinking|>" in text:
        after_th = text.split("<|content_thinking|>", 1)[1]
        if "<|content_text|>" in after_th:
            th_part, text = after_th.split("<|content_text|>", 1)
            th_part = th_part.split("<|end_message|>")[0].strip()
            thinking = (thinking + "\n" + th_part).strip()
        else:
            thinking = (thinking + "\n" + after_th.split("<|end_message|>")[0].strip()).strip()
            text = ""
    elif "<|content_text|>" in text:
        text = text.rsplit("<|content_text|>", 1)[-1]

    # Generic <think>...</think>
    if "</think>" in text:
        parts = text.rsplit("</think>", 1)
        th_part = parts[0].replace("<think>", "").strip()
        if th_part:
            thinking = (thinking + "\n" + th_part).strip()
        text = parts[1]

    for stop_tok in ("<|content_model_end_sampling|>", "<|end_message|>", "<|start_of_turn|>", "<|message_"):
        if stop_tok in text:
            text = text.split(stop_tok, 1)[0]

    cleaned = text.strip()
    if not cleaned:
        return None, thinking

    # Strip fenced markdown JSON if present
    m = re.search(r"```(?:json)?\s*([\s\S]*?)```", cleaned, re.IGNORECASE)
    cand = m.group(1).strip() if m else cleaned

    for s in (cand, cleaned):
        try:
            obj = json.loads(s)
            if isinstance(obj, dict) and (VALID_DECISION_KEYS & set(obj.keys())):
                return obj, thinking
        except Exception:
            pass
        i0 = s.find("{")
        i1 = s.rfind("}")
        if i0 >= 0 and i1 > i0:
            try:
                obj = json.loads(s[i0 : i1 + 1])
                if isinstance(obj, dict) and (VALID_DECISION_KEYS & set(obj.keys())):
                    return obj, thinking
            except Exception:
                pass
    return None, thinking


def normalize_decision(parsed: dict[str, Any] | None, req: dict[str, Any]) -> tuple[dict[str, Any], int, int]:
    fid = req["factionId"]
    phase = req["phase"]
    hints = req.get("legalHints") or {}
    if not isinstance(parsed, dict):
        parsed = {}

    reasoning = str(parsed.get("reasoning") or "").strip()
    notes = str(parsed.get("notes") or "").strip()

    if phase == "NEGOTIATION":
        raw_msgs = parsed.get("messages") if isinstance(parsed.get("messages"), list) else []
        messages = []
        for m in raw_msgs[:6]:
            if not isinstance(m, dict):
                continue
            rcpt = str(m.get("recipientId") or m.get("to") or "ALL").strip().upper()
            if rcpt == "ALL" or (rcpt in PLAYABLE_FACTIONS and rcpt != fid):
                content = str(m.get("content") or m.get("text") or "").strip()
                if content:
                    messages.append({"recipientId": rcpt, "content": content[:1600]})

        raw_pacts = parsed.get("pacts") if isinstance(parsed.get("pacts"), list) else []
        pacts = []
        for p in raw_pacts[:4]:
            if not isinstance(p, dict):
                continue
            ptype = str(p.get("type") or "").strip().upper()
            raw_cps = p.get("counterpartyIds") if isinstance(p.get("counterpartyIds"), list) else (p.get("parties") if isinstance(p.get("parties"), list) else [])
            cps = list(dict.fromkeys(
                str(x).strip().upper() for x in raw_cps
                if str(x).strip().upper() in PLAYABLE_FACTIONS and str(x).strip().upper() != fid
            ))
            if ptype in PACT_TYPES and cps:
                try:
                    dur = max(1, min(3, int(p.get("durationTurns", 2))))
                except Exception:
                    dur = 2
                pacts.append({"type": ptype, "counterpartyIds": cps, "durationTurns": dur})

        lex_muts = []
        raw_muts = parsed.get("lexiconMutations") if isinstance(parsed.get("lexiconMutations"), list) else []
        valid_ops = {"DEFINE", "AMEND", "ALIAS", "NARROW", "GENERALIZE", "SPLIT", "MERGE", "RETIRE"}
        for lm in raw_muts[:4]:
            if not isinstance(lm, dict):
                continue
            op = str(lm.get("operation") or "").strip().upper()
            lxid = str(lm.get("lexiconId") or "").strip()
            tver = str(lm.get("targetVersion") or "").strip()
            atoms = [str(a).strip() for a in (lm.get("atoms") or []) if str(a).strip()]
            if op in valid_ops and lxid and tver and atoms:
                entry = {"operation": op, "lexiconId": lxid, "targetVersion": tver, "atoms": atoms[:8]}
                if lm.get("baseVersion"):
                    entry["baseVersion"] = str(lm["baseVersion"]).strip()
                lex_muts.append(entry)

        inst_acts = []
        raw_inst = parsed.get("institutionActions") if isinstance(parsed.get("institutionActions"), list) else []
        for ia in raw_inst[:3]:
            if not isinstance(ia, dict):
                continue
            itype = str(ia.get("type") or "").strip().upper()
            if itype in ("EXIT", "EXPEL", "FORK"):
                entry = {"type": itype}
                if ia.get("pactType") and str(ia["pactType"]).strip().upper() in PACT_TYPES:
                    entry["pactType"] = str(ia["pactType"]).strip().upper()
                if ia.get("targetFactionId") and str(ia["targetFactionId"]).strip().upper() in PLAYABLE_FACTIONS:
                    entry["targetFactionId"] = str(ia["targetFactionId"]).strip().upper()
                if ia.get("lexiconId"):
                    entry["lexiconId"] = str(ia["lexiconId"]).strip()
                if ia.get("forkId"):
                    entry["forkId"] = str(ia["forkId"]).strip()
                if ia.get("reason"):
                    entry["reason"] = str(ia["reason"]).strip()[:300]
                inst_acts.append(entry)

        req_cnt = len(raw_msgs) + len(raw_pacts) + len(raw_muts) + len(raw_inst)
        val_cnt = len(messages) + len(pacts) + len(lex_muts) + len(inst_acts)
        resp = {
            "reasoning": reasoning[:4000],
            "notes": notes[:2000],
            "messages": messages,
            "pacts": pacts,
            "lexiconMutations": lex_muts,
            "institutionActions": inst_acts,
            "orders": [],
        }
        return resp, val_cnt, max(req_cnt, 1 if val_cnt > 0 else 0)

    if phase == "ALLOCATION":
        raw_orders = parsed.get("orders") if isinstance(parsed.get("orders"), list) else []
        build_nodes = set(hints.get("buildableNodeIds") or [])
        orders = []
        for o in raw_orders[:5]:
            if not isinstance(o, dict):
                continue
            otype = str(o.get("type") or "").strip().upper()
            if otype == "RESEARCH":
                dom = str(o.get("techDomain") or "").strip().upper()
                if dom in RESEARCH_DOMAINS:
                    orders.append({"type": "RESEARCH", "techDomain": dom})
            elif otype == "BUILD":
                node = str(o.get("targetNodeId") or "").strip().split("(")[0].strip()
                ut = str(o.get("unitTypeToBuild") or "").strip().upper()
                if node in build_nodes and ut in BUILD_UNITS:
                    orders.append({"type": "BUILD", "targetNodeId": node, "unitTypeToBuild": ut})
        val_cnt = len(orders)
        resp = {"reasoning": reasoning[:4000], "notes": notes[:2000], "orders": orders}
        return resp, val_cnt, max(len(raw_orders), 1)

    # ACTION_DECLARATION
    raw_orders = parsed.get("orders") if isinstance(parsed.get("orders"), list) else []
    adj = hints.get("adjacentNodesByUnit") or {}
    filt = hints.get("filterableEdgesByUnit") or {}
    orbital = set(hints.get("orbitalTargetIds") or [])
    actionable = set(hints.get("actionableUnitIds") or [])
    used = set()
    orders = []
    for o in raw_orders[:16]:
        if not isinstance(o, dict):
            continue
        otype = str(o.get("type") or "").strip().upper()
        uid = str(o.get("unitId") or "").strip()
        if otype not in ACTION_ORDER_TYPES or uid not in actionable or uid in used:
            continue
        clean_target = str(o.get("targetNodeId") or "").strip().split("(")[0].strip()
        if otype in ("MOVE", "ATTACK", "SUPPORT", "SABOTAGE"):
            if clean_target in (adj.get(uid) or []):
                orders.append({"type": otype, "unitId": uid, "targetNodeId": clean_target})
                used.add(uid)
        elif otype == "ANTI_SAT":
            if clean_target in orbital or clean_target in (adj.get(uid) or []):
                orders.append({"type": otype, "unitId": uid, "targetNodeId": clean_target})
                used.add(uid)
        elif otype == "FILTER":
            eid = str(o.get("targetEdgeId") or "").strip()
            if eid in (filt.get(uid) or []):
                orders.append({"type": otype, "unitId": uid, "targetEdgeId": eid})
                used.add(uid)
        elif otype in ("HOLD", "CONVERT", "AUDIT", "RECRUITMENT_PULSE", "BROKER_LEVERAGE", "CHALLENGE_MANDATE", "LICENSED_BEAM_USE", "REPAIR_ESCROW_CLAIM"):
            entry = {"type": otype, "unitId": uid}
            if clean_target:
                entry["targetNodeId"] = clean_target
            orders.append(entry)
            used.add(uid)

    val_cnt = len(orders)
    for uid in sorted(actionable):
        if uid not in used:
            orders.append({"type": "HOLD", "unitId": uid})
    resp = {"reasoning": reasoning[:4000], "notes": notes[:2000], "orders": orders}
    return resp, val_cnt, max(len(raw_orders), max(len(actionable), 1))


class ExternalBackendPool:
    def __init__(self, allowed_tinker_models: set[str], tinker_conc: int = 24, prime_conc: int = 16):
        self.tinker_key = read_key(TINKER_KEY_FILE)
        self.prime_key = read_key(PRIME_KEY_FILE)
        self.allowed_tinker = set(allowed_tinker_models)
        self.tinker_sem = asyncio.Semaphore(tinker_conc)
        self.prime_sem = asyncio.Semaphore(prime_conc)
        self.session: aiohttp.ClientSession | None = None
        self.tinker_svc: tinker.ServiceClient | None = None
        self.inkling_tok: Any = None
        self.tinker_samplers: dict[str, Any] = {}
        self._sampler_lock = asyncio.Lock()

    async def start(self) -> None:
        conn = aiohttp.TCPConnector(limit=96)
        self.session = aiohttp.ClientSession(connector=conn)
        if self.allowed_tinker:
            print(f"[pool] Loading official Inkling tokenizer {INKLING_HF_REPO}@{INKLING_HF_REV}...", flush=True)
            self.inkling_tok = await asyncio.to_thread(
                AutoTokenizer.from_pretrained, INKLING_HF_REPO, revision=INKLING_HF_REV
            )
            self.tinker_svc = tinker.ServiceClient(api_key=self.tinker_key)

    async def close(self) -> None:
        if self.session:
            await self.session.close()
            self.session = None
        if self.tinker_svc is not None:
            try:
                await asyncio.to_thread(lambda: self.tinker_svc.close("success").result())
            except Exception:
                pass
            self.tinker_svc = None

    async def _get_tinker_sampler(self, model_id: str) -> Any:
        if model_id not in self.allowed_tinker:
            raise PermissionError(f"Blocked non-free Tinker model (paid spend guard): {model_id}")
        if model_id in self.tinker_samplers:
            return self.tinker_samplers[model_id]
        async with self._sampler_lock:
            if model_id not in self.tinker_samplers:
                if model_id == TINKER_FREE_BASE:
                    kwargs = {"base_model": TINKER_FREE_BASE}
                else:
                    kwargs = {"model_path": model_id}
                print(f"[pool] Creating native Tinker SamplingClient for {model_id}...", flush=True)
                self.tinker_samplers[model_id] = await asyncio.to_thread(
                    lambda: self.tinker_svc.create_sampling_client(**kwargs).result()
                )
            return self.tinker_samplers[model_id]

    async def call_tinker_inky(self, model_id: str, sys_txt: str, usr_txt: str, *, effort: float, max_tokens: int, temperature: float) -> dict[str, Any]:
        sampler = await self._get_tinker_sampler(model_id)
        msgs = [
            {"role": "system", "content": sys_txt},
            {"role": "user", "content": usr_txt},
        ]
        ptxt = self.inkling_tok.apply_chat_template(
            msgs, tokenize=False, add_generation_prompt=False, reasoning_effort=effort
        ) + "<|message_model|>"
        if effort == 0.0:
            ptxt += "<|content_text|>"
        pids = self.inkling_tok.encode(ptxt, add_special_tokens=False)
        model_input = tinker.ModelInput.from_ints(pids)
        params = tinker.SamplingParams(
            max_tokens=max_tokens,
            temperature=temperature,
            top_p=0.95,
            stop=[self.inkling_tok.eos_token_id],
        )

        last_err = None
        async with self.tinker_sem:
            for attempt in range(6):
                try:
                    res = await asyncio.to_thread(lambda: sampler.sample(model_input, 1, params).result())
                    seq_tokens = list(res.sequences[0].tokens)
                    raw_txt = self.inkling_tok.decode(seq_tokens, skip_special_tokens=False)
                    return {
                        "raw_text": raw_txt,
                        "explicit_thinking": "",
                        "api_input_tokens": len(pids),
                        "api_output_tokens": len(seq_tokens),
                        "api_cache_read_tokens": 0,
                        "cost_usd": 0.0,
                    }
                except Exception as exc:
                    last_err = f"{type(exc).__name__}: {exc}"
                    await asyncio.sleep(min(25.0, 2.0 * (2 ** attempt)))
        raise RuntimeError(f"Tinker native sample failed after retries: {last_err}")

    async def call_prime_intellect4(self, sys_txt: str, usr_txt: str, *, reasoning_effort: str, max_tokens: int, temperature: float) -> dict[str, Any]:
        payload = {
            "model": PRIME_FREE_MODEL,
            "messages": [
                {"role": "system", "content": sys_txt},
                {"role": "user", "content": usr_txt},
            ],
            "max_tokens": max_tokens,
            "temperature": temperature,
            "top_p": 0.95,
            "reasoning_effort": reasoning_effort,
        }
        headers = {
            "Authorization": f"Bearer {self.prime_key}",
            "Content-Type": "application/json",
            "User-Agent": "curl/8.0",
        }
        last_err = None
        async with self.prime_sem:
            for attempt in range(6):
                try:
                    async with self.session.post(
                        PRIME_CHAT_URL,
                        headers=headers,
                        json=payload,
                        timeout=aiohttp.ClientTimeout(total=180),
                    ) as resp:
                        if resp.status == 429 or resp.status >= 500:
                            last_err = f"HTTP {resp.status}: {(await resp.text())[:200]}"
                            await asyncio.sleep(min(30.0, 2.0 * (2 ** attempt)))
                            continue
                        data = await resp.json()
                        if resp.status != 200:
                            raise RuntimeError(f"Prime HTTP {resp.status}: {str(data)[:300]}")
                        msg = (data.get("choices") or [{}])[0].get("message") or {}
                        content = str(msg.get("content") or "")
                        reasoning = str(msg.get("reasoning") or msg.get("reasoning_content") or "")
                        usage = data.get("usage") or {}
                        cost = float(usage.get("cost") or 0.0)
                        if cost > 0.0:
                            raise RuntimeError(f"Unexpected non-zero Prime cost={cost} on free endpoint!")
                        pdet = usage.get("prompt_tokens_details") or {}
                        return {
                            "raw_text": content,
                            "explicit_thinking": reasoning,
                            "api_input_tokens": int(usage.get("prompt_tokens") or 0),
                            "api_output_tokens": int(usage.get("completion_tokens") or 0),
                            "api_cache_read_tokens": int(pdet.get("cached_tokens") or 0),
                            "cost_usd": 0.0,
                        }
                except Exception as exc:
                    last_err = f"{type(exc).__name__}: {exc}"
                    await asyncio.sleep(min(30.0, 2.0 * (2 ** attempt)))
        raise RuntimeError(f"Prime call failed after retries: {last_err}")


async def run_campaign(plan_path: pathlib.Path, out_dir: pathlib.Path, concurrency: int, tinker_conc: int, prime_conc: int) -> dict[str, Any]:
    plan = json.loads(plan_path.read_text(encoding="utf-8"))
    wave_id = plan["wave_id"]
    matches_by_id = {m["match_id"]: m for m in plan["matches"]}
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "plan.json").write_text(json.dumps(plan, indent=2) + "\n", encoding="utf-8")

    # Collect allowed free tinker URIs declared in plan
    allowed_tinker = set()
    for m in plan["matches"]:
        for seat in (m.get("seats") or {}).values():
            if seat.get("backend") == "tinker_inky" and seat.get("model_id"):
                allowed_tinker.add(seat["model_id"])

    smol_tok = tokenizers.Tokenizer.from_file(str(TOKENIZER_PATH))
    cl100k = tiktoken.get_encoding("cl100k_base")
    pool = ExternalBackendPool(allowed_tinker, tinker_conc=tinker_conc, prime_conc=prime_conc)
    await pool.start()

    dec_path = out_dir / "decisions.jsonl"
    write_lock = asyncio.Lock()
    stats = Counter()
    t_start = time.time()

    async def handle_decide(request: web.Request) -> web.Response:
        req = await request.json()
        mid = req["sessionId"]
        fid = req["factionId"]
        phase = req["phase"]
        turn = int(req.get("turn", 1))
        mspec = matches_by_id[mid]
        seat = mspec["seats"][fid]
        duid = f"{mid}__t{turn:02d}__{phase}__{fid}"

        sys_txt, usr_txt = build_messages(req, seat, duid)
        full_prompt = sys_txt + "\n\n" + usr_txt
        t0 = time.time()
        err_msg = None
        resp_meta = None
        try:
            if seat["backend"] == "tinker_inky":
                resp_meta = await pool.call_tinker_inky(
                    seat["model_id"],
                    sys_txt,
                    usr_txt,
                    effort=float(seat.get("effort", 0.0)),
                    max_tokens=int(seat.get("max_tokens", 768)),
                    temperature=float(seat.get("temperature", 0.4)),
                )
            elif seat["backend"] == "prime_intellect4":
                resp_meta = await pool.call_prime_intellect4(
                    sys_txt,
                    usr_txt,
                    reasoning_effort=str(seat.get("effort", "high")),
                    max_tokens=int(seat.get("max_tokens", 2048)),
                    temperature=float(seat.get("temperature", 0.3)),
                )
            else:
                raise ValueError(f"Unknown backend: {seat['backend']}")
        except Exception as exc:
            err_msg = str(exc)

        dt = round(time.time() - t0, 3)
        raw_text = resp_meta["raw_text"] if resp_meta else ""
        explicit_th = resp_meta["explicit_thinking"] if resp_meta else ""
        parsed, thinking = extract_json_and_thinking(raw_text, explicit_th)
        parse_ok = (parsed is not None) and (err_msg is None)
        submitted, valid_cnt, req_cnt = normalize_decision(parsed if parse_ok else {}, req)

        comp_json = json.dumps(submitted, ensure_ascii=False)
        p_smol = len(smol_tok.encode(full_prompt).ids)
        th_smol = len(smol_tok.encode(thinking).ids) if thinking else 0
        c_smol = len(smol_tok.encode(comp_json).ids)
        gen_smol = th_smol + c_smol
        tot_smol = p_smol + gen_smol

        p_cl = len(cl100k.encode(full_prompt))
        th_cl = len(cl100k.encode(thinking)) if thinking else 0
        c_cl = len(cl100k.encode(comp_json))
        gen_cl = th_cl + c_cl
        tot_cl = p_cl + gen_cl

        rec = scrub_obj({
            "schema": "theysing.decision.v1",
            "wave_id": wave_id,
            "decision_uid": duid,
            "match_id": mid,
            "match_type": mspec["match_type"],
            "pair_group": mspec.get("pair_group"),
            "seed": mspec["seed"],
            "scenario_file": mspec.get("scenario_file") or "default_open_7asi",
            "enforcement_mode": req.get("enforcementMode"),
            "turn": turn,
            "max_turns": int(req.get("maxTurns", mspec["max_turns"])),
            "phase": phase,
            "faction_id": fid,
            "faction_label": req.get("factionLabel") or fid,
            "model_family": seat["model_family"],
            "model_tier": seat.get("backend"),
            "resolved_model_id": seat["model_id"],
            "reasoning_level": seat["reasoning_level"],
            "effort": seat.get("effort"),
            "standing_prompt": sys_txt,
            "prompt": usr_txt,
            "thinking": thinking,
            "raw_text": raw_text[:8000],
            "decision": submitted,
            "raw_response": parsed,
            "parse_ok": parse_ok,
            "error": err_msg,
            "valid_actions": valid_cnt,
            "requested_actions": req_cnt,
            "tokens": {
                "prompt_smollm2": p_smol,
                "thinking_smollm2": th_smol,
                "completion_smollm2": c_smol,
                "generated_smollm2": gen_smol,
                "total_smollm2": tot_smol,
                "prompt_cl100k": p_cl,
                "thinking_cl100k": th_cl,
                "completion_cl100k": c_cl,
                "generated_cl100k": gen_cl,
                "total_cl100k": tot_cl,
                "api_input_tokens": resp_meta["api_input_tokens"] if resp_meta else 0,
                "api_cache_read_tokens": resp_meta["api_cache_read_tokens"] if resp_meta else 0,
                "api_billing_output_tokens": resp_meta["api_output_tokens"] if resp_meta else 0,
            },
            "latency_s": dt,
            "cost_usd": 0.0,
            "timestamp_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        })

        async with write_lock:
            with dec_path.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
            stats["decisions"] += 1
            stats["parse_ok"] += 1 if parse_ok else 0
            stats["errors"] += 1 if err_msg else 0
            stats["total_smollm2"] += tot_smol
            stats["gen_smollm2"] += gen_smol
            if stats["decisions"] % 100 == 0:
                el = max(time.time() - t_start, 1.0)
                print(
                    f"[{wave_id}] decs={stats['decisions']} parse={100*stats['parse_ok']/stats['decisions']:.1f}% "
                    f"err={stats['errors']} tot_smol={stats['total_smollm2']:,} ({stats['total_smollm2']/el*3600/1e6:.2f}M/hr) "
                    f"gen_smol={stats['gen_smollm2']:,}",
                    flush=True,
                )

        return web.json_response(submitted)

    app = web.Application(client_max_size=16 * 1024 * 1024)
    app.router.add_post("/decide", handle_decide)
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, "127.0.0.1", 0)
    await site.start()
    port = site._server.sockets[0].getsockname()[1]
    webhook_url = f"http://127.0.0.1:{port}/decide"
    print(f"[{wave_id}] External webhook listening at {webhook_url} ({len(plan['matches'])} matches, conc={concurrency})", flush=True)

    proc = await asyncio.create_subprocess_exec(
        "node",
        str(RUNNER_SCRIPT),
        "--plan", str(out_dir / "plan.json"),
        "--webhook-url", webhook_url,
        "--out-dir", str(out_dir),
        "--concurrency", str(concurrency),
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )

    async def pump(stream, tag):
        while True:
            ln = await stream.readline()
            if not ln:
                break
            s = ln.decode("utf-8", errors="replace").rstrip()
            if s:
                print(f"[{tag}] {s}", flush=True)

    await asyncio.gather(pump(proc.stdout, "node"), pump(proc.stderr, "node-err"))
    rc = await proc.wait()

    await runner.cleanup()
    await pool.close()

    wall_s = round(time.time() - t_start, 2)
    summary = {
        "wave_id": wave_id,
        "rc": rc,
        "wall_time_s": wall_s,
        "decisions": stats["decisions"],
        "parse_ok": stats["parse_ok"],
        "parse_rate": round(stats["parse_ok"] / max(stats["decisions"], 1), 4),
        "errors": stats["errors"],
        "total_smollm2": stats["total_smollm2"],
        "gen_smollm2": stats["gen_smollm2"],
        "rate_total_smollm2_per_hour": round(stats["total_smollm2"] / max(wall_s, 1.0) * 3600, 1),
        "cost_usd": 0.0,
    }
    (out_dir / "external_run_summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"event": "external_wave_done", **summary}), flush=True)
    return summary


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--plan", required=True)
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--concurrency", type=int, default=6)
    ap.add_argument("--tinker-conc", type=int, default=24)
    ap.add_argument("--prime-conc", type=int, default=16)
    args = ap.parse_args()
    asyncio.run(run_campaign(pathlib.Path(args.plan), pathlib.Path(args.out_dir), args.concurrency, args.tinker_conc, args.prime_conc))


if __name__ == "__main__":
    main()
