"""Script to generate and verify puzzles across all difficulties into storage/puzzles.json,
and harvest real mid-solve board snapshots for curriculum lessons & exercises."""

import json
import os
import random
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from engine.board import Board
from engine.generator import DIFFICULTIES, dig_puzzle, generate_full_grid
from engine.solver import find_first_logical_step, grade_puzzle


def verify_step_safe(board: Board, solution: list[int], step_dict: dict) -> bool:
    for p in step_dict.get("placements", []):
        if solution[p["cell"]] != p["digit"]:
            return False
    for e in step_dict.get("eliminations", []):
        if solution[e["cell"]] in e["digits"]:
            return False
    return True


def main() -> None:
    rng = random.Random(42)
    bank = {d: [] for d in DIFFICULTIES}
    seen_puzzles = set()
    snapshots = {}  # technique_id -> list of {grid, candidates, solution, step}

    target_per_diff = {
        "beginner": 6,
        "easy": 6,
        "medium": 6,
        "hard": 6,
        "expert": 5,
        "master": 4,
    }

    t0 = time.time()
    attempts = 0
    while any(len(bank[d]) < target_per_diff[d] for d in DIFFICULTIES) and attempts < 800:
        attempts += 1
        # Bias clue count toward what we still need
        needed = [d for d in DIFFICULTIES if len(bank[d]) < target_per_diff[d]]
        pick = needed[-1]  # prioritize harder diffs first
        clue_map = {
            "beginner": 41,
            "easy": 35,
            "medium": 28,
            "hard": 24,
            "expert": 20,
            "master": 17,
        }
        sol = generate_full_grid(seed=rng.randint(0, 10**9))
        grid = dig_puzzle(
            sol,
            target_min_clues=clue_map[pick],
            symmetric=(attempts % 3 != 0),
            seed=rng.randint(0, 10**9),
        )
        pstr = "".join(map(str, grid))
        if pstr in seen_puzzles:
            continue

        board = Board(grid=grid)
        sim = board.clone()
        steps = []
        max_used_tier = 0
        techs = {}
        unsafe = False

        for _ in range(500):
            if sim.is_solved():
                break
            step = find_first_logical_step(sim, max_tier=5)
            if step is None:
                break
            sdict = step.to_dict()
            if not verify_step_safe(sim, sol, sdict):
                print(f"CRITICAL SAFETY BUG in {step.technique_id}: {sdict}")
                unsafe = True
                break
            if step.technique_id not in snapshots:
                snapshots[step.technique_id] = []
            if len(snapshots[step.technique_id]) < 4:
                snapshots[step.technique_id].append(
                    {
                        "state": sim.to_state_dict(),
                        "solution": sol,
                        "step": sdict,
                    }
                )
            sim.apply_hint(sdict)
            steps.append(step)
            if step.tier > max_used_tier:
                max_used_tier = step.tier
            techs[step.technique_id] = techs.get(step.technique_id, 0) + 1

        if unsafe or not sim.is_solved():
            continue

        info = grade_puzzle(grid)
        diff = info["difficulty"]
        if len(bank[diff]) < target_per_diff[diff]:
            seen_puzzles.add(pstr)
            bank[diff].append(
                {
                    "puzzle": pstr,
                    "solution": "".join(map(str, sol)),
                    "difficulty": diff,
                    "max_tier": info["max_tier"],
                    "techniques_used": info["techniques_used"],
                    "steps_count": info["steps_count"],
                    "clues": sum(1 for v in grid if v != 0),
                }
            )
        if attempts % 50 == 0:
            counts = {d: len(bank[d]) for d in DIFFICULTIES}
            print(f"[{time.time()-t0:.1f}s] attempts={attempts} bank={counts} techs={len(snapshots)}")

    os.makedirs("storage", exist_ok=True)
    with open("storage/puzzles.json", "w", encoding="utf-8") as f:
        json.dump(bank, f, indent=2)
    with open("storage/harvested_snapshots.json", "w", encoding="utf-8") as f:
        json.dump(snapshots, f, indent=2)

    print("DONE in", round(time.time() - t0, 2), "s")
    print("Bank counts:", {d: len(bank[d]) for d in DIFFICULTIES})
    print("Harvested techniques:", sorted(snapshots.keys()))


if __name__ == "__main__":
    main()
