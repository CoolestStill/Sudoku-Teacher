"""Logical human-style Sudoku solver, multi-technique hint finder, and exact uniqueness verifier."""

from __future__ import annotations

import random
from typing import Callable, Dict, List, Optional, Tuple

from engine.board import Board
from engine.techniques.tier1_basics import (
    detect_full_house,
    detect_hidden_single,
    detect_naked_single,
)
from engine.techniques.tier2_subsets import (
    detect_box_line_reduction,
    detect_hidden_subsets,
    detect_naked_subsets,
    detect_pointing,
)
from engine.techniques.tier3_fish import (
    detect_empty_rectangle,
    detect_fish,
    detect_skyscraper,
    detect_two_string_kite,
)
from engine.techniques.tier4_wings_ur import (
    detect_unique_rectangles,
    detect_w_wing,
    detect_xy_wing,
    detect_xyz_wing,
)
from engine.techniques.tier5_chains import (
    detect_aic,
    detect_bug_plus_one,
    detect_simple_coloring,
    detect_x_chain,
    detect_xy_chain,
)
from engine.types import HintStep


DetectorEntry = Tuple[str, int, Callable[[Board], List[HintStep]]]

TECHNIQUE_DETECTORS: List[DetectorEntry] = [
    ("full_house", 1, detect_full_house),
    ("naked_single", 1, detect_naked_single),
    ("hidden_single", 1, detect_hidden_single),
    ("pointing", 2, detect_pointing),
    ("box_line_reduction", 2, detect_box_line_reduction),
    ("naked_pair", 2, lambda b: detect_naked_subsets(b, 2)),
    ("hidden_pair", 2, lambda b: detect_hidden_subsets(b, 2)),
    ("naked_triple", 2, lambda b: detect_naked_subsets(b, 3)),
    ("hidden_triple", 2, lambda b: detect_hidden_subsets(b, 3)),
    ("naked_quad", 2, lambda b: detect_naked_subsets(b, 4)),
    ("hidden_quad", 2, lambda b: detect_hidden_subsets(b, 4)),
    ("x_wing", 3, lambda b: detect_fish(b, 2)),
    ("skyscraper", 3, detect_skyscraper),
    ("two_string_kite", 3, detect_two_string_kite),
    ("empty_rectangle", 3, detect_empty_rectangle),
    ("swordfish", 3, lambda b: detect_fish(b, 3)),
    ("jellyfish", 3, lambda b: detect_fish(b, 4)),
    ("xy_wing", 4, detect_xy_wing),
    ("xyz_wing", 4, detect_xyz_wing),
    ("w_wing", 4, detect_w_wing),
    ("unique_rectangle", 4, detect_unique_rectangles),
    ("bug_plus_one", 5, detect_bug_plus_one),
    ("simple_coloring", 5, detect_simple_coloring),
    ("x_chain", 5, detect_x_chain),
    ("xy_chain", 5, detect_xy_chain),
    ("aic", 5, detect_aic),
]

DETECTOR_BY_ID: Dict[str, Callable[[Board], List[HintStep]]] = {
    tid: fn for tid, _, fn in TECHNIQUE_DETECTORS
}


def detect_technique(board: Board, technique_id: str) -> List[HintStep]:
    fn = DETECTOR_BY_ID.get(technique_id)
    if fn is None:
        return []
    return fn(board)


def find_all_hints(
    board: Board,
    max_tier: int = 5,
    max_per_technique: int = 2,
    max_total: int = 12,
    include_higher_tiers: bool = True,
) -> List[HintStep]:
    """Find multiple valid logical deductions available on the current board."""
    results: List[HintStep] = []
    seen_sigs = set()
    seen_outcomes = set()

    for tid, tier, fn in TECHNIQUE_DETECTORS:
        if tier > max_tier:
            continue
        if not include_higher_tiers and results and tier > results[0].tier:
            break
        steps = fn(board)
        count_for_tid = 0
        for step in steps:
            sig = step.signature()
            out_sig = step.outcome_signature()
            if sig in seen_sigs:
                continue
            # Prefer showing distinct techniques, but avoid identical outcomes from generic AIC
            if tid == "aic" and out_sig in seen_outcomes:
                continue
            seen_sigs.add(sig)
            seen_outcomes.add(out_sig)
            results.append(step)
            count_for_tid += 1
            if count_for_tid >= max_per_technique:
                break
        if len(results) >= max_total:
            break

    return results[:max_total]


def find_first_logical_step(board: Board, max_tier: int = 5) -> Optional[HintStep]:
    """Return the lowest-tier valid deduction on the board."""
    for _, tier, fn in TECHNIQUE_DETECTORS:
        if tier > max_tier:
            continue
        steps = fn(board)
        if steps:
            return steps[0]
    return None


def logical_solve(board: Board, max_tier: int = 5) -> Dict[str, object]:
    """Solve as far as possible with human-style techniques and return grading metrics."""
    sim = board.clone()
    steps: List[HintStep] = []
    max_used_tier = 0
    techniques_used: Dict[str, int] = {}

    for _ in range(800):
        if sim.is_solved():
            break
        step = find_first_logical_step(sim, max_tier=max_tier)
        if step is None:
            break
        sim.apply_hint(step.to_dict())
        steps.append(step)
        if step.tier > max_used_tier:
            max_used_tier = step.tier
        techniques_used[step.technique_id] = (
            techniques_used.get(step.technique_id, 0) + 1
        )

    solved = sim.is_solved()
    return {
        "solved": solved,
        "max_tier": max_used_tier,
        "steps_count": len(steps),
        "techniques_used": techniques_used,
        "final_board": sim,
        "steps": steps,
    }


def solve_backtrack(
    grid: List[int], randomize: bool = False, rng: Optional[random.Random] = None
) -> Optional[List[int]]:
    """Fast MRV backtracking solver returning one valid solution or None."""
    work = list(grid)
    all_mask = (1 << 9) - 1
    row_used = [0] * 9
    col_used = [0] * 9
    box_used = [0] * 9

    for idx, val in enumerate(work):
        if val != 0:
            bit = 1 << (val - 1)
            r, c = idx // 9, idx % 9
            b = (r // 3) * 3 + (c // 3)
            if (row_used[r] & bit) or (col_used[c] & bit) or (box_used[b] & bit):
                return None
            row_used[r] |= bit
            col_used[c] |= bit
            box_used[b] |= bit

    empties = [i for i, v in enumerate(work) if v == 0]
    digits = [1, 2, 3, 4, 5, 6, 7, 8, 9]

    def dfs() -> bool:
        best_idx = -1
        best_mask = 0
        best_count = 10
        for idx in empties:
            if work[idx] != 0:
                continue
            r, c = idx // 9, idx % 9
            b = (r // 3) * 3 + (c // 3)
            avail = all_mask & ~(row_used[r] | col_used[c] | box_used[b])
            cnt = avail.bit_count()
            if cnt == 0:
                return False
            if cnt < best_count:
                best_count = cnt
                best_idx = idx
                best_mask = avail
                if cnt == 1:
                    break
        if best_idx == -1:
            return True

        r, c = best_idx // 9, best_idx % 9
        b = (r // 3) * 3 + (c // 3)
        cand_digits = [d for d in digits if best_mask & (1 << (d - 1))]
        if randomize:
            (rng or random).shuffle(cand_digits)

        for d in cand_digits:
            bit = 1 << (d - 1)
            work[best_idx] = d
            row_used[r] |= bit
            col_used[c] |= bit
            box_used[b] |= bit
            if dfs():
                return True
            work[best_idx] = 0
            row_used[r] &= ~bit
            col_used[c] &= ~bit
            box_used[b] &= ~bit
        return False

    if dfs():
        return work
    return None


def count_solutions(grid: List[int], limit: int = 2) -> int:
    """Count solutions up to `limit` using MRV backtracking."""
    work = list(grid)
    all_mask = (1 << 9) - 1
    row_used = [0] * 9
    col_used = [0] * 9
    box_used = [0] * 9

    for idx, val in enumerate(work):
        if val != 0:
            bit = 1 << (val - 1)
            r, c = idx // 9, idx % 9
            b = (r // 3) * 3 + (c // 3)
            if (row_used[r] & bit) or (col_used[c] & bit) or (box_used[b] & bit):
                return 0
            row_used[r] |= bit
            col_used[c] |= bit
            box_used[b] |= bit

    empties = [i for i, v in enumerate(work) if v == 0]
    found = 0

    def dfs() -> None:
        nonlocal found
        if found >= limit:
            return
        best_idx = -1
        best_mask = 0
        best_count = 10
        for idx in empties:
            if work[idx] != 0:
                continue
            r, c = idx // 9, idx % 9
            b = (r // 3) * 3 + (c // 3)
            avail = all_mask & ~(row_used[r] | col_used[c] | box_used[b])
            cnt = avail.bit_count()
            if cnt == 0:
                return
            if cnt < best_count:
                best_count = cnt
                best_idx = idx
                best_mask = avail
                if cnt == 1:
                    break
        if best_idx == -1:
            found += 1
            return

        r, c = best_idx // 9, best_idx % 9
        b = (r // 3) * 3 + (c // 3)
        for d in range(1, 10):
            bit = 1 << (d - 1)
            if not (best_mask & bit):
                continue
            work[best_idx] = d
            row_used[r] |= bit
            col_used[c] |= bit
            box_used[b] |= bit
            dfs()
            work[best_idx] = 0
            row_used[r] &= ~bit
            col_used[c] &= ~bit
            box_used[b] &= ~bit
            if found >= limit:
                return

    dfs()
    return found


def grade_puzzle(grid: List[int]) -> Dict[str, object]:
    """Grade a puzzle strictly by its logical solving requirements."""
    if count_solutions(grid, limit=2) != 1:
        return {"valid": False, "difficulty": "invalid", "max_tier": 0}

    board = Board(grid=grid)
    res = logical_solve(board, max_tier=5)
    if not res["solved"]:
        return {
            "valid": True,
            "solved_logically": False,
            "difficulty": "master",
            "max_tier": 6,
            "techniques_used": res["techniques_used"],
            "steps_count": res["steps_count"],
        }

    max_tier = int(res["max_tier"])  # type: ignore[arg-type]
    techs: Dict[str, int] = res["techniques_used"]  # type: ignore[assignment]

    if max_tier <= 1:
        # Distinguish beginner (mostly full house + naked/hidden singles, >=35 clues or <=35 steps) vs easy
        naked_hidden_ratio = techs.get("hidden_single", 0)
        clues = sum(1 for v in grid if v != 0)
        difficulty = "beginner" if clues >= 36 and naked_hidden_ratio < 18 else "easy"
    elif max_tier == 2:
        has_subsets = any(
            k in techs
            for k in (
                "naked_pair",
                "hidden_pair",
                "naked_triple",
                "hidden_triple",
                "naked_quad",
                "hidden_quad",
            )
        )
        difficulty = "medium" if has_subsets else "easy"
    elif max_tier == 3:
        difficulty = "hard"
    elif max_tier == 4:
        difficulty = "expert"
    else:
        difficulty = "master"

    return {
        "valid": True,
        "solved_logically": True,
        "difficulty": difficulty,
        "max_tier": max_tier,
        "techniques_used": techs,
        "steps_count": res["steps_count"],
    }
