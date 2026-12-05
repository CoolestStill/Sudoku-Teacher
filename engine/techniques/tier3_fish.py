"""Tier 3: Single-digit fish and pattern techniques (X-Wing, Swordfish, Jellyfish, Skyscraper, 2-String Kite, Empty Rectangle)."""

from __future__ import annotations

from itertools import combinations
from typing import Dict, List, Set

from engine.board import (
    BOXES,
    COLS,
    ROWS,
    Board,
    cell_box,
    cell_name,
    cell_rc,
    common_peers,
)
from engine.types import HintStep


def detect_fish(board: Board, size: int) -> List[HintStep]:
    tech_map = {
        2: ("x_wing", "X-Wing"),
        3: ("swordfish", "Swordfish"),
        4: ("jellyfish", "Jellyfish"),
    }
    tech_id, tech_name = tech_map[size]
    hints: List[HintStep] = []

    for digit in range(1, 10):
        # Row-based fish
        row_cols: Dict[int, Set[int]] = {}
        for r in range(9):
            cols = {cell_rc(c)[1] for c in board.cells_with_candidate_in_unit(ROWS[r], digit)}
            if 2 <= len(cols) <= size:
                row_cols[r] = cols

        if len(row_cols) >= size:
            for base_rows in combinations(sorted(row_cols.keys()), size):
                cover_cols: Set[int] = set()
                for r in base_rows:
                    cover_cols |= row_cols[r]
                if len(cover_cols) != size:
                    continue

                # Avoid redundant larger fish built from a smaller fish
                decomposable = False
                for sub_sz in range(2, size):
                    for sub_rows in combinations(base_rows, sub_sz):
                        sub_cols: Set[int] = set()
                        for sr in sub_rows:
                            sub_cols |= row_cols[sr]
                        if len(sub_cols) <= sub_sz:
                            decomposable = True
                            break
                    if decomposable:
                        break
                if decomposable:
                    continue

                base_set = set(base_rows)
                eliminations = []
                elim_highlights = []
                for rr in range(9):
                    if rr in base_set:
                        continue
                    for cc in sorted(cover_cols):
                        idx = rr * 9 + cc
                        if board.grid[idx] == 0 and digit in board.candidates[idx]:
                            eliminations.append({"cell": idx, "digits": [digit]})
                            elim_highlights.append(
                                {"cell": idx, "digits": [digit], "role": "eliminate"}
                            )
                if eliminations:
                    pattern_cells = [
                        r * 9 + c
                        for r in base_rows
                        for c in sorted(row_cols[r])
                    ]
                    r_str = ", ".join(str(r + 1) for r in base_rows)
                    c_str = ", ".join(str(c + 1) for c in sorted(cover_cols))
                    hints.append(
                        HintStep(
                            technique_id=tech_id,
                            name=tech_name,
                            tier=3,
                            action_type="eliminate",
                            eliminations=eliminations,
                            focus_cells=pattern_cells,
                            highlight_candidates=[
                                {"cell": idx, "digits": [digit], "role": "pivot"}
                                for idx in pattern_cells
                            ]
                            + elim_highlights,
                            explanation=(
                                f"{tech_name} on digit {digit}: in Rows {r_str}, {digit} is "
                                f"restricted to Columns {c_str}. Thus {digit} can be eliminated "
                                f"from all other rows in Columns {c_str}."
                            ),
                        )
                    )

        # Column-based fish
        col_rows: Dict[int, Set[int]] = {}
        for c in range(9):
            rows = {cell_rc(idx)[0] for idx in board.cells_with_candidate_in_unit(COLS[c], digit)}
            if 2 <= len(rows) <= size:
                col_rows[c] = rows

        if len(col_rows) >= size:
            for base_cols in combinations(sorted(col_rows.keys()), size):
                cover_rows: Set[int] = set()
                for c in base_cols:
                    cover_rows |= col_rows[c]
                if len(cover_rows) != size:
                    continue

                decomposable = False
                for sub_sz in range(2, size):
                    for sub_cols in combinations(base_cols, sub_sz):
                        sub_rows: Set[int] = set()
                        for sc in sub_cols:
                            sub_rows |= col_rows[sc]
                        if len(sub_rows) <= sub_sz:
                            decomposable = True
                            break
                    if decomposable:
                        break
                if decomposable:
                    continue

                base_set = set(base_cols)
                eliminations = []
                elim_highlights = []
                for cc in range(9):
                    if cc in base_set:
                        continue
                    for rr in sorted(cover_rows):
                        idx = rr * 9 + cc
                        if board.grid[idx] == 0 and digit in board.candidates[idx]:
                            eliminations.append({"cell": idx, "digits": [digit]})
                            elim_highlights.append(
                                {"cell": idx, "digits": [digit], "role": "eliminate"}
                            )
                if eliminations:
                    pattern_cells = [
                        r * 9 + c
                        for c in base_cols
                        for r in sorted(col_rows[c])
                    ]
                    c_str = ", ".join(str(c + 1) for c in base_cols)
                    r_str = ", ".join(str(r + 1) for r in sorted(cover_rows))
                    hints.append(
                        HintStep(
                            technique_id=tech_id,
                            name=tech_name,
                            tier=3,
                            action_type="eliminate",
                            eliminations=eliminations,
                            focus_cells=pattern_cells,
                            highlight_candidates=[
                                {"cell": idx, "digits": [digit], "role": "pivot"}
                                for idx in pattern_cells
                            ]
                            + elim_highlights,
                            explanation=(
                                f"{tech_name} on digit {digit}: in Columns {c_str}, {digit} is "
                                f"restricted to Rows {r_str}. Thus {digit} can be eliminated "
                                f"from all other columns in Rows {r_str}."
                            ),
                        )
                    )

    return hints


def detect_skyscraper(board: Board) -> List[HintStep]:
    hints: List[HintStep] = []
    for digit in range(1, 10):
        # Row-based Skyscraper
        row_pairs = []
        for r in range(9):
            cells = board.cells_with_candidate_in_unit(ROWS[r], digit)
            if len(cells) == 2:
                row_pairs.append((r, cells))
        for (r1, c1s), (r2, c2s) in combinations(row_pairs, 2):
            cols1 = {cell_rc(c)[1] for c in c1s}
            cols2 = {cell_rc(c)[1] for c in c2s}
            shared = cols1 & cols2
            if len(shared) != 1:
                continue
            shared_col = next(iter(shared))
            base1 = r1 * 9 + shared_col
            base2 = r2 * 9 + shared_col
            roof1 = c1s[1] if c1s[0] == base1 else c1s[0]
            roof2 = c2s[1] if c2s[0] == base2 else c2s[0]
            pattern_set = {base1, base2, roof1, roof2}

            targets = [
                p
                for p in sorted(common_peers([roof1, roof2]))
                if p not in pattern_set
                and board.grid[p] == 0
                and digit in board.candidates[p]
            ]
            if targets:
                hints.append(
                    HintStep(
                        technique_id="skyscraper",
                        name="Skyscraper",
                        tier=3,
                        action_type="eliminate",
                        eliminations=[{"cell": t, "digits": [digit]} for t in targets],
                        focus_cells=[base1, base2, roof1, roof2],
                        highlight_candidates=[
                            {"cell": base1, "digits": [digit], "role": "pivot"},
                            {"cell": base2, "digits": [digit], "role": "pivot"},
                            {"cell": roof1, "digits": [digit], "role": "wing"},
                            {"cell": roof2, "digits": [digit], "role": "wing"},
                        ]
                        + [
                            {"cell": t, "digits": [digit], "role": "eliminate"}
                            for t in targets
                        ],
                        explanation=(
                            f"Skyscraper on {digit}: Rows {r1 + 1} and {r2 + 1} each have "
                            f"two candidates for {digit}, aligned on Column {shared_col + 1}. "
                            f"At least one of {cell_name(roof1)} or {cell_name(roof2)} must be {digit}, "
                            f"eliminating {digit} from common peers ({', '.join(cell_name(t) for t in targets)})."
                        ),
                    )
                )

        # Column-based Skyscraper
        col_pairs = []
        for c in range(9):
            cells = board.cells_with_candidate_in_unit(COLS[c], digit)
            if len(cells) == 2:
                col_pairs.append((c, cells))
        for (c1, r1s), (c2, r2s) in combinations(col_pairs, 2):
            rows1 = {cell_rc(x)[0] for x in r1s}
            rows2 = {cell_rc(x)[0] for x in r2s}
            shared = rows1 & rows2
            if len(shared) != 1:
                continue
            shared_row = next(iter(shared))
            base1 = shared_row * 9 + c1
            base2 = shared_row * 9 + c2
            roof1 = r1s[1] if r1s[0] == base1 else r1s[0]
            roof2 = r2s[1] if r2s[0] == base2 else r2s[0]
            pattern_set = {base1, base2, roof1, roof2}

            targets = [
                p
                for p in sorted(common_peers([roof1, roof2]))
                if p not in pattern_set
                and board.grid[p] == 0
                and digit in board.candidates[p]
            ]
            if targets:
                hints.append(
                    HintStep(
                        technique_id="skyscraper",
                        name="Skyscraper",
                        tier=3,
                        action_type="eliminate",
                        eliminations=[{"cell": t, "digits": [digit]} for t in targets],
                        focus_cells=[base1, base2, roof1, roof2],
                        highlight_candidates=[
                            {"cell": base1, "digits": [digit], "role": "pivot"},
                            {"cell": base2, "digits": [digit], "role": "pivot"},
                            {"cell": roof1, "digits": [digit], "role": "wing"},
                            {"cell": roof2, "digits": [digit], "role": "wing"},
                        ]
                        + [
                            {"cell": t, "digits": [digit], "role": "eliminate"}
                            for t in targets
                        ],
                        explanation=(
                            f"Skyscraper on {digit}: Columns {c1 + 1} and {c2 + 1} each have "
                            f"two candidates for {digit}, aligned on Row {shared_row + 1}. "
                            f"At least one of {cell_name(roof1)} or {cell_name(roof2)} must be {digit}, "
                            f"eliminating {digit} from common peers ({', '.join(cell_name(t) for t in targets)})."
                        ),
                    )
                )
    return hints


def detect_two_string_kite(board: Board) -> List[HintStep]:
    hints: List[HintStep] = []
    for digit in range(1, 10):
        row_pairs = [
            board.cells_with_candidate_in_unit(ROWS[r], digit)
            for r in range(9)
        ]
        row_pairs = [p for p in row_pairs if len(p) == 2]
        col_pairs = [
            board.cells_with_candidate_in_unit(COLS[c], digit)
            for c in range(9)
        ]
        col_pairs = [p for p in col_pairs if len(p) == 2]

        for rp in row_pairs:
            for cp in col_pairs:
                if set(rp) & set(cp):
                    continue
                for r_in, r_out in ((rp[0], rp[1]), (rp[1], rp[0])):
                    for c_in, c_out in ((cp[0], cp[1]), (cp[1], cp[0])):
                        if cell_box(r_in) != cell_box(c_in):
                            continue
                        pattern = {r_in, r_out, c_in, c_out}
                        targets = [
                            p
                            for p in sorted(common_peers([r_out, c_out]))
                            if p not in pattern
                            and board.grid[p] == 0
                            and digit in board.candidates[p]
                        ]
                        if targets:
                            hints.append(
                                HintStep(
                                    technique_id="two_string_kite",
                                    name="2-String Kite",
                                    tier=3,
                                    action_type="eliminate",
                                    eliminations=[
                                        {"cell": t, "digits": [digit]} for t in targets
                                    ],
                                    focus_cells=[r_out, r_in, c_in, c_out],
                                    highlight_candidates=[
                                        {"cell": r_in, "digits": [digit], "role": "pivot"},
                                        {"cell": c_in, "digits": [digit], "role": "pivot"},
                                        {"cell": r_out, "digits": [digit], "role": "wing"},
                                        {"cell": c_out, "digits": [digit], "role": "wing"},
                                    ]
                                    + [
                                        {
                                            "cell": t,
                                            "digits": [digit],
                                            "role": "eliminate",
                                        }
                                        for t in targets
                                    ],
                                    explanation=(
                                        f"2-String Kite on {digit}: strong row link {cell_name(r_out)}–{cell_name(r_in)} "
                                        f"and strong column link {cell_name(c_in)}–{cell_name(c_out)} meet inside "
                                        f"Box {cell_box(r_in) + 1}. One of {cell_name(r_out)} or {cell_name(c_out)} "
                                        f"must be {digit}, eliminating {digit} from {', '.join(cell_name(t) for t in targets)}."
                                    ),
                                )
                            )
    return hints


def detect_empty_rectangle(board: Board) -> List[HintStep]:
    hints: List[HintStep] = []
    for digit in range(1, 10):
        row_pairs = [
            (r, board.cells_with_candidate_in_unit(ROWS[r], digit))
            for r in range(9)
        ]
        row_pairs = [(r, p) for r, p in row_pairs if len(p) == 2]
        col_pairs = [
            (c, board.cells_with_candidate_in_unit(COLS[c], digit))
            for c in range(9)
        ]
        col_pairs = [(c, p) for c, p in col_pairs if len(p) == 2]

        for b in range(9):
            box_cells = board.cells_with_candidate_in_unit(BOXES[b], digit)
            if len(box_cells) < 2:
                continue
            rows_in_box = {cell_rc(x)[0] for x in box_cells}
            cols_in_box = {cell_rc(x)[1] for x in box_cells}
            if len(rows_in_box) < 2 or len(cols_in_box) < 2:
                continue  # Pointing/single-line, not an L-shape ER

            # Check each candidate intersection (er_r, er_c) inside box b
            for anchor in BOXES[b]:
                er_r, er_c = cell_rc(anchor)
                if not all(
                    cell_rc(x)[0] == er_r or cell_rc(x)[1] == er_c for x in box_cells
                ):
                    continue

                # Case A: conjugate pair in a row outside box b
                for r2, rp in row_pairs:
                    if cell_box(rp[0]) == b or cell_box(rp[1]) == b:
                        continue
                    for p1, p2 in ((rp[0], rp[1]), (rp[1], rp[0])):
                        if cell_rc(p1)[1] != er_c:
                            continue
                        c2 = cell_rc(p2)[1]
                        target = er_r * 9 + c2
                        if (
                            cell_box(target) != b
                            and board.grid[target] == 0
                            and digit in board.candidates[target]
                        ):
                            hints.append(
                                HintStep(
                                    technique_id="empty_rectangle",
                                    name="Empty Rectangle",
                                    tier=3,
                                    action_type="eliminate",
                                    eliminations=[{"cell": target, "digits": [digit]}],
                                    focus_cells=list(box_cells) + [p1, p2],
                                    highlight_candidates=[
                                        {"cell": x, "digits": [digit], "role": "pivot"}
                                        for x in box_cells
                                    ]
                                    + [
                                        {"cell": p1, "digits": [digit], "role": "wing"},
                                        {"cell": p2, "digits": [digit], "role": "wing"},
                                        {
                                            "cell": target,
                                            "digits": [digit],
                                            "role": "eliminate",
                                        },
                                    ],
                                    explanation=(
                                        f"Empty Rectangle on {digit} in Box {b + 1} (arms Row {er_r + 1} & Col {er_c + 1}) "
                                        f"paired with strong link {cell_name(p1)}–{cell_name(p2)} in Row {r2 + 1}: "
                                        f"placing {digit} in {cell_name(target)} would empty Box {b + 1} of {digit}. "
                                        f"Eliminate {digit} from {cell_name(target)}."
                                    ),
                                )
                            )

                # Case B: conjugate pair in a col outside box b
                for c2, cp in col_pairs:
                    if cell_box(cp[0]) == b or cell_box(cp[1]) == b:
                        continue
                    for p1, p2 in ((cp[0], cp[1]), (cp[1], cp[0])):
                        if cell_rc(p1)[0] != er_r:
                            continue
                        r2 = cell_rc(p2)[0]
                        target = r2 * 9 + er_c
                        if (
                            cell_box(target) != b
                            and board.grid[target] == 0
                            and digit in board.candidates[target]
                        ):
                            hints.append(
                                HintStep(
                                    technique_id="empty_rectangle",
                                    name="Empty Rectangle",
                                    tier=3,
                                    action_type="eliminate",
                                    eliminations=[{"cell": target, "digits": [digit]}],
                                    focus_cells=list(box_cells) + [p1, p2],
                                    highlight_candidates=[
                                        {"cell": x, "digits": [digit], "role": "pivot"}
                                        for x in box_cells
                                    ]
                                    + [
                                        {"cell": p1, "digits": [digit], "role": "wing"},
                                        {"cell": p2, "digits": [digit], "role": "wing"},
                                        {
                                            "cell": target,
                                            "digits": [digit],
                                            "role": "eliminate",
                                        },
                                    ],
                                    explanation=(
                                        f"Empty Rectangle on {digit} in Box {b + 1} (arms Row {er_r + 1} & Col {er_c + 1}) "
                                        f"paired with strong link {cell_name(p1)}–{cell_name(p2)} in Column {c2 + 1}: "
                                        f"placing {digit} in {cell_name(target)} would empty Box {b + 1} of {digit}. "
                                        f"Eliminate {digit} from {cell_name(target)}."
                                    ),
                                )
                            )
    return hints


def detect_tier3(board: Board) -> List[HintStep]:
    return (
        detect_fish(board, 2)
        + detect_skyscraper(board)
        + detect_two_string_kite(board)
        + detect_empty_rectangle(board)
        + detect_fish(board, 3)
        + detect_fish(board, 4)
    )
