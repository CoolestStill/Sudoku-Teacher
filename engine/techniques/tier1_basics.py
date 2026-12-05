"""Tier 1: Fundamental Sudoku techniques (Full House, Naked Single, Hidden Single)."""

from __future__ import annotations

from typing import List

from engine.board import ALL_UNITS, Board, cell_name, unit_label
from engine.types import HintStep


def detect_full_house(board: Board) -> List[HintStep]:
    hints: List[HintStep] = []
    all_digits = {1, 2, 3, 4, 5, 6, 7, 8, 9}
    for utype, uidx, unit in ALL_UNITS:
        empty = [c for c in unit if board.grid[c] == 0]
        if len(empty) != 1:
            continue
        target = empty[0]
        present = {board.grid[c] for c in unit if board.grid[c] != 0}
        missing = all_digits - present
        if len(missing) != 1:
            continue
        digit = next(iter(missing))
        if digit not in board.candidates[target]:
            continue
        hints.append(
            HintStep(
                technique_id="full_house",
                name="Full House",
                tier=1,
                action_type="place",
                placements=[{"cell": target, "digit": digit}],
                focus_cells=[c for c in unit],
                highlight_candidates=[
                    {"cell": target, "digits": [digit], "role": "target"}
                ],
                explanation=(
                    f"{unit_label(utype, uidx)} has 8 of 9 digits filled. "
                    f"Only {digit} is missing, so {cell_name(target)} must be {digit}."
                ),
            )
        )
    return hints


def detect_naked_single(board: Board) -> List[HintStep]:
    hints: List[HintStep] = []
    for idx in range(81):
        if board.grid[idx] == 0 and len(board.candidates[idx]) == 1:
            digit = next(iter(board.candidates[idx]))
            hints.append(
                HintStep(
                    technique_id="naked_single",
                    name="Naked Single",
                    tier=1,
                    action_type="place",
                    placements=[{"cell": idx, "digit": digit}],
                    focus_cells=[idx],
                    highlight_candidates=[
                        {"cell": idx, "digits": [digit], "role": "target"}
                    ],
                    explanation=(
                        f"{cell_name(idx)} has only one remaining candidate: {digit} "
                        f"(all other digits 1–9 are already blocked by its row, column, or box)."
                    ),
                )
            )
    return hints


def detect_hidden_single(board: Board) -> List[HintStep]:
    hints: List[HintStep] = []
    for utype, uidx, unit in ALL_UNITS:
        placed = {board.grid[c] for c in unit if board.grid[c] != 0}
        for digit in range(1, 10):
            if digit in placed:
                continue
            cells = board.cells_with_candidate_in_unit(unit, digit)
            if len(cells) == 1:
                target = cells[0]
                hints.append(
                    HintStep(
                        technique_id="hidden_single",
                        name="Hidden Single",
                        tier=1,
                        action_type="place",
                        placements=[{"cell": target, "digit": digit}],
                        focus_cells=list(unit),
                        highlight_candidates=[
                            {"cell": target, "digits": [digit], "role": "target"}
                        ],
                        explanation=(
                            f"In {unit_label(utype, uidx)}, {digit} can only go in "
                            f"{cell_name(target)}."
                        ),
                    )
                )
    return hints


def detect_tier1(board: Board) -> List[HintStep]:
    return (
        detect_full_house(board)
        + detect_naked_single(board)
        + detect_hidden_single(board)
    )
