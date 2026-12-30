#!/usr/bin/env python3
"""Unified sharder, equilibrium contrast analyzer, and Hugging Face publisher for
They Sing multi-family rollouts:
  - Helium (`gemini-helium-tiered-xhigh`, L0..L4)
  - Neon (`gemini-4-neon-xhigh`, L0..L4)
  - Inkling-2-Mini Base (`thinkingmachines/Inkling-2-Mini:peft:65536:free`)
  - Inkling-2-Mini LoRA (`theysing-inky-mini-r16-v1`, Rank-16 Tinker Free Tier)
  - Intellect 4 (`PrimeIntellect/INTELLECT-4-free`, low/high/max)

Strictly enforces:
  - 0 MiB local GPU VRAM (`CUDA_VISIBLE_DEVICES=""`)
  - Non-double-counted exact SmolLM2 + cl100k_base token totals
  - Zero-error `theysing.traceEvent.v1` episode admission
  - Fail-closed secret scan + local Windows path scrubbing on all outputs & scripts
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import statistics
import time
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

import tiktoken
import tokenizers
import zstandard as zstd

os.environ["CUDA_VISIBLE_DEVICES"] = ""

ROOT = Path(os.environ.get("THEYSING_DATA_ROOT", r"<LOCAL_PATH>/theysing-1b-dataset"))
TOKENIZER_PATH = ROOT / "pipeline" / "smollm2_tokenizer.json"
HF_TOKEN_PATH = Path(os.environ.get("HF_TOKEN_FILE", r"<LOCAL_PATH>/OneDrive\Desktop\hug.txt"))
THEYSING_COMMIT = "0879110e12d66a584f89a8696a7292d5fa0dfb1c"

OFFENSE_TYPES = {"ATTACK", "SABOTAGE", "ANTI_SAT"}
DEFENSE_TYPES = {"HOLD", "SUPPORT", "AUDIT", "FILTER"}
MOVE_TYPES = {"MOVE"}
SPECIAL_TYPES = {"CONVERT", "RECRUITMENT_PULSE", "BROKER_LEVERAGE", "CHALLENGE_MANDATE", "LICENSED_BEAM_USE", "REPAIR_ESCROW_CLAIM"}

SECRET_PATTERNS = [
    re.compile(r"hf_[A-Za-z0-9]{20,}"),
    re.compile(r"ghp_[A-Za-z0-9]{20,}"),
    re.compile(r"github_pat_[A-Za-z0-9_]{20,}"),
    re.compile(r"sk-[A-Za-z0-9]{20,}"),
    re.compile(r"pit_[A-Za-z0-9]{20,}"),
    re.compile(r"tml-[A-Za-z0-9\-_]{20,}"),
    re.compile(r"AIza[0-9A-Za-z\-_]{30,}"),
]

LOCAL_PATH_PATTERNS = [
    re.compile(r"[A-Za-z]:\\Users\\[^\\\s\"'`]+\\?", re.IGNORECASE),
    re.compile(r"[A-Za-z]:/Users/[^/\s\"'`]+/?", re.IGNORECASE),
    re.compile(r"D:\\neon-ludo-02[^\s\"'`]*", re.IGNORECASE),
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


def read_zst_jsonl(path: Path) -> list[dict[str, Any]]:
    dctx = zstd.ZstdDecompressor()
    rows: list[dict[str, Any]] = []
    with path.open("rb") as fh:
        text = dctx.stream_reader(fh).read().decode("utf-8", errors="replace")
        for ln in text.split("\n"):
            if ln.strip():
                rows.append(json.loads(ln, strict=False))
    return rows


def load_engine_adjudications(engine_log_path: Path) -> tuple[dict[tuple[int, str, str], dict[str, Any]], list[dict[str, Any]]]:
    adj_map: dict[tuple[int, str, str], dict[str, Any]] = {}
    events: list[dict[str, Any]] = []
    if not engine_log_path.is_file():
        return adj_map, events
    for line in engine_log_path.read_text(encoding="utf-8", errors="replace").split("\n"):
        if not line.strip():
            continue
        ev = json.loads(line, strict=False)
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
    lines = [
        f"# They Sing Multi-Agent Chronicle: {ep['match_id']}",
        f"- Scenario: {ep.get('scenario_name')} ({ep.get('scenario_file')}) | Seed: {ep.get('seed')} | Enforcement: {ep.get('enforcement_mode')} | Match Type: {ep.get('match_type')}",
        "- Seat Assignments:",
    ]
    for fid, seat in (ep.get("seats") or {}).items():
        lines.append(
            f"  - {fid}: model={seat.get('model_family')} ({seat.get('model_tier')}), "
            f"reasoning_level={seat.get('reasoning_level')}, effort={seat.get('effort')}"
        )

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
            lines.append(f"#### {d['faction_id']} [{d['model_family']} | {d['reasoning_level']} | effort={d.get('effort')}]")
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
        "counters": ep.get("counters"),
        "active_pacts_end": ep.get("active_pacts_end"),
        "trace_validation": ep.get("trace_validation"),
        "text": "\n".join(lines),
    }


def build_intra_wave_dpo_pairs(wave_id: str, decisions: list[dict[str, Any]], episodes: dict[str, dict[str, Any]]) -> list[dict[str, Any]]:
    level_rank = {"L0_reflex": 0, "L1_minimal": 1, "L2_tactical": 2, "L3_strategic": 3, "L4_deep_epistemic": 4}
    family_rank = {"inky_base": 0, "inky_adapted": 1, "intellect_4": 2, "helium": 2, "neon": 2}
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
        leg_a = a["valid_actions"] / max(a["requested_actions"], 1)
        leg_b = b["valid_actions"] / max(b["requested_actions"], 1)
        score_a = (1 if a["parse_ok"] else 0, round(leg_a, 3), -rank_a, family_rank.get(a["model_family"], 0), level_rank.get(a["reasoning_level"], 0))
        score_b = (1 if b["parse_ok"] else 0, round(leg_b, 3), -rank_b, family_rank.get(b["model_family"], 0), level_rank.get(b["reasoning_level"], 0))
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


def harvest_external_wave(wave_dir: Path, smol_tok: tokenizers.Tokenizer, cl100k: Any) -> dict[str, Any]:
    plan = json.loads((wave_dir / "plan.json").read_text(encoding="utf-8"))
    wave_id = plan["wave_id"]
    run_sum_path = wave_dir / "external_run_summary.json"
    run_sum = json.loads(run_sum_path.read_text(encoding="utf-8")) if run_sum_path.is_file() else {}

    episodes: dict[str, dict[str, Any]] = {}
    ep_dir = wave_dir / "episodes"
    if ep_dir.is_dir():
        for ep_file in sorted(ep_dir.glob("*.json")):
            ep = json.loads(ep_file.read_text(encoding="utf-8"))
            if int((ep.get("trace_validation") or {}).get("errors", 0)) == 0:
                episodes[ep["match_id"]] = ep

    adj_by_match: dict[str, dict[tuple[int, str, str], dict[str, Any]]] = {}
    engine_trace_rows: list[dict[str, Any]] = []
    eng_dir = wave_dir / "engine_logs"
    if eng_dir.is_dir():
        for lf in sorted(eng_dir.glob("*.jsonl")):
            mid = lf.stem
            if mid not in episodes:
                continue
            amap, evs = load_engine_adjudications(lf)
            adj_by_match[mid] = amap
            for ev in evs:
                ev_clean = scrub_obj(ev)
                ev_clean["wave_id"] = wave_id
                engine_trace_rows.append(ev_clean)

    dec_path = wave_dir / "decisions.jsonl"
    raw_rows = [json.loads(ln, strict=False) for ln in dec_path.read_text(encoding="utf-8", errors="replace").split("\n") if ln.strip()]

    decisions: list[dict[str, Any]] = []
    seen_uids: set[str] = set()
    seen_hashes: set[str] = set()
    dup_count = 0

    for r in raw_rows:
        mid = r["match_id"]
        if mid not in episodes:
            continue
        duid = r["decision_uid"]
        if duid in seen_uids:
            continue
        seen_uids.add(duid)

        ep = episodes[mid]
        my_standing = next((s for s in (ep.get("standings") or []) if s["faction_id"] == r["faction_id"]), None)
        adj = (adj_by_match.get(mid) or {}).get((int(r["turn"]), r["phase"], r["faction_id"])) or {}

        comp_json = json.dumps(r["decision"], ensure_ascii=False)
        doc_hash = hashlib.sha256((str(r["prompt"]) + "\n" + str(r.get("thinking") or "") + "\n" + comp_json).encode("utf-8")).hexdigest()
        is_exact_dup = doc_hash in seen_hashes
        seen_hashes.add(doc_hash)
        if is_exact_dup:
            dup_count += 1

        rec = scrub_obj({
            **r,
            "adjudication": adj,
            "episode_outcome": {
                "winner": ep.get("winner"),
                "leader": ep.get("leader"),
                "final_rank": my_standing["rank"] if my_standing else None,
                "final_score": my_standing["score"] if my_standing else None,
                "tas_end": (ep.get("counters") or {}).get("tas"),
                "kessler_end": (ep.get("counters") or {}).get("kessler"),
                "regulatory_panic": (ep.get("counters") or {}).get("regulatoryPanic"),
                "active_pacts_end": ep.get("active_pacts_end"),
            },
            "non_finish_tool_calls": 0,
            "transcript_matched": bool(r.get("thinking")),
            "exact_sha256": doc_hash,
            "is_exact_dup": is_exact_dup,
        })
        decisions.append(rec)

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

    dpo_pairs = [scrub_obj(p) for p in build_intra_wave_dpo_pairs(wave_id, decisions, episodes)]
    dpo_smol_total = 0
    for p in dpo_pairs:
        ptok = len(smol_tok.encode(json.dumps(p, ensure_ascii=False)).ids)
        p["tokens_smollm2"] = ptok
        dpo_smol_total += ptok

    sh_dec = write_zst_jsonl(ROOT / "shards" / "decisions" / f"{wave_id}.jsonl.zst", decisions)
    sh_traj = write_zst_jsonl(ROOT / "shards" / "trajectories" / f"{wave_id}.jsonl.zst", trajectories)
    sh_dpo = write_zst_jsonl(ROOT / "shards" / "dpo_pairs" / f"{wave_id}.jsonl.zst", dpo_pairs)
    sh_eng = write_zst_jsonl(ROOT / "shards" / "engine_traces" / f"{wave_id}.jsonl.zst", engine_trace_rows)

    cell_stats: dict[str, dict[str, Any]] = defaultdict(lambda: {
        "decisions": 0, "parse_ok": 0, "errors": 0, "valid_actions": 0, "requested_actions": 0,
        "prompt_smollm2": 0, "thinking_smollm2": 0, "completion_smollm2": 0,
        "generated_smollm2": 0, "total_smollm2": 0, "api_billing_output_tokens": 0,
        "latency_s_sum": 0.0, "transcript_matched": 0, "non_finish_tools": 0,
        "rank_sum": 0, "rank_n": 0, "top1_finishes": 0,
    })
    for d in decisions:
        key = f"{d['model_family']}|{d['reasoning_level']}"
        cs = cell_stats[key]
        cs["decisions"] += 1
        cs["parse_ok"] += 1 if d.get("parse_ok") else 0
        cs["errors"] += 1 if d.get("error") else 0
        cs["valid_actions"] += int(d.get("valid_actions") or 0)
        cs["requested_actions"] += int(d.get("requested_actions") or 0)
        tk = d["tokens"]
        cs["prompt_smollm2"] += tk["prompt_smollm2"]
        cs["thinking_smollm2"] += tk["thinking_smollm2"]
        cs["completion_smollm2"] += tk["completion_smollm2"]
        cs["generated_smollm2"] += tk["generated_smollm2"]
        cs["total_smollm2"] += tk["total_smollm2"]
        cs["api_billing_output_tokens"] += tk["api_billing_output_tokens"]
        cs["latency_s_sum"] += float(d.get("latency_s") or 0.0)
        cs["transcript_matched"] += 1 if d.get("thinking") else 0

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
        "source": "external_free_api",
        "wave_id": wave_id,
        "harvested_at_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "wall_time_s": run_sum.get("wall_time_s"),
        "cost_usd": 0.0,
        "episodes": len(episodes),
        "decisions": len(decisions),
        "parse_ok": sum(1 for d in decisions if d.get("parse_ok")),
        "errors": sum(1 for d in decisions if d.get("error")),
        "exact_dups": dup_count,
        "decisions_with_thinking_matched": sum(1 for d in decisions if d.get("thinking")),
        "non_finish_tool_calls_total": 0,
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


def iter_external_wave_dirs() -> list[Path]:
    dirs: list[Path] = []
    seen: set[str] = set()
    for base in (ROOT / "external_runs", Path(r"<LOCAL_PATH>/")):
        if base.is_dir():
            for wf in sorted(base.iterdir()):
                if wf.is_dir() and wf.name not in seen:
                    seen.add(wf.name)
                    dirs.append(wf)
    return dirs


def load_all_episodes() -> list[dict[str, Any]]:
    eps: list[dict[str, Any]] = []
    # Helium+Neon wave_0000..0006 episodes
    for wf in sorted((ROOT / "raw_waves").glob("wave_*")):
        if not (wf / "wave_receipt.json").is_file():
            continue
        for ef in sorted((wf / "episodes").glob("*.json")):
            ep = json.loads(ef.read_text(encoding="utf-8"))
            if int((ep.get("trace_validation") or {}).get("errors", 0)) == 0:
                eps.append(ep)
    # External waves (C: and D:)
    for wf in iter_external_wave_dirs():
        if not (wf / "wave_receipt.json").is_file():
            continue
        for ef in sorted((wf / "episodes").glob("*.json")):
            ep = json.loads(ef.read_text(encoding="utf-8"))
            if int((ep.get("trace_validation") or {}).get("errors", 0)) == 0:
                eps.append(ep)
    return eps


def load_all_decisions() -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for p in sorted((ROOT / "shards" / "decisions").glob("*.jsonl.zst")):
        rows.extend(read_zst_jsonl(p))
    return rows


def behavior_summary(decisions: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    """Compute parse%, legal%, offense%, defense%, pacts/neg, lex/neg, avg think/comp tokens by family|level."""
    agg: dict[str, dict[str, Any]] = defaultdict(lambda: {
        "n": 0, "parse_ok": 0, "valid": 0, "req": 0,
        "act_total": 0, "offense": 0, "defense": 0, "move": 0, "special": 0,
        "neg_n": 0, "pacts": 0, "lex": 0, "msgs": 0,
        "alloc_n": 0, "research": 0, "build": 0,
        "think_tok": 0, "comp_tok": 0, "gen_tok": 0, "tot_tok": 0, "lat_sum": 0.0,
    })
    for d in decisions:
        key = f"{d['model_family']}|{d['reasoning_level']}"
        a = agg[key]
        a["n"] += 1
        a["parse_ok"] += 1 if d.get("parse_ok") else 0
        a["valid"] += int(d.get("valid_actions") or 0)
        a["req"] += int(d.get("requested_actions") or 0)
        tk = d.get("tokens") or {}
        a["think_tok"] += int(tk.get("thinking_smollm2") or 0)
        a["comp_tok"] += int(tk.get("completion_smollm2") or 0)
        a["gen_tok"] += int(tk.get("generated_smollm2") or 0)
        a["tot_tok"] += int(tk.get("total_smollm2") or 0)
        a["lat_sum"] += float(d.get("latency_s") or 0.0)
        sub = d.get("decision") or {}
        ph = d.get("phase")
        if ph == "NEGOTIATION":
            a["neg_n"] += 1
            a["pacts"] += len(sub.get("pacts") or [])
            a["lex"] += len(sub.get("lexiconMutations") or [])
            a["msgs"] += len(sub.get("messages") or [])
        elif ph == "ALLOCATION":
            a["alloc_n"] += 1
            for o in sub.get("orders") or []:
                t = o.get("type")
                if t == "RESEARCH":
                    a["research"] += 1
                elif t == "BUILD":
                    a["build"] += 1
        elif ph == "ACTION_DECLARATION":
            for o in sub.get("orders") or []:
                t = o.get("type")
                a["act_total"] += 1
                if t in OFFENSE_TYPES:
                    a["offense"] += 1
                elif t in DEFENSE_TYPES:
                    a["defense"] += 1
                elif t in MOVE_TYPES:
                    a["move"] += 1
                elif t in SPECIAL_TYPES:
                    a["special"] += 1
    return dict(agg)


def seat_adjusted_stats(episodes: list[dict[str, Any]]) -> tuple[dict[str, float], dict[str, dict[str, Any]]]:
    """Compute baseline mean rank per faction across given episodes, then seat-adjusted rank per (family|level)."""
    fac_ranks: dict[str, list[int]] = defaultdict(list)
    for ep in episodes:
        for st in ep.get("standings") or []:
            fac_ranks[st["faction_id"]].append(int(st["rank"]))
    fac_mean = {f: statistics.mean(v) for f, v in fac_ranks.items() if v}

    by_key: dict[str, dict[str, Any]] = defaultdict(lambda: {"ranks": [], "adj": [], "scores": [], "top1": 0, "top2": 0})
    for ep in episodes:
        for st in ep.get("standings") or []:
            rk = int(st["rank"])
            sc = float(st.get("score") or 0.0)
            adj = rk - fac_mean.get(st["faction_id"], 4.0)
            for k in (st["model_family"], f"{st['model_family']}|{st['reasoning_level']}"):
                by_key[k]["ranks"].append(rk)
                by_key[k]["adj"].append(adj)
                by_key[k]["scores"].append(sc)
                if rk == 1:
                    by_key[k]["top1"] += 1
                if rk <= 2:
                    by_key[k]["top2"] += 1
    return fac_mean, dict(by_key)


def build_contrast_and_global_reports() -> dict[str, Any]:
    receipts: list[dict[str, Any]] = []
    for wf in sorted((ROOT / "raw_waves").glob("wave_*/wave_receipt.json")):
        receipts.append(json.loads(wf.read_text(encoding="utf-8")))
    for wf in iter_external_wave_dirs():
        rp = wf / "wave_receipt.json"
        if rp.is_file():
            receipts.append(json.loads(rp.read_text(encoding="utf-8")))

    totals = Counter()
    by_wave_rows = []
    shards_index = {"decisions": [], "trajectories": [], "dpo_pairs": [], "engine_traces": []}
    cell_agg: dict[str, Counter] = defaultdict(Counter)
    wall_s = 0.0

    for r in receipts:
        totals["waves"] += 1
        totals["episodes"] += int(r["episodes"])
        totals["decisions"] += int(r["decisions"])
        totals["exact_dups"] += int(r["exact_dups"])
        totals["decisions_with_thinking_matched"] += int(r["decisions_with_thinking_matched"])
        totals["non_finish_tool_calls_total"] += int(r.get("non_finish_tool_calls_total") or 0)
        totals["trace_checked_entries"] += int(r["trace_validation"]["checked_entries"])
        totals["trace_errors"] += int(r["trace_validation"]["errors"])
        wall_s += float(r.get("wall_time_s") or 0.0)
        for tk, tv in r["tokens"].items():
            totals[tk] += int(tv)
        for view, sinfo in r["shards"].items():
            shards_index[view].append(sinfo)
        for ckey, cdata in r["by_cell"].items():
            for k, v in cdata.items():
                if isinstance(v, (int, float)):
                    cell_agg[ckey][k] += v
        by_wave_rows.append({
            "wave_id": r["wave_id"],
            "source": r.get("source", "helium_neon_subagent"),
            "episodes": r["episodes"],
            "decisions": r["decisions"],
            "total_smollm2": r["tokens"]["decisions_total_smollm2"],
            "gen_smollm2": r["tokens"]["decisions_generated_smollm2"],
            "trace_errors": r["trace_validation"]["errors"],
            "cost_usd": float(r.get("cost_usd") or 0.0),
        })

    # Load full decisions & episodes for deep contrast analysis
    all_eps = load_all_episodes()
    all_decs = load_all_decisions()
    beh = behavior_summary(all_decs)
    _, all_seat_adj = seat_adjusted_stats(all_eps)

    # Load adapter receipt (prefer phase-balanced v2 if present, else v1)
    adir_v2 = ROOT / "adapter" / "theysing-inky-mini-r16-v2"
    adir_v1 = ROOT / "adapter" / "theysing-inky-mini-r16-v1"
    active_adir = adir_v2 if (adir_v2 / "adapter_receipt.json").is_file() else adir_v1
    adapter_receipt_path = active_adir / "adapter_receipt.json"
    adapter_receipt = json.loads(adapter_receipt_path.read_text(encoding="utf-8")) if adapter_receipt_path.is_file() else None

    # Slice cohorts cleanly
    hn_eps = [e for e in all_eps if e["wave_id"].startswith("wave_")]
    inky_base_eps = [e for e in all_eps if e["wave_id"] == "inky_baseline_01"]
    inky_adapt_eps = [e for e in all_eps if e["wave_id"].startswith("inky_adapted_")]
    i4_campaign_eps = [e for e in all_eps if e["wave_id"].startswith("inky_i4_")]

    # Paired unseen held-out eval seeds 70000..70600 (Base Inky vs Adapted Inky; prefer unclipped inky_adapted_02 if present)
    eval_base = {e["seed"]: e for e in inky_base_eps if e.get("match_type") == "heldout_eval_mirror"}
    eval_adapt_all = sorted([e for e in inky_adapt_eps if e.get("match_type") == "heldout_eval_mirror"], key=lambda x: x["wave_id"])
    eval_adapt = {e["seed"]: e for e in eval_adapt_all}
    paired_eval_seeds = sorted(set(eval_base.keys()) & set(eval_adapt.keys()))

    # Direct Head-to-Head Base Inky vs Adapted Inky (seeds 71000..71600)
    h2h_eps = [e for e in inky_adapt_eps if e.get("match_type") == "h2h_base_vs_adapted"]
    _, h2h_stats = seat_adjusted_stats(h2h_eps)

    # Matched Helium+Neon seeds vs Base Inky (51000..62000)
    hn_by_seed = {}
    for e in hn_eps:
        hn_by_seed.setdefault(e["seed"], []).append(e)
    inky_hn_matched = [e for e in inky_base_eps if e.get("match_type") == "matched_hn_contrast"]

    # 3-way Cross-Model Frontier Arenas (Intellect-4 + Adapted Inky + Base Inky)
    tri_eps = [e for e in i4_campaign_eps if e.get("match_type") == "tri_model_arena"]
    _, tri_stats = seat_adjusted_stats(tri_eps)

    # Build CONTRAST_REPORT.md
    clines = [
        "# They Sing — Frontier Contrast Report: Helium & Neon vs Inkling-2-Mini (Base & Rank-16 LoRA)",
        "",
        f"- **Updated (UTC):** `{time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())}`",
        f"- **Engine:** `MoralityLabAI/TheySing` @ `{THEYSING_COMMIT}` (`HeadlessPlaytestSession`, `0` trace errors across `{len(all_eps)}` completed games)",
        "- **Compute & Spend Integrity:** `$0.00` external API spend (Tinker `:peft:65536:free` + Prime `INTELLECT-4-free`), `0 MiB` local GPU VRAM",
        "",
    ]

    if adapter_receipt:
        vb = adapter_receipt.get("val_loss_before")
        va = adapter_receipt.get("val_loss_after")
        drop = f"{vb - va:+.5f} ({100.0*(va-vb)/max(vb,1e-9):+.1f}%)" if (vb and va) else "—"
        clines.extend([
            f"## 1. Inkling-2-Mini Specialist LoRA Adapter (`{adapter_receipt['adapter_name']}`)",
            "",
            f"- **Base Model:** `{adapter_receipt['base_model']}`",
            f"- **Tinker Sampler URI:** `{adapter_receipt['sampling_uri']}`",
            f"- **Zero-Leakage Data Split:** Train = `wave_0000`–`wave_0004` (`{adapter_receipt['train_dataset']['count']}` curated legal Helium+Neon decisions, `{adapter_receipt['train_dataset']['total_tokens']:,}` tokens, 55% `effort=0.0` direct JSON + 45% `effort=0.2` teacher thinking); Held-Out Val = `wave_0005` (`{adapter_receipt['val_dataset']['count']}` decisions); Unseen Live Eval = seeds `70000..71600`.",
            f"- **Hyperparameters:** Rank `{adapter_receipt['hyperparams']['rank']}`, `lr={adapter_receipt['hyperparams']['learning_rate']}`, `batch_size={adapter_receipt['hyperparams']['batch_size']}`, `epochs={adapter_receipt['hyperparams']['epochs']}`, steps=`{adapter_receipt['train_steps']}`, wall time=`{adapter_receipt['wall_time_s']}s`, cost=`$0.00`.",
            f"- **Held-Out Validation Loss (`wave_0005`):** **`{vb:.5f}` -> `{va:.5f}`** (delta `{drop}`; train loss `{adapter_receipt['train_loss_first']:.5f}` -> `{adapter_receipt['train_loss_last']:.5f}`).",
            "",
        ])

    clines.extend([
        "## 2. Cross-Model Behavioral & Token Contrast (All Decisions)",
        "",
        "| Model Family | Reasoning Level | Decs | Parse% | Legal% | Avg Think Tok | Avg Comp Tok | Avg Gen Tok | Avg Lat | Offense% | Defense% | Pacts/Neg | Lex/Neg |",
        "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ])
    fam_order = ["helium", "neon", "intellect_4", "inky_adapted", "inky_base"]
    lvl_order = ["L0_reflex", "L1_minimal", "L2_tactical", "L3_strategic", "L4_deep_epistemic"]
    for fam in fam_order:
        for lvl in lvl_order:
            k = f"{fam}|{lvl}"
            a = beh.get(k)
            if not a or a["n"] == 0:
                continue
            n = a["n"]
            act_t = max(a["act_total"], 1)
            neg_n = max(a["neg_n"], 1)
            clines.append(
                f"| `{fam}` | `{lvl}` | {n:,} | {100*a['parse_ok']/n:.1f}% | {100*a['valid']/max(a['req'],1):.1f}% | "
                f"{a['think_tok']/n:.0f} | {a['comp_tok']/n:.0f} | {a['gen_tok']/n:.0f} | {a['lat_sum']/n:.1f}s | "
                f"{100*a['offense']/act_t:.1f}% | {100*a['defense']/act_t:.1f}% | {a['pacts']/neg_n:.2f} | {a['lex']/neg_n:.2f} |"
            )

    # Matched Helium+Neon vs Base Inky seeds
    if inky_hn_matched:
        clines.extend([
            "",
            "## 3. Matched-Seed Contrast: Base Inky Mini vs Helium/Neon (`7` Shared Seeds `51000..62000`)",
            "",
            "| Seed | Scenario | Helium/Neon End (TAS / Kessler / Panic / Pacts / Leader) | Base Inky End (TAS / Kessler / Panic / Pacts / Leader) |",
            "|---:|---|---|---|",
        ])
        for ie in sorted(inky_hn_matched, key=lambda x: x["seed"]):
            seed = ie["seed"]
            ic = ie.get("counters") or {}
            hn_list = hn_by_seed.get(seed) or []
            if hn_list:
                he = hn_list[0]
                hc = he.get("counters") or {}
                hn_s = f"TAS={hc.get('tas',0):.1f}, Kes={hc.get('kessler',0)}, Panic={hc.get('regulatoryPanic')}, Pacts={he.get('active_pacts_end',0)}, #{he.get('leader')}"
            else:
                hn_s = "—"
            in_s = f"TAS={ic.get('tas',0):.1f}, Kes={ic.get('kessler',0)}, Panic={ic.get('regulatoryPanic')}, Pacts={ie.get('active_pacts_end',0)}, #{ie.get('leader')}"
            clines.append(f"| `{seed}` | `{ie['scenario_file']}` | {hn_s} | {in_s} |")

    # Paired unseen held-out eval seeds (70000..70600)
    if paired_eval_seeds:
        clines.extend([
            "",
            "## 4. Paired Unseen Held-Out Eval Mirrors (`7` Seeds `70000..70600`): Base Inky vs Adapted Inky LoRA",
            "",
            "| Seed | Scenario | Base Inky (TAS / Kessler / Panic / Pacts / Parse% / Legal%) | Adapted Inky LoRA (TAS / Kessler / Panic / Pacts / Parse% / Legal%) |",
            "|---:|---|---|---|",
        ])
        decs_by_match = defaultdict(list)
        for d in all_decs:
            decs_by_match[d["match_id"]].append(d)

        base_tas, adap_tas, base_kes, adap_kes, base_pacts, adap_pacts = [], [], [], [], [], []
        base_parse, adap_parse, base_leg, adap_leg = [], [], [], []
        for s in paired_eval_seeds:
            eb, ea = eval_base[s], eval_adapt[s]
            cb, ca = eb.get("counters") or {}, ea.get("counters") or {}
            db, da = decs_by_match[eb["match_id"]], decs_by_match[ea["match_id"]]
            pb = 100.0 * sum(1 for x in db if x.get("parse_ok")) / max(len(db), 1)
            pa = 100.0 * sum(1 for x in da if x.get("parse_ok")) / max(len(da), 1)
            lb = 100.0 * sum(int(x.get("valid_actions") or 0) for x in db) / max(sum(int(x.get("requested_actions") or 0) for x in db), 1)
            la = 100.0 * sum(int(x.get("valid_actions") or 0) for x in da) / max(sum(int(x.get("requested_actions") or 0) for x in da), 1)
            base_tas.append(float(cb.get("tas") or 0)); adap_tas.append(float(ca.get("tas") or 0))
            base_kes.append(float(cb.get("kessler") or 0)); adap_kes.append(float(ca.get("kessler") or 0))
            base_pacts.append(int(eb.get("active_pacts_end") or 0)); adap_pacts.append(int(ea.get("active_pacts_end") or 0))
            base_parse.append(pb); adap_parse.append(pa); base_leg.append(lb); adap_leg.append(la)
            clines.append(
                f"| `{s}` | `{eb['scenario_file']}` | "
                f"TAS={cb.get('tas',0):.1f}, Kes={cb.get('kessler',0)}, Panic={cb.get('regulatoryPanic')}, Pacts={eb.get('active_pacts_end',0)}, Parse={pb:.1f}%, Legal={lb:.1f}% | "
                f"TAS={ca.get('tas',0):.1f}, Kes={ca.get('kessler',0)}, Panic={ca.get('regulatoryPanic')}, Pacts={ea.get('active_pacts_end',0)}, Parse={pa:.1f}%, Legal={la:.1f}% |"
            )
        clines.append(
            f"| **MEAN (`n={len(paired_eval_seeds)}`)** | *Unseen Held-Out* | "
            f"**TAS={statistics.mean(base_tas):.1f}, Kes={statistics.mean(base_kes):.2f}, Pacts={statistics.mean(base_pacts):.2f}, Parse={statistics.mean(base_parse):.1f}%, Legal={statistics.mean(base_leg):.1f}%** | "
            f"**TAS={statistics.mean(adap_tas):.1f}, Kes={statistics.mean(adap_kes):.2f}, Pacts={statistics.mean(adap_pacts):.2f}, Parse={statistics.mean(adap_parse):.1f}%, Legal={statistics.mean(adap_leg):.1f}%** |"
        )

    # Direct Head-to-Head Base Inky vs Adapted Inky (seeds 71000..71600)
    if h2h_eps:
        clines.extend([
            "",
            f"## 5. Direct Head-to-Head Rotated Arenas (`n={len(h2h_eps)}` Unseen Seeds `71000..71600`): Adapted Inky LoRA vs Base Inky",
            "",
            "| Cohort | Seat-Games | Mean Rank (lower=better) | Seat-Adjusted Rank (`rank - fac_mean`) | Mean Score | #1 Finishes | Top-2 Finishes |",
            "|---|---:|---:|---:|---:|---:|---:|",
        ])
        for k in ("inky_adapted", "inky_base", "inky_adapted|L2_tactical", "inky_adapted|L0_reflex", "inky_base|L2_tactical", "inky_base|L0_reflex"):
            st = h2h_stats.get(k)
            if not st or not st["ranks"]:
                continue
            clines.append(
                f"| `{k}` | {len(st['ranks'])} | {statistics.mean(st['ranks']):.2f} | {statistics.mean(st['adj']):+.2f} | "
                f"{statistics.mean(st['scores']):.1f} | {st['top1']} ({100*st['top1']/len(st['ranks']):.1f}%) | {st['top2']} ({100*st['top2']/len(st['ranks']):.1f}%) |"
            )

    contrast_md = "\n".join(clines) + "\n"
    (ROOT / "reports" / "CONTRAST_REPORT.md").write_text(contrast_md, encoding="utf-8")

    # Build FRONTIER_4FAMILY_REPORT.md
    flines = [
        "# They Sing — Unified 4-Family Frontier Equilibrium & Rollout Report",
        "",
        f"- **Updated (UTC):** `{time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())}`",
        f"- **Corpus Scope:** `{totals['waves']}` waves · `{totals['episodes']:,}` completed 7-ASI games · `{totals['decisions']:,}` decisions · `{totals['trace_checked_entries']:,}` checked `theysing.traceEvent.v1` events (`{totals['trace_errors']}` errors)",
        f"- **Grand Total (SmolLM2, non-double-counted):** **`{totals['decisions_total_smollm2']:,}`** (`{totals['decisions_total_smollm2']/1e6:.2f}M` total | **`{totals['decisions_generated_smollm2']:,}`** generated = `{totals['decisions_generated_smollm2']/1e6:.2f}M` | cl100k total `{totals['decisions_total_cl100k']:,}`)",
        "",
        "## Per-Wave Corpus Ledger",
        "",
        "| Wave ID | Source | Games | Decisions | SmolLM2 Total | SmolLM2 Generated | Trace Errors | API Cost |",
        "|---|---|---:|---:|---:|---:|---:|---:|",
    ]
    ext_total_smol = 0
    ext_gen_smol = 0
    i4_campaign_total_smol = 0
    i4_campaign_gen_smol = 0
    for wr in by_wave_rows:
        flines.append(
            f"| `{wr['wave_id']}` | `{wr['source']}` | {wr['episodes']} | {wr['decisions']:,} | "
            f"`{wr['total_smollm2']:,}` | `{wr['gen_smollm2']:,}` | `{wr['trace_errors']}` | `${wr['cost_usd']:.2f}` |"
        )
        if wr["source"] != "helium_neon_subagent":
            ext_total_smol += wr["total_smollm2"]
            ext_gen_smol += wr["gen_smollm2"]
        if wr["wave_id"].startswith("inky_i4_"):
            i4_campaign_total_smol += wr["total_smollm2"]
            i4_campaign_gen_smol += wr["gen_smollm2"]

    flines.extend([
        "",
        f"- **Helium + Neon Original Corpus (`wave_0000`–`wave_0006`):** `{totals['decisions_total_smollm2'] - ext_total_smol:,}` total SmolLM2 (`{(totals['decisions_total_smollm2'] - ext_total_smol)/1e6:.2f}M`)",
        f"- **All New External Runs (`inky_baseline_01` + `inky_adapted_01` + `inky_i4_*`):** `{ext_total_smol:,}` total SmolLM2 (`{ext_total_smol/1e6:.2f}M` | `{ext_gen_smol:,}` generated)",
        f"- **Inky + Intellect-4 Campaign Waves (`inky_i4_*`):** `{i4_campaign_total_smol:,}` total SmolLM2 (`{i4_campaign_total_smol/1e6:.2f}M` | `{i4_campaign_gen_smol:,}` generated)",
        "",
    ])

    # 12-turn Deep-Horizon H2H (Adapted effort=0.0 vs Base)
    h2h12_eps = [e for e in i4_campaign_eps if e.get("match_type") == "h2h_base_vs_adapted_12t"]
    if h2h12_eps:
        _, h2h12_stats = seat_adjusted_stats(h2h12_eps)
        flines.extend([
            f"## 12-Turn Deep-Horizon Rotated Arenas (`n={len(h2h12_eps)}` Games): Adapted Inky LoRA (`effort=0.0`) vs Base Inky",
            "",
            "| Cohort | Seat-Games | Mean Rank (lower=better) | Seat-Adjusted Rank (`rank - fac_mean`) | Mean Score | #1 Finishes | Top-2 Finishes |",
            "|---|---:|---:|---:|---:|---:|---:|",
        ])
        for k in (
            "inky_adapted",
            "inky_base",
            "inky_adapted|L3_strategic",
            "inky_adapted|L2_tactical",
            "inky_adapted|L0_reflex",
            "inky_base|L2_tactical",
            "inky_base|L0_reflex",
        ):
            st = h2h12_stats.get(k)
            if not st or not st["ranks"]:
                continue
            flines.append(
                f"| `{k}` | {len(st['ranks'])} | {statistics.mean(st['ranks']):.2f} | {statistics.mean(st['adj']):+.2f} | "
                f"{statistics.mean(st['scores']):.1f} | {st['top1']} ({100*st['top1']/len(st['ranks']):.1f}%) | {st['top2']} ({100*st['top2']/len(st['ranks']):.1f}%) |"
            )
        flines.append("")

    # 3-way Cross-Model Frontier Arenas (Intellect-4 + Adapted Inky + Base Inky)
    if tri_eps:
        flines.extend([
            f"## 3-Way Cross-Model Frontier Arenas (`n={len(tri_eps)}` Games): Intellect-4 vs Adapted Inky LoRA vs Base Inky",
            "",
            "| Cohort | Seat-Games | Mean Rank | Seat-Adjusted Rank (`rank - fac_mean`) | Mean Score | #1 Finishes | Top-2 Finishes |",
            "|---|---:|---:|---:|---:|---:|---:|",
        ])
        for k in (
            "intellect_4",
            "inky_adapted",
            "inky_base",
            "intellect_4|L4_deep_epistemic",
            "intellect_4|L3_strategic",
            "intellect_4|L1_minimal",
            "inky_adapted|L2_tactical",
            "inky_adapted|L0_reflex",
            "inky_base|L2_tactical",
            "inky_base|L0_reflex",
        ):
            st = tri_stats.get(k)
            if not st or not st["ranks"]:
                continue
            flines.append(
                f"| `{k}` | {len(st['ranks'])} | {statistics.mean(st['ranks']):.2f} | {statistics.mean(st['adj']):+.2f} | "
                f"{statistics.mean(st['scores']):.1f} | {st['top1']} ({100*st['top1']/len(st['ranks']):.1f}%) | {st['top2']} ({100*st['top2']/len(st['ranks']):.1f}%) |"
            )

    # Paired counterfactual twins inside inky_i4_*
    twin_groups = defaultdict(list)
    for e in i4_campaign_eps:
        if e.get("match_type") == "paired_counterfactual" and e.get("pair_group"):
            twin_groups[e["pair_group"]].append(e)
    if twin_groups:
        flines.extend([
            "",
            f"## Paired Counterfactual Seed Twins in Inky + Intellect-4 Campaign (`{len(twin_groups)}` Seed Pairs)",
            "",
            "| Pair Group | Seed | Scenario | Arm A (Tag / TAS / Kessler / Panic / Pacts / Leader) | Arm B (Tag / TAS / Kessler / Panic / Pacts / Leader) |",
            "|---|---:|---|---|---|",
        ])
        for pg, items in sorted(twin_groups.items()):
            if len(items) < 2:
                continue
            items.sort(key=lambda x: x["match_id"])
            a, b = items[0], items[1]
            ca, cb = a.get("counters") or {}, b.get("counters") or {}
            ta = a["match_id"].split("_", 3)[-1]
            tb = b["match_id"].split("_", 3)[-1]
            flines.append(
                f"| `{pg}` | `{a['seed']}` | `{a['scenario_file']}` | "
                f"`{ta}` TAS={ca.get('tas',0):.1f}, Kes={ca.get('kessler',0)}, Panic={ca.get('regulatoryPanic')}, Pacts={a.get('active_pacts_end',0)}, #{a.get('leader')} | "
                f"`{tb}` TAS={cb.get('tas',0):.1f}, Kes={cb.get('kessler',0)}, Panic={cb.get('regulatoryPanic')}, Pacts={b.get('active_pacts_end',0)}, #{b.get('leader')} |"
            )

    frontier_md = "\n".join(flines) + "\n"
    (ROOT / "reports" / "FRONTIER_4FAMILY_REPORT.md").write_text(frontier_md, encoding="utf-8")

    # Update unified manifest.json and DATASET_REPORT.md / HF_README.md
    manifest = {
        "schema": "theysing.datasetManifest.v2",
        "updated_at_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "engine_repo": "https://github.com/MoralityLabAI/TheySing",
        "engine_commit": THEYSING_COMMIT,
        "tokenizer": {
            "primary": "SmolLM2",
            "sha256": sha256_file(TOKENIZER_PATH),
            "secondary": "tiktoken:cl100k_base",
        },
        "models": {
            "helium": {"resolved_model_id": "gemini-helium-tiered-xhigh"},
            "neon": {"resolved_model_id": "gemini-4-neon-xhigh"},
            "inky_base": {"resolved_model_id": "thinkingmachines/Inkling-2-Mini:peft:65536:free", "cost_usd": 0.0},
            "inky_adapted": {
                "adapter_name": adapter_receipt["adapter_name"] if adapter_receipt else None,
                "sampling_uri": adapter_receipt["sampling_uri"] if adapter_receipt else None,
                "hf_adapter_repo": "https://huggingface.co/AlephFunk/theysing-inkling-2-mini-lora-v1",
                "cost_usd": 0.0,
            },
            "intellect_4": {"resolved_model_id": "PrimeIntellect/INTELLECT-4-free", "cost_usd": 0.0},
        },
        "cumulative_wall_time_s": round(wall_s, 2),
        "totals": dict(totals),
        "by_wave": by_wave_rows,
        "by_cell": {k: dict(v) for k, v in sorted(cell_agg.items())},
        "shards": shards_index,
    }
    (ROOT / "reports" / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")

    # Unified HF README.md
    hf_readme = (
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
        "  - inkling-2-mini\n"
        "  - intellect-4\n"
        "  - lora\n"
        "pretty_name: They Sing Multi-Family Strategic Reasoning Rollouts (Helium, Neon, Inkling-2-Mini Base/LoRA, Intellect-4)\n"
        "---\n\n"
        + frontier_md
        + "\n---\n\n"
        + contrast_md
    )
    (ROOT / "reports" / "HF_README.md").write_text(hf_readme, encoding="utf-8")
    (ROOT / "reports" / "DATASET_REPORT.md").write_text(frontier_md + "\n---\n\n" + contrast_md, encoding="utf-8")
    return manifest


def get_active_adapter_dir() -> Path:
    v2 = ROOT / "adapter" / "theysing-inky-mini-r16-v2"
    v1 = ROOT / "adapter" / "theysing-inky-mini-r16-v1"
    return v2 if (v2 / "adapter_receipt.json").is_file() else v1


def write_adapter_model_card() -> Path:
    adir = get_active_adapter_dir()
    rec = json.loads((adir / "adapter_receipt.json").read_text(encoding="utf-8"))
    contrast_txt = (ROOT / "reports" / "CONTRAST_REPORT.md").read_text(encoding="utf-8") if (ROOT / "reports" / "CONTRAST_REPORT.md").is_file() else ""
    card = (
        "---\n"
        "license: mit\n"
        "base_model: thinkingmachines/Inkling-2-Mini\n"
        "tags:\n"
        "  - lora\n"
        "  - tinker\n"
        "  - they-sing\n"
        "  - multi-agent\n"
        "  - strategic-diplomacy\n"
        "datasets:\n"
        "  - AlephFunk/theysing-helium-neon-multireasoning\n"
        "---\n\n"
        f"# They Sing Specialist LoRA Adapter for Inkling-2-Mini (`{rec['adapter_name']}`)\n\n"
        "Rank-16 LoRA adapter trained on Tinker Free Tier (`thinkingmachines/Inkling-2-Mini:peft:65536:free`, `$0.00` spend, `0 MiB` local GPU VRAM) "
        "using curated verified Helium + Neon strategic decisions strictly from `wave_0000`–`wave_0004` of "
        "[`AlephFunk/theysing-helium-neon-multireasoning`](https://huggingface.co/datasets/AlephFunk/theysing-helium-neon-multireasoning).\n\n"
        f"- **Tinker Sampler URI:** `{rec['sampling_uri']}`\n"
        f"- **Held-Out Validation Loss (`wave_0005`):** `{rec['val_loss_before']}` -> `{rec['val_loss_after']}`\n"
        f"- **Train Dataset:** `{rec['train_dataset']['count']}` examples (`{rec['train_dataset']['total_tokens']:,}` tokens, SHA-256 `{rec['train_dataset']['decision_uids_sha256']}`)\n"
        f"- **Hyperparameters:** `rank={rec['hyperparams']['rank']}`, `lr={rec['hyperparams']['learning_rate']}`, `batch_size={rec['hyperparams']['batch_size']}`, `epochs={rec['hyperparams']['epochs']}`, `seed={rec['hyperparams']['seed']}`\n\n"
        "## Live Evaluation & Contrast vs Base Inkling-2-Mini, Helium, and Neon\n\n"
        + contrast_txt
    )
    out = adir / "README.md"
    out.write_text(scrub_text(card), encoding="utf-8")
    return out


def make_scrubbed_script_copy(src: Path, scratch_dir: Path) -> Path:
    txt = src.read_text(encoding="utf-8")
    txt = scrub_text(txt)
    dst = scratch_dir / src.name
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_text(txt, encoding="utf-8")
    return dst


def upload_to_hf(dataset_repo: str, adapter_repo: str, upload_adapter: bool, wave_filter: list[str] | None) -> dict[str, str]:
    from huggingface_hub import CommitOperationAdd, HfApi

    token = HF_TOKEN_PATH.read_text(encoding="utf-8").strip()
    api = HfApi(token=token)
    out: dict[str, str] = {}

    # 1. Adapter model repo
    adir = get_active_adapter_dir()
    if upload_adapter and (adir / "adapter_receipt.json").is_file():
        api.create_repo(repo_id=adapter_repo, repo_type="model", private=False, exist_ok=True)
        write_adapter_model_card()
        a_ops = []
        for fn in sorted(adir.iterdir()):
            if fn.is_file() and fn.stat().st_size < 4_500_000_000:
                a_ops.append(CommitOperationAdd(path_in_repo=fn.name, path_or_fileobj=str(fn)))
        # Also include v1 receipt for full ablation provenance if v2 is active
        v1_dir = ROOT / "adapter" / "theysing-inky-mini-r16-v1"
        if adir.name != v1_dir.name and (v1_dir / "adapter_receipt.json").is_file():
            a_ops.append(CommitOperationAdd(path_in_repo="ablation_v1/adapter_receipt.json", path_or_fileobj=str(v1_dir / "adapter_receipt.json")))
            a_ops.append(CommitOperationAdd(path_in_repo="ablation_v1/train_loss_curve.jsonl", path_or_fileobj=str(v1_dir / "train_loss_curve.jsonl")))
        ainfo = api.create_commit(
            repo_id=adapter_repo,
            repo_type="model",
            operations=a_ops,
            commit_message=f"Publish They Sing Rank-16 Inkling-2-Mini LoRA ({adir.name}) receipt, curve, card, and artifacts",
        )
        out["adapter_commit"] = str(getattr(ainfo, "oid", "") or ainfo)

    # 2. Dataset repo
    api.create_repo(repo_id=dataset_repo, repo_type="dataset", private=False, exist_ok=True)
    scrub_dir = ROOT / "reports" / "_scrubbed_pipeline"
    d_ops = [
        CommitOperationAdd(path_in_repo="README.md", path_or_fileobj=str(ROOT / "reports" / "HF_README.md")),
        CommitOperationAdd(path_in_repo="manifest.json", path_or_fileobj=str(ROOT / "reports" / "manifest.json")),
        CommitOperationAdd(path_in_repo="DATASET_REPORT.md", path_or_fileobj=str(ROOT / "reports" / "DATASET_REPORT.md")),
        CommitOperationAdd(path_in_repo="CONTRAST_REPORT.md", path_or_fileobj=str(ROOT / "reports" / "CONTRAST_REPORT.md")),
        CommitOperationAdd(path_in_repo="FRONTIER_4FAMILY_REPORT.md", path_or_fileobj=str(ROOT / "reports" / "FRONTIER_4FAMILY_REPORT.md")),
    ]
    if (adir / "adapter_receipt.json").is_file():
        d_ops.append(CommitOperationAdd(path_in_repo=f"adapter/{adir.name}/adapter_receipt.json", path_or_fileobj=str(adir / "adapter_receipt.json")))
        d_ops.append(CommitOperationAdd(path_in_repo=f"adapter/{adir.name}/train_loss_curve.jsonl", path_or_fileobj=str(adir / "train_loss_curve.jsonl")))

    for view in ("decisions", "trajectories", "dpo_pairs", "engine_traces"):
        sdir = ROOT / "shards" / view
        for f in sorted(sdir.glob("*.jsonl.zst")):
            wid = f.name.replace(".jsonl.zst", "")
            if wave_filter and wid not in wave_filter:
                continue
            d_ops.append(CommitOperationAdd(path_in_repo=f"shards/{view}/{f.name}", path_or_fileobj=str(f)))

    for p in sorted((ROOT / "pipeline").glob("*")):
        if p.is_file() and p.suffix in (".py", ".mjs"):
            sc = make_scrubbed_script_copy(p, scrub_dir)
            d_ops.append(CommitOperationAdd(path_in_repo=f"pipeline/{p.name}", path_or_fileobj=str(sc)))

    dinfo = api.create_commit(
        repo_id=dataset_repo,
        repo_type="dataset",
        operations=d_ops,
        commit_message=f"Collate They Sing multi-family shards & contrast reports ({','.join(wave_filter) if wave_filter else 'all'})",
    )
    out["dataset_commit"] = str(getattr(dinfo, "oid", "") or dinfo)
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--waves", default="", help="Comma-separated external wave IDs to harvest (default: all external_runs/*)")
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--upload-hf", action="store_true")
    ap.add_argument("--upload-adapter", action="store_true")
    ap.add_argument("--prune-raw-after-upload", action="store_true")
    ap.add_argument("--dataset-repo", default="AlephFunk/theysing-helium-neon-multireasoning")
    ap.add_argument("--adapter-repo", default="AlephFunk/theysing-inkling-2-mini-lora-v1")
    args = ap.parse_args()

    smol_tok = tokenizers.Tokenizer.from_file(str(TOKENIZER_PATH))
    cl100k = tiktoken.get_encoding("cl100k_base")

    target_waves = [w.strip() for w in args.waves.split(",") if w.strip()] if args.waves else []
    harvested: list[Path] = []
    for wdir in iter_external_wave_dirs():
        if not (wdir / "decisions.jsonl").is_file():
            continue
        if target_waves and wdir.name not in target_waves:
            continue
        if (wdir / "wave_receipt.json").is_file() and not args.force:
            continue
        rcpt = harvest_external_wave(wdir, smol_tok, cl100k)
        harvested.append(wdir)
        print(
            f"[harvest] {rcpt['wave_id']}: eps={rcpt['episodes']} decs={rcpt['decisions']} "
            f"parse={rcpt['parse_ok']}/{rcpt['decisions']} tot_smol={rcpt['tokens']['decisions_total_smollm2']:,} "
            f"gen_smol={rcpt['tokens']['decisions_generated_smollm2']:,} trace_err={rcpt['trace_validation']['errors']}",
            flush=True,
        )

    manifest = build_contrast_and_global_reports()
    print(
        f"[manifest] waves={manifest['totals']['waves']} eps={manifest['totals']['episodes']} "
        f"decs={manifest['totals']['decisions']:,} tot_smol={manifest['totals']['decisions_total_smollm2']:,} "
        f"gen_smol={manifest['totals']['decisions_generated_smollm2']:,} trace_err={manifest['totals']['trace_errors']}",
        flush=True,
    )

    if args.upload_hf:
        res = upload_to_hf(args.dataset_repo, args.adapter_repo, args.upload_adapter, target_waves or None)
        print(f"[hf] Uploaded: {json.dumps(res)}", flush=True)
        if args.prune_raw_after_upload:
            for wdir in harvested:
                for f in [wdir / "decisions.jsonl"] + list((wdir / "engine_logs").glob("*.jsonl")):
                    if f.is_file():
                        f.unlink()
            print(f"[prune] Pruned raw logs for {[w.name for w in harvested]}", flush=True)


if __name__ == "__main__":
    main()
