"""Tier 2: Intersections (Pointing, Claiming) and Naked/Hidden Subsets."""

from __future__ import annotations

from itertools import combinations
from typing import Dict, List, Set

from engine.board import (
    ALL_UNITS,
    BOXES,
    COLS,
    ROWS,
    Board,
    cell_box,
    cell_name,
    cell_rc,
    unit_label,
)
from engine.types import HintStep


def detect_pointing(board: Board) -> List[HintStep]:
    hints: List[HintStep] = []
    for box_idx in range(9):
        box_cells = BOXES[box_idx]
        box_set = set(box_cells)
        for digit in range(1, 10):
            cells = board.cells_with_candidate_in_unit(box_cells, digit)
            if len(cells) < 2:
                continue
            rows = {cell_rc(c)[0] for c in cells}
            cols = {cell_rc(c)[1] for c in cells}
            if len(rows) == 1:
                r = next(iter(rows))
                outside = [
                    c
                    for c in ROWS[r]
                    if c not in box_set
                    and board.grid[c] == 0
                    and digit in board.candidates[c]
                ]
                if outside:
                    kind = "Pair" if len(cells) == 2 else "Triple"
                    cnames = ", ".join(cell_name(c) for c in cells)
                    enames = ", ".join(cell_name(c) for c in outside)
                    hints.append(
                        HintStep(
                            technique_id="pointing",
                            name=f"Pointing {kind}",
                            tier=2,
                            action_type="eliminate",
                            eliminations=[{"cell": c, "digits": [digit]} for c in outside],
                            focus_cells=list(cells),
                            highlight_candidates=[
                                {"cell": c, "digits": [digit], "role": "pivot"}
                                for c in cells
                            ]
                            + [
                                {"cell": c, "digits": [digit], "role": "eliminate"}
                                for c in outside
                            ],
                            explanation=(
                                f"In Box {box_idx + 1}, all candidates for {digit} ({cnames}) "
                                f"lie in Row {r + 1}. Therefore, {digit} can be eliminated from "
                                f"{enames} along Row {r + 1}."
                            ),
                        )
                    )
            if len(cols) == 1:
                col = next(iter(cols))
                outside = [
                    c
                    for c in COLS[col]
                    if c not in box_set
                    and board.grid[c] == 0
                    and digit in board.candidates[c]
                ]
                if outside:
                    kind = "Pair" if len(cells) == 2 else "Triple"
                    cnames = ", ".join(cell_name(c) for c in cells)
                    enames = ", ".join(cell_name(c) for c in outside)
                    hints.append(
                        HintStep(
                            technique_id="pointing",
                            name=f"Pointing {kind}",
                            tier=2,
                            action_type="eliminate",
                            eliminations=[{"cell": c, "digits": [digit]} for c in outside],
                            focus_cells=list(cells),
                            highlight_candidates=[
                                {"cell": c, "digits": [digit], "role": "pivot"}
                                for c in cells
                            ]
                            + [
                                {"cell": c, "digits": [digit], "role": "eliminate"}
                                for c in outside
                            ],
                            explanation=(
                                f"In Box {box_idx + 1}, all candidates for {digit} ({cnames}) "
                                f"lie in Column {col + 1}. Therefore, {digit} can be eliminated "
                                f"from {enames} along Column {col + 1}."
                            ),
                        )
                    )
    return hints


def detect_box_line_reduction(board: Board) -> List[HintStep]:
    hints: List[HintStep] = []
    line_units = [("row", i, ROWS[i]) for i in range(9)] + [
        ("col", i, COLS[i]) for i in range(9)
    ]
    for utype, uidx, unit in line_units:
        unit_set = set(unit)
        for digit in range(1, 10):
            cells = board.cells_with_candidate_in_unit(unit, digit)
            if len(cells) < 2:
                continue
            boxes = {cell_box(c) for c in cells}
            if len(boxes) == 1:
                b = next(iter(boxes))
                outside = [
                    c
                    for c in BOXES[b]
                    if c not in unit_set
                    and board.grid[c] == 0
                    and digit in board.candidates[c]
                ]
                if outside:
                    cnames = ", ".join(cell_name(c) for c in cells)
                    enames = ", ".join(cell_name(c) for c in outside)
                    hints.append(
                        HintStep(
                            technique_id="box_line_reduction",
                            name="Box-Line Reduction",
                            tier=2,
                            action_type="eliminate",
                            eliminations=[{"cell": c, "digits": [digit]} for c in outside],
                            focus_cells=list(cells),
                            highlight_candidates=[
                                {"cell": c, "digits": [digit], "role": "pivot"}
                                for c in cells
                            ]
                            + [
                                {"cell": c, "digits": [digit], "role": "eliminate"}
                                for c in outside
                            ],
                            explanation=(
                                f"In {unit_label(utype, uidx)}, {digit} only appears in Box {b + 1} "
                                f"({cnames}). Thus {digit} must be placed there and can be eliminated "
                                f"from {enames} in Box {b + 1}."
                            ),
                        )
                    )
    return hints


def detect_naked_subsets(board: Board, size: int) -> List[HintStep]:
    tech_map = {
        2: ("naked_pair", "Naked Pair"),
        3: ("naked_triple", "Naked Triple"),
        4: ("naked_quad", "Naked Quad"),
    }
    tech_id, tech_name = tech_map[size]
    hints: List[HintStep] = []

    for utype, uidx, unit in ALL_UNITS:
        eligible = [
            c
            for c in unit
            if board.grid[c] == 0 and 2 <= len(board.candidates[c]) <= size
        ]
        if len(eligible) < size:
            continue
        for combo in combinations(eligible, size):
            union: Set[int] = set()
            for c in combo:
                union |= board.candidates[c]
            if len(union) != size:
                continue

            # Ensure no proper subset already forms a smaller naked subset
            decomposable = False
            for sub_size in range(2, size):
                for sub in combinations(combo, sub_size):
                    sub_union: Set[int] = set()
                    for sc in sub:
                        sub_union |= board.candidates[sc]
                    if len(sub_union) <= sub_size:
                        decomposable = True
                        break
                if decomposable:
                    break
            if decomposable:
                continue

            combo_set = set(combo)
            eliminations = []
            elim_highlights = []
            for other in unit:
                if other in combo_set or board.grid[other] != 0:
                    continue
                overlap = sorted(board.candidates[other] & union)
                if overlap:
                    eliminations.append({"cell": other, "digits": overlap})
                    elim_highlights.append(
                        {"cell": other, "digits": overlap, "role": "eliminate"}
                    )
            if eliminations:
                digits_str = ", ".join(str(d) for d in sorted(union))
                cells_str = ", ".join(cell_name(c) for c in combo)
                hints.append(
                    HintStep(
                        technique_id=tech_id,
                        name=tech_name,
                        tier=2,
                        action_type="eliminate",
                        eliminations=eliminations,
                        focus_cells=list(combo),
                        highlight_candidates=[
                            {
                                "cell": c,
                                "digits": sorted(board.candidates[c]),
                                "role": "pivot",
                            }
                            for c in combo
                        ]
                        + elim_highlights,
                        explanation=(
                            f"In {unit_label(utype, uidx)}, cells {cells_str} only contain "
                            f"candidates {{{digits_str}}}. Those {size} digits are locked into "
                            f"these cells and can be removed from other cells in {unit_label(utype, uidx)}."
                        ),
                    )
                )
    return hints


def detect_hidden_subsets(board: Board, size: int) -> List[HintStep]:
    tech_map = {
        2: ("hidden_pair", "Hidden Pair"),
        3: ("hidden_triple", "Hidden Triple"),
        4: ("hidden_quad", "Hidden Quad"),
    }
    tech_id, tech_name = tech_map[size]
    hints: List[HintStep] = []

    for utype, uidx, unit in ALL_UNITS:
        digit_cells: Dict[int, List[int]] = {}
        for d in range(1, 10):
            cells = board.cells_with_candidate_in_unit(unit, d)
            if 2 <= len(cells) <= size:
                digit_cells[d] = cells
        if len(digit_cells) < size:
            continue

        for digits in combinations(sorted(digit_cells.keys()), size):
            cells_union: Set[int] = set()
            for d in digits:
                cells_union.update(digit_cells[d])
            if len(cells_union) != size:
                continue

            # Ensure no proper subset of digits forms a smaller hidden subset
            decomposable = False
            for sub_size in range(1, size):
                for sub_digits in combinations(digits, sub_size):
                    sub_cells: Set[int] = set()
                    for sd in sub_digits:
                        sub_cells.update(digit_cells[sd])
                    if len(sub_cells) <= sub_size:
                        decomposable = True
                        break
                if decomposable:
                    break
            if decomposable:
                continue

            digits_set = set(digits)
            eliminations = []
            highlights = []
            ordered_cells = sorted(cells_union)
            for c in ordered_cells:
                extra = sorted(board.candidates[c] - digits_set)
                if extra:
                    eliminations.append({"cell": c, "digits": extra})
                    highlights.append(
                        {"cell": c, "digits": extra, "role": "eliminate"}
                    )
                kept = sorted(board.candidates[c] & digits_set)
                if kept:
                    highlights.append({"cell": c, "digits": kept, "role": "pivot"})

            if eliminations:
                digits_str = ", ".join(str(d) for d in digits)
                cells_str = ", ".join(cell_name(c) for c in ordered_cells)
                hints.append(
                    HintStep(
                        technique_id=tech_id,
                        name=tech_name,
                        tier=2,
                        action_type="eliminate",
                        eliminations=eliminations,
                        focus_cells=ordered_cells,
                        highlight_candidates=highlights,
                        explanation=(
                            f"In {unit_label(utype, uidx)}, digits {{{digits_str}}} appear "
                            f"only in cells {cells_str}. All other candidates in those cells "
                            f"can be eliminated."
                        ),
                    )
                )
    return hints


def detect_tier2(board: Board) -> List[HintStep]:
    return (
        detect_pointing(board)
        + detect_box_line_reduction(board)
        + detect_naked_subsets(board, 2)
        + detect_hidden_subsets(board, 2)
        + detect_naked_subsets(board, 3)
        + detect_hidden_subsets(board, 3)
        + detect_naked_subsets(board, 4)
        + detect_hidden_subsets(board, 4)
    )
