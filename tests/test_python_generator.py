"""Tests for the Python Sudoku generator, logical solver, and fallback puzzle bank."""

import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from engine.board import Board, PEERS, sees
from engine.generator import DIFFICULTIES
from engine.solver import count_solutions, find_all_hints, logical_solve
from engine.techniques.tier4_wings_ur import detect_unique_rectangles


def test_peers_symmetric_and_excludes_self():
    for i in range(81):
        assert i not in PEERS[i]
        assert len(PEERS[i]) == 20
        for p in PEERS[i]:
            assert i in PEERS[p]
            assert sees(i, p)


def test_ur_rejects_four_box_rectangle():
    b = Board(grid=[0] * 81)
    for idx in (0, 3, 27):
        b.candidates[idx] = {1, 2}
    b.candidates[30] = {1, 2, 5}
    assert detect_unique_rectangles(b) == []


def test_multi_technique_hints_simultaneous():
    b = Board(grid=[0] * 81)
    b.candidates[0] = {1, 2}
    b.candidates[1] = {1, 2}
    b.candidates[2] = {1, 2, 5}
    for idx in range(54, 81):
        b.candidates[idx].discard(9)
    b.candidates[6 * 9 + 6].add(9)
    b.candidates[6 * 9 + 7].add(9)
    b.candidates[6 * 9 + 0].add(9)

    hints = find_all_hints(b, max_tier=5, include_higher_tiers=True)
    tech_ids = {h.technique_id for h in hints}
    assert "naked_pair" in tech_ids
    assert "pointing" in tech_ids


def test_fallback_puzzle_bank_valid_and_logically_solvable():
    path = os.path.join(ROOT, "public", "data", "puzzles_fallback.json")
    with open(path, "r", encoding="utf-8") as f:
        bank = json.load(f)

    for diff in DIFFICULTIES:
        assert len(bank[diff]) >= 3
        for entry in bank[diff]:
            b = Board.from_string(entry["puzzle"])
            assert count_solutions(b.grid, limit=2) == 1
            res = logical_solve(b, max_tier=5)
            assert res["solved"] is True
            assert res["final_board"].to_string() == entry["solution"]
