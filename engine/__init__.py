"""Sudoku Teacher logic engine."""

from engine.board import Board
from engine.solver import (
    TECHNIQUE_DETECTORS,
    count_solutions,
    detect_technique,
    find_all_hints,
    find_first_logical_step,
    grade_puzzle,
    logical_solve,
    solve_backtrack,
)
from engine.types import TIER_LABELS, HintStep

__all__ = [
    "Board",
    "HintStep",
    "TIER_LABELS",
    "TECHNIQUE_DETECTORS",
    "detect_technique",
    "find_all_hints",
    "find_first_logical_step",
    "logical_solve",
    "grade_puzzle",
    "count_solutions",
    "solve_backtrack",
]
