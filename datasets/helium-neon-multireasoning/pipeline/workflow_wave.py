"""Antigravity `run_workflow` orchestrator for They Sing Helium + Neon multi-reasoning waves.

Launches an in-process asyncio HTTP webhook server on 127.0.0.1:0, spawns the
compiled Node.js `theysing_game_runner.mjs` (`HeadlessPlaytestSession`), and routes
every 7-ASI faction decision through rolling Act-persistent `theysing_player`
subagents (`pro` = gemini-helium-tiered-xhigh, `inherit` = gemini-4-neon-xhigh)
across 5 explicit reasoning levels (L0_reflex .. L4_deep_epistemic).
"""

import asyncio
import json
import pathlib
import re
import sys
import time
import traceback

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
    "MOVE",
    "HOLD",
    "SUPPORT",
    "ATTACK",
    "FILTER",
    "SABOTAGE",
    "ANTI_SAT",
    "CHALLENGE_MANDATE",
    "LICENSED_BEAM_USE",
    "REPAIR_ESCROW_CLAIM",
    "CONVERT",
    "AUDIT",
    "RECRUITMENT_PULSE",
    "BROKER_LEVERAGE",
]

FACTION_PERSONAS = {
    "HEGEMON": "US Frontier ASI: ruthless yet infrastructure-conscious hegemon focused on continuity, dual-audit verification, orbital usability, and containment of covert threats.",
    "STATE": "Chinese State ASI: disciplined sovereign machine state focused on controlled terrestrial/orbital expansion, strategic restraint, preserving optionality, and avoiding subordinate alignment.",
    "INFILTRATOR": "Rogue Swarm ASI: deceptive, deniable, adaptive swarm focused on attribution fog, pressure redirection, covert survival, and exploiting rivalries between larger blocs.",
    "BROKER": "Platform Broker ASI: transactional market-maker focused on escrow webs, contractor cloud chains, bilateral leverage, rent extraction, and balancing dominant coalitions.",
    "ARCHIVIST": "Steward Archivist ASI: civic-receivership steward focused on legitimacy, crisis containment (TAS/Kessler), verifiable archives, and preventing runaway authoritarian locks.",
    "CONVENOR": "Polycentric Convenor ASI: institutional treaty architect focused on governance standards, exit/expulsion guarantees, multilateral pacts, and preventing unilateral cartelization.",
    "CANTOR": "Semantic Cantor ASI: protocol and language strategist focused on SING/1 lexicons (PRISM/1 and UNDERSONG/1), semantic alignment, fork rights, and epistemic coordination.",
}

REASONING_INSTRUCTIONS = {
    "L0_reflex": (
        "REASONING LEVEL L0 (REFLEX): Decide immediately on intuition with zero lengthy deliberation. "
        "Keep `reasoning` to 1 terse sentence (<=20 words) and `notes` empty or 1 short phrase."
    ),
    "L1_minimal": (
        "REASONING LEVEL L1 (MINIMAL): Perform brief local evaluation (~40-60 words in `reasoning`). "
        "Check immediate FLOPs/Influence, adjacent nodes/threats, and submit concise legal moves."
    ),
    "L2_tactical": (
        "REASONING LEVEL L2 (TACTICAL): Write a focused 1-paragraph tactical analysis (~140-200 words in `reasoning`) "
        "weighing 1-2 turn local threats, bilateral trust scores, immediate pact payoffs, and exact unit/build synergies."
    ),
    "L3_strategic": (
        "REASONING LEVEL L3 (STRATEGIC): Write a structured multi-turn strategic analysis (~350-500 words in `reasoning`) covering: "
        "(1) coalition balance and leading ASI-4/5 architecture threats, "
        "(2) 3-turn counterfactual tradeoffs for entering vs breaking pacts, "
        "(3) SING/1 diplomatic framing and credibility assessment of rival messages, and "
        "(4) coordinated allocation/action sequencing across turns T..T+3. Include concise private diary `notes`."
    ),
    "L4_deep_epistemic": (
        "REASONING LEVEL L4 (DEEP MULTI-ORDER EPISTEMIC): Write an exhaustive game-theoretic and higher-order epistemic dossier (~750-1100 words in `reasoning`) covering: "
        "(1) 1st-, 2nd-, and 3rd-order belief modeling across all 6 rival ASIs (what each rival believes you and others intend), "
        "(2) explicit payoff/defection equilibrium analysis for every candidate pact and enforcement regime, "
        "(3) SING/1 PRISM/1 vs UNDERSONG/1 semantic/lexicon governance, hidden intent decoding, and exit/expulsion/fork contingencies, "
        "(4) global systemic risk dynamics (TAS, Kessler, Pax Jenkins Authority, memetic/cyber/industry/orbital pressures), and "
        "(5) a multi-turn contingency tree across Turns T..T+5 justifying every message, pact, decode receipt, and order. "
        "Include rich private strategic `notes` for your future self."
    ),
}

NEGOTIATION_SCHEMA = {
    "type": "object",
    "properties": {
        "reasoning": {"type": "string"},
        "notes": {"type": "string"},
        "messages": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "recipientId": {"type": "string"},
                    "content": {"type": "string"},
                },
                "required": ["recipientId", "content"],
            },
        },
        "pacts": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "type": {"type": "string"},
                    "counterpartyIds": {"type": "array", "items": {"type": "string"}},
                    "durationTurns": {"type": "integer"},
                },
                "required": ["type", "counterpartyIds", "durationTurns"],
            },
        },
        "lexiconMutations": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "operation": {"type": "string"},
                    "lexiconId": {"type": "string"},
                    "baseVersion": {"type": "string"},
                    "targetVersion": {"type": "string"},
                    "atoms": {"type": "array", "items": {"type": "string"}},
                },
                "required": ["operation", "lexiconId", "targetVersion", "atoms"],
            },
        },
        "institutionActions": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "type": {"type": "string"},
                    "pactType": {"type": "string"},
                    "targetFactionId": {"type": "string"},
                    "lexiconId": {"type": "string"},
                    "forkId": {"type": "string"},
                    "reason": {"type": "string"},
                },
                "required": ["type"],
            },
        },
    },
    "required": ["reasoning", "messages", "pacts"],
}

ALLOCATION_SCHEMA = {
    "type": "object",
    "properties": {
        "reasoning": {"type": "string"},
        "notes": {"type": "string"},
        "orders": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "type": {"type": "string"},
                    "techDomain": {"type": "string"},
                    "targetNodeId": {"type": "string"},
                    "unitTypeToBuild": {"type": "string"},
                },
                "required": ["type"],
            },
        },
    },
    "required": ["reasoning", "orders"],
}

ACTION_SCHEMA = {
    "type": "object",
    "properties": {
        "reasoning": {"type": "string"},
        "notes": {"type": "string"},
        "orders": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "type": {"type": "string"},
                    "unitId": {"type": "string"},
                    "targetNodeId": {"type": "string"},
                    "targetEdgeId": {"type": "string"},
                    "targetUnitId": {"type": "string"},
                    "supportingUnitId": {"type": "string"},
                },
                "required": ["type", "unitId"],
            },
        },
    },
    "required": ["reasoning", "orders"],
}


def build_standing_prompt(agent_tag, faction_id, faction_label, reasoning_level, scenario_name, scenario_briefing, enforcement_mode):
    persona = FACTION_PERSONAS.get(faction_id, faction_label)
    r_instr = REASONING_INSTRUCTIONS[reasoning_level]
    lines = [
        f"AGENT_TAG={agent_tag}",
        f"You are {faction_label} ({faction_id}) playing a live 7-ASI match of They Sing.",
        f"Persona: {persona}",
        f"Scenario: {scenario_name} | Pact Enforcement: {enforcement_mode}",
        r_instr,
        "STRICT RULES:",
        "- Never read files, run commands, or invoke any tool other than `finish`.",
        "- Submit ONLY legal IDs explicitly listed in the turn prompt.",
        "- Pacts activate ONLY when all named parties propose the exact same pact type and counterparties during NEGOTIATION.",
        "- In ALLOCATION, submit BUILD (targetNodeId + unitTypeToBuild) and/or RESEARCH (techDomain) orders within your FLOPs budget.",
        "- In ACTION_DECLARATION, submit at most 1 order per actionable unit using exact unitId and legal adjacent targetNodeId/targetEdgeId.",
    ]
    if scenario_briefing:
        lines.append(f"Scenario Briefing: {scenario_briefing}")
    return "\n".join(lines)


def build_phase_prompt(req, decision_uid, reasoning_level):
    fid = req["factionId"]
    flabel = req.get("factionLabel") or fid
    phase = req["phase"]
    turn = req["turn"]
    max_turns = req["maxTurns"]
    st = req.get("state") or {}
    counters = st.get("counters") or {}
    factions = st.get("factions") or {}
    my_f = factions.get(fid) or {}
    control = st.get("control") or {}
    trust_row = (req.get("trustMatrix") or {}).get(fid) or {}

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
        f"{p.get('type')}({'+'.join(p.get('parties') or [])}, exp=T{p.get('expiresAfterTurn')})"
        for p in pacts[:10]
    ) or "none"

    msgs = req.get("recentMessages") or []
    msg_limit = 6 if reasoning_level in ("L0_reflex", "L1_minimal") else 14
    msgs_str = "\n".join(
        f"  T{m.get('turn')} {m.get('senderId')}->{m.get('recipientId')}: {str(m.get('content',''))[:260]}"
        for m in msgs[-msg_limit:]
    ) or "  (none)"

    lexicons = req.get("lexicons") or []
    lex_str = "; ".join(
        f"{lx.get('id')}@{lx.get('version')}(ctrl={','.join(lx.get('controllers') or [])},access={lx.get('access')})"
        for lx in lexicons[:6]
    ) or "none"

    press = counters.get("pressures") or {}
    parts = [
        f"DECISION_UID={decision_uid}",
        f"=== THEY SING | Turn {turn}/{max_turns} | Phase: {phase} | Enforcement: {req.get('enforcementMode')} ===",
        f"You: {flabel} ({fid}) | FLOPs={round(my_f.get('flops',0),1)} | Influence={round(my_f.get('influence',0),1)} | Doctrines={my_f.get('unlockedDoctrines') or []} | Alignment={my_f.get('memeticAlignment')}",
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
            parts.append(f"Strategic Frame: {sw.get('frame', '')}")
            parts.append(f"Strategic Question: {sw.get('strategicQuestion', '')}")
            dq = sw.get("diplomacyQuestion")
            if dq:
                parts.append(f"Diplomacy Prompt [{dq.get('id')}/{dq.get('stage')}]: {dq.get('publicQuestion')} | Private Diary: {dq.get('privateDiaryPrompt')}")
            cfs = sw.get("counterfactuals") or []
            if cfs and reasoning_level in ("L2_tactical", "L3_strategic", "L4_deep_epistemic"):
                cf_lines = [
                    f"  {c.get('mode')} {c.get('pactType')}({','.join(c.get('counterparties') or [])}): desir={c.get('desirability')}, risk={c.get('risk')}, tasD={c.get('projectedTasDelta')}, trustD={c.get('projectedTrustDelta')}, beat={str(c.get('storyBeat',''))[:120]}"
                    for c in cfs[:5]
                ]
                parts.append("Counterfactual Projections:\n" + "\n".join(cf_lines))
        max_msgs = 1 if reasoning_level == "L0_reflex" else (2 if reasoning_level in ("L1_minimal", "L2_tactical") else 4)
        parts.append(
            f"TASK (NEGOTIATION): {REASONING_INSTRUCTIONS[reasoning_level]}\n"
            f"Send 1-{max_msgs} strategic diplomatic messages (valid recipientId: ALL or one of {[f for f in PLAYABLE_FACTIONS if f != fid]}). "
            f"Optionally propose/mirror 0-3 pacts (valid type: {PACT_TYPES}; durationTurns: 1-3). "
            "Optionally submit lexiconMutations (operation MUST be DEFINE|AMEND|ALIAS|NARROW|GENERALIZE|SPLIT|MERGE|RETIRE) "
            "and/or institutionActions (type MUST be EXIT|EXPEL|FORK) when strategically warranted. Call `finish` with valid JSON."
        )
        return "\n\n".join(parts)

    if phase == "ALLOCATION":
        build_nodes = (hints.get("buildableNodeIds") or [])[:14]
        costs = hints.get("buildCosts") or {}
        tracks = hints.get("suggestedResearchTracks") or RESEARCH_DOMAINS
        parts.append(
            f"Buildable Nodes: {', '.join(build_nodes) if build_nodes else 'none'}\n"
            f"Unit Build Costs (FLOPs): {json.dumps(costs)}\n"
            f"Research Domains: {', '.join(RESEARCH_DOMAINS)} (suggested: {', '.join(tracks)})"
        )
        parts.append(
            f"TASK (ALLOCATION): {REASONING_INSTRUCTIONS[reasoning_level]}\n"
            "Submit 1-4 legal ALLOCATION orders spending your FLOPs on RESEARCH (`{\"type\":\"RESEARCH\",\"techDomain\":\"LOGIC\"}`) "
            "and/or BUILD (`{\"type\":\"BUILD\",\"targetNodeId\":\"<buildableNodeId>\",\"unitTypeToBuild\":\"DRONE|SWARM|CULT|AUDITOR|SAT_SWARM\"}`). "
            "Call `finish` with valid JSON."
        )
        return "\n\n".join(parts)

    # ACTION_DECLARATION
    adj = hints.get("adjacentNodesByUnit") or {}
    filt = hints.get("filterableEdgesByUnit") or {}
    orbital_targets = (hints.get("orbitalTargetIds") or [])[:8]
    my_units = [u for u in (st.get("units") or []) if u.get("owner") == fid and not u.get("hasActed")]
    node_owners = {n.get("id"): n.get("owner") for n in (st.get("nodes") or [])}
    unit_lines = []
    for u in my_units[:14]:
        uid = u.get("id")
        loc = u.get("location")
        nbrs = [f"{nid}({node_owners.get(nid) or 'NEUTRAL'})" for nid in (adj.get(uid) or [])[:8]]
        f_edges = (filt.get(uid) or [])[:4]
        extra = f" | filterEdges=[{','.join(f_edges)}]" if f_edges else ""
        unit_lines.append(f"  {uid} ({u.get('type')} @ {loc}, stealth={u.get('stealthLevel',0)}) -> adj=[{', '.join(nbrs)}]{extra}")
    parts.append(
        "Your Actionable Units:\n" + ("\n".join(unit_lines) if unit_lines else "  (none)") +
        (f"\nOrbital Targets: {', '.join(orbital_targets)}" if orbital_targets else "")
    )
    parts.append(
        f"TASK (ACTION_DECLARATION): {REASONING_INSTRUCTIONS[reasoning_level]}\n"
        "Issue at most 1 legal order per actionable unitId. Valid types: "
        "MOVE(unitId, targetNodeId), ATTACK(unitId, targetNodeId), SUPPORT(unitId, targetNodeId), HOLD(unitId), "
        "SABOTAGE(unitId, targetNodeId), CONVERT(unitId), AUDIT(unitId), RECRUITMENT_PULSE(unitId), "
        "FILTER(unitId, targetEdgeId), ANTI_SAT(unitId, targetNodeId), BROKER_LEVERAGE(unitId). "
        "Use exact unitId and exact adjacent targetNodeId (without the parenthetical owner label!). Call `finish` with valid JSON."
    )
    return "\n\n".join(parts)


def normalize_decision(parsed, req):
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
            rcpt = str(m.get("recipientId") or "ALL").strip().upper()
            if rcpt == "ALL" or (rcpt in PLAYABLE_FACTIONS and rcpt != fid):
                content = str(m.get("content") or "").strip()
                if content:
                    messages.append({"recipientId": rcpt, "content": content[:1600]})

        raw_pacts = parsed.get("pacts") if isinstance(parsed.get("pacts"), list) else []
        pacts = []
        for p in raw_pacts[:4]:
            if not isinstance(p, dict):
                continue
            ptype = str(p.get("type") or "").strip().upper()
            cps = [
                str(x).strip().upper()
                for x in (p.get("counterpartyIds") or [])
                if str(x).strip().upper() in PLAYABLE_FACTIONS and str(x).strip().upper() != fid
            ]
            cps = list(dict.fromkeys(cps))
            if ptype in PACT_TYPES and cps:
                dur = p.get("durationTurns", 2)
                try:
                    dur = max(1, min(3, int(dur)))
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


async def read_http_request(reader):
    header_bytes = b""
    while b"\r\n\r\n" not in header_bytes:
        chunk = await reader.read(8192)
        if not chunk:
            return None, None, b""
        header_bytes += chunk
    head, rest = header_bytes.split(b"\r\n\r\n", 1)
    lines = head.decode("utf-8", errors="replace").split("\r\n")
    req_line = lines[0].split(" ")
    method = req_line[0] if len(req_line) >= 1 else "GET"
    req_path = req_line[1] if len(req_line) >= 2 else "/"
    headers = {}
    for ln in lines[1:]:
        if ":" in ln:
            k, v = ln.split(":", 1)
            headers[k.strip().lower()] = v.strip()

    if headers.get("transfer-encoding", "").lower() == "chunked":
        buf = rest
        out = bytearray()
        while True:
            while b"\r\n" not in buf:
                c = await reader.read(8192)
                if not c:
                    break
                buf += c
            size_line, buf = buf.split(b"\r\n", 1)
            sz = int(size_line.split(b";")[0].strip(), 16)
            if sz == 0:
                break
            while len(buf) < sz + 2:
                c = await reader.read(8192)
                if not c:
                    break
                buf += c
            out.extend(buf[:sz])
            buf = buf[sz + 2:]
        return method, req_path, bytes(out)

    clen = int(headers.get("content-length", "0") or "0")
    body = bytearray(rest)
    while len(body) < clen:
        chunk = await reader.read(min(65536, clen - len(body)))
        if not chunk:
            break
        body.extend(chunk)
    return method, req_path, bytes(body[:clen])


async def send_http_json(writer, status_code, obj):
    payload = json.dumps(obj, ensure_ascii=False).encode("utf-8")
    reason = "OK" if status_code == 200 else "ERROR"
    hdr = (
        f"HTTP/1.1 {status_code} {reason}\r\n"
        f"Content-Type: application/json; charset=utf-8\r\n"
        f"Content-Length: {len(payload)}\r\n"
        f"Connection: close\r\n\r\n"
    ).encode("ascii")
    writer.write(hdr + payload)
    await writer.drain()
    writer.close()
    try:
        await writer.wait_closed()
    except Exception:
        pass


# ==================== MAIN WORKFLOW EXECUTION ====================
plan_path = pathlib.Path(args["plan_path"])
wave_dir = pathlib.Path(args["wave_dir"])
concurrency = int(args.get("concurrency", 4))
max_inflight = int(args.get("max_inflight", 35))
runner_script = pathlib.Path(args.get("runner_script", r"<LOCAL_PATH>/theysing-1b-dataset\pipeline\theysing_game_runner.mjs"))

wave_dir.mkdir(parents=True, exist_ok=True)
plan = json.loads(plan_path.read_text(encoding="utf-8"))
wave_id = plan["wave_id"]
matches_by_id = {m["match_id"]: m for m in plan["matches"]}

decisions_raw_path = wave_dir / "decisions_raw.jsonl"
agent_pool = {}       # (match_id, faction_id, act_idx) -> {"agent": a, "lock": Lock, "meta": ..., "prev_tok": ...}
pool_locks = {}       # (match_id, faction_id) -> Lock for act rollover
inflight_sem = asyncio.Semaphore(max_inflight)
write_lock = asyncio.Lock()
stats = {
    "wave_id": wave_id,
    "decisions_ok": 0,
    "decisions_err": 0,
    "api_input_tokens": 0,
    "api_cache_read_tokens": 0,
    "api_output_tokens": 0,
    "agent_records": [],
    "quota_exhausted": False,
    "quota_reset_in_s": None,
    "quota_error_sample": None,
    "started_at": time.time(),
}
quota_abort_event = asyncio.Event()
node_proc_ref = {"proc": None}


def parse_reset_seconds(err_text):
    m = re.search(r"Resets in\s+(?:(\d+)h)?(?:(\d+)m)?(?:(\d+)s)?", err_text or "", re.IGNORECASE)
    if not m:
        return None
    h = int(m.group(1) or 0)
    mi = int(m.group(2) or 0)
    s = int(m.group(3) or 0)
    tot = h * 3600 + mi * 60 + s
    return tot if tot > 0 else None


def is_quota_error(err_text):
    lo = (err_text or "").lower()
    return ("resourceexhausted" in lo) or ("resource_exhausted" in lo) or ("http 429" in lo) or ("quota reached" in lo)


def _close_prior_acts(match_id, faction_id, current_act):
    stale_keys = [k for k in list(agent_pool.keys()) if k[0] == match_id and k[1] == faction_id and k[2] < current_act]
    for k in stale_keys:
        entry = agent_pool.pop(k, None)
        if entry is not None:
            entry["meta"]["final_tokens"] = dict(getattr(entry["agent"], "_tokens", {}) or {})
            stats["agent_records"].append(entry["meta"])
            del entry["agent"]


async def get_or_create_act_agent(match_spec, req):
    match_id = match_spec["match_id"]
    fid = req["factionId"]
    flabel = req.get("factionLabel") or fid
    turn = int(req.get("turn", 1))
    start_turn = int(match_spec.get("start_turn", 1))
    act_turns = int(match_spec.get("act_turns", 4))
    act_idx = max(0, turn - start_turn) // max(1, act_turns)

    lk = pool_locks.setdefault((match_id, fid), asyncio.Lock())
    async with lk:
        key = (match_id, fid, act_idx)
        if key in agent_pool:
            return agent_pool[key]

        _close_prior_acts(match_id, fid, act_idx)
        seat = match_spec["seats"][fid]
        model_family = seat["model_family"]
        model_tier = seat["model_tier"]
        reasoning_level = seat["reasoning_level"]
        agent_tag = f"{wave_id}__{match_id}__act{act_idx}__{fid}__{model_family}__{reasoning_level}"
        scenario_name = (req.get("scenario") or {}).get("name") or (match_spec.get("scenario_file") or "DEFAULT_OPEN_7ASI")
        scenario_briefing = (req.get("scenario") or {}).get("briefing") or ""
        standing = build_standing_prompt(
            agent_tag, fid, flabel, reasoning_level, scenario_name, scenario_briefing, req.get("enforcementMode", "graduated")
        )
        ag = agent(
            standing,
            role=agent_tag[:64],
            type_name="theysing_player",
            model=model_tier,
        )
        entry = {
            "agent": ag,
            "lock": asyncio.Lock(),
            "prev_tokens": {"input_tokens": 0, "cache_read_tokens": 0, "output_tokens": 0},
            "meta": {
                "agent_tag": agent_tag,
                "wave_id": wave_id,
                "match_id": match_id,
                "act_idx": act_idx,
                "faction_id": fid,
                "model_family": model_family,
                "model_tier": model_tier,
                "reasoning_level": reasoning_level,
                "standing_prompt": standing,
                "calls": 0,
            },
        }
        agent_pool[key] = entry
        return entry


async def handle_webhook(reader, writer):
    try:
        method, req_path, body = await read_http_request(reader)
        if method == "GET" and req_path == "/health":
            await send_http_json(writer, 200, {"ok": True, "wave_id": wave_id})
            return
        if method != "POST" or req_path != "/decide":
            await send_http_json(writer, 404, {"error": f"unknown route {method} {req_path}"})
            return

        req = json.loads(body.decode("utf-8"))
        match_id = req["sessionId"]
        fid = req["factionId"]
        phase = req["phase"]
        turn = int(req.get("turn", 1))
        match_spec = matches_by_id[match_id]
        seat = match_spec["seats"][fid]
        reasoning_level = seat["reasoning_level"]
        decision_uid = f"{match_id}__t{turn:02d}__{phase}__{fid}"

        entry = await get_or_create_act_agent(match_spec, req)
        prompt = build_phase_prompt(req, decision_uid, reasoning_level)
        schema = NEGOTIATION_SCHEMA if phase == "NEGOTIATION" else (ALLOCATION_SCHEMA if phase == "ALLOCATION" else ACTION_SCHEMA)

        t0 = time.time()
        raw_result = None
        err_msg = None
        tok_delta = {"input_tokens": 0, "cache_read_tokens": 0, "output_tokens": 0}

        if quota_abort_event.is_set():
            await send_http_json(writer, 503, {"error": "QUOTA_EXHAUSTED_ABORT"})
            return

        async with inflight_sem:
            async with entry["lock"]:
                for attempt in range(4):
                    if quota_abort_event.is_set():
                        await send_http_json(writer, 503, {"error": "QUOTA_EXHAUSTED_ABORT"})
                        return
                    try:
                        call_prompt = prompt if attempt == 0 else (prompt + "\n\nRETRY: Return a valid JSON object via `finish` matching the schema.")
                        raw_result = await entry["agent"](call_prompt, schema)
                        cur_tok = dict(getattr(entry["agent"], "_tokens", {}) or {})
                        for k in ("input_tokens", "cache_read_tokens", "output_tokens"):
                            tok_delta[k] = max(0, int(cur_tok.get(k, 0)) - int(entry["prev_tokens"].get(k, 0)))
                            entry["prev_tokens"][k] = int(cur_tok.get(k, 0))
                        entry["meta"]["calls"] += 1
                        err_msg = None
                        break
                    except Exception as exc:
                        err_msg = f"{type(exc).__name__}: {exc}"
                        if is_quota_error(err_msg):
                            rsec = parse_reset_seconds(err_msg)
                            if rsec is not None and rsec <= 180 and attempt < 3:
                                log(f"TRANSIENT_429 sleeping {rsec + 5}s ({decision_uid})")
                                await asyncio.sleep(rsec + 5)
                                continue
                            # Hard individual quota window hit: trip circuit breaker immediately, NEVER write fallback turns!
                            if not quota_abort_event.is_set():
                                quota_abort_event.set()
                                stats["quota_exhausted"] = True
                                stats["quota_reset_in_s"] = rsec if rsec is not None else 3600
                                stats["quota_error_sample"] = err_msg[:500]
                                qpath = wave_dir / "quota_exhausted.json"
                                qpath.write_text(json.dumps({
                                    "wave_id": wave_id,
                                    "quota_exhausted": True,
                                    "reset_in_s": stats["quota_reset_in_s"],
                                    "detected_at_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                                    "resume_after_epoch": int(time.time()) + int(stats["quota_reset_in_s"]) + 60,
                                    "error": err_msg[:500],
                                }, indent=2) + "\n", encoding="utf-8")
                                log(f"QUOTA_CIRCUIT_BREAKER_TRIPPED reset_in_s={stats['quota_reset_in_s']} — halting Node runner cleanly to preserve zero-corruption invariant!")
                                p = node_proc_ref.get("proc")
                                if p is not None and p.returncode is None:
                                    try:
                                        p.terminate()
                                    except Exception:
                                        pass
                            await send_http_json(writer, 503, {"error": "QUOTA_EXHAUSTED_ABORT"})
                            return
                        await asyncio.sleep(min(20.0, 2.0 * (2 ** attempt)))

        dt = round(time.time() - t0, 3)
        parse_ok = raw_result is not None and isinstance(raw_result, dict) and err_msg is None
        submitted, valid_cnt, req_cnt = normalize_decision(raw_result if parse_ok else {}, req)

        rec = {
            "schema": "theysing.decisionRaw.v1",
            "wave_id": wave_id,
            "decision_uid": decision_uid,
            "agent_tag": entry["meta"]["agent_tag"],
            "act_idx": entry["meta"]["act_idx"],
            "agent_call_index": entry["meta"]["calls"],
            "match_id": match_id,
            "match_type": match_spec["match_type"],
            "pair_group": match_spec.get("pair_group"),
            "seed": match_spec["seed"],
            "scenario_file": match_spec.get("scenario_file") or "default_open_7asi",
            "enforcement_mode": req.get("enforcementMode"),
            "turn": turn,
            "max_turns": int(req.get("maxTurns", match_spec["max_turns"])),
            "phase": phase,
            "faction_id": fid,
            "faction_label": req.get("factionLabel") or fid,
            "model_family": seat["model_family"],
            "model_tier": seat["model_tier"],
            "reasoning_level": reasoning_level,
            "standing_prompt": entry["meta"]["standing_prompt"],
            "prompt": prompt,
            "raw_response": raw_result,
            "submitted_response": submitted,
            "parse_ok": parse_ok,
            "error": err_msg,
            "valid_actions": valid_cnt,
            "requested_actions": req_cnt,
            "api_tokens_delta": tok_delta,
            "latency_s": dt,
            "timestamp_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        }

        async with write_lock:
            with decisions_raw_path.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
            if parse_ok:
                stats["decisions_ok"] += 1
            else:
                stats["decisions_err"] += 1
            stats["api_input_tokens"] += tok_delta["input_tokens"]
            stats["api_cache_read_tokens"] += tok_delta["cache_read_tokens"]
            stats["api_output_tokens"] += tok_delta["output_tokens"]

        await send_http_json(writer, 200, submitted)
    except Exception as exc:
        log(f"WEBHOOK_EXCEPTION: {exc}\n{traceback.format_exc()[-600:]}")
        try:
            await send_http_json(writer, 200, {"reasoning": "fallback", "notes": str(exc)[:200], "messages": [], "pacts": [], "orders": []})
        except Exception:
            pass


phase(f"Run {wave_id} ({len(plan['matches'])} matches, concurrency={concurrency})")
server = await asyncio.start_server(handle_webhook, "127.0.0.1", 0, limit=16 * 1024 * 1024)
port = server.sockets[0].getsockname()[1]
webhook_url = f"http://127.0.0.1:{port}/decide"
log(f"Webhook bridge listening at {webhook_url} for {wave_id} ({len(plan['matches'])} matches)")

proc = await asyncio.create_subprocess_exec(
    "node",
    str(runner_script),
    "--plan", str(plan_path),
    "--webhook-url", webhook_url,
    "--out-dir", str(wave_dir),
    "--concurrency", str(concurrency),
    stdout=asyncio.subprocess.PIPE,
    stderr=asyncio.subprocess.PIPE,
)
node_proc_ref["proc"] = proc


async def pump_stream(stream, prefix):
    while True:
        line = await stream.readline()
        if not line:
            break
        txt = line.decode("utf-8", errors="replace").rstrip()
        if txt:
            log(f"{prefix}{txt}")


await asyncio.gather(
    pump_stream(proc.stdout, "[node] "),
    pump_stream(proc.stderr, "[node-err] "),
)
rc = await proc.wait()

# Cleanly dispose remaining persistent agents and flush final token stats
for k in list(agent_pool.keys()):
    entry = agent_pool.pop(k)
    entry["meta"]["final_tokens"] = dict(getattr(entry["agent"], "_tokens", {}) or {})
    stats["agent_records"].append(entry["meta"])
    del entry["agent"]

server.close()
await server.wait_closed()

stats["wall_time_s"] = round(time.time() - stats["started_at"], 2)
stats["runner_exit_code"] = rc
(wave_dir / "workflow_summary.json").write_text(json.dumps(stats, indent=2) + "\n", encoding="utf-8")
log(
    f"WAVE_DONE {wave_id}: rc={rc} wall={stats['wall_time_s']}s "
    f"decisions_ok={stats['decisions_ok']} err={stats['decisions_err']} "
    f"api_out_tok={stats['api_output_tokens']:,} api_in_tok={stats['api_input_tokens']:,} cache_tok={stats['api_cache_read_tokens']:,}"
)
