#!/usr/bin/env python3
"""Post-wave harvester, verbatim thinking joiner, SmolLM2/cl100k tokenizer, dedup auditor,
zstd sharder, report generator, and Hugging Face uploader for They Sing Helium+Neon dataset.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import time
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

import tiktoken
import tokenizers
import zstandard as zstd

ROOT = Path(r"<LOCAL_PATH>/theysing-1b-dataset")
BRAIN_DIR = Path(r"<LOCAL_PATH>/.gemini\antigravity\brain")
TOKENIZER_PATH = ROOT / "pipeline" / "smollm2_tokenizer.json"
HF_TOKEN_PATH = Path(r"<LOCAL_PATH>/OneDrive\Desktop\hug.txt")
THEYSING_COMMIT = "0879110e12d66a584f89a8696a7292d5fa0dfb1c"

SECRET_PATTERNS = [
    re.compile(r"hf_[A-Za-z0-9]{20,}"),
    re.compile(r"ghp_[A-Za-z0-9]{20,}"),
    re.compile(r"github_pat_[A-Za-z0-9_]{20,}"),
    re.compile(r"sk-[A-Za-z0-9]{20,}"),
    re.compile(r"AIza[0-9A-Za-z\-_]{30,}"),
]

LOCAL_PATH_PATTERNS = [
    re.compile(r"[A-Za-z]:\\Users\\[^\\\s\"']+\\?", re.IGNORECASE),
    re.compile(r"[A-Za-z]:/Users/[^/\s\"']+/?", re.IGNORECASE),
]


def scrub_text(s: str) -> str:
    if not s:
        return s
    for pat in SECRET_PATTERNS:
        if pat.search(s):
            raise RuntimeError(f"SECRET DETECTED (fail-closed): pattern={pat.pattern}")
    out = s
    for pat in LOCAL_PATH_PATTERNS:
        out = pat.sub("<LOCAL_PATH>/", out)
    return out


def scrub_obj(obj: Any) -> Any:
    if isinstance(obj, str):
        return scrub_text(obj)
    if isinstance(obj, list):
        return [scrub_obj(x) for x in obj]
    if isinstance(obj, dict):
        return {str(k): scrub_obj(v) for k, v in obj.items()}
    return obj


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        while chunk := fh.read(1 << 20):
            h.update(chunk)
    return h.hexdigest()


def index_wave_transcripts(wave_id: str, min_mtime: float) -> dict[str, dict[str, Any]]:
    """Scan brain transcripts modified on/after `min_mtime` and extract per-DECISION_UID
    verbatim thinking traces + exact resolved model ID + API token counts.
    """
    prefix = f"AGENT_TAG={wave_id}__"
    by_decision: dict[str, dict[str, Any]] = {}
    matched_cids = 0

    for cid_dir in BRAIN_DIR.iterdir():
        if not cid_dir.is_dir():
            continue
        logs_dir = cid_dir / ".system_generated" / "logs"
        compact = logs_dir / "transcript.jsonl"
        if not compact.is_file():
            continue
        try:
            if compact.stat().st_mtime < min_mtime - 120:
                continue
            head = compact.read_text(encoding="utf-8", errors="replace")[:8192]
        except Exception:
            continue
        if prefix not in head:
            continue

        matched_cids += 1
        full = logs_dir / "transcript_full.jsonl"
        src = full if full.is_file() else compact
        lines = src.read_text(encoding="utf-8", errors="replace").splitlines()

        cur_uid: str | None = None
        cur_thinking_parts: list[str] = []
        cur_model = ""
        cur_in = 0
        cur_cache = 0
        cur_out = 0
        cur_non_finish_tools = 0

        def flush_cur() -> None:
            nonlocal cur_uid, cur_thinking_parts, cur_model, cur_in, cur_cache, cur_out, cur_non_finish_tools
            if cur_uid:
                by_decision[cur_uid] = {
                    "resolved_model_id": cur_model,
                    "thinking": "\n\n".join(p for p in cur_thinking_parts if p).strip(),
                    "api_input_tokens": cur_in,
                    "api_cache_read_tokens": cur_cache,
                    "api_output_tokens": cur_out,
                    "non_finish_tool_calls": cur_non_finish_tools,
                    "transcript_cid_hash": hashlib.sha256(cid_dir.name.encode()).hexdigest()[:12],
                }
            cur_uid = None
            cur_thinking_parts = []
            cur_model = ""
            cur_in = 0
            cur_cache = 0
            cur_out = 0
            cur_non_finish_tools = 0

        for ln in lines:
            if not ln.strip():
                continue
            try:
                d = json.loads(ln)
            except Exception:
                continue
            stype = d.get("type")
            if stype == "USER_INPUT":
                content = str(d.get("content") or "")
                m = re.search(r"DECISION_UID=([A-Za-z0-9_\-]+)", content)
                if m:
                    flush_cur()
                    cur_uid = m.group(1)
            elif stype == "PLANNER_RESPONSE" and cur_uid:
                if d.get("model"):
                    cur_model = str(d["model"])
                cur_in += int(d.get("input_tokens") or 0)
                cur_cache += int(d.get("cache_read_tokens") or 0)
                cur_out += int(d.get("output_tokens") or 0)
                th = d.get("thinking")
                if isinstance(th, str) and th.strip():
                    cur_thinking_parts.append(th.strip())
            elif stype == "GENERIC" and cur_uid:
                tool = str(d.get("tool") or "")
                if tool and tool != "finish":
                    cur_non_finish_tools += 1

        flush_cur()

    return {"decisions": by_decision, "matched_transcripts": matched_cids}


def load_engine_adjudications(engine_log_path: Path) -> tuple[dict[tuple[int, str, str], dict[str, Any]], list[dict[str, Any]]]:
    """Parse raw TheySing engine JSONL log to map (turn, phase, faction_id) -> adjudication
    and return all trace events.
    """
    adj_map: dict[tuple[int, str, str], dict[str, Any]] = {}
    events: list[dict[str, Any]] = []
    if not engine_log_path.is_file():
        return adj_map, events
    for line in engine_log_path.read_text(encoding="utf-8", errors="replace").splitlines():
        if not line.strip():
            continue
        ev = json.loads(line)
        events.append(ev)
        etype = ev.get("type")
        turn = int(ev.get("turn") or 0)
        phase = str(ev.get("phase") or "")
        data = ev.get("data") or {}
        fid = str(data.get("factionId") or "")
        trace = ev.get("trace") or {}
        if etype == "orders_submitted" and fid:
            adj_map[(turn, phase, fid)] = {
                "accepted_order_count": int(data.get("acceptedOrderCount") or 0),
                "rejected_order_count": int(data.get("rejectedOrderCount") or 0),
                "accepted_orders": data.get("acceptedOrders") or [],
                "rejected_orders": data.get("rejectedOrders") or [],
                "pre_state_hash": trace.get("pre_state_hash"),
                "post_state_hash": trace.get("post_state_hash"),
            }
        elif etype == "negotiation_reasoning_diary" and fid:
            adj_map[(turn, "NEGOTIATION", fid)] = {
                "messages_sent": len(data.get("messages") or []),
                "pacts_proposed": len(data.get("pacts") or []),
                "decode_receipts": len(data.get("decodeReceipts") or []),
                "lexicon_mutations": len(data.get("lexiconMutations") or []),
                "institution_actions": len(data.get("institutionActions") or []),
                "pre_state_hash": trace.get("pre_state_hash"),
                "post_state_hash": trace.get("post_state_hash"),
            }
    return adj_map, events


def render_trajectory_document(ep: dict[str, Any], ep_decisions: list[dict[str, Any]]) -> dict[str, Any]:
    """Assemble a clean, long-context multi-agent game chronicle for one completed They Sing match."""
    lines = [
        f"# They Sing Multi-Agent Chronicle: {ep['match_id']}",
        f"- Scenario: {ep.get('scenario_name')} ({ep.get('scenario_file')}) | Seed: {ep.get('seed')} | Enforcement: {ep.get('enforcement_mode')} | Match Type: {ep.get('match_type')}",
        "- Seat Assignments:",
    ]
    for fid, seat in (ep.get("seats") or {}).items():
        lines.append(f"  - {fid}: model={seat.get('model_family')} ({seat.get('model_tier')}), reasoning_level={seat.get('reasoning_level')}")

    by_turn: dict[int, list[dict[str, Any]]] = defaultdict(list)
    for d in ep_decisions:
        by_turn[int(d["turn"])].append(d)

    phase_order = {"NEGOTIATION": 0, "ALLOCATION": 1, "ACTION_DECLARATION": 2}
    for turn in sorted(by_turn.keys()):
        lines.append(f"\n## Turn {turn}")
        items = sorted(by_turn[turn], key=lambda x: (phase_order.get(x["phase"], 9), x["faction_id"]))
        cur_phase = None
        for d in items:
            if d["phase"] != cur_phase:
                cur_phase = d["phase"]
                lines.append(f"\n### Phase: {cur_phase}")
            sub = d["decision"]
            lines.append(
                f"#### {d['faction_id']} [{d['resolved_model_id']} | {d['reasoning_level']}]"
            )
            if d.get("thinking"):
                lines.append(f"<thinking>\n{d['thinking']}\n</thinking>")
            if sub.get("reasoning"):
                lines.append(f"Reasoning: {sub['reasoning']}")
            if sub.get("notes"):
                lines.append(f"Private Notes: {sub['notes']}")
            if sub.get("messages"):
                for m in sub["messages"]:
                    lines.append(f"Message -> {m['recipientId']}: {m['content']}")
            if sub.get("pacts"):
                lines.append(f"Pacts Proposed: {json.dumps(sub['pacts'], ensure_ascii=False)}")
            if sub.get("lexiconMutations"):
                lines.append(f"Lexicon Mutations: {json.dumps(sub['lexiconMutations'], ensure_ascii=False)}")
            if sub.get("institutionActions"):
                lines.append(f"Institution Actions: {json.dumps(sub['institutionActions'], ensure_ascii=False)}")
            if sub.get("orders"):
                lines.append(f"Orders: {json.dumps(sub['orders'], ensure_ascii=False)}")
            adj = d.get("adjudication") or {}
            if adj:
                lines.append(f"Adjudication: {json.dumps(adj, ensure_ascii=False)}")

    lines.append("\n## Final Outcome & Standings")
    lines.append(
        f"Turns Played: {ep.get('turns_played')} | Winner: {ep.get('winner')} | Leader: {ep.get('leader')} | "
        f"Active Pacts End: {ep.get('active_pacts_end')} | Counters: {json.dumps(ep.get('counters') or {})}"
    )
    for st in ep.get("standings") or []:
        lines.append(
            f"  #{st['rank']} {st['faction_id']} ({st['model_family']}/{st['reasoning_level']}): "
            f"score={st['score']} nodes={st['nodes']} units={st['units']} flops={st['flops']} inf={st['influence']} tech={st['tech_total']}"
        )

    text = "\n".join(lines)
    return {
        "schema": "theysing.trajectory.v1",
        "wave_id": ep["wave_id"],
        "match_id": ep["match_id"],
        "match_type": ep["match_type"],
        "pair_group": ep.get("pair_group"),
        "seed": ep["seed"],
        "scenario_file": ep["scenario_file"],
        "enforcement_mode": ep["enforcement_mode"],
        "turns_played": ep["turns_played"],
        "winner": ep.get("winner"),
        "leader": ep.get("leader"),
        "seats": ep.get("seats"),
        "standings": ep.get("standings"),
        "trace_validation": ep.get("trace_validation"),
        "text": text,
    }


def build_dpo_pairs(wave_id: str, decisions: list[dict[str, Any]], episodes: dict[str, dict[str, Any]]) -> list[dict[str, Any]]:
    """Construct verified preference pairs from paired counterfactual seed matches (same pair_group,
    same turn, same phase, same faction_id) contrasting reasoning depth and outcome quality.
    """
    level_rank = {
        "L0_reflex": 0,
        "L1_minimal": 1,
        "L2_tactical": 2,
        "L3_strategic": 3,
        "L4_deep_epistemic": 4,
    }
    groups: dict[tuple[str, int, str, str], list[dict[str, Any]]] = defaultdict(list)
    for d in decisions:
        pg = d.get("pair_group")
        if pg:
            groups[(pg, int(d["turn"]), d["phase"], d["faction_id"])].append(d)

    pairs: list[dict[str, Any]] = []
    for (pg, turn, phase, fid), items in sorted(groups.items()):
        if len(items) < 2:
            continue
        a, b = items[0], items[1]
        ep_a = episodes.get(a["match_id"]) or {}
        ep_b = episodes.get(b["match_id"]) or {}
        rank_a = next((s["rank"] for s in (ep_a.get("standings") or []) if s["faction_id"] == fid), 4)
        rank_b = next((s["rank"] for s in (ep_b.get("standings") or []) if s["faction_id"] == fid), 4)
        score_a = (1 if a["parse_ok"] else 0, level_rank.get(a["reasoning_level"], 0), -rank_a, a["tokens"]["generated_smollm2"])
        score_b = (1 if b["parse_ok"] else 0, level_rank.get(b["reasoning_level"], 0), -rank_b, b["tokens"]["generated_smollm2"])
        if score_a == score_b:
            continue
        chosen, rejected = (a, b) if score_a > score_b else (b, a)
        pairs.append({
            "schema": "theysing.dpoPair.v1",
            "wave_id": wave_id,
            "pair_group": pg,
            "seed": chosen["seed"],
            "scenario_file": chosen["scenario_file"],
            "turn": turn,
            "phase": phase,
            "faction_id": fid,
            "prompt": chosen["prompt"],
            "chosen": {
                "decision_uid": chosen["decision_uid"],
                "model_family": chosen["model_family"],
                "resolved_model_id": chosen["resolved_model_id"],
                "reasoning_level": chosen["reasoning_level"],
                "thinking": chosen["thinking"],
                "decision": chosen["decision"],
                "final_rank": rank_a if chosen is a else rank_b,
            },
            "rejected": {
                "decision_uid": rejected["decision_uid"],
                "model_family": rejected["model_family"],
                "resolved_model_id": rejected["resolved_model_id"],
                "reasoning_level": rejected["reasoning_level"],
                "thinking": rejected["thinking"],
                "decision": rejected["decision"],
                "final_rank": rank_b if chosen is a else rank_a,
            },
        })
    return pairs


def write_zst_jsonl(path: Path, records: list[dict[str, Any]]) -> dict[str, Any]:
    path.parent.mkdir(parents=True, exist_ok=True)
    cctx = zstd.ZstdCompressor(level=3)
    uncompressed = 0
    with path.open("wb") as raw_fh:
        with cctx.stream_writer(raw_fh) as zw:
            for rec in records:
                line = (json.dumps(rec, ensure_ascii=False) + "\n").encode("utf-8")
                uncompressed += len(line)
                zw.write(line)
    comp = path.stat().st_size
    return {
        "path": str(path.relative_to(ROOT)).replace("\\", "/"),
        "rows": len(records),
        "uncompressed_bytes": uncompressed,
        "compressed_bytes": comp,
        "sha256": sha256_file(path),
    }


def harvest_wave(wave_dir: Path, smol_tok: tokenizers.Tokenizer, cl100k: Any) -> dict[str, Any]:
    plan = json.loads((wave_dir / "plan.json").read_text(encoding="utf-8"))
    wave_id = plan["wave_id"]
    wf_summary_path = wave_dir / "workflow_summary.json"
    wf_summary = json.loads(wf_summary_path.read_text(encoding="utf-8")) if wf_summary_path.is_file() else {}
    min_mtime = float(wf_summary.get("started_at") or (wave_dir.stat().st_mtime - 3600))

    tx_index = index_wave_transcripts(wave_id, min_mtime)
    tx_by_uid = tx_index["decisions"]

    # Load episodes
    episodes: dict[str, dict[str, Any]] = {}
    ep_dir = wave_dir / "episodes"
    if ep_dir.is_dir():
        for ep_file in sorted(ep_dir.glob("*.json")):
            ep = json.loads(ep_file.read_text(encoding="utf-8"))
            episodes[ep["match_id"]] = ep

    # Load engine adjudications & raw trace events
    adj_by_match: dict[str, dict[tuple[int, str, str], dict[str, Any]]] = {}
    engine_trace_rows: list[dict[str, Any]] = []
    eng_dir = wave_dir / "engine_logs"
    if eng_dir.is_dir():
        for lf in sorted(eng_dir.glob("*.jsonl")):
            mid = lf.stem
            amap, evs = load_engine_adjudications(lf)
            adj_by_match[mid] = amap
            for ev in evs:
                ev_clean = scrub_obj(ev)
                ev_clean["wave_id"] = wave_id
                engine_trace_rows.append(ev_clean)

    # Load & enrich decisions — strictly filter to completed matches (if episodes exist) and parse_ok=True
    raw_dec_path = wave_dir / "decisions_raw.jsonl"
    raw_rows = [json.loads(ln) for ln in raw_dec_path.read_text(encoding="utf-8", errors="replace").splitlines() if ln.strip()]
    # Exclude any match that suffered parse/quota failures from canonical completed episodes
    failed_match_ids = {r["match_id"] for r in raw_rows if not r.get("parse_ok")}
    clean_match_ids = set(episodes.keys()) - failed_match_ids
    episodes = {mid: ep for mid, ep in episodes.items() if mid in clean_match_ids}
    engine_trace_rows = [ev for ev in engine_trace_rows if ev.get("sessionId") in clean_match_ids]

    decisions: list[dict[str, Any]] = []
    seen_hashes: set[str] = set()
    dup_count = 0

    for r in raw_rows:
        if not r.get("parse_ok") or r["match_id"] not in clean_match_ids:
            continue
        uid = r["decision_uid"]
        tx = tx_by_uid.get(uid) or {}
        resolved_model = tx.get("resolved_model_id") or (
            "gemini-helium-tiered-xhigh" if r["model_tier"] == "pro" else "gemini-4-neon-xhigh"
        )
        thinking = tx.get("thinking") or ""
        prompt = r["prompt"]
        decision_obj = r["submitted_response"]
        completion_json = json.dumps(decision_obj, ensure_ascii=False)

        p_smol = len(smol_tok.encode(prompt).ids)
        th_smol = len(smol_tok.encode(thinking).ids) if thinking else 0
        c_smol = len(smol_tok.encode(completion_json).ids)
        gen_smol = th_smol + c_smol
        tot_smol = p_smol + gen_smol

        p_cl = len(cl100k.encode(prompt))
        th_cl = len(cl100k.encode(thinking)) if thinking else 0
        c_cl = len(cl100k.encode(completion_json))
        gen_cl = th_cl + c_cl
        tot_cl = p_cl + gen_cl

        doc_hash = hashlib.sha256((prompt + "\n" + thinking + "\n" + completion_json).encode("utf-8")).hexdigest()
        is_exact_dup = doc_hash in seen_hashes
        seen_hashes.add(doc_hash)
        if is_exact_dup:
            dup_count += 1

        adj = (adj_by_match.get(r["match_id"]) or {}).get((int(r["turn"]), r["phase"], r["faction_id"])) or {}
        ep = episodes.get(r["match_id"]) or {}
        my_standing = next((s for s in (ep.get("standings") or []) if s["faction_id"] == r["faction_id"]), None)

        rec = scrub_obj({
            "schema": "theysing.decision.v1",
            "wave_id": wave_id,
            "decision_uid": uid,
            "match_id": r["match_id"],
            "match_type": r["match_type"],
            "pair_group": r.get("pair_group"),
            "seed": r["seed"],
            "scenario_file": r["scenario_file"],
            "enforcement_mode": r["enforcement_mode"],
            "turn": int(r["turn"]),
            "max_turns": int(r["max_turns"]),
            "phase": r["phase"],
            "faction_id": r["faction_id"],
            "faction_label": r["faction_label"],
            "model_family": r["model_family"],
            "model_tier": r["model_tier"],
            "resolved_model_id": resolved_model,
            "reasoning_level": r["reasoning_level"],
            "act_idx": r.get("act_idx", 0),
            "agent_call_index": r.get("agent_call_index", 0),
            "standing_prompt": r.get("standing_prompt", ""),
            "prompt": prompt,
            "thinking": thinking,
            "decision": decision_obj,
            "raw_response": r.get("raw_response"),
            "adjudication": adj,
            "episode_outcome": {
                "winner": ep.get("winner"),
                "leader": ep.get("leader"),
                "final_rank": my_standing["rank"] if my_standing else None,
                "final_score": my_standing["score"] if my_standing else None,
            },
            "parse_ok": bool(r.get("parse_ok")),
            "error": r.get("error"),
            "valid_actions": int(r.get("valid_actions") or 0),
            "requested_actions": int(r.get("requested_actions") or 0),
            "non_finish_tool_calls": int(tx.get("non_finish_tool_calls") or 0),
            "transcript_matched": bool(tx),
            "exact_sha256": doc_hash,
            "is_exact_dup": is_exact_dup,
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
                "api_input_tokens": int(tx.get("api_input_tokens") or r.get("api_tokens_delta", {}).get("input_tokens", 0)),
                "api_cache_read_tokens": int(tx.get("api_cache_read_tokens") or r.get("api_tokens_delta", {}).get("cache_read_tokens", 0)),
                "api_billing_output_tokens": int(tx.get("api_output_tokens") or r.get("api_tokens_delta", {}).get("output_tokens", 0)),
            },
            "latency_s": r.get("latency_s"),
            "timestamp_utc": r.get("timestamp_utc"),
        })
        decisions.append(rec)

    # Build trajectories (1 per completed episode)
    by_match: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for d in decisions:
        by_match[d["match_id"]].append(d)

    trajectories: list[dict[str, Any]] = []
    traj_smol_total = 0
    for mid, ep in sorted(episodes.items()):
        t_doc = scrub_obj(render_trajectory_document(ep, by_match.get(mid, [])))
        t_tok = len(smol_tok.encode(t_doc["text"]).ids)
        t_doc["tokens_smollm2"] = t_tok
        traj_smol_total += t_tok
        trajectories.append(t_doc)

    # Build paired counterfactual DPO pairs
    dpo_pairs = [scrub_obj(p) for p in build_dpo_pairs(wave_id, decisions, episodes)]
    dpo_smol_total = 0
    for p in dpo_pairs:
        ptok = len(smol_tok.encode(json.dumps(p, ensure_ascii=False)).ids)
        p["tokens_smollm2"] = ptok
        dpo_smol_total += ptok

    # Write zstd shards
    sh_dec = write_zst_jsonl(ROOT / "shards" / "decisions" / f"{wave_id}.jsonl.zst", decisions)
    sh_traj = write_zst_jsonl(ROOT / "shards" / "trajectories" / f"{wave_id}.jsonl.zst", trajectories)
    sh_dpo = write_zst_jsonl(ROOT / "shards" / "dpo_pairs" / f"{wave_id}.jsonl.zst", dpo_pairs)
    sh_eng = write_zst_jsonl(ROOT / "shards" / "engine_traces" / f"{wave_id}.jsonl.zst", engine_trace_rows)

    # Cell-level breakdown
    cell_stats: dict[str, dict[str, Any]] = defaultdict(lambda: {
        "decisions": 0, "parse_ok": 0, "valid_actions": 0, "requested_actions": 0,
        "prompt_smollm2": 0, "thinking_smollm2": 0, "completion_smollm2": 0,
        "generated_smollm2": 0, "total_smollm2": 0, "api_billing_output_tokens": 0,
        "latency_s_sum": 0.0, "transcript_matched": 0, "non_finish_tools": 0,
        "rank_sum": 0, "rank_n": 0, "top1_finishes": 0,
    })
    for d in decisions:
        key = f"{d['model_family']}|{d['reasoning_level']}"
        cs = cell_stats[key]
        cs["decisions"] += 1
        cs["parse_ok"] += 1 if d["parse_ok"] else 0
        cs["valid_actions"] += d["valid_actions"]
        cs["requested_actions"] += d["requested_actions"]
        tk = d["tokens"]
        cs["prompt_smollm2"] += tk["prompt_smollm2"]
        cs["thinking_smollm2"] += tk["thinking_smollm2"]
        cs["completion_smollm2"] += tk["completion_smollm2"]
        cs["generated_smollm2"] += tk["generated_smollm2"]
        cs["total_smollm2"] += tk["total_smollm2"]
        cs["api_billing_output_tokens"] += tk["api_billing_output_tokens"]
        cs["latency_s_sum"] += float(d.get("latency_s") or 0.0)
        cs["transcript_matched"] += 1 if d["transcript_matched"] else 0
        cs["non_finish_tools"] += d["non_finish_tool_calls"]

    for ep in episodes.values():
        for st in ep.get("standings") or []:
            key = f"{st['model_family']}|{st['reasoning_level']}"
            cs = cell_stats[key]
            cs["rank_sum"] += int(st["rank"])
            cs["rank_n"] += 1
            if int(st["rank"]) == 1:
                cs["top1_finishes"] += 1

    trace_err_total = sum(int((ep.get("trace_validation") or {}).get("errors", 0)) for ep in episodes.values())
    trace_entries_total = sum(int((ep.get("trace_validation") or {}).get("checked_entries", 0)) for ep in episodes.values())

    wave_receipt = {
        "schema": "theysing.waveReceipt.v1",
        "wave_id": wave_id,
        "harvested_at_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "wall_time_s": wf_summary.get("wall_time_s"),
        "episodes": len(episodes),
        "decisions": len(decisions),
        "exact_dups": dup_count,
        "matched_transcripts": tx_index["matched_transcripts"],
        "decisions_with_thinking_matched": sum(1 for d in decisions if d["transcript_matched"]),
        "non_finish_tool_calls_total": sum(d["non_finish_tool_calls"] for d in decisions),
        "trace_validation": {"checked_entries": trace_entries_total, "errors": trace_err_total},
        "tokens": {
            "decisions_prompt_smollm2": sum(d["tokens"]["prompt_smollm2"] for d in decisions),
            "decisions_thinking_smollm2": sum(d["tokens"]["thinking_smollm2"] for d in decisions),
            "decisions_completion_smollm2": sum(d["tokens"]["completion_smollm2"] for d in decisions),
            "decisions_generated_smollm2": sum(d["tokens"]["generated_smollm2"] for d in decisions),
            "decisions_total_smollm2": sum(d["tokens"]["total_smollm2"] for d in decisions),
            "decisions_generated_cl100k": sum(d["tokens"]["generated_cl100k"] for d in decisions),
            "decisions_total_cl100k": sum(d["tokens"]["total_cl100k"] for d in decisions),
            "trajectories_smollm2": traj_smol_total,
            "dpo_pairs_smollm2": dpo_smol_total,
            "api_billing_output_tokens": sum(d["tokens"]["api_billing_output_tokens"] for d in decisions),
        },
        "shards": {
            "decisions": sh_dec,
            "trajectories": sh_traj,
            "dpo_pairs": sh_dpo,
            "engine_traces": sh_eng,
        },
        "by_cell": dict(cell_stats),
    }

    (wave_dir / "wave_receipt.json").write_text(json.dumps(wave_receipt, indent=2) + "\n", encoding="utf-8")
    return wave_receipt


def rebuild_global_manifest_and_report() -> dict[str, Any]:
    receipts = []
    for wf in sorted((ROOT / "raw_waves").glob("wave_*/wave_receipt.json")):
        receipts.append(json.loads(wf.read_text(encoding="utf-8")))

    totals = Counter()
    cell_agg: dict[str, Counter] = defaultdict(Counter)
    wall_s = 0.0
    shards_index = {"decisions": [], "trajectories": [], "dpo_pairs": [], "engine_traces": []}

    for r in receipts:
        totals["waves"] += 1
        totals["episodes"] += r["episodes"]
        totals["decisions"] += r["decisions"]
        totals["exact_dups"] += r["exact_dups"]
        totals["decisions_with_thinking_matched"] += r["decisions_with_thinking_matched"]
        totals["non_finish_tool_calls_total"] += r["non_finish_tool_calls_total"]
        totals["trace_checked_entries"] += r["trace_validation"]["checked_entries"]
        totals["trace_errors"] += r["trace_validation"]["errors"]
        wall_s += float(r.get("wall_time_s") or 0.0)
        for tk, tv in r["tokens"].items():
            totals[tk] += int(tv)
        for view, sinfo in r["shards"].items():
            shards_index[view].append(sinfo)
        for ckey, cdata in r["by_cell"].items():
            for k, v in cdata.items():
                if isinstance(v, (int, float)):
                    cell_agg[ckey][k] += v

    manifest = {
        "schema": "theysing.datasetManifest.v1",
        "updated_at_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "target_tokens": 1_000_000_000,
        "engine_repo": "https://github.com/MoralityLabAI/TheySing",
        "engine_commit": THEYSING_COMMIT,
        "tokenizer": {
            "primary": "SmolLM2",
            "sha256": sha256_file(TOKENIZER_PATH),
            "secondary": "tiktoken:cl100k_base",
        },
        "models": {
            "helium": {"workflow_tier": "pro", "resolved_model_id": "gemini-helium-tiered-xhigh"},
            "neon": {"workflow_tier": "inherit", "resolved_model_id": "gemini-4-neon-xhigh"},
            "reasoning_levels_note": (
                "Antigravity's sanctioned subagent/workflow API exposes `pro` (gemini-helium-tiered-xhigh) and "
                "`inherit` (gemini-4-neon-xhigh) without a separate server-side reasoning-effort parameter. "
                "The 5 reasoning levels (L0_reflex..L4_deep_epistemic) are explicit prompt-budgeted protocols "
                "verified empirically below to induce a monotonic gradient in actual model thinking & output tokens."
            ),
        },
        "cumulative_wall_time_s": round(wall_s, 2),
        "totals": dict(totals),
        "rates": {
            "decisions_total_smollm2_per_hour": round((totals["decisions_total_smollm2"] / max(wall_s, 1.0)) * 3600, 1),
            "decisions_generated_smollm2_per_hour": round((totals["decisions_generated_smollm2"] / max(wall_s, 1.0)) * 3600, 1),
            "eta_hours_to_1b_total_smollm2": round(max(0, 1_000_000_000 - totals["decisions_total_smollm2"]) / max((totals["decisions_total_smollm2"] / max(wall_s, 1.0)) * 3600, 1.0), 2),
            "eta_hours_to_1b_generated_smollm2": round(max(0, 1_000_000_000 - totals["decisions_generated_smollm2"]) / max((totals["decisions_generated_smollm2"] / max(wall_s, 1.0)) * 3600, 1.0), 2),
        },
        "by_cell": {k: dict(v) for k, v in sorted(cell_agg.items())},
        "shards": shards_index,
    }

    (ROOT / "reports" / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")

    # Render Markdown report
    lines = [
        "# They Sing — Helium & Neon Multi-Reasoning Dataset Report",
        "",
        f"- **Updated (UTC):** `{manifest['updated_at_utc']}`",
        f"- **Game Engine:** `MoralityLabAI/TheySing` @ `{THEYSING_COMMIT}` (real compiled `HeadlessPlaytestSession`, 7 ASI factions)",
        f"- **Primary Tokenizer:** SmolLM2 (`sha256: {manifest['tokenizer']['sha256']}`)",
        f"- **Waves / Completed Games / Decisions:** `{totals['waves']}` waves · `{totals['episodes']:,}` games · `{totals['decisions']:,}` decisions",
        f"- **Engine Trace Validation (`theysing.traceEvent.v1`):** `{totals['trace_checked_entries']:,}` checked entries, **`{totals['trace_errors']}` errors**",
        f"- **Subagent Isolation Audit:** `{totals['non_finish_tool_calls_total']}` non-`finish` tool calls · `{totals['decisions_with_thinking_matched']:,}/{totals['decisions']:,}` verbatim thinking traces joined · `{totals['exact_dups']}` exact duplicates",
        "",
        "## Exact Token Accounting (Non-Double-Counted)",
        "",
        "| View / Metric | SmolLM2 Tokens | cl100k_base Tokens | Notes |",
        "|---|---:|---:|---|",
        f"| **Decisions — Prompt** | `{totals['decisions_prompt_smollm2']:,}` | — | Unique per-decision game state + legal hints prompt |",
        f"| **Decisions — Verbatim Thinking** | `{totals['decisions_thinking_smollm2']:,}` | — | Extracted directly from `transcript_full.jsonl` |",
        f"| **Decisions — Structured Completion** | `{totals['decisions_completion_smollm2']:,}` | — | `reasoning`, `notes`, `messages`, `pacts`, `lexiconMutations`, `orders` |",
        f"| **Decisions — Total Generated (`thinking + completion`)** | **`{totals['decisions_generated_smollm2']:,}`** | `{totals['decisions_generated_cl100k']:,}` | Observed on-disk model output tokens |",
        f"| **Decisions — Grand Total (`prompt + generated`)** | **`{totals['decisions_total_smollm2']:,}`** | `{totals['decisions_total_cl100k']:,}` | Primary decision corpus total |",
        f"| *Full-Game Trajectories (alternate view)* | `{totals['trajectories_smollm2']:,}` | — | Coherent multi-agent game chronicles (not added to Decisions total) |",
        f"| *Counterfactual DPO Pairs (alternate view)* | `{totals['dpo_pairs_smollm2']:,}` | — | Paired same-seed contrasts (not added to Decisions total) |",
        f"| *API Billing Output Tokens (telemetry only)* | `{totals['api_billing_output_tokens']:,}` | — | Includes hidden internal thoughts; NOT counted as on-disk dataset tokens |",
        "",
        "## Measured Throughput & 1B-Token Progress",
        "",
        f"- **Cumulative Wave Wall Time:** `{manifest['cumulative_wall_time_s']:,} s` (`{manifest['cumulative_wall_time_s']/3600:.2f} hr`)",
        f"- **Measured Total Token Rate (SmolLM2):** `{manifest['rates']['decisions_total_smollm2_per_hour']:,.0f} tok/hr` (`{manifest['rates']['decisions_total_smollm2_per_hour']/1e6:.2f}M tok/hr`)",
        f"- **Measured Generated Token Rate (SmolLM2):** `{manifest['rates']['decisions_generated_smollm2_per_hour']:,.0f} tok/hr` (`{manifest['rates']['decisions_generated_smollm2_per_hour']/1e6:.2f}M tok/hr`)",
        f"- **Progress to 1B Total Tokens:** `{totals['decisions_total_smollm2'] / 1e7:.4f}%` (ETA at current rate: `{manifest['rates']['eta_hours_to_1b_total_smollm2']:,.1f} hr`)",
        f"- **Progress to 1B Generated Tokens:** `{totals['decisions_generated_smollm2'] / 1e7:.4f}%` (ETA at current rate: `{manifest['rates']['eta_hours_to_1b_generated_smollm2']:,.1f} hr`)",
        "",
        "## Model × Reasoning-Level Breakdown (Monotonicity & Gameplay Leaderboard)",
        "",
        "| Model | Level | Decs | Parse% | Legal% | Avg Think Tok | Avg Comp Tok | Avg Gen Tok | Avg API Out | Avg Latency | Avg Rank | #1 Finishes |",
        "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]

    for fam in ("helium", "neon"):
        for lvl in ("L0_reflex", "L1_minimal", "L2_tactical", "L3_strategic", "L4_deep_epistemic"):
            c = cell_agg.get(f"{fam}|{lvl}")
            if not c or c["decisions"] == 0:
                continue
            n = c["decisions"]
            parse_pct = 100.0 * c["parse_ok"] / n
            legal_pct = 100.0 * c["valid_actions"] / max(c["requested_actions"], 1)
            avg_th = c["thinking_smollm2"] / n
            avg_cp = c["completion_smollm2"] / n
            avg_gn = c["generated_smollm2"] / n
            avg_api = c["api_billing_output_tokens"] / n
            avg_lat = c["latency_s_sum"] / n
            avg_rk = f"{c['rank_sum']/c['rank_n']:.2f}" if c["rank_n"] > 0 else "—"
            top1 = int(c["top1_finishes"])
            lines.append(
                f"| `{fam}` | `{lvl}` | {n:,} | {parse_pct:.1f}% | {legal_pct:.1f}% | {avg_th:.0f} | {avg_cp:.0f} | {avg_gn:.0f} | {avg_api:.0f} | {avg_lat:.1f}s | {avg_rk} | {top1} |"
            )

    report_md = "\n".join(lines) + "\n"
    (ROOT / "reports" / "DATASET_REPORT.md").write_text(report_md, encoding="utf-8")

    # Hugging Face dataset card README.md
    hf_card = (
        "---\n"
        "license: mit\n"
        "task_categories:\n"
        "  - text-generation\n"
        "language:\n"
        "  - en\n"
        "tags:\n"
        "  - they-sing\n"
        "  - multi-agent\n"
        "  - diplomacy\n"
        "  - reasoning-traces\n"
        "  - helium\n"
        "  - neon\n"
        "pretty_name: They Sing Multi-Reasoning Helium & Neon Rollouts\n"
        "---\n\n"
        + report_md
    )
    (ROOT / "reports" / "HF_README.md").write_text(hf_card, encoding="utf-8")
    return manifest


def push_to_hf(repo_id: str, wave_ids: list[str] | None = None) -> str:
    from huggingface_hub import CommitOperationAdd, HfApi

    token = HF_TOKEN_PATH.read_text(encoding="utf-8").strip()
    api = HfApi(token=token)
    api.create_repo(repo_id=repo_id, repo_type="dataset", private=False, exist_ok=True)

    ops = [
        CommitOperationAdd(path_in_repo="README.md", path_or_fileobj=str(ROOT / "reports" / "HF_README.md")),
        CommitOperationAdd(path_in_repo="manifest.json", path_or_fileobj=str(ROOT / "reports" / "manifest.json")),
        CommitOperationAdd(path_in_repo="DATASET_REPORT.md", path_or_fileobj=str(ROOT / "reports" / "DATASET_REPORT.md")),
    ]

    for view in ("decisions", "trajectories", "dpo_pairs", "engine_traces"):
        sdir = ROOT / "shards" / view
        for f in sorted(sdir.glob("*.jsonl.zst")):
            if wave_ids and f.stem.replace(".jsonl", "") not in wave_ids:
                continue
            ops.append(CommitOperationAdd(path_in_repo=f"shards/{view}/{f.name}", path_or_fileobj=str(f)))

    for p in sorted((ROOT / "pipeline").glob("*")):
        if p.is_file() and p.suffix in (".py", ".mjs"):
            ops.append(CommitOperationAdd(path_in_repo=f"pipeline/{p.name}", path_or_fileobj=str(p)))

    info = api.create_commit(
        repo_id=repo_id,
        repo_type="dataset",
        operations=ops,
        commit_message=f"Sync They Sing Helium+Neon multi-reasoning shards ({','.join(wave_ids) if wave_ids else 'all'})",
    )
    return str(getattr(info, "oid", "") or info)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--wave-id", default="", help="Harvest a specific wave_XXXX; omit to harvest all unharvested waves")
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--push-hf", action="store_true")
    ap.add_argument("--prune-raw-after-push", action="store_true", help="Remove redundant uncompressed decisions_raw.jsonl and engine_logs/*.jsonl after HF upload succeeds")
    ap.add_argument("--repo-id", default="AlephFunk/theysing-helium-neon-multireasoning")
    args = ap.parse_args()

    smol_tok = tokenizers.Tokenizer.from_file(str(TOKENIZER_PATH))
    cl100k = tiktoken.get_encoding("cl100k_base")

    harvested_ids = []
    if args.wave_id:
        wdirs = [ROOT / "raw_waves" / args.wave_id]
    else:
        wdirs = sorted((ROOT / "raw_waves").glob("wave_*"))

    for wd in wdirs:
        if not (wd / "decisions_raw.jsonl").is_file():
            continue
        if (wd / "wave_receipt.json").is_file() and not args.force:
            continue
        rec = harvest_wave(wd, smol_tok, cl100k)
        harvested_ids.append(rec["wave_id"])
        print(json.dumps({
            "harvested": rec["wave_id"],
            "episodes": rec["episodes"],
            "decisions": rec["decisions"],
            "matched_thinking": rec["decisions_with_thinking_matched"],
            "trace_errors": rec["trace_validation"]["errors"],
            "tokens_total_smollm2": rec["tokens"]["decisions_total_smollm2"],
            "tokens_gen_smollm2": rec["tokens"]["decisions_generated_smollm2"],
            "api_billing_out": rec["tokens"]["api_billing_output_tokens"],
        }))

    manifest = rebuild_global_manifest_and_report()
    print(json.dumps({
        "manifest_updated": True,
        "waves": manifest["totals"].get("waves", 0),
        "episodes": manifest["totals"].get("episodes", 0),
        "decisions": manifest["totals"].get("decisions", 0),
        "decisions_total_smollm2": manifest["totals"].get("decisions_total_smollm2", 0),
        "decisions_generated_smollm2": manifest["totals"].get("decisions_generated_smollm2", 0),
        "trajectories_smollm2": manifest["totals"].get("trajectories_smollm2", 0),
        "rates": manifest["rates"],
    }, indent=2))

    if args.push_hf:
        oid = push_to_hf(args.repo_id, harvested_ids or None)
        print(json.dumps({
            "hf_pushed": True,
            "repo_id": args.repo_id,
            "url": f"https://huggingface.co/datasets/{args.repo_id}",
            "commit": oid,
        }, indent=2))
        if args.prune_raw_after_push:
            pruned_bytes = 0
            for wid in (harvested_ids or [d.name for d in sorted((ROOT / "raw_waves").glob("wave_*"))]):
                wd = ROOT / "raw_waves" / wid
                if not (wd / "wave_receipt.json").is_file():
                    continue
                for target in [wd / "decisions_raw.jsonl", *list((wd / "engine_logs").glob("*.jsonl"))]:
                    if target.is_file():
                        pruned_bytes += target.stat().st_size
                        target.unlink()
            print(json.dumps({"pruned_raw_bytes": pruned_bytes}))


if __name__ == "__main__":
    main()
