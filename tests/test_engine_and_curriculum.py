"""Comprehensive tests for Sudoku engine, technique detectors, puzzle bank, and curriculum."""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from curriculum.lessons import CURRICULUM, validate_exercise
from engine.board import Board, PEERS, sees
from engine.generator import DIFFICULTIES, load_puzzle_bank
from engine.solver import (
    count_solutions,
    detect_technique,
    find_all_hints,
    logical_solve,
)
from engine.techniques.tier4_wings_ur import detect_unique_rectangles


def test_peers_symmetric_and_excludes_self():
    for i in range(81):
        assert i not in PEERS[i]
        assert len(PEERS[i]) == 20
        for p in PEERS[i]:
            assert i in PEERS[p]
            assert sees(i, p)


def test_ur_rejects_four_box_rectangle():
    """Unique Rectangle MUST span exactly 2 boxes, never 4 boxes."""
    b = Board(grid=[0] * 81)
    # Corners at (0,0), (0,3), (3,0), (3,3) -> 4 different boxes (0, 1, 3, 4)
    for idx in (0, 3, 27):
        b.candidates[idx] = {1, 2}
    b.candidates[30] = {1, 2, 5}
    steps = detect_unique_rectangles(b)
    assert steps == []


def test_multi_technique_hints_simultaneous():
    """Verify find_all_hints returns multiple distinct techniques when multiple inferences exist."""
    # Take a board where both a Naked Pair and a Pointing Pair (or Tier 1 + Tier 2) exist
    b = Board(grid=[0] * 81)
    # Row 0: Naked Pair {1, 2} at R1C1 and R1C2, plus R1C3 has {1, 2, 5}
    b.candidates[0] = {1, 2}
    b.candidates[1] = {1, 2}
    b.candidates[2] = {1, 2, 5}
    # Box 8 (rows 6-8, cols 6-8): digit 9 only at R7C7, R7C8 -> Pointing Pair in Row 7
    for idx in range(54, 81):
        b.candidates[idx].discard(9)
    b.candidates[6 * 9 + 6].add(9)
    b.candidates[6 * 9 + 7].add(9)
    b.candidates[6 * 9 + 0].add(9)  # Target to eliminate along Row 7

    hints = find_all_hints(b, max_tier=5, include_higher_tiers=True)
    tech_ids = {h.technique_id for h in hints}
    assert "naked_pair" in tech_ids
    assert "pointing" in tech_ids
    assert len(hints) >= 2


def test_puzzle_bank_uniqueness_and_logical_solvability():
    bank_path = os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
        "storage",
        "puzzles.json",
    )
    bank = load_puzzle_bank(bank_path)
    for diff in DIFFICULTIES:
        assert len(bank[diff]) >= 3, f"Expected at least 3 puzzles for {diff}"
        for entry in bank[diff]:
            b = Board.from_string(entry["puzzle"])
            assert count_solutions(b.grid, limit=2) == 1
            res = logical_solve(b, max_tier=5)
            assert res["solved"] is True
            assert res["final_board"].to_string() == entry["solution"]


def test_all_curriculum_lessons_and_exercises_verified():
    assert len(CURRICULUM) == 26
    for lesson in CURRICULUM:
        tid = lesson["id"]
        assert lesson["example"] is not None, f"Missing example for {tid}"
        ex_board = Board.from_state_dict(lesson["example"]["state"])
        assert detect_technique(ex_board, tid), f"Example failed for {tid}"

        exercises = lesson["exercises"]
        assert len(exercises) >= 2, f"Expected >=2 exercises for {tid}"
        for ex in exercises:
            b = Board.from_state_dict(ex["state"])
            detected = detect_technique(b, tid)
            assert detected, f"Exercise {ex['exercise_id']} failed detection for {tid}"
            ref = ex["reference_step"]
            if ex["action_type"] == "place":
                res = validate_exercise(
                    tid, ex["index"], placements=ref["placements"]
                )
            else:
                res = validate_exercise(
                    tid, ex["index"], eliminations=ref["eliminations"]
                )
            assert res["correct"] is True, f"Validation failed for {ex['exercise_id']}: {res}"

            # Negative check: wrong submission must fail
            bad_res = validate_exercise(
                tid,
                ex["index"],
                placements=[{"cell": 80, "digit": 9}] if ex["action_type"] == "place" else None,
                eliminations=[{"cell": 80, "digits": [9]}] if ex["action_type"] == "eliminate" else None,
            )
            # Only assert false if cell 80 digit 9 wasn't actually the exact unique answer
            if ref["action_type"] == "place" and ref["placements"] != [{"cell": 80, "digit": 9}]:
                assert bad_res["correct"] is False
