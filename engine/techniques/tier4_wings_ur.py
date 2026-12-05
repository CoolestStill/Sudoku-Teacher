"""Tier 4: Wings (XY-Wing, XYZ-Wing, W-Wing) and Unique Rectangles (Types 1-4)."""

from __future__ import annotations

from itertools import combinations
from typing import List, Set

from engine.board import (
    ALL_UNITS,
    PEERS,
    Board,
    cell_box,
    cell_name,
    common_peers,
    sees,
    unit_label,
)
from engine.types import HintStep


def detect_xy_wing(board: Board) -> List[HintStep]:
    hints: List[HintStep] = []
    bivalues = [
        i for i in range(81) if board.grid[i] == 0 and len(board.candidates[i]) == 2
    ]
    bivalue_set = set(bivalues)

    for pivot in bivalues:
        a, b = sorted(board.candidates[pivot])
        peer_bi = [p for p in PEERS[pivot] if p in bivalue_set]
        for w1, w2 in combinations(sorted(peer_bi), 2):
            c1 = board.candidates[w1]
            c2 = board.candidates[w2]
            if c1 == c2:
                continue
            # One must contain A and Z, the other B and Z (Z not in {A, B})
            if not (
                (a in c1 and b not in c1 and b in c2 and a not in c2)
                or (b in c1 and a not in c1 and a in c2 and b not in c2)
            ):
                continue
            z_set = (c1 & c2) - {a, b}
            if len(z_set) != 1:
                continue
            z = next(iter(z_set))
            targets = [
                t
                for t in sorted(common_peers([w1, w2]))
                if t not in (pivot, w1, w2)
                and board.grid[t] == 0
                and z in board.candidates[t]
            ]
            if targets:
                hints.append(
                    HintStep(
                        technique_id="xy_wing",
                        name="XY-Wing",
                        tier=4,
                        action_type="eliminate",
                        eliminations=[{"cell": t, "digits": [z]} for t in targets],
                        focus_cells=[pivot, w1, w2],
                        highlight_candidates=[
                            {
                                "cell": pivot,
                                "digits": sorted(board.candidates[pivot]),
                                "role": "pivot",
                            },
                            {
                                "cell": w1,
                                "digits": sorted(board.candidates[w1]),
                                "role": "wing",
                            },
                            {
                                "cell": w2,
                                "digits": sorted(board.candidates[w2]),
                                "role": "wing",
                            },
                        ]
                        + [
                            {"cell": t, "digits": [z], "role": "eliminate"}
                            for t in targets
                        ],
                        explanation=(
                            f"XY-Wing: Pivot {cell_name(pivot)} ({a}/{b}) connects to wings "
                            f"{cell_name(w1)} ({'/'.join(map(str, sorted(c1)))}) and "
                            f"{cell_name(w2)} ({'/'.join(map(str, sorted(c2)))}). "
                            f"Whether the pivot is {a} or {b}, one wing must be {z}, eliminating {z} "
                            f"from {', '.join(cell_name(t) for t in targets)}."
                        ),
                    )
                )
    return hints


def detect_xyz_wing(board: Board) -> List[HintStep]:
    hints: List[HintStep] = []
    bivalue_set = {
        i for i in range(81) if board.grid[i] == 0 and len(board.candidates[i]) == 2
    }
    trivalues = [
        i for i in range(81) if board.grid[i] == 0 and len(board.candidates[i]) == 3
    ]

    for pivot in trivalues:
        pcands = board.candidates[pivot]
        peer_bi = [
            p
            for p in PEERS[pivot]
            if p in bivalue_set and board.candidates[p] < pcands
        ]
        for w1, w2 in combinations(sorted(peer_bi), 2):
            c1 = board.candidates[w1]
            c2 = board.candidates[w2]
            if c1 == c2:
                continue
            shared = c1 & c2
            if len(shared) != 1:
                continue
            z = next(iter(shared))
            targets = [
                t
                for t in sorted(common_peers([pivot, w1, w2]))
                if board.grid[t] == 0 and z in board.candidates[t]
            ]
            if targets:
                hints.append(
                    HintStep(
                        technique_id="xyz_wing",
                        name="XYZ-Wing",
                        tier=4,
                        action_type="eliminate",
                        eliminations=[{"cell": t, "digits": [z]} for t in targets],
                        focus_cells=[pivot, w1, w2],
                        highlight_candidates=[
                            {
                                "cell": pivot,
                                "digits": sorted(pcands),
                                "role": "pivot",
                            },
                            {
                                "cell": w1,
                                "digits": sorted(c1),
                                "role": "wing",
                            },
                            {
                                "cell": w2,
                                "digits": sorted(c2),
                                "role": "wing",
                            },
                        ]
                        + [
                            {"cell": t, "digits": [z], "role": "eliminate"}
                            for t in targets
                        ],
                        explanation=(
                            f"XYZ-Wing: Pivot {cell_name(pivot)} ({'/'.join(map(str, sorted(pcands)))}) "
                            f"and wings {cell_name(w1)} ({'/'.join(map(str, sorted(c1)))}) and "
                            f"{cell_name(w2)} ({'/'.join(map(str, sorted(c2)))}) all contain {z}. "
                            f"Any cell seeing all three ({', '.join(cell_name(t) for t in targets)}) "
                            f"cannot be {z}."
                        ),
                    )
                )
    return hints


def detect_w_wing(board: Board) -> List[HintStep]:
    hints: List[HintStep] = []
    by_pair: dict[tuple[int, int], List[int]] = {}
    for i in range(81):
        if board.grid[i] == 0 and len(board.candidates[i]) == 2:
            key = tuple(sorted(board.candidates[i]))  # type: ignore[assignment]
            by_pair.setdefault((key[0], key[1]), []).append(i)

    # Precompute conjugate pairs per digit
    strong_links: dict[int, List[tuple[int, int, str, int]]] = {d: [] for d in range(1, 10)}
    for utype, uidx, unit in ALL_UNITS:
        for d in range(1, 10):
            cells = board.cells_with_candidate_in_unit(unit, d)
            if len(cells) == 2:
                strong_links[d].append((cells[0], cells[1], utype, uidx))

    for (a, b), cells in by_pair.items():
        if len(cells) < 2:
            continue
        for c1, c2 in combinations(cells, 2):
            if sees(c1, c2):
                continue
            for link_digit, elim_digit in ((a, b), (b, a)):
                for l1, l2, utype, uidx in strong_links[link_digit]:
                    if l1 in (c1, c2) or l2 in (c1, c2):
                        continue
                    matched = False
                    if sees(c1, l1) and sees(c2, l2):
                        matched = True
                        pair_order = (l1, l2)
                    elif sees(c1, l2) and sees(c2, l1):
                        matched = True
                        pair_order = (l2, l1)
                    if not matched:
                        continue

                    targets = [
                        t
                        for t in sorted(common_peers([c1, c2]))
                        if board.grid[t] == 0 and elim_digit in board.candidates[t]
                    ]
                    if targets:
                        hints.append(
                            HintStep(
                                technique_id="w_wing",
                                name="W-Wing",
                                tier=4,
                                action_type="eliminate",
                                eliminations=[
                                    {"cell": t, "digits": [elim_digit]} for t in targets
                                ],
                                focus_cells=[c1, c2, pair_order[0], pair_order[1]],
                                highlight_candidates=[
                                    {"cell": c1, "digits": [a, b], "role": "pivot"},
                                    {"cell": c2, "digits": [a, b], "role": "pivot"},
                                    {
                                        "cell": pair_order[0],
                                        "digits": [link_digit],
                                        "role": "wing",
                                    },
                                    {
                                        "cell": pair_order[1],
                                        "digits": [link_digit],
                                        "role": "wing",
                                    },
                                ]
                                + [
                                    {
                                        "cell": t,
                                        "digits": [elim_digit],
                                        "role": "eliminate",
                                    }
                                    for t in targets
                                ],
                                explanation=(
                                    f"W-Wing: {cell_name(c1)} and {cell_name(c2)} both have {{{a}, {b}}}. "
                                    f"They are linked via the strong link on {link_digit} in {unit_label(utype, uidx)} "
                                    f"({cell_name(pair_order[0])}–{cell_name(pair_order[1])}), forcing at least one "
                                    f"of {cell_name(c1)} or {cell_name(c2)} to be {elim_digit}. "
                                    f"Eliminate {elim_digit} from {', '.join(cell_name(t) for t in targets)}."
                                ),
                            )
                        )
    return hints


def detect_unique_rectangles(board: Board) -> List[HintStep]:
    hints: List[HintStep] = []
    for r1, r2 in combinations(range(9), 2):
        for c1, c2 in combinations(range(9), 2):
            rect = [r1 * 9 + c1, r1 * 9 + c2, r2 * 9 + c1, r2 * 9 + c2]
            if any(board.grid[x] != 0 for x in rect):
                continue
            if len({cell_box(x) for x in rect}) != 2:
                continue

            common_cands = set.intersection(*(board.candidates[x] for x in rect))
            if len(common_cands) < 2:
                continue

            for a, b in combinations(sorted(common_cands), 2):
                pair_set = {a, b}
                floor = [x for x in rect if board.candidates[x] == pair_set]
                roof = [x for x in rect if board.candidates[x] != pair_set]

                # Type 1: 3 floor cells, 1 roof cell -> eliminate A, B from roof
                if len(floor) == 3 and len(roof) == 1:
                    r_cell = roof[0]
                    hints.append(
                        HintStep(
                            technique_id="unique_rectangle",
                            name="Unique Rectangle (Type 1)",
                            tier=4,
                            action_type="eliminate",
                            eliminations=[{"cell": r_cell, "digits": [a, b]}],
                            focus_cells=rect,
                            highlight_candidates=[
                                {"cell": x, "digits": [a, b], "role": "pivot"}
                                for x in floor
                            ]
                            + [
                                {
                                    "cell": r_cell,
                                    "digits": [a, b],
                                    "role": "eliminate",
                                }
                            ],
                            explanation=(
                                f"Unique Rectangle Type 1 on {{{a}, {b}}}: three corners "
                                f"({', '.join(cell_name(x) for x in floor)}) contain only {{{a}, {b}}}. "
                                f"To avoid a deadly two-solution pattern, {cell_name(r_cell)} cannot be {a} or {b}."
                            ),
                        )
                    )
                    continue

                if len(floor) == 2 and len(roof) == 2:
                    rf1, rf2 = roof[0], roof[1]
                    extra1 = board.candidates[rf1] - pair_set
                    extra2 = board.candidates[rf2] - pair_set

                    # Roof cells must share a unit for Types 2, 3, 4
                    shared_units = [
                        (utype, uidx, unit)
                        for utype, uidx, unit in ALL_UNITS
                        if rf1 in unit and rf2 in unit
                    ]
                    if not shared_units:
                        continue

                    # Type 2: both roof cells share the exact same single extra candidate X
                    if extra1 == extra2 and len(extra1) == 1:
                        x_digit = next(iter(extra1))
                        targets = [
                            t
                            for t in sorted(common_peers([rf1, rf2]))
                            if t not in rect
                            and board.grid[t] == 0
                            and x_digit in board.candidates[t]
                        ]
                        if targets:
                            hints.append(
                                HintStep(
                                    technique_id="unique_rectangle",
                                    name="Unique Rectangle (Type 2)",
                                    tier=4,
                                    action_type="eliminate",
                                    eliminations=[
                                        {"cell": t, "digits": [x_digit]}
                                        for t in targets
                                    ],
                                    focus_cells=rect,
                                    highlight_candidates=[
                                        {"cell": x, "digits": [a, b], "role": "pivot"}
                                        for x in floor
                                    ]
                                    + [
                                        {
                                            "cell": rf1,
                                            "digits": [x_digit],
                                            "role": "wing",
                                        },
                                        {
                                            "cell": rf2,
                                            "digits": [x_digit],
                                            "role": "wing",
                                        },
                                    ]
                                    + [
                                        {
                                            "cell": t,
                                            "digits": [x_digit],
                                            "role": "eliminate",
                                        }
                                        for t in targets
                                    ],
                                    explanation=(
                                        f"Unique Rectangle Type 2 on {{{a}, {b}}}: roof cells "
                                        f"{cell_name(rf1)} and {cell_name(rf2)} each have one extra "
                                        f"candidate {x_digit}. One of them must be {x_digit} to avoid "
                                        f"a deadly pattern, eliminating {x_digit} from {', '.join(cell_name(t) for t in targets)}."
                                    ),
                                )
                            )

                    # Type 4: one of {A, B} is locked into the roof cells within a shared unit -> eliminate the other from roof
                    for utype, uidx, unit in shared_units:
                        cells_a = board.cells_with_candidate_in_unit(unit, a)
                        cells_b = board.cells_with_candidate_in_unit(unit, b)
                        if set(cells_a) == {rf1, rf2} and set(cells_b) != {rf1, rf2}:
                            hints.append(
                                HintStep(
                                    technique_id="unique_rectangle",
                                    name="Unique Rectangle (Type 4)",
                                    tier=4,
                                    action_type="eliminate",
                                    eliminations=[
                                        {"cell": rf1, "digits": [b]},
                                        {"cell": rf2, "digits": [b]},
                                    ],
                                    focus_cells=rect,
                                    highlight_candidates=[
                                        {"cell": x, "digits": [a, b], "role": "pivot"}
                                        for x in floor
                                    ]
                                    + [
                                        {"cell": rf1, "digits": [a], "role": "wing"},
                                        {"cell": rf2, "digits": [a], "role": "wing"},
                                        {
                                            "cell": rf1,
                                            "digits": [b],
                                            "role": "eliminate",
                                        },
                                        {
                                            "cell": rf2,
                                            "digits": [b],
                                            "role": "eliminate",
                                        },
                                    ],
                                    explanation=(
                                        f"Unique Rectangle Type 4 on {{{a}, {b}}}: in {unit_label(utype, uidx)}, "
                                        f"{a} is restricted to {cell_name(rf1)} and {cell_name(rf2)}, so one of them "
                                        f"must be {a}. The other cannot be {b}, eliminating {b} from both roof cells."
                                    ),
                                )
                            )
                        elif set(cells_b) == {rf1, rf2} and set(cells_a) != {rf1, rf2}:
                            hints.append(
                                HintStep(
                                    technique_id="unique_rectangle",
                                    name="Unique Rectangle (Type 4)",
                                    tier=4,
                                    action_type="eliminate",
                                    eliminations=[
                                        {"cell": rf1, "digits": [a]},
                                        {"cell": rf2, "digits": [a]},
                                    ],
                                    focus_cells=rect,
                                    highlight_candidates=[
                                        {"cell": x, "digits": [a, b], "role": "pivot"}
                                        for x in floor
                                    ]
                                    + [
                                        {"cell": rf1, "digits": [b], "role": "wing"},
                                        {"cell": rf2, "digits": [b], "role": "wing"},
                                        {
                                            "cell": rf1,
                                            "digits": [a],
                                            "role": "eliminate",
                                        },
                                        {
                                            "cell": rf2,
                                            "digits": [a],
                                            "role": "eliminate",
                                        },
                                    ],
                                    explanation=(
                                        f"Unique Rectangle Type 4 on {{{a}, {b}}}: in {unit_label(utype, uidx)}, "
                                        f"{b} is restricted to {cell_name(rf1)} and {cell_name(rf2)}, so one of them "
                                        f"must be {b}. The other cannot be {a}, eliminating {a} from both roof cells."
                                    ),
                                )
                            )

                    # Type 3: roof extra candidates combine with other cells in a shared unit to form a naked subset
                    extra_union = extra1 | extra2
                    if len(extra_union) >= 2:
                        rect_set = set(rect)
                        for utype, uidx, unit in shared_units:
                            other_cells = [
                                c
                                for c in unit
                                if c not in rect_set
                                and board.grid[c] == 0
                                and len(board.candidates[c]) >= 2
                            ]
                            for k in (1, 2):
                                if len(other_cells) < k:
                                    continue
                                for others in combinations(other_cells, k):
                                    sub_union: Set[int] = set(extra_union)
                                    for oc in others:
                                        sub_union |= board.candidates[oc]
                                    if len(sub_union) != k + 1:
                                        continue
                                    others_set = set(others)
                                    elims = []
                                    elim_hl = []
                                    for target in unit:
                                        if (
                                            target in rect_set
                                            or target in others_set
                                            or board.grid[target] != 0
                                        ):
                                            continue
                                        rem = sorted(board.candidates[target] & sub_union)
                                        if rem:
                                            elims.append({"cell": target, "digits": rem})
                                            elim_hl.append(
                                                {
                                                    "cell": target,
                                                    "digits": rem,
                                                    "role": "eliminate",
                                                }
                                            )
                                    if elims:
                                        sub_str = ", ".join(map(str, sorted(sub_union)))
                                        hints.append(
                                            HintStep(
                                                technique_id="unique_rectangle",
                                                name="Unique Rectangle (Type 3)",
                                                tier=4,
                                                action_type="eliminate",
                                                eliminations=elims,
                                                focus_cells=rect + list(others),
                                                highlight_candidates=[
                                                    {
                                                        "cell": x,
                                                        "digits": [a, b],
                                                        "role": "pivot",
                                                    }
                                                    for x in floor
                                                ]
                                                + [
                                                    {
                                                        "cell": rf1,
                                                        "digits": sorted(extra1),
                                                        "role": "wing",
                                                    },
                                                    {
                                                        "cell": rf2,
                                                        "digits": sorted(extra2),
                                                        "role": "wing",
                                                    },
                                                ]
                                                + [
                                                    {
                                                        "cell": oc,
                                                        "digits": sorted(
                                                            board.candidates[oc]
                                                        ),
                                                        "role": "wing",
                                                    }
                                                    for oc in others
                                                ]
                                                + elim_hl,
                                                explanation=(
                                                    f"Unique Rectangle Type 3 on {{{a}, {b}}}: at least one "
                                                    f"of {cell_name(rf1)}/{cell_name(rf2)} must hold an extra digit "
                                                    f"({', '.join(map(str, sorted(extra_union)))}), forming a pseudo-subset "
                                                    f"{{{sub_str}}} with {', '.join(cell_name(oc) for oc in others)} in "
                                                    f"{unit_label(utype, uidx)}."
                                                ),
                                            )
                                        )
    return hints


def detect_tier4(board: Board) -> List[HintStep]:
    return (
        detect_xy_wing(board)
        + detect_xyz_wing(board)
        + detect_w_wing(board)
        + detect_unique_rectangles(board)
    )
