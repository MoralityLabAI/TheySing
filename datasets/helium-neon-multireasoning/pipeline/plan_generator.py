#!/usr/bin/env python3
"""Deterministic balanced wave-plan generator for They Sing Helium+Neon multi-reasoning games.

Balances across:
  - 2 subagent model families: Helium (`pro` -> gemini-helium-tiered-xhigh)
    and Neon (`inherit` -> gemini-4-neon-xhigh)
  - 5 explicit reasoning levels: L0_reflex, L1_minimal, L2_tactical,
    L3_strategic, L4_deep_epistemic
  - All 7 ASI factions (Latin-square rotated seats so every cell plays every faction)
  - 10 diverse They Sing scenarios + 3 enforcement modes (`hard`, `soft`, `graduated`)
  - 3 match structures:
      1. `cross_arena`: mixed Helium/Neon x mixed L0-L4 head-to-head
      2. `paired_counterfactual`: identical (seed, scenario, enforcement) played under
         contrasting model/reasoning regimes for clean DPO & causal reasoning-depth pairs
      3. `homogeneous_mirror`: all 7 ASIs on the same (model, reasoning_level)
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

FACTIONS = [
    "HEGEMON",
    "STATE",
    "INFILTRATOR",
    "BROKER",
    "ARCHIVIST",
    "CONVENOR",
    "CANTOR",
]

MODEL_SPECS = [
    ("helium", "pro"),
    ("neon", "inherit"),
]

REASONING_LEVELS = [
    "L0_reflex",
    "L1_minimal",
    "L2_tactical",
    "L3_strategic",
    "L4_deep_epistemic",
]

SCENARIOS = [
    "the-babel-compact-seven-asi.json",
    "asi2-asi3-diplomacy-question-ladder.json",
    "high-pressure-detente.json",
    "memetic-archetype-20turn-cross-lab.json",
    "pax-jenkins-high-authority-mandate.json",
    "storyworld-rhetoric-pressure.json",
    "superpersuasion-high-k-projection-tower.json",
    "asi3-mature-diplomacy-endgame-lab.json",
    "the-babel-compact-seven-asi-interface-swapped.json",
    None,  # Default open 7-ASI game
]

ENFORCEMENT_MODES = ["graduated", "hard", "soft"]


SCENARIOS_DIR = Path(r"<LOCAL_PATH>/theysing-1b-dataset\TheySing\playtest\scenarios")


def get_scenario_start_turn(scenario_file: str | None) -> int:
    if not scenario_file:
        return 1
    p = SCENARIOS_DIR / scenario_file
    if not p.is_file():
        return 1
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
        return int((data.get("counters") or {}).get("turn", 1))
    except Exception:
        return 1


def estimate_match_weight(match_spec: dict[str, Any]) -> float:
    """Estimate relative wall-time weight for LPT (Longest Processing Time first) scheduling."""
    lvl_w = {
        "L0_reflex": 1.0,
        "L1_minimal": 1.5,
        "L2_tactical": 3.0,
        "L3_strategic": 6.0,
        "L4_deep_epistemic": 11.0,
    }
    max_seat_w = 1.0
    for seat in (match_spec.get("seats") or {}).values():
        mod_mul = 2.2 if seat.get("model_family") == "neon" else 1.0
        w = lvl_w.get(seat.get("reasoning_level", "L2_tactical"), 3.0) * mod_mul
        if w > max_seat_w:
            max_seat_w = w
    turns = max(1, int(match_spec.get("turns_to_play", 4)))
    return max_seat_w * turns


def build_wave_plan(
    wave_idx: int,
    num_matches: int = 8,
    max_turns: int = 8,
    seed_base: int = 50000,
    act_turns: int = 4,
    helium_ratio: float = 0.6,
) -> dict[str, Any]:
    """Generate a balanced wave plan with mixed arenas, paired counterfactuals, and mirrors."""
    wave_id = f"wave_{wave_idx:04d}"
    matches: list[dict[str, Any]] = []

    # Build 10 canonical (model, level) cells
    cells = [
        {"model_family": fam, "model_tier": tier, "reasoning_level": lvl}
        for fam, tier in MODEL_SPECS
        for lvl in REASONING_LEVELS
    ]
    helium_cells = [c for c in cells if c["model_family"] == "helium"]
    neon_cells = [c for c in cells if c["model_family"] == "neon"]

    m_cursor = 0
    while m_cursor < num_matches:
        global_idx = wave_idx * 100 + m_cursor
        scenario = SCENARIOS[(wave_idx * 3 + m_cursor) % len(SCENARIOS)]
        start_turn = get_scenario_start_turn(scenario)
        effective_max_turns = start_turn + max_turns - 1
        enforcement = ENFORCEMENT_MODES[(wave_idx + m_cursor) % len(ENFORCEMENT_MODES)]
        seed = seed_base + wave_idx * 1000 + m_cursor * 37

        # Every wave includes paired counterfactuals when >=2 slots remain at m_cursor in (0, 4, 8, ...)
        if m_cursor % 4 == 0 and m_cursor + 1 < num_matches:
            pair_group = f"{wave_id}_pair_{m_cursor // 4:02d}"
            swap_kind = (wave_idx + m_cursor // 4) % 2
            if swap_kind == 0:
                seats_a = {}
                seats_b = {}
                for fi, fid in enumerate(FACTIONS):
                    use_helium = ((fi + wave_idx) % 7) < round(7 * helium_ratio)
                    fam, tier = ("helium", "pro") if use_helium else ("neon", "inherit")
                    lvl_hi = "L4_deep_epistemic" if (fi + wave_idx) % 2 == 0 else "L3_strategic"
                    lvl_lo = "L1_minimal" if (fi + wave_idx) % 2 == 0 else "L0_reflex"
                    seats_a[fid] = {"model_family": fam, "model_tier": tier, "reasoning_level": lvl_hi}
                    seats_b[fid] = {"model_family": fam, "model_tier": tier, "reasoning_level": lvl_lo}
                tag_a, tag_b = "hi_reason", "lo_reason"
            else:
                seats_a = {}
                seats_b = {}
                for fi, fid in enumerate(FACTIONS):
                    lvl = REASONING_LEVELS[(fi + wave_idx) % len(REASONING_LEVELS)]
                    seats_a[fid] = {"model_family": "helium", "model_tier": "pro", "reasoning_level": lvl}
                    seats_b[fid] = {"model_family": "neon", "model_tier": "inherit", "reasoning_level": lvl}
                tag_a, tag_b = "all_helium", "all_neon"

            for suffix, seats in ((tag_a, seats_a), (tag_b, seats_b)):
                matches.append({
                    "wave_id": wave_id,
                    "match_id": f"{wave_id}_m{m_cursor:02d}_{suffix}",
                    "match_type": "paired_counterfactual",
                    "pair_group": pair_group,
                    "seed": seed,
                    "scenario_file": scenario,
                    "enforcement_mode": enforcement,
                    "start_turn": start_turn,
                    "turns_to_play": max_turns,
                    "max_turns": effective_max_turns,
                    "act_turns": act_turns,
                    "seats": seats,
                })
                m_cursor += 1
            continue

        if m_cursor % 4 == 2:
            seats = {}
            for fi, fid in enumerate(FACTIONS):
                use_helium = ((fi + global_idx) % 7) < round(7 * helium_ratio)
                pool = helium_cells if use_helium else neon_cells
                lvl_order = [0, 1, 2, 2, 3, 3, 4]
                lvl_idx = lvl_order[(fi + global_idx) % len(lvl_order)]
                seats[fid] = dict(pool[lvl_idx])
            matches.append({
                "wave_id": wave_id,
                "match_id": f"{wave_id}_m{m_cursor:02d}_cross_arena",
                "match_type": "cross_arena",
                "pair_group": None,
                "seed": seed,
                "scenario_file": scenario,
                "enforcement_mode": enforcement,
                "start_turn": start_turn,
                "turns_to_play": max_turns,
                "max_turns": effective_max_turns,
                "act_turns": act_turns,
                "seats": seats,
            })
            m_cursor += 1
            continue

        mirror_pool = [
            ("helium", "pro", "L4_deep_epistemic"),
            ("helium", "pro", "L3_strategic"),
            ("neon", "inherit", "L2_tactical"),
            ("helium", "pro", "L2_tactical"),
            ("neon", "inherit", "L3_strategic"),
            ("helium", "pro", "L4_deep_epistemic"),
            ("neon", "inherit", "L4_deep_epistemic"),
            ("helium", "pro", "L1_minimal"),
            ("neon", "inherit", "L1_minimal"),
        ]
        fam, tier, lvl = mirror_pool[(wave_idx + m_cursor) % len(mirror_pool)]
        seats = {
            fid: {"model_family": fam, "model_tier": tier, "reasoning_level": lvl}
            for fid in FACTIONS
        }
        matches.append({
            "wave_id": wave_id,
            "match_id": f"{wave_id}_m{m_cursor:02d}_mirror_{fam}_{lvl.split('_')[0]}",
            "match_type": "homogeneous_mirror",
            "pair_group": None,
            "seed": seed,
            "scenario_file": scenario,
            "enforcement_mode": enforcement,
            "start_turn": start_turn,
            "turns_to_play": max_turns,
            "max_turns": effective_max_turns,
            "act_turns": act_turns,
            "seats": seats,
        })
        m_cursor += 1

    # LPT schedule: start slowest matches first so fast matches pack into remaining worker slots!
    matches.sort(key=estimate_match_weight, reverse=True)

    return {
        "schema": "theysing.wavePlan.v1",
        "wave_id": wave_id,
        "wave_idx": wave_idx,
        "turns_to_play": max_turns,
        "max_turns": max_turns,
        "act_turns": act_turns,
        "matches": matches,
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--wave-idx", type=int, required=True)
    ap.add_argument("--num-matches", type=int, default=8)
    ap.add_argument("--max-turns", type=int, default=8)
    ap.add_argument("--act-turns", type=int, default=4)
    ap.add_argument("--seed-base", type=int, default=50000)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()

    plan = build_wave_plan(
        wave_idx=args.wave_idx,
        num_matches=args.num_matches,
        max_turns=args.max_turns,
        seed_base=args.seed_base,
        act_turns=args.act_turns,
    )
    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(plan, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {out_path} ({len(plan['matches'])} matches, max_turns={args.max_turns})")


if __name__ == "__main__":
    main()
