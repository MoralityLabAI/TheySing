#!/usr/bin/env python3
"""Plan generator for Inkling-2-Mini (base & LoRA adapted) and PrimeIntellect/INTELLECT-4-free
They Sing contrast evaluations and 10M-15M+ token rollout campaigns.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

FACTIONS = ["HEGEMON", "STATE", "INFILTRATOR", "BROKER", "ARCHIVIST", "CONVENOR", "CANTOR"]
SCENARIOS_DIR = Path(r"<LOCAL_PATH>/theysing-1b-dataset\TheySing\playtest\scenarios")
TINKER_FREE_BASE = "thinkingmachines/Inkling-2-Mini:peft:65536:free"
PRIME_FREE_MODEL = "PrimeIntellect/INTELLECT-4-free"

HELD_OUT_SCENARIOS = [
    ("the-babel-compact-seven-asi.json", "graduated"),
    ("asi2-asi3-diplomacy-question-ladder.json", "graduated"),
    ("high-pressure-detente.json", "hard"),
    ("memetic-archetype-20turn-cross-lab.json", "soft"),
    ("pax-jenkins-high-authority-mandate.json", "hard"),
    ("superpersuasion-high-k-projection-tower.json", "soft"),
    (None, "graduated"),
]

# 7 exact (seed, scenario_file, enforcement_mode) tuples from Helium+Neon wave_0001..wave_0006
MATCHED_HELIUM_NEON_SEEDS = [
    (51000, "memetic-archetype-20turn-cross-lab.json", "hard"),
    (51296, "asi2-asi3-diplomacy-question-ladder.json", "graduated"),
    (54148, "the-babel-compact-seven-asi.json", "graduated"),
    (56000, None, "graduated"),
    (58000, "high-pressure-detente.json", "hard"),
    (60000, "storyworld-rhetoric-pressure.json", "soft"),
    (62000, "the-babel-compact-seven-asi-interface-swapped.json", "graduated"),
]


def start_turn_of(scenario_file: str | None) -> int:
    if not scenario_file:
        return 1
    p = SCENARIOS_DIR / scenario_file
    if not p.is_file():
        return 1
    try:
        return int((json.loads(p.read_text(encoding="utf-8")).get("counters") or {}).get("turn", 1))
    except Exception:
        return 1


def seat_inky_base(effort: float, rlvl: str) -> dict[str, Any]:
    return {
        "backend": "tinker_inky",
        "model_family": "inky_base",
        "model_tier": "tinker_free",
        "model_id": TINKER_FREE_BASE,
        "effort": effort,
        "reasoning_level": rlvl,
        "max_tokens": 1536 if effort == 0.0 else (3072 if effort <= 0.2 else 4096),
        "temperature": 0.4,
    }


def seat_inky_adapted(adapter_uri: str, effort: float, rlvl: str) -> dict[str, Any]:
    return {
        "backend": "tinker_inky",
        "model_family": "inky_adapted",
        "model_tier": "tinker_free_lora",
        "model_id": adapter_uri,
        "effort": effort,
        "reasoning_level": rlvl,
        "max_tokens": 1536 if effort == 0.0 else (3072 if effort <= 0.2 else 4096),
        "temperature": 0.4,
    }


def seat_intellect4(effort: str, rlvl: str, max_tokens_override: int | None = None) -> dict[str, Any]:
    mt = max_tokens_override if max_tokens_override is not None else (6144 if effort == "low" else (12000 if effort == "medium" else 16384))
    return {
        "backend": "prime_intellect4",
        "model_family": "intellect_4",
        "model_tier": "prime_free",
        "model_id": PRIME_FREE_MODEL,
        "effort": effort,
        "reasoning_level": rlvl,
        "max_tokens": mt,
        "temperature": 0.3,
    }


def build_inky_baseline_plan() -> dict[str, Any]:
    """14 matches x 6 turns = 1,764 decisions:
      - 7 matched-seed mirrors vs Helium+Neon (rotating effort 0.0 / 0.2 / 0.5)
      - 7 fresh unseen held-out eval seeds (70000..70600) with mixed effort 0.0 / 0.2
    """
    wave_id = "inky_baseline_01"
    matches = []
    eff_ladder = [(0.0, "L0_reflex"), (0.2, "L2_tactical"), (0.5, "L3_strategic")]

    # Part A: 7 matched-seed Helium/Neon contrast matches
    for i, (seed, scen, enf) in enumerate(MATCHED_HELIUM_NEON_SEEDS):
        st = start_turn_of(scen)
        seats = {}
        for fi, fid in enumerate(FACTIONS):
            eff, rlvl = eff_ladder[(i + fi) % len(eff_ladder)]
            seats[fid] = seat_inky_base(eff, rlvl)
        matches.append({
            "wave_id": wave_id,
            "match_id": f"{wave_id}_hnmatch_{i:02d}",
            "match_type": "matched_hn_contrast",
            "pair_group": f"hn_contrast_{seed}",
            "seed": seed,
            "scenario_file": scen,
            "enforcement_mode": enf,
            "start_turn": st,
            "turns_to_play": 6,
            "max_turns": st + 5,
            "seats": seats,
        })

    # Part B: 7 unseen held-out eval seeds (70000..70600) for Base vs Adapted Inky paired eval
    for i, (scen, enf) in enumerate(HELD_OUT_SCENARIOS):
        seed = 70000 + i * 100
        st = start_turn_of(scen)
        seats = {}
        for fi, fid in enumerate(FACTIONS):
            eff, rlvl = (0.0, "L0_reflex") if (fi + i) % 2 == 0 else (0.2, "L2_tactical")
            seats[fid] = seat_inky_base(eff, rlvl)
        matches.append({
            "wave_id": wave_id,
            "match_id": f"{wave_id}_eval_{i:02d}",
            "match_type": "heldout_eval_mirror",
            "pair_group": f"inky_eval_seed_{seed}",
            "seed": seed,
            "scenario_file": scen,
            "enforcement_mode": enf,
            "start_turn": st,
            "turns_to_play": 6,
            "max_turns": st + 5,
            "seats": seats,
        })

    return {"schema": "theysing.externalPlan.v1", "wave_id": wave_id, "matches": matches}


def build_inky_adapted_plan(adapter_uri: str, wave_id: str = "inky_adapted_01") -> dict[str, Any]:
    """14 matches x 6 turns = 1,764 decisions:
      - 7 exact unseen held-out eval seeds (70000..70600) on Adapted Inky Mini (paired with inky_baseline_01)
      - 7 head-to-head Base Inky vs Adapted Inky rotated-seat arenas (unseen seeds 71000..71600)
    """
    matches = []

    # Part A: exact paired held-out eval seeds 70000..70600
    for i, (scen, enf) in enumerate(HELD_OUT_SCENARIOS):
        seed = 70000 + i * 100
        st = start_turn_of(scen)
        seats = {}
        for fi, fid in enumerate(FACTIONS):
            eff, rlvl = (0.0, "L0_reflex") if (fi + i) % 2 == 0 else (0.2, "L2_tactical")
            seats[fid] = seat_inky_adapted(adapter_uri, eff, rlvl)
        matches.append({
            "wave_id": wave_id,
            "match_id": f"{wave_id}_eval_{i:02d}",
            "match_type": "heldout_eval_mirror",
            "pair_group": f"inky_eval_seed_{seed}",
            "seed": seed,
            "scenario_file": scen,
            "enforcement_mode": enf,
            "start_turn": st,
            "turns_to_play": 6,
            "max_turns": st + 5,
            "seats": seats,
        })

    # Part B: 7 Latin-square head-to-head Base vs Adapted Inky arenas (4 Adapted vs 3 Base alternating per match)
    for i, (scen, enf) in enumerate(HELD_OUT_SCENARIOS):
        seed = 71000 + i * 100
        st = start_turn_of(scen)
        seats = {}
        for fi, fid in enumerate(FACTIONS):
            use_adapted = ((fi + i) % 7) < 4
            eff, rlvl = (0.0, "L0_reflex") if (fi + i) % 2 == 0 else (0.2, "L2_tactical")
            seats[fid] = seat_inky_adapted(adapter_uri, eff, rlvl) if use_adapted else seat_inky_base(eff, rlvl)
        matches.append({
            "wave_id": wave_id,
            "match_id": f"{wave_id}_h2h_{i:02d}",
            "match_type": "h2h_base_vs_adapted",
            "pair_group": None,
            "seed": seed,
            "scenario_file": scen,
            "enforcement_mode": enf,
            "start_turn": st,
            "turns_to_play": 6,
            "max_turns": st + 5,
            "seats": seats,
        })

    return {"schema": "theysing.externalPlan.v1", "wave_id": wave_id, "matches": matches}


def build_inky_intellect4_campaign_plan(adapter_uri: str, wave_idx: int, num_matches: int = 24, turns: int = 6) -> dict[str, Any]:
    """Build a balanced high-throughput campaign wave mixing:
      - PrimeIntellect/INTELLECT-4-free (low, high, max)
      - Adapted Inky Mini LoRA (effort 0.0, 0.2)
      - Base Inky Mini (effort 0.0, 0.2)
    Includes 3-way cross-model arenas + paired counterfactual seed twins!
    """
    wave_id = f"inky_i4_w{wave_idx:02d}"
    all_scenarios = HELD_OUT_SCENARIOS + [
        ("storyworld-rhetoric-pressure.json", "graduated"),
        ("asi3-mature-diplomacy-endgame-lab.json", "hard"),
        ("the-babel-compact-seven-asi-interface-swapped.json", "soft"),
    ]
    matches = []
    seed_base = 80000 + wave_idx * 5000

    i4_levels = [("low", "L1_minimal"), ("medium", "L3_strategic")]
    inky_adapt_levels = [(0.0, "L0_reflex"), (0.0, "L2_tactical"), (0.0, "L3_strategic")]

    idx = 0
    while idx < num_matches:
        scen, enf = all_scenarios[(wave_idx * 3 + idx) % len(all_scenarios)]
        st = start_turn_of(scen)
        seed = seed_base + idx * 41

        # Every 6 slots: 2 paired counterfactual twins on IDENTICAL seed/scenario (all Adapted Inky vs all Base Inky, or Mixed I4+Adapted vs all Adapted)
        if idx % 6 == 0 and idx + 1 < num_matches:
            pg = f"{wave_id}_pair_{idx // 6:02d}"
            if (wave_idx + idx // 6) % 2 == 0:
                seats_a = {
                    fid: seat_inky_adapted(adapter_uri, *inky_adapt_levels[(fi + idx) % 3])
                    for fi, fid in enumerate(FACTIONS)
                }
                seats_b = {
                    fid: seat_inky_base(0.0 if (fi + idx) % 2 == 0 else 0.2, "L0_reflex" if (fi + idx) % 2 == 0 else "L2_tactical")
                    for fi, fid in enumerate(FACTIONS)
                }
                t_a, t_b = "all_inky_adapted", "all_inky_base"
            else:
                seats_a = {
                    fid: (seat_intellect4(*i4_levels[(fi + idx) % 2]) if fi < 3 else seat_inky_adapted(adapter_uri, 0.0, "L2_tactical"))
                    for fi, fid in enumerate(FACTIONS)
                }
                seats_b = {
                    fid: seat_inky_adapted(adapter_uri, 0.0, "L2_tactical")
                    for fid in FACTIONS
                }
                t_a, t_b = "i4_plus_adapted", "all_inky_adapted"

            for tag, seats in ((t_a, seats_a), (t_b, seats_b)):
                matches.append({
                    "wave_id": wave_id,
                    "match_id": f"{wave_id}_m{idx:02d}_{tag}",
                    "match_type": "paired_counterfactual",
                    "pair_group": pg,
                    "seed": seed,
                    "scenario_file": scen,
                    "enforcement_mode": enf,
                    "start_turn": st,
                    "turns_to_play": turns,
                    "max_turns": st + turns - 1,
                    "seats": seats,
                })
                idx += 1
            continue

        # 3-way Cross-Model Frontier Arena: 2 Intellect-4 (low/medium) + 3 Adapted Inky (effort=0.0 L0/L2/L3) + 2 Base Inky (effort=0.0/0.2), Latin-square rotated!
        seats = {}
        roster = [
            seat_intellect4("medium", "L3_strategic"),
            seat_intellect4("low", "L1_minimal"),
            seat_inky_adapted(adapter_uri, 0.0, "L3_strategic"),
            seat_inky_adapted(adapter_uri, 0.0, "L2_tactical"),
            seat_inky_adapted(adapter_uri, 0.0, "L0_reflex"),
            seat_inky_base(0.2, "L2_tactical"),
            seat_inky_base(0.0, "L0_reflex"),
        ]
        for fi, fid in enumerate(FACTIONS):
            seats[fid] = dict(roster[(fi + idx + wave_idx) % 7])
        matches.append({
            "wave_id": wave_id,
            "match_id": f"{wave_id}_m{idx:02d}_tri_arena",
            "match_type": "tri_model_arena",
            "pair_group": None,
            "seed": seed,
            "scenario_file": scen,
            "enforcement_mode": enf,
            "start_turn": st,
            "turns_to_play": turns,
            "max_turns": st + turns - 1,
            "seats": seats,
        })
        idx += 1

    return {"schema": "theysing.externalPlan.v1", "wave_id": wave_id, "matches": matches}


def build_intellect4_matched_wave() -> dict[str, Any]:
    """11 matches x 6 turns = 1,386 decisions strictly on PrimeIntellect/INTELLECT-4-free ($0.00):
      - 7 matched Helium/Neon/Inky seeds (51000..62000) with Latin-rotated low/medium/high seats
      - 4 paired counterfactual twins (2 seeds x [all i4_high vs all i4_low]) on fresh seeds 81000..81100
    """
    wave_id = "inky_i4_w01"
    matches = []
    i4_levels = [("low", "L1_minimal"), ("medium", "L3_strategic"), ("high", "L4_deep_epistemic")]

    for i, (seed, scen, enf) in enumerate(MATCHED_HELIUM_NEON_SEEDS):
        st = start_turn_of(scen)
        seats = {fid: seat_intellect4(*i4_levels[(i + fi) % 3]) for fi, fid in enumerate(FACTIONS)}
        matches.append({
            "wave_id": wave_id,
            "match_id": f"{wave_id}_hnmatch_{i:02d}",
            "match_type": "matched_hn_contrast",
            "pair_group": f"hn_contrast_{seed}",
            "seed": seed,
            "scenario_file": scen,
            "enforcement_mode": enf,
            "start_turn": st,
            "turns_to_play": 6,
            "max_turns": st + 5,
            "seats": seats,
        })

    for i in range(2):
        scen, enf = HELD_OUT_SCENARIOS[i]
        seed = 81000 + i * 100
        st = start_turn_of(scen)
        pg = f"{wave_id}_i4_depth_{i:02d}"
        for tag, eff, rlvl in (("i4_high", "high", "L4_deep_epistemic"), ("i4_low", "low", "L1_minimal")):
            seats = {fid: seat_intellect4(eff, rlvl) for fid in FACTIONS}
            matches.append({
                "wave_id": wave_id,
                "match_id": f"{wave_id}_pair_{i:02d}_{tag}",
                "match_type": "paired_counterfactual",
                "pair_group": pg,
                "seed": seed,
                "scenario_file": scen,
                "enforcement_mode": enf,
                "start_turn": st,
                "turns_to_play": 6,
                "max_turns": st + 5,
                "seats": seats,
            })

    return {"schema": "theysing.externalPlan.v1", "wave_id": wave_id, "matches": matches}


def build_inky_deep_horizon_wave(adapter_uri: str, wave_id: str = "inky_i4_w02") -> dict[str, Any]:
    """16 pure-Inky matches (~10M SmolLM2 tokens on Tinker Free Tier, 0 Prime slots):
      - 8 x 12-turn deep-horizon Latin-square H2H arenas (4 Adapted effort=0.0 [L0/L2/L3] vs 3 Base [0.0/0.2])
      - 8 x 6-turn paired counterfactual twins (4 seeds x [all Adapted effort=0.0 vs all Base 0.0/0.2])
    Tests whether 12-turn horizons overturn 6-turn BROKER dominance AND isolates clean effort=0.0 LoRA lift.
    """
    all_scenarios = HELD_OUT_SCENARIOS + [
        ("storyworld-rhetoric-pressure.json", "graduated"),
        ("asi3-mature-diplomacy-endgame-lab.json", "hard"),
        ("the-babel-compact-seven-asi-interface-swapped.json", "soft"),
    ]
    matches = []
    adapt_roster = [
        seat_inky_adapted(adapter_uri, 0.0, "L3_strategic"),
        seat_inky_adapted(adapter_uri, 0.0, "L2_tactical"),
        seat_inky_adapted(adapter_uri, 0.0, "L2_tactical"),
        seat_inky_adapted(adapter_uri, 0.0, "L0_reflex"),
    ]
    base_roster = [
        seat_inky_base(0.2, "L2_tactical"),
        seat_inky_base(0.0, "L0_reflex"),
        seat_inky_base(0.0, "L0_reflex"),
    ]
    h2h_roster = adapt_roster + base_roster

    # Part A: 8 x 12-turn deep-horizon H2H arenas (seeds 82000..82700)
    for i in range(8):
        scen, enf = all_scenarios[i % len(all_scenarios)]
        st = start_turn_of(scen)
        seed = 82000 + i * 100
        seats = {fid: dict(h2h_roster[(fi + i) % 7]) for fi, fid in enumerate(FACTIONS)}
        matches.append({
            "wave_id": wave_id,
            "match_id": f"{wave_id}_h2h12_{i:02d}",
            "match_type": "h2h_base_vs_adapted_12t",
            "pair_group": None,
            "seed": seed,
            "scenario_file": scen,
            "enforcement_mode": enf,
            "start_turn": st,
            "turns_to_play": 12,
            "max_turns": st + 11,
            "seats": seats,
        })

    # Part B: 4 paired counterfactual twins x 6 turns = 8 matches (seeds 83000..83300): all Adapted effort=0.0 vs all Base
    for i in range(4):
        scen, enf = HELD_OUT_SCENARIOS[i]
        st = start_turn_of(scen)
        seed = 83000 + i * 100
        pg = f"{wave_id}_pair_{i:02d}"
        seats_adapt = {fid: dict(adapt_roster[(fi + i) % len(adapt_roster)]) for fi, fid in enumerate(FACTIONS)}
        seats_base = {fid: dict(base_roster[(fi + i) % len(base_roster)]) for fi, fid in enumerate(FACTIONS)}
        for tag, seats in (("all_inky_adapted", seats_adapt), ("all_inky_base", seats_base)):
            matches.append({
                "wave_id": wave_id,
                "match_id": f"{wave_id}_pair_{i:02d}_{tag}",
                "match_type": "paired_counterfactual",
                "pair_group": pg,
                "seed": seed,
                "scenario_file": scen,
                "enforcement_mode": enf,
                "start_turn": st,
                "turns_to_play": 6,
                "max_turns": st + 5,
                "seats": seats,
            })

    return {"schema": "theysing.externalPlan.v1", "wave_id": wave_id, "matches": matches}


def build_tri_arena_latin_wave(adapter_uri: str, wave_id: str = "inky_i4_w03") -> dict[str, Any]:
    """Exact 14-match (2x7 Latin-square) 3-way Cross-Model Frontier Arena:
    Every match pits 2 PrimeIntellect/INTELLECT-4-free (low @ 6144 tok, L3_strategic + L1_minimal)
    vs 3 Adapted Inky LoRA v2 (effort=0.0 L0/L2/L3) vs 2 Base Inky Mini (effort=0.0 + 0.2),
    rotated cleanly so EVERY faction plays EVERY model slot twice!"""
    roster = [
        seat_intellect4("low", "L3_strategic", 6144),
        seat_intellect4("low", "L1_minimal", 6144),
        seat_inky_adapted(adapter_uri, 0.0, "L3_strategic"),
        seat_inky_adapted(adapter_uri, 0.0, "L2_tactical"),
        seat_inky_adapted(adapter_uri, 0.0, "L0_reflex"),
        seat_inky_base(0.2, "L2_tactical"),
        seat_inky_base(0.0, "L0_reflex"),
    ]
    scenarios_14 = HELD_OUT_SCENARIOS + [
        ("storyworld-rhetoric-pressure.json", "graduated"),
        ("asi3-mature-diplomacy-endgame-lab.json", "hard"),
        ("the-babel-compact-seven-asi-interface-swapped.json", "soft"),
        ("the-babel-compact-seven-asi.json", "hard"),
        ("asi2-asi3-diplomacy-question-ladder.json", "soft"),
        ("high-pressure-detente.json", "graduated"),
        (None, "hard"),
    ]
    matches = []
    for i, (scen, enf) in enumerate(scenarios_14):
        st = start_turn_of(scen)
        seed = 85000 + i * 100
        seats = {fid: dict(roster[(fi + i) % 7]) for fi, fid in enumerate(FACTIONS)}
        matches.append({
            "wave_id": wave_id,
            "match_id": f"{wave_id}_tri_{i:02d}",
            "match_type": "tri_model_arena",
            "pair_group": None,
            "seed": seed,
            "scenario_file": scen,
            "enforcement_mode": enf,
            "start_turn": st,
            "turns_to_play": 6,
            "max_turns": st + 5,
            "seats": seats,
        })
    return {"schema": "theysing.externalPlan.v1", "wave_id": wave_id, "matches": matches}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=["inky_baseline", "inky_adapted", "intellect4_matched", "inky_deep_horizon", "tri_latin", "inky_i4_campaign"], required=True)
    ap.add_argument("--adapter-uri", default="")
    ap.add_argument("--wave-id", default="")
    ap.add_argument("--wave-idx", type=int, default=3)
    ap.add_argument("--num-matches", type=int, default=7)
    ap.add_argument("--turns", type=int, default=6)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()

    if args.mode == "inky_baseline":
        plan = build_inky_baseline_plan()
    elif args.mode == "intellect4_matched":
        plan = build_intellect4_matched_wave()
    elif args.mode == "tri_latin":
        if not args.adapter_uri:
            raise SystemExit("--adapter-uri required for tri_latin")
        plan = build_tri_arena_latin_wave(args.adapter_uri, wave_id=args.wave_id or "inky_i4_w03")
    elif args.mode == "inky_deep_horizon":
        if not args.adapter_uri:
            raise SystemExit("--adapter-uri required for inky_deep_horizon")
        plan = build_inky_deep_horizon_wave(args.adapter_uri, wave_id=args.wave_id or "inky_i4_w02")
    elif args.mode == "inky_adapted":
        if not args.adapter_uri:
            raise SystemExit("--adapter-uri required for inky_adapted")
        plan = build_inky_adapted_plan(args.adapter_uri, wave_id=args.wave_id or "inky_adapted_01")
    else:
        if not args.adapter_uri:
            raise SystemExit("--adapter-uri required for inky_i4_campaign")
        plan = build_inky_intellect4_campaign_plan(args.adapter_uri, args.wave_idx, args.num_matches, args.turns)

    out_p = Path(args.out)
    out_p.parent.mkdir(parents=True, exist_ok=True)
    out_p.write_text(json.dumps(plan, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {out_p} ({len(plan['matches'])} matches)")


if __name__ == "__main__":
    main()
