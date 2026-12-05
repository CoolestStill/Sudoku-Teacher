"""Sudoku board representation with placed digits and candidate pencil marks."""

from __future__ import annotations

from typing import Dict, FrozenSet, Iterable, List, Optional, Set, Tuple

ROWS: Tuple[Tuple[int, ...], ...] = tuple(
    tuple(r * 9 + c for c in range(9)) for r in range(9)
)
COLS: Tuple[Tuple[int, ...], ...] = tuple(
    tuple(r * 9 + c for r in range(9)) for c in range(9)
)
BOXES: Tuple[Tuple[int, ...], ...] = tuple(
    tuple(
        ((b // 3) * 3 + dr) * 9 + ((b % 3) * 3 + dc)
        for dr in range(3)
        for dc in range(3)
    )
    for b in range(9)
)

ALL_UNITS: Tuple[Tuple[str, int, Tuple[int, ...]], ...] = (
    tuple(("row", i, ROWS[i]) for i in range(9))
    + tuple(("col", i, COLS[i]) for i in range(9))
    + tuple(("box", i, BOXES[i]) for i in range(9))
)


def cell_rc(idx: int) -> Tuple[int, int]:
    return idx // 9, idx % 9


def cell_box(idx: int) -> int:
    r, c = idx // 9, idx % 9
    return (r // 3) * 3 + (c // 3)


def cell_name(idx: int) -> str:
    return f"R{idx // 9 + 1}C{idx % 9 + 1}"


def unit_label(unit_type: str, unit_idx: int) -> str:
    if unit_type == "row":
        return f"Row {unit_idx + 1}"
    if unit_type == "col":
        return f"Column {unit_idx + 1}"
    return f"Box {unit_idx + 1}"


PEERS: Tuple[FrozenSet[int], ...] = tuple(
    frozenset(
        (set(ROWS[i // 9]) | set(COLS[i % 9]) | set(BOXES[cell_box(i)])) - {i}
    )
    for i in range(81)
)


def sees(a: int, b: int) -> bool:
    return a != b and b in PEERS[a]


def common_peers(cells: Iterable[int]) -> Set[int]:
    cell_list = list(cells)
    if not cell_list:
        return set()
    result = set(PEERS[cell_list[0]])
    for c in cell_list[1:]:
        result &= PEERS[c]
    return result


class Board:
    """Represents a 9x9 Sudoku puzzle with explicit candidate tracking."""

    def __init__(
        self,
        grid: Optional[List[int]] = None,
        candidates: Optional[List[Set[int]]] = None,
        givens: Optional[List[bool]] = None,
    ) -> None:
        self.grid: List[int] = list(grid) if grid is not None else [0] * 81
        if len(self.grid) != 81:
            raise ValueError("Grid must have length 81")

        if givens is not None:
            self.givens = list(givens)
        else:
            self.givens = [v != 0 for v in self.grid]

        if candidates is not None:
            self.candidates: List[Set[int]] = [set(c) for c in candidates]
        else:
            self.candidates = [set() for _ in range(81)]
            self.reset_candidates()

    @classmethod
    def from_string(cls, s: str) -> "Board":
        cleaned = [ch for ch in s.strip() if ch in "0123456789."]
        if len(cleaned) != 81:
            raise ValueError(f"Expected 81 cells, got {len(cleaned)}")
        grid = [0 if ch in ("0", ".") else int(ch) for ch in cleaned]
        return cls(grid=grid)

    @classmethod
    def from_state_dict(cls, data: Dict[str, object]) -> "Board":
        grid = [int(x) for x in data["grid"]]  # type: ignore[index]
        raw_cands = data.get("candidates")
        givens = data.get("givens")
        cands = (
            [set(int(d) for d in c) for c in raw_cands]  # type: ignore[union-attr]
            if raw_cands is not None
            else None
        )
        givens_list = (
            [bool(g) for g in givens]  # type: ignore[union-attr]
            if givens is not None
            else None
        )
        return cls(grid=grid, candidates=cands, givens=givens_list)

    def to_string(self) -> str:
        return "".join(str(v) for v in self.grid)

    def to_state_dict(self) -> Dict[str, object]:
        return {
            "grid": list(self.grid),
            "candidates": [sorted(c) for c in self.candidates],
            "givens": list(self.givens),
        }

    def clone(self) -> "Board":
        return Board(
            grid=self.grid,
            candidates=self.candidates,
            givens=self.givens,
        )

    def reset_candidates(self) -> None:
        """Recompute all legal candidates purely from currently placed digits."""
        all_digits = {1, 2, 3, 4, 5, 6, 7, 8, 9}
        for idx in range(81):
            if self.grid[idx] != 0:
                self.candidates[idx] = set()
            else:
                used = {self.grid[p] for p in PEERS[idx] if self.grid[p] != 0}
                self.candidates[idx] = all_digits - used

    def place(self, idx: int, digit: int) -> None:
        """Place a digit and eliminate it from all peer candidates."""
        if not 1 <= digit <= 9:
            raise ValueError(f"Invalid digit {digit}")
        self.grid[idx] = digit
        self.candidates[idx] = set()
        for p in PEERS[idx]:
            self.candidates[p].discard(digit)

    def eliminate(self, idx: int, digit: int) -> bool:
        """Remove a candidate digit from a cell. Returns True if removed."""
        if digit in self.candidates[idx]:
            self.candidates[idx].remove(digit)
            return True
        return False

    def apply_hint(self, hint_dict: Dict[str, object]) -> None:
        """Apply a HintStep (or its dict representation) onto this board."""
        for p in hint_dict.get("placements", []):  # type: ignore[attr-defined]
            self.place(int(p["cell"]), int(p["digit"]))
        for e in hint_dict.get("eliminations", []):  # type: ignore[attr-defined]
            cell = int(e["cell"])
            for d in e["digits"]:
                self.eliminate(cell, int(d))

    def empty_cells(self) -> List[int]:
        return [i for i in range(81) if self.grid[i] == 0]

    def is_solved(self) -> bool:
        if any(v == 0 for v in self.grid):
            return False
        target = set(range(1, 10))
        for _, _, unit in ALL_UNITS:
            if {self.grid[i] for i in unit} != target:
                return False
        return True

    def has_conflicts(self) -> bool:
        for _, _, unit in ALL_UNITS:
            seen: Set[int] = set()
            for i in unit:
                v = self.grid[i]
                if v != 0:
                    if v in seen:
                        return True
                    seen.add(v)
        for i in range(81):
            if self.grid[i] == 0 and not self.candidates[i]:
                return True
        return False

    def cells_with_candidate_in_unit(
        self, unit: Tuple[int, ...], digit: int
    ) -> List[int]:
        return [i for i in unit if self.grid[i] == 0 and digit in self.candidates[i]]
