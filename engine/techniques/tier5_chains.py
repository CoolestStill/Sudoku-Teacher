"""Tier 5: Advanced techniques (BUG+1, Simple Coloring, X-Chain, XY-Chain, AIC)."""

from __future__ import annotations

from collections import deque
from typing import Dict, List, Set, Tuple

from engine.board import (
    ALL_UNITS,
    BOXES,
    COLS,
    PEERS,
    ROWS,
    Board,
    cell_box,
    cell_name,
    cell_rc,
    common_peers,
    sees,
)
from engine.types import HintStep


def detect_bug_plus_one(board: Board) -> List[HintStep]:
    trivalues = []
    for i in range(81):
        if board.grid[i] != 0:
            continue
        cnt = len(board.candidates[i])
        if cnt == 3:
            trivalues.append(i)
        elif cnt != 2:
            return []

    if len(trivalues) != 1:
        return []

    target = trivalues[0]
    r, c = cell_rc(target)
    b = cell_box(target)

    # In a BUG+1 state, the solution digit appears 3 times in target's row, col, and box
    for d in sorted(board.candidates[target]):
        rc = len(board.cells_with_candidate_in_unit(ROWS[r], d))
        cc = len(board.cells_with_candidate_in_unit(COLS[c], d))
        bc = len(board.cells_with_candidate_in_unit(BOXES[b], d))
        if rc == 3 and cc == 3 and bc == 3:
            return [
                HintStep(
                    technique_id="bug_plus_one",
                    name="BUG+1",
                    tier=5,
                    action_type="place",
                    placements=[{"cell": target, "digit": d}],
                    focus_cells=[target],
                    highlight_candidates=[
                        {"cell": target, "digits": [d], "role": "target"}
                    ],
                    explanation=(
                        f"BUG+1: Every unsolved cell has 2 candidates except {cell_name(target)} "
                        f"which has 3. To avoid a Bivalue Universal Grave (two solutions), "
                        f"{cell_name(target)} must be {d} (the candidate appearing 3 times in its units)."
                    ),
                )
            ]
    return []


def detect_simple_coloring(board: Board) -> List[HintStep]:
    hints: List[HintStep] = []
    for digit in range(1, 10):
        adj: Dict[int, Set[int]] = {}
        for _, _, unit in ALL_UNITS:
            cells = board.cells_with_candidate_in_unit(unit, digit)
            if len(cells) == 2:
                u, v = cells
                adj.setdefault(u, set()).add(v)
                adj.setdefault(v, set()).add(u)

        visited: Set[int] = set()
        for start in sorted(adj.keys()):
            if start in visited:
                continue
            colors: Dict[int, int] = {start: 0}
            queue = deque([start])
            comp: List[int] = []
            bipartite = True
            while queue:
                cur = queue.popleft()
                visited.add(cur)
                comp.append(cur)
                for nxt in sorted(adj.get(cur, set())):
                    if nxt not in colors:
                        colors[nxt] = 1 - colors[cur]
                        queue.append(nxt)
                    elif colors[nxt] == colors[cur]:
                        bipartite = False

            if len(comp) < 3 or not bipartite:
                continue

            color_a = sorted(c for c, col in colors.items() if col == 0)
            color_b = sorted(c for c, col in colors.items() if col == 1)

            # Rule 1: Color Wrap (two cells of same color see each other)
            wrap_found = False
            for bad_color, good_color, label in (
                (color_a, color_b, "Color A"),
                (color_b, color_a, "Color B"),
            ):
                conflict = any(
                    sees(bad_color[i], bad_color[j])
                    for i in range(len(bad_color))
                    for j in range(i + 1, len(bad_color))
                )
                if conflict:
                    wrap_found = True
                    hints.append(
                        HintStep(
                            technique_id="simple_coloring",
                            name="Simple Coloring (Wrap)",
                            tier=5,
                            action_type="eliminate",
                            eliminations=[
                                {"cell": c, "digits": [digit]} for c in bad_color
                            ],
                            focus_cells=comp,
                            highlight_candidates=[
                                {"cell": c, "digits": [digit], "role": "eliminate"}
                                for c in bad_color
                            ]
                            + [
                                {"cell": c, "digits": [digit], "role": "chain_a"}
                                for c in good_color
                            ],
                            explanation=(
                                f"Simple Coloring on {digit}: two cells of {label} see each other, "
                                f"creating a contradiction. All {label} cells "
                                f"({', '.join(cell_name(c) for c in bad_color)}) cannot be {digit}."
                            ),
                        )
                    )
            if wrap_found:
                continue

            # Rule 2: Color Trap (uncolored cell sees both colors)
            comp_set = set(comp)
            trapped = []
            for t in range(81):
                if t in comp_set or board.grid[t] != 0 or digit not in board.candidates[t]:
                    continue
                sees_a = any(sees(t, a) for a in color_a)
                sees_b = any(sees(t, b) for b in color_b)
                if sees_a and sees_b:
                    trapped.append(t)
            if trapped:
                hints.append(
                    HintStep(
                        technique_id="simple_coloring",
                        name="Simple Coloring (Trap)",
                        tier=5,
                        action_type="eliminate",
                        eliminations=[{"cell": t, "digits": [digit]} for t in trapped],
                        focus_cells=comp,
                        highlight_candidates=[
                            {"cell": c, "digits": [digit], "role": "chain_a"}
                            for c in color_a
                        ]
                        + [
                            {"cell": c, "digits": [digit], "role": "chain_b"}
                            for c in color_b
                        ]
                        + [
                            {"cell": t, "digits": [digit], "role": "eliminate"}
                            for t in trapped
                        ],
                        explanation=(
                            f"Simple Coloring on {digit}: conjugate pairs form a two-color chain. "
                            f"Cell(s) {', '.join(cell_name(t) for t in trapped)} see both colors, "
                            f"so {digit} can be eliminated from them."
                        ),
                    )
                )
    return hints


def detect_x_chain(board: Board, max_links: int = 5) -> List[HintStep]:
    hints: List[HintStep] = []
    seen_outcomes: Set[tuple] = set()

    for digit in range(1, 10):
        strong: Dict[int, Set[int]] = {}
        for _, _, unit in ALL_UNITS:
            cells = board.cells_with_candidate_in_unit(unit, digit)
            if len(cells) == 2:
                u, v = cells
                strong.setdefault(u, set()).add(v)
                strong.setdefault(v, set()).add(u)

        if not strong:
            continue

        all_cand_cells = [
            i for i in range(81) if board.grid[i] == 0 and digit in board.candidates[i]
        ]
        weak: Dict[int, List[int]] = {
            c: [p for p in all_cand_cells if p != c and sees(c, p)]
            for c in all_cand_cells
        }

        for start in sorted(strong.keys()):
            # BFS/DFS alternating: odd step = strong, even step = weak
            # State: (current_node, path_tuple, next_is_strong)
            queue = deque([(start, (start,), True)])
            while queue:
                cur, path, need_strong = queue.popleft()
                links = len(path) - 1
                if links >= 3 and not need_strong:
                    end = cur
                    if start < end:
                        targets = [
                            t
                            for t in sorted(common_peers([start, end]))
                            if t not in path
                            and board.grid[t] == 0
                            and digit in board.candidates[t]
                        ]
                        if targets:
                            sig = (digit, tuple(targets))
                            if sig not in seen_outcomes:
                                seen_outcomes.add(sig)
                                chain_str = " → ".join(cell_name(c) for c in path)
                                hints.append(
                                    HintStep(
                                        technique_id="x_chain",
                                        name="X-Chain",
                                        tier=5,
                                        action_type="eliminate",
                                        eliminations=[
                                            {"cell": t, "digits": [digit]}
                                            for t in targets
                                        ],
                                        focus_cells=list(path),
                                        highlight_candidates=[
                                            {
                                                "cell": c,
                                                "digits": [digit],
                                                "role": "chain_a"
                                                if idx % 2 == 0
                                                else "chain_b",
                                            }
                                            for idx, c in enumerate(path)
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
                                            f"X-Chain on {digit} ({chain_str}): alternating strong/weak "
                                            f"links prove at least one endpoint ({cell_name(start)} or {cell_name(end)}) "
                                            f"must be {digit}, eliminating {digit} from {', '.join(cell_name(t) for t in targets)}."
                                        ),
                                    )
                                )
                if links >= max_links:
                    continue

                if need_strong:
                    for nxt in sorted(strong.get(cur, set())):
                        if nxt not in path:
                            queue.append((nxt, path + (nxt,), False))
                else:
                    for nxt in weak.get(cur, []):
                        if nxt not in path:
                            queue.append((nxt, path + (nxt,), True))
            if len(hints) >= 8:
                return hints
    return hints


def detect_xy_chain(board: Board, max_cells: int = 6) -> List[HintStep]:
    hints: List[HintStep] = []
    seen_outcomes: Set[tuple] = set()

    bivalues = [
        i for i in range(81) if board.grid[i] == 0 and len(board.candidates[i]) == 2
    ]
    bivalue_set = set(bivalues)
    bi_peers: Dict[int, List[int]] = {
        c: sorted(p for p in PEERS[c] if p in bivalue_set) for c in bivalues
    }

    for start in bivalues:
        cands = sorted(board.candidates[start])
        for target_digit in cands:
            next_digit = cands[1] if target_digit == cands[0] else cands[0]
            # (current_cell, outgoing_digit, path)
            queue = deque([(start, next_digit, (start,))])
            while queue:
                cur, link_d, path = queue.popleft()
                for nxt in bi_peers[cur]:
                    if nxt in path:
                        continue
                    nxt_cands = board.candidates[nxt]
                    if link_d not in nxt_cands:
                        continue
                    other_d = next(iter(nxt_cands - {link_d}))
                    new_path = path + (nxt,)

                    # Need >= 4 cells so we don't duplicate XY-Wing (3 cells)
                    if other_d == target_digit and len(new_path) >= 4 and start < nxt:
                        targets = [
                            t
                            for t in sorted(common_peers([start, nxt]))
                            if t not in new_path
                            and board.grid[t] == 0
                            and target_digit in board.candidates[t]
                        ]
                        if targets:
                            sig = (target_digit, tuple(targets))
                            if sig not in seen_outcomes:
                                seen_outcomes.add(sig)
                                chain_str = " → ".join(cell_name(c) for c in new_path)
                                hints.append(
                                    HintStep(
                                        technique_id="xy_chain",
                                        name="XY-Chain",
                                        tier=5,
                                        action_type="eliminate",
                                        eliminations=[
                                            {"cell": t, "digits": [target_digit]}
                                            for t in targets
                                        ],
                                        focus_cells=list(new_path),
                                        highlight_candidates=[
                                            {
                                                "cell": c,
                                                "digits": sorted(board.candidates[c]),
                                                "role": "chain_a"
                                                if idx in (0, len(new_path) - 1)
                                                else "chain_b",
                                            }
                                            for idx, c in enumerate(new_path)
                                        ]
                                        + [
                                            {
                                                "cell": t,
                                                "digits": [target_digit],
                                                "role": "eliminate",
                                            }
                                            for t in targets
                                        ],
                                        explanation=(
                                            f"XY-Chain ({chain_str}): forcing chain on bivalue cells shows "
                                            f"that at least one of {cell_name(start)} or {cell_name(nxt)} must be "
                                            f"{target_digit}, eliminating {target_digit} from "
                                            f"{', '.join(cell_name(t) for t in targets)}."
                                        ),
                                    )
                                )
                    if len(new_path) < max_cells:
                        queue.append((nxt, other_d, new_path))
                if len(hints) >= 8:
                    return hints
    return hints


def detect_aic(board: Board, max_links: int = 5) -> List[HintStep]:
    """Bounded Alternating Inference Chain detector (Type 1 & Type 2)."""
    hints: List[HintStep] = []
    seen_outcomes: Set[tuple] = set()

    Node = Tuple[int, int]
    strong: Dict[Node, Set[Node]] = {}
    weak: Dict[Node, Set[Node]] = {}

    def add_strong(a: Node, b: Node) -> None:
        strong.setdefault(a, set()).add(b)
        strong.setdefault(b, set()).add(a)

    def add_weak(a: Node, b: Node) -> None:
        weak.setdefault(a, set()).add(b)
        weak.setdefault(b, set()).add(a)

    # Strong links inside bivalue cells + weak links inside all multivalue cells
    for c in range(81):
        if board.grid[c] != 0:
            continue
        cands = sorted(board.candidates[c])
        if len(cands) == 2:
            add_strong((c, cands[0]), (c, cands[1]))
        for i in range(len(cands)):
            for j in range(i + 1, len(cands)):
                add_weak((c, cands[i]), (c, cands[j]))

    # Strong & weak links across units
    for _, _, unit in ALL_UNITS:
        for d in range(1, 10):
            cells = board.cells_with_candidate_in_unit(unit, d)
            if len(cells) == 2:
                add_strong((cells[0], d), (cells[1], d))
            if len(cells) >= 2:
                for i in range(len(cells)):
                    for j in range(i + 1, len(cells)):
                        add_weak((cells[i], d), (cells[j], d))

    for start in sorted(strong.keys()):
        queue = deque([(start, (start,), True)])
        while queue:
            cur, path, need_strong = queue.popleft()
            links = len(path) - 1
            if links >= 3 and not need_strong:
                c0, d0 = start
                ck, dk = cur
                # Type 1: same digit, different cells
                if d0 == dk and c0 < ck:
                    targets = [
                        t
                        for t in sorted(common_peers([c0, ck]))
                        if board.grid[t] == 0 and d0 in board.candidates[t]
                    ]
                    if targets:
                        sig = ("t1", d0, tuple(targets))
                        if sig not in seen_outcomes:
                            seen_outcomes.add(sig)
                            hints.append(
                                HintStep(
                                    technique_id="aic",
                                    name="Alternating Inference Chain (AIC)",
                                    tier=5,
                                    action_type="eliminate",
                                    eliminations=[
                                        {"cell": t, "digits": [d0]} for t in targets
                                    ],
                                    focus_cells=sorted({c for c, _ in path}),
                                    highlight_candidates=[
                                        {
                                            "cell": c,
                                            "digits": [d],
                                            "role": "chain_a"
                                            if idx % 2 == 0
                                            else "chain_b",
                                        }
                                        for idx, (c, d) in enumerate(path)
                                    ]
                                    + [
                                        {
                                            "cell": t,
                                            "digits": [d0],
                                            "role": "eliminate",
                                        }
                                        for t in targets
                                    ],
                                    explanation=(
                                        f"AIC Type 1: Alternating chain proves {cell_name(c0)}={d0} or "
                                        f"{cell_name(ck)}={d0}. Either way, {d0} is eliminated from "
                                        f"{', '.join(cell_name(t) for t in targets)}."
                                    ),
                                )
                            )
                # Type 2: different digits, endpoints see each other (or same cell)
                elif d0 != dk and start < cur:
                    if c0 == ck:
                        others = sorted(board.candidates[c0] - {d0, dk})
                        if others:
                            sig = ("t2_same", c0, tuple(others))
                            if sig not in seen_outcomes:
                                seen_outcomes.add(sig)
                                hints.append(
                                    HintStep(
                                        technique_id="aic",
                                        name="Alternating Inference Chain (AIC)",
                                        tier=5,
                                        action_type="eliminate",
                                        eliminations=[{"cell": c0, "digits": others}],
                                        focus_cells=sorted({c for c, _ in path}),
                                        highlight_candidates=[
                                            {
                                                "cell": c,
                                                "digits": [d],
                                                "role": "chain_a"
                                                if idx % 2 == 0
                                                else "chain_b",
                                            }
                                            for idx, (c, d) in enumerate(path)
                                        ]
                                        + [
                                            {
                                                "cell": c0,
                                                "digits": others,
                                                "role": "eliminate",
                                            }
                                        ],
                                        explanation=(
                                            f"AIC Discontinuous Loop: {cell_name(c0)} must be either {d0} or {dk}, "
                                            f"eliminating {', '.join(map(str, others))} from {cell_name(c0)}."
                                        ),
                                    )
                                )
                    elif sees(c0, ck):
                        elims = []
                        hl = []
                        if dk in board.candidates[c0]:
                            elims.append({"cell": c0, "digits": [dk]})
                            hl.append({"cell": c0, "digits": [dk], "role": "eliminate"})
                        if d0 in board.candidates[ck]:
                            elims.append({"cell": ck, "digits": [d0]})
                            hl.append({"cell": ck, "digits": [d0], "role": "eliminate"})
                        if elims:
                            sig = ("t2_diff", c0, dk, ck, d0)
                            if sig not in seen_outcomes:
                                seen_outcomes.add(sig)
                                hints.append(
                                    HintStep(
                                        technique_id="aic",
                                        name="Alternating Inference Chain (AIC)",
                                        tier=5,
                                        action_type="eliminate",
                                        eliminations=elims,
                                        focus_cells=sorted({c for c, _ in path}),
                                        highlight_candidates=[
                                            {
                                                "cell": c,
                                                "digits": [d],
                                                "role": "chain_a"
                                                if idx % 2 == 0
                                                else "chain_b",
                                            }
                                            for idx, (c, d) in enumerate(path)
                                        ]
                                        + hl,
                                        explanation=(
                                            f"AIC Type 2: Since {cell_name(c0)}={d0} or {cell_name(ck)}={dk} "
                                            f"and both cells see each other, {cell_name(c0)} cannot be {dk} "
                                            f"and {cell_name(ck)} cannot be {d0}."
                                        ),
                                    )
                                )

            if links >= max_links:
                continue

            if need_strong:
                for nxt in sorted(strong.get(cur, set())):
                    if nxt not in path:
                        queue.append((nxt, path + (nxt,), False))
            else:
                for nxt in sorted(weak.get(cur, set())):
                    if nxt not in path:
                        queue.append((nxt, path + (nxt,), True))

            if len(hints) >= 8:
                return hints
    return hints


def detect_tier5(board: Board) -> List[HintStep]:
    return (
        detect_bug_plus_one(board)
        + detect_simple_coloring(board)
        + detect_x_chain(board)
        + detect_xy_chain(board)
        + detect_aic(board)
    )
