#!/usr/bin/env python3
"""Train a They Sing Specialist Rank-16 LoRA Adapter for Inkling-2-Mini strictly on
Tinker Free Tier (`thinkingmachines/Inkling-2-Mini:peft:65536:free`, $0.00 spend, 0 MiB local GPU).

Data Split (strict zero-leakage):
  - TRAIN: curated verified Helium + Neon decisions from `wave_0000`..`wave_0004` (40 games,
           seeds 50000..58999). Selected strictly for `parse_ok == True` and high legal action
           adherence, balanced across phases (NEGOTIATION / ALLOCATION / ACTION_DECLARATION),
           all 7 ASI factions, and weighted toward top-performing strategic (L2/L3/L4) teachers.
           Mixes both `effort=0` (direct JSON) and `effort=0.2` (distilled teacher thinking -> JSON).
  - VAL:   held-out Helium + Neon decisions from `wave_0005` (seeds 60000..60999), never trained on.
  - EVAL:  completely unseen seeds 70000..71600 played live in They Sing `HeadlessPlaytestSession`.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import random
import sys
import time
from collections import Counter
from pathlib import Path
from typing import Any

import zstandard as zstd

os.environ["CUDA_VISIBLE_DEVICES"] = ""
sys.path.insert(0, r"<LOCAL_PATH>/")

import tinker
from transformers import AutoTokenizer

ROOT = Path(r"<LOCAL_PATH>/theysing-1b-dataset")
SHARDS_DIR = ROOT / "shards" / "decisions"
ADAPTER_DIR = ROOT / "adapter" / "theysing-inky-mini-r16-v1"
KEY_FILE = Path(r"<LOCAL_PATH>/OneDrive\Desktop\tinker.txt.txt")

FREE_BASE_MODEL = "thinkingmachines/Inkling-2-Mini:peft:65536:free"
HF_TOKENIZER_MODEL = "thinkingmachines/Inkling-2-Mini"
HF_TOKENIZER_REV = "ed40e7da625f594fc9c4990f5f66be24873c22d7"

TRAIN_WAVES = ("wave_0000", "wave_0001", "wave_0002", "wave_0003", "wave_0004")
VAL_WAVES = ("wave_0005",)

PHASE_SCHEMA_HINT = {
    "NEGOTIATION": (
        'JSON schema: {"reasoning": "string", "notes": "string", '
        '"messages": [{"recipientId": "ALL|<FACTION_ID>", "content": "string"}], '
        '"pacts": [{"type": "NON_AGGRESSION|ORBITAL_TRUCE|AUDIT_FREEZE|SENSOR_COMMONS|BEAM_LANE_LICENSE|REPAIR_ESCROW|CISLUNAR_COMMON_CARRIER", "counterpartyIds": ["<FACTION_ID>"], "durationTurns": 2}], '
        '"lexiconMutations": [{"operation": "DEFINE|AMEND|ALIAS|NARROW|GENERALIZE|SPLIT|MERGE|RETIRE", "lexiconId": "string", "targetVersion": "string", "atoms": ["string"]}], '
        '"institutionActions": [{"type": "EXIT|EXPEL|FORK", "pactType": "optional", "targetFactionId": "optional", "lexiconId": "optional", "forkId": "optional", "reason": "optional"}]}'
    ),
    "ALLOCATION": (
        'JSON schema: {"reasoning": "string", "notes": "string", '
        '"orders": [{"type": "RESEARCH", "techDomain": "KINETIC|INFO|LOGIC|MEMETIC"}, '
        '{"type": "BUILD", "targetNodeId": "<buildableNodeId>", "unitTypeToBuild": "DRONE|SWARM|CULT|AUDITOR|SAT_SWARM"}]}'
    ),
    "ACTION_DECLARATION": (
        'JSON schema: {"reasoning": "string", "notes": "string", '
        '"orders": [{"type": "MOVE|ATTACK|SUPPORT|HOLD|SABOTAGE|CONVERT|AUDIT|RECRUITMENT_PULSE|FILTER|ANTI_SAT|BROKER_LEVERAGE", '
        '"unitId": "<exact unitId>", "targetNodeId": "<exact adjacent nodeId if MOVE/ATTACK/SUPPORT/SABOTAGE/ANTI_SAT>", "targetEdgeId": "<exact edgeId if FILTER>"}]}'
    ),
}


def load_wave_decisions(wave_ids: tuple[str, ...]) -> list[dict[str, Any]]:
    dctx = zstd.ZstdDecompressor()
    rows: list[dict[str, Any]] = []
    for wid in wave_ids:
        p = SHARDS_DIR / f"{wid}.jsonl.zst"
        if not p.is_file():
            continue
        with p.open("rb") as fh:
            for ln in dctx.stream_reader(fh).read().decode("utf-8").splitlines():
                if ln.strip():
                    rows.append(json.loads(ln))
    return rows


def build_compact_target(rec: dict[str, Any], max_reasoning_chars: int = 900) -> dict[str, Any]:
    """Keep 100% of legal messages/pacts/lexiconMutations/institutionActions/orders while
    trimming overly verbose L4 reasoning/notes cleanly so Inkling-2-Mini learns dense,
    high-signal strategic decisions that fit well within fast sampling budgets.
    """
    dec = rec["decision"]
    out: dict[str, Any] = {}
    rsn = str(dec.get("reasoning") or "").strip()
    if len(rsn) > max_reasoning_chars:
        rsn = rsn[:max_reasoning_chars].rsplit(" ", 1)[0] + "..."
    out["reasoning"] = rsn
    notes = str(dec.get("notes") or "").strip()
    if notes:
        out["notes"] = notes[:320]
    phase = rec["phase"]
    if phase == "NEGOTIATION":
        out["messages"] = dec.get("messages") or []
        out["pacts"] = dec.get("pacts") or []
        if dec.get("lexiconMutations"):
            out["lexiconMutations"] = dec["lexiconMutations"]
        if dec.get("institutionActions"):
            out["institutionActions"] = dec["institutionActions"]
    else:
        out["orders"] = dec.get("orders") or []
    return out


def clean_standing_prompt(rec: dict[str, Any]) -> str:
    sp = str(rec.get("standing_prompt") or "")
    lines = [ln for ln in sp.splitlines() if not ln.startswith("AGENT_TAG=") and "finish" not in ln.lower()]
    lines.append("Return ONE valid JSON object ONLY (no markdown prose outside JSON). Use ONLY exact legal IDs listed in the prompt.")
    lines.append(PHASE_SCHEMA_HINT[rec["phase"]])
    return "\n".join(lines)


def encode_sft_datum(
    tokenizer: Any,
    rec: dict[str, Any],
    *,
    effort: float,
    max_seq_len: int = 8192,
) -> tuple[tinker.Datum | None, dict[str, int]]:
    sys_txt = clean_standing_prompt(rec)
    usr_txt = str(rec.get("prompt") or "").replace("Call `finish` with valid JSON.", "Return JSON only.")
    target_obj = build_compact_target(rec, max_reasoning_chars=700 if effort == 0.0 else 1000)
    target_json = json.dumps(target_obj, ensure_ascii=False)

    msgs = [
        {"role": "system", "content": sys_txt},
        {"role": "user", "content": usr_txt},
    ]

    if effort == 0.0:
        asst: dict[str, Any] = {"role": "assistant", "content": target_json}
    else:
        th = str(rec.get("thinking") or "").strip()
        if not th:
            return None, {}
        if len(th) > 1400:
            th = th[:1400].rsplit(" ", 1)[0] + "..."
        asst = {"role": "assistant", "reasoning_content": th, "content": target_json}

    prefix_txt = tokenizer.apply_chat_template(msgs, tokenize=False, add_generation_prompt=False, reasoning_effort=effort) + "<|message_model|>"
    full_txt = tokenizer.apply_chat_template(msgs + [asst], tokenize=False, add_generation_prompt=False, reasoning_effort=effort)

    prefix_ids = tokenizer.encode(prefix_txt, add_special_tokens=False)
    full_ids = tokenizer.encode(full_txt, add_special_tokens=False)

    if len(full_ids) > max_seq_len or len(full_ids) <= len(prefix_ids) + 8:
        return None, {}
    if full_ids[: len(prefix_ids)] != prefix_ids:
        return None, {}

    asst_len = len(full_ids) - len(prefix_ids)
    weights = [0.0] * (len(prefix_ids) - 1) + [1.0 / asst_len] * asst_len
    datum = tinker.Datum(
        model_input=tinker.ModelInput.from_ints(full_ids[:-1]),
        loss_fn_inputs={
            "target_tokens": tinker.TensorData(data=full_ids[1:], dtype="int64"),
            "weights": tinker.TensorData(data=weights, dtype="float32"),
        },
    )
    return datum, {"total_tokens": len(full_ids), "asst_tokens": asst_len, "effort_is_think": 1 if effort > 0 else 0}


def curate_examples(
    rows: list[dict[str, Any]],
    tokenizer: Any,
    *,
    max_examples: int,
    seed: int,
) -> tuple[list[tinker.Datum], dict[str, Any]]:
    rng = random.Random(seed)
    # Filter to high-quality legal teacher decisions (prefer L2/L3/L4 + winning/top-4 seats, keep balanced phases & factions)
    eligible = []
    for r in rows:
        if not r.get("parse_ok"):
            continue
        req_a = int(r.get("requested_actions") or 0)
        val_a = int(r.get("valid_actions") or 0)
        if req_a > 0 and val_a < req_a:
            continue
        # Score teacher quality: higher reasoning level + better final rank + Neon/Helium diversity
        lvl_score = {"L0_reflex": 0, "L1_minimal": 1, "L2_tactical": 3, "L3_strategic": 4, "L4_deep_epistemic": 5}.get(r["reasoning_level"], 2)
        rank = (r.get("episode_outcome") or {}).get("final_rank") or 4
        # Keep strong preference for L2/L3/L4 and top-4 finishers while maintaining diversity
        priority = lvl_score * 2 + (8 - rank) + rng.random() * 1.5
        eligible.append((priority, r))

    eligible.sort(key=lambda x: x[0], reverse=True)

    # Stratify evenly across the 3 phases (NEGOTIATION / ALLOCATION / ACTION_DECLARATION)
    by_phase: dict[str, list[dict[str, Any]]] = {"NEGOTIATION": [], "ALLOCATION": [], "ACTION_DECLARATION": []}
    for _, r in eligible:
        if r["phase"] in by_phase:
            by_phase[r["phase"]].append(r)

    per_phase = max_examples // 3
    datums: list[tinker.Datum] = []
    meta_counts = Counter()
    total_tok = 0
    asst_tok = 0
    seen_uids: list[str] = []

    for ph in ("NEGOTIATION", "ALLOCATION", "ACTION_DECLARATION"):
        ph_added = 0
        for idx, r in enumerate(by_phase[ph]):
            if ph_added >= per_phase:
                break
            # 55% effort=0.0 (fast direct JSON) + 45% effort=0.2 (teacher thinking -> JSON) per phase
            effort = 0.0 if (ph_added % 20) < 11 else 0.2
            datum, info = encode_sft_datum(tokenizer, r, effort=effort)
            if datum is None and effort > 0:
                datum, info = encode_sft_datum(tokenizer, r, effort=0.0)
                effort = 0.0
            if datum is None:
                continue
            datums.append(datum)
            seen_uids.append(r["decision_uid"])
            total_tok += info["total_tokens"]
            asst_tok += info["asst_tokens"]
            meta_counts[f"phase:{r['phase']}"] += 1
            meta_counts[f"teacher:{r['model_family']}"] += 1
            meta_counts[f"level:{r['reasoning_level']}"] += 1
            meta_counts[f"effort:{effort}"] += 1
            ph_added += 1

    rng.shuffle(datums)

    uids_sha = hashlib.sha256("\n".join(sorted(seen_uids)).encode("utf-8")).hexdigest()
    return datums, {
        "count": len(datums),
        "total_tokens": total_tok,
        "assistant_tokens": asst_tok,
        "decision_uids_sha256": uids_sha,
        "breakdown": dict(sorted(meta_counts.items())),
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--name", default="theysing-inky-mini-r16-v1")
    ap.add_argument("--rank", type=int, default=16)
    ap.add_argument("--lr", type=float, default=2e-4)
    ap.add_argument("--batch-size", type=int, default=16)
    ap.add_argument("--epochs", type=int, default=2)
    ap.add_argument("--max-train", type=int, default=960)
    ap.add_argument("--max-val", type=int, default=96)
    ap.add_argument("--seed", type=int, default=42)
    args = ap.parse_args()

    adapter_dir = ROOT / "adapter" / args.name
    adapter_dir.mkdir(parents=True, exist_ok=True)
    print(f"[train] Loading Inkling tokenizer {HF_TOKENIZER_MODEL}@{HF_TOKENIZER_REV}...", flush=True)
    tokenizer = AutoTokenizer.from_pretrained(HF_TOKENIZER_MODEL, revision=HF_TOKENIZER_REV)

    print(f"[train] Curating train waves {TRAIN_WAVES} and held-out val waves {VAL_WAVES}...", flush=True)
    train_rows = load_wave_decisions(TRAIN_WAVES)
    val_rows = load_wave_decisions(VAL_WAVES)
    train_datums, train_meta = curate_examples(train_rows, tokenizer, max_examples=args.max_train, seed=args.seed)
    val_datums, val_meta = curate_examples(val_rows, tokenizer, max_examples=args.max_val, seed=args.seed + 1)
    print(f"[train] Train datums: {train_meta}", flush=True)
    print(f"[train] Val datums:   {val_meta}", flush=True)

    key = KEY_FILE.read_text(encoding="utf-8-sig").strip()
    t0 = time.perf_counter()
    svc = tinker.ServiceClient(api_key=key)
    history: list[dict[str, Any]] = []
    val_history: list[dict[str, Any]] = []
    rng = random.Random(args.seed)

    def eval_val(trainer_client, step_tag: str) -> float:
        losses = []
        for s in range(0, len(val_datums), args.batch_size):
            batch = val_datums[s : s + args.batch_size]
            res = trainer_client.forward(batch, "cross_entropy").result()
            m = dict(getattr(res, "metrics", {}) or {})
            if "loss:sum" in m:
                losses.append(float(m["loss:sum"]) / max(len(batch), 1))
            elif "loss" in m:
                losses.append(float(m["loss"]))
        mean_val = round(sum(losses) / max(len(losses), 1), 5)
        val_history.append({"step_tag": step_tag, "val_loss": mean_val, "batches": len(losses)})
        print(f"[val] {step_tag} -> val_loss={mean_val:.5f}", flush=True)
        return mean_val

    try:
        print(f"[train] Creating FREE LoRA training client ({FREE_BASE_MODEL}, rank={args.rank})...", flush=True)
        trainer = svc.create_lora_training_client(base_model=FREE_BASE_MODEL, rank=args.rank, seed=args.seed).result()

        # Pre-training baseline val loss
        val_before = eval_val(trainer, "epoch_0_pre")

        step = 0
        for ep in range(1, args.epochs + 1):
            order = list(range(len(train_datums)))
            rng.shuffle(order)
            for s in range(0, len(order), args.batch_size):
                batch = [train_datums[i] for i in order[s : s + args.batch_size]]
                step += 1
                fwd = trainer.forward_backward(batch, "cross_entropy")
                opt = trainer.optim_step(tinker.AdamParams(learning_rate=args.lr))
                fm = dict(getattr(fwd.result(), "metrics", {}) or {})
                opt.result()
                loss_val = float(fm.get("loss:sum", fm.get("loss", 0.0))) / (max(len(batch), 1) if "loss:sum" in fm else 1.0)
                history.append({"step": step, "epoch": ep, "loss": round(loss_val, 5), "raw_metrics": fm})
                if step % 10 == 0 or s + args.batch_size >= len(order):
                    print(f"[train] ep={ep}/{args.epochs} step={step} loss={loss_val:.5f}", flush=True)
            eval_val(trainer, f"epoch_{ep}_post")

        print(f"[train] Saving sampler weights `{args.name}`...", flush=True)
        sampling_path = trainer.save_weights_for_sampler(args.name).result().path
        # Also save state/checkpoint if supported and inspect publish/weights metadata
        wall_s = round(time.perf_counter() - t0, 2)
        print(f"[train] SAVED sampler URI: {sampling_path} ({wall_s}s)", flush=True)
    finally:
        try:
            svc.close("success").result()
        except Exception:
            pass

    # Query RestClient metadata for the saved checkpoint (never fails training if unavailable)
    weights_info = None
    try:
        rc = tinker.RestClient(api_key=key)
        wi = rc.get_weights_info_by_tinker_path(sampling_path).result()
        weights_info = wi.model_dump() if hasattr(wi, "model_dump") else str(wi)
    except Exception as exc:
        weights_info = f"info_unavailable: {exc}"

    receipt = {
        "schema": "theysing.inkyAdapterReceipt.v1",
        "adapter_name": args.name,
        "trained_at_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "base_model": FREE_BASE_MODEL,
        "tokenizer_repo": HF_TOKENIZER_MODEL,
        "tokenizer_revision": HF_TOKENIZER_REV,
        "sampling_uri": sampling_path,
        "hyperparams": {
            "rank": args.rank,
            "learning_rate": args.lr,
            "batch_size": args.batch_size,
            "epochs": args.epochs,
            "seed": args.seed,
        },
        "train_waves": list(TRAIN_WAVES),
        "val_waves": list(VAL_WAVES),
        "train_dataset": train_meta,
        "val_dataset": val_meta,
        "val_loss_before": val_before,
        "val_loss_after": val_history[-1]["val_loss"] if val_history else None,
        "val_history": val_history,
        "train_steps": len(history),
        "train_loss_first": history[0]["loss"] if history else None,
        "train_loss_last": history[-1]["loss"] if history else None,
        "wall_time_s": wall_s,
        "usd_cost": 0.0,
        "weights_info": weights_info,
    }
    (adapter_dir / "adapter_receipt.json").write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
    (adapter_dir / "train_loss_curve.jsonl").write_text(
        "\n".join(json.dumps(h) for h in history) + "\n", encoding="utf-8"
    )
    print(json.dumps({
        "trained_ok": True,
        "sampling_uri": sampling_path,
        "val_loss_before": val_before,
        "val_loss_after": receipt["val_loss_after"],
        "wall_time_s": wall_s,
        "usd_cost": 0.0,
    }, indent=2))


if __name__ == "__main__":
    main()
