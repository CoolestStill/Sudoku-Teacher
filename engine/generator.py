"""Sudoku puzzle generator and verified puzzle bank manager."""

from __future__ import annotations

import json
import os
import random
from typing import Dict, List, Optional

from engine.solver import count_solutions, grade_puzzle, solve_backtrack


DIFFICULTIES = ("beginner", "easy", "medium", "hard", "expert", "master")


def generate_full_grid(seed: Optional[int] = None) -> List[int]:
    rng = random.Random(seed)
    sol = solve_backtrack([0] * 81, randomize=True, rng=rng)
    if sol is None:
        raise RuntimeError("Failed to generate full Sudoku grid")
    return sol


def dig_puzzle(
    solution: List[int],
    target_min_clues: int = 22,
    symmetric: bool = True,
    seed: Optional[int] = None,
) -> List[int]:
    rng = random.Random(seed)
    grid = list(solution)
    clues = 81

    if symmetric:
        pairs = []
        seen = set()
        for idx in range(81):
            if idx in seen:
                continue
            sym = 80 - idx
            seen.add(idx)
            seen.add(sym)
            pairs.append((idx,) if idx == sym else (idx, sym))
        rng.shuffle(pairs)
        for pair in pairs:
            if clues <= target_min_clues:
                break
            saved = [(i, grid[i]) for i in pair]
            for i in pair:
                grid[i] = 0
            if count_solutions(grid, limit=2) == 1:
                clues -= len(pair)
            else:
                for i, val in saved:
                    grid[i] = val
    else:
        indices = list(range(81))
        rng.shuffle(indices)
        for idx in indices:
            if clues <= target_min_clues:
                break
            saved_val = grid[idx]
            grid[idx] = 0
            if count_solutions(grid, limit=2) == 1:
                clues -= 1
            else:
                grid[idx] = saved_val

    return grid


def generate_puzzle_for_difficulty(
    difficulty: str, max_attempts: int = 40, seed: Optional[int] = None
) -> Optional[Dict[str, object]]:
    """Attempt to generate and logically verify a puzzle matching `difficulty`."""
    rng = random.Random(seed)
    clue_targets = {
        "beginner": 40,
        "easy": 34,
        "medium": 28,
        "hard": 24,
        "expert": 20,
        "master": 17,
    }
    target_clues = clue_targets.get(difficulty, 26)

    for _ in range(max_attempts):
        sol = generate_full_grid(seed=rng.randint(0, 10**9))
        grid = dig_puzzle(
            sol,
            target_min_clues=target_clues,
            symmetric=True,
            seed=rng.randint(0, 10**9),
        )
        info = grade_puzzle(grid)
        if not info.get("valid") or not info.get("solved_logically"):
            continue
        if info["difficulty"] == difficulty:
            return {
                "puzzle": "".join(map(str, grid)),
                "solution": "".join(map(str, sol)),
                "difficulty": difficulty,
                "max_tier": info["max_tier"],
                "techniques_used": info["techniques_used"],
                "steps_count": info["steps_count"],
                "clues": sum(1 for v in grid if v != 0),
            }
    return None


def load_puzzle_bank(bank_path: str) -> Dict[str, List[Dict[str, object]]]:
    if not os.path.exists(bank_path):
        return {d: [] for d in DIFFICULTIES}
    with open(bank_path, "r", encoding="utf-8") as f:
        data = json.load(f)
    for d in DIFFICULTIES:
        data.setdefault(d, [])
    return data


def get_puzzle(
    difficulty: str,
    bank_path: Optional[str] = None,
    prefer_live: bool = False,
) -> Dict[str, object]:
    """Return a verified puzzle for the requested difficulty."""
    if difficulty not in DIFFICULTIES:
        difficulty = "medium"

    if not prefer_live and bank_path and os.path.exists(bank_path):
        bank = load_puzzle_bank(bank_path)
        entries = bank.get(difficulty, [])
        if entries:
            chosen = random.choice(entries)
            return dict(chosen)

    # Try live generation (fast for beginner/easy/medium, fallback to bank for expert/master)
    attempts = 30 if difficulty in ("beginner", "easy", "medium") else 25
    generated = generate_puzzle_for_difficulty(difficulty, max_attempts=attempts)
    if generated is not None:
        return generated

    if bank_path and os.path.exists(bank_path):
        bank = load_puzzle_bank(bank_path)
        entries = bank.get(difficulty, [])
        if entries:
            return dict(random.choice(entries))

    # Last resort: return any valid logical puzzle
    sol = generate_full_grid()
    grid = dig_puzzle(sol, target_min_clues=32)
    info = grade_puzzle(grid)
    return {
        "puzzle": "".join(map(str, grid)),
        "solution": "".join(map(str, sol)),
        "difficulty": info.get("difficulty", difficulty),
        "max_tier": info.get("max_tier", 1),
        "techniques_used": info.get("techniques_used", {}),
        "steps_count": info.get("steps_count", 0),
        "clues": sum(1 for v in grid if v != 0),
    }
