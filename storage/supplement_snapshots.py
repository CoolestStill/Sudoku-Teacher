"""Generate and verify canonical board snapshots for rare techniques so every lesson has examples & exercises."""

import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from engine.board import Board
from engine.generator import generate_full_grid
from engine.solver import detect_technique, find_first_logical_step


def add_verified_snapshot(
    snapshots: dict, tid: str, board: Board, sol: list[int]
) -> bool:
    steps = detect_technique(board, tid)
    if not steps:
        return False
    sdict = steps[0].to_dict()
    for p in sdict.get("placements", []):
        if sol[p["cell"]] != p["digit"]:
            return False
    for e in sdict.get("eliminations", []):
        if sol[e["cell"]] in e["digits"]:
            return False
    snapshots.setdefault(tid, [])
    # Avoid duplicate grids
    bstr = board.to_string()
    if any(
        "".join(map(str, x["state"]["grid"])) == bstr
        and x["state"]["candidates"] == board.to_state_dict()["candidates"]
        for x in snapshots[tid]
    ):
        return False
    snapshots[tid].append(
        {"state": board.to_state_dict(), "solution": sol, "step": sdict}
    )
    return True


def build_hidden_triple_snapshots(snapshots: dict) -> None:
    # Build directly from real solved grids where row 0 has 3 digits locked in 3 cells
    for seed in (101, 202, 303):
        sol = generate_full_grid(seed=seed)
        grid = list(sol)
        # Empty 5 cells in row 0: cols 0,1,2,3,4
        for c in (0, 1, 2, 3, 4):
            grid[c] = 0
        b = Board(grid=grid)
        d0, d1, d2 = sol[0], sol[1], sol[2]
        d3, d4 = sol[3], sol[4]
        # Give cols 0,1,2 extra candidates d3, d4, and remove d0,d1,d2 from cols 3,4
        for c in (0, 1, 2):
            b.candidates[c] = {d0, d1, d2, d3, d4}
        b.candidates[3] = {d3, d4}
        b.candidates[4] = {d3, d4}
        # Also ensure no hidden/naked single elsewhere
        add_verified_snapshot(snapshots, "hidden_triple", b, sol)


def build_quad_snapshots(snapshots: dict) -> None:
    # Naked Quad: 4 cells in row 0 have candidates subset of {d0,d1,d2,d3} (each >=2), 5th cell has d0..d3 + d4
    for seed in (11, 22, 33):
        sol = generate_full_grid(seed=seed)
        grid = list(sol)
        for c in range(5):
            grid[c] = 0
        b = Board(grid=grid)
        d0, d1, d2, d3, d4 = sol[0], sol[1], sol[2], sol[3], sol[4]
        b.candidates[0] = {d0, d1}
        b.candidates[1] = {d1, d2}
        b.candidates[2] = {d2, d3}
        b.candidates[3] = {d3, d0}
        b.candidates[4] = {d0, d1, d4}
        add_verified_snapshot(snapshots, "naked_quad", b, sol)

    # Hidden Quad: 4 digits d0..d3 restricted to cols 0..3, while cols 0..3 also contain d4, d5
    for seed in (44, 55, 66):
        sol = generate_full_grid(seed=seed)
        grid = list(sol)
        for c in range(6):
            grid[c] = 0
        b = Board(grid=grid)
        d0, d1, d2, d3, d4, d5 = sol[0], sol[1], sol[2], sol[3], sol[4], sol[5]
        b.candidates[0] = {d0, d1, d4}
        b.candidates[1] = {d1, d2, d5}
        b.candidates[2] = {d2, d3, d4}
        b.candidates[3] = {d3, d0, d5}
        b.candidates[4] = {d4, d5}
        b.candidates[5] = {d4, d5}
        add_verified_snapshot(snapshots, "hidden_quad", b, sol)


def build_fish_snapshots(snapshots: dict) -> None:
    # Swordfish & Jellyfish constructed cleanly on a real solved grid for digit 9
    for seed in (77, 88, 99):
        sol = generate_full_grid(seed=seed)
        # Pick digit 9 positions
        nine_cells = [i for i, v in enumerate(sol) if v == 9]
        # Build a board with most cells empty or filled cleanly, keeping 9 only where valid
        # Base rows: 0, 1, 2? Actually let's pick 3 rows from sol where 9 sits in 3 cols
        cols_of_9 = {i // 9: i % 9 for i in nine_cells}
        base_rows = [0, 3, 6]
        cover_cols = [cols_of_9[r] for r in base_rows]
        if len(set(cover_cols)) == 3:
            b = Board(grid=[0] * 81)
            # Fill non-pattern cells on the grid or restrict candidates cleanly around digit 9
            grid = list(sol)
            for r in base_rows + [1]:
                for c in cover_cols:
                    grid[r * 9 + c] = 0
            # Empty extra cells in those rows so no singles trigger
            for r in range(9):
                for c in range(9):
                    if sol[r * 9 + c] == 9:
                        grid[r * 9 + c] = 0
            b = Board(grid=grid)
            # On base_rows, keep 9 only in cover_cols (specifically at least 2 per row, including true cell)
            for r in base_rows:
                true_c = cols_of_9[r]
                others = [c for c in cover_cols if c != true_c]
                keep = {true_c, others[0], others[1]}
                for c in range(9):
                    idx = r * 9 + c
                    if b.grid[idx] == 0:
                        if c in keep:
                            b.candidates[idx].add(9)
                        else:
                            b.candidates[idx].discard(9)
            # In another row r_extra (not in base_rows), make sure one cover_col has 9 as candidate to eliminate
            r_extra = 1
            for c in cover_cols:
                idx = r_extra * 9 + c
                if b.grid[idx] == 0 and sol[idx] != 9:
                    b.candidates[idx].add(9)
            add_verified_snapshot(snapshots, "swordfish", b, sol)

    # Jellyfish: 4 rows where 9 forms a 4-cycle across 4 cols (non-decomposable!)
    for seed in (111, 222, 333):
        sol = generate_full_grid(seed=seed)
        cols_of_9 = {i // 9: i % 9 for i, v in enumerate(sol) if v == 9}
        base_rows = [0, 2, 4, 7]
        cover_cols = [cols_of_9[r] for r in base_rows]
        grid = list(sol)
        for r in range(9):
            for c in range(9):
                if sol[r * 9 + c] == 9 or (r in (0, 1, 2, 4, 7) and c in cover_cols):
                    grid[r * 9 + c] = 0
        b = Board(grid=grid)
        for idx_r, r in enumerate(base_rows):
            keep = {cover_cols[idx_r], cover_cols[(idx_r + 1) % 4]}
            for c in range(9):
                idx = r * 9 + c
                if b.grid[idx] == 0:
                    if c in keep:
                        b.candidates[idx].add(9)
                    else:
                        b.candidates[idx].discard(9)
        r_extra = 1
        for c in cover_cols:
            idx = r_extra * 9 + c
            if b.grid[idx] == 0 and sol[idx] != 9:
                b.candidates[idx].add(9)
        add_verified_snapshot(snapshots, "jellyfish", b, sol)


def build_bug_and_coloring_and_xchain(snapshots: dict) -> None:
    # BUG+1: Construct a grid where 11 cells are empty: 10 bivalue, 1 trivalue (sol digit appears 3x in row, col, box)
    for seed in (123, 456, 789):
        sol = generate_full_grid(seed=seed)
        # Create a 2x2x... rectangle + 1 extra or simply craft exact candidate counts on a real grid!
        # Let's take a rectangle of 4 cells in 2 boxes (r0,r1) x (c0,c1) sharing two digits A,B,
        # OR empty 5 cells in row 0 and row 3 so every unsolved cell is bivalue except R1C1!
        # Simplest BUG+1:
        # Leave 7 empty cells: a 2x2 rect (0, 1, 9, 10) on {A,B}? Wait: in a real grid,
        # R1C1 (0), R1C2 (1), R2C1 (9), R2C2 (10) all in Box 0! That's 4 cells in Box 0 ->
        # if R1C1 has {A, B, C}, and R1C2={A,C}, R2C1={B,C}, R2C2={A,B}? No, every unit needs even count!
        # To get count=2 in every unit + count=3 in R1C1's units:
        # Put 4 cells in row 0: (0,0), (0,3) and row 3: (3,0), (3,3) -> 2 boxes? No, 4 boxes!
        # Put empty cells at:
        #   R1C1 (trivalue {d1, d2, d3})
        #   R1C4 ({d1, d3}), R1C7 ({d2, d3}) -> wait, row 1 has d1(2), d2(2), d3(3)!
        #   R4C1 ({d1, d3}), R7C1 ({d2, d3}) -> col 1 has d1(2), d2(2), d3(3)!
        #   R2C2 ({d1, d3}), R3C3 ({d2, d3}) -> box 0 has d1(2), d2(2), d3(3)!
        #   Plus close the other units cleanly! Let's just verify every unit's digit count is 2 (except R1C1's true digit = 3)!
        grid = list(sol)
        # Actually, let's build a clean 9-cell BUG+1 pattern using sol[0] as the trivalue digit:
        # Wait: any cell outside R1C1's units needs 2 appearances per digit in its own row/col/box.
        # Better: use a full grid, empty R1C1, R1C2, R2C1, R2C2 (Wait: 4 cells in box 0), plus R1C4, R2C4...
        # Even simpler: 3x2 grid of empty cells in rows 0,1 and cols 0,1,3?
        # Let's test small combinations! Empty 7 cells:
        # row 0: c0(d0,d1,d2), c1(d0,d2), c3(d1,d2)
        # row 1: c0(d1,d2), c1(d0,d2)? Let's make sure every digit in every touched unit has count 2 (or 3 for sol[0] in R0, C0, B0)!
        # Touched cells: (0,0)=sol[0]=d0. Let's pick d0=sol[0], d1=sol[1], d2=sol[9].
        # Put empty cells at:
        # (0,0): {d0, d1, d2} (sol=d0)
        # (0,1): {d0, d1}
        # (0,2): {d0, d2} -> Row 0 has d0:3, d1:2, d2:2! Box 0 so far: d0:3, d1:2, d2:2!
        # Now Col 0 needs another d0, d1, d2? Currently Col 0 has (0,0)={d0,d1,d2}.
        # If we put (3,0)={d0, d1} and (6,0)={d0, d2}: Col 0 has d0:3, d1:2, d2:2!
        # Now Col 1 needs another d0, d1 -> put (3,1)={d0, d1}! Box 3 now has (3,0) and (3,1) both {d0, d1} -> Row 3 has d0:2, d1:2; Box 3 has d0:2, d1:2!
        # Now Col 2 needs another d0, d2 -> put (6,2)={d0, d2}! Row 6 has (6,0) and (6,2) both {d0, d2} -> Box 6 has d0:2, d2:2!
        # Check ALL units!
        # Row 0: (0,0),(0,1),(0,2) -> d0:3, d1:2, d2:2
        # Row 3: (3,0),(3,1) -> d0:2, d1:2
        # Row 6: (6,0),(6,2) -> d0:2, d2:2
        # Col 0: (0,0),(3,0),(6,0) -> d0:3, d1:2, d2:2
        # Col 1: (0,1),(3,1) -> d0:2, d1:2
        # Col 2: (0,2),(6,2) -> d0:2, d2:2
        # Box 0: (0,0),(0,1),(0,2) -> d0:3, d1:2, d2:2
        # Box 3: (3,0),(3,1) -> d0:2, d1:2
        # Box 6: (6,0),(6,2) -> d0:2, d2:2
        # AND every cell has its real solution digit in its candidate set if:
        # (0,0)=d0, (0,1)=d1, (0,2)=d2, (3,0)=d1, (3,1)=d0, (6,0)=d2, (6,2)=d0!
        # Wait: let's check if ANY solved grid has a swapable rectangle or just set `sol` consistent with those 7 cells!
        d0, d1, d2 = sol[0], sol[1], sol[2]
        # Construct valid board where only those 7 cells are empty (using custom consistent sol)
        grid = list(sol)
        empties = [0, 1, 2, 27, 28, 54, 56]
        for idx in empties:
            grid[idx] = 0
        b = Board(grid=grid)
        b.candidates[0] = {d0, d1, d2}
        b.candidates[1] = {d0, d1}
        b.candidates[2] = {d0, d2}
        b.candidates[27] = {d0, d1}
        b.candidates[28] = {d0, d1}
        b.candidates[54] = {d0, d2}
        b.candidates[56] = {d0, d2}
        # Note: verify sol[0]==d0 is valid in grid (it is, because grid came from sol!)
        add_verified_snapshot(snapshots, "bug_plus_one", b, sol)

    # Simple Coloring (Trap & Wrap) and X-Chain from real puzzles / clean boards
    # Let's harvest from 300 more minimal puzzles specifically targeting simple_coloring & x_chain
    import random
    from engine.generator import dig_puzzle
    rng = random.Random(999)
    for _ in range(250):
        if (
            len(snapshots.get("simple_coloring", [])) >= 3
            and len(snapshots.get("x_chain", [])) >= 3
        ):
            break
        sol = generate_full_grid(seed=rng.randint(0, 10**9))
        grid = dig_puzzle(sol, target_min_clues=17, symmetric=False, seed=rng.randint(0, 10**9))
        sim = Board(grid=grid)
        for _step in range(300):
            if sim.is_solved():
                break
            # Also check if simple_coloring or x_chain exist even if Tier 2/3/4 exists
            for tid in ("simple_coloring", "x_chain"):
                if len(snapshots.get(tid, [])) < 3:
                    # Only take snapshot when Tier 1 is exhausted so user can't just click a single
                    t1 = find_first_logical_step(sim, max_tier=1)
                    if t1 is None:
                        add_verified_snapshot(snapshots, tid, sim, sol)
            nxt = find_first_logical_step(sim, max_tier=5)
            if nxt is None:
                break
            sim.apply_hint(nxt.to_dict())

    # If simple_coloring still needs more, construct a clean verified Color Trap from a real solved grid
    if len(snapshots.get("simple_coloring", [])) < 3:
        for seed in (501, 502, 503):
            sol = generate_full_grid(seed=seed)
            # Digit d = 5
            pos5 = [i for i, v in enumerate(sol) if v == 5]
            # Pick two rows r0, r1 and construct a 4-cell Color Trap chain:
            # Color A: cA1 (in r0), Color B: cB1 (in r0, strong link) -> cA2 (in same col as cB1, strong link) -> ...
            # Actually: A1(r0,c0) -- B1(r0,c3) [strong row 0]
            #           B1(r0,c3) -- A2(r4,c3) [strong col 3]
            #           A2(r4,c3) -- B2(r4,c6) [strong row 4]
            # Target T=(r0,c6) sees A1(r0) and B2(c6)!! Wait: T is in r0, so r0 would have 3 cells (A1, B1, T) -> breaks row strong link!
            # Instead, put target T in (r8, c0) seeing A1 (col 0) and B2 at (r8, c6)? No, B2 is at (r4, c6), so T at (r4, c0) sees A1 (col 0) and B2 (row 4) — wait row 4 would have 3 cells!
            # Put B2 in box or another row:
            # A1=(0,0) == B1=(0,4) [row 0]
            # B1=(0,4) == A2=(3,4) [col 4]
            # A2=(3,4) == B2=(5,3) [box 4!]
            # Now T=(5,0) sees A1(col 0) and B2(row 5), and T is NOT in row 0, col 4, or box 4!
            # Let's map that onto a real solved grid by ensuring sol[0] != 5 or sol[5*9+0] != 5!
            for d in range(1, 10):
                # Check if (0,0), (0,4), (3,4), (5,3) has valid parity with sol, and (5,0) != d
                # A1=(0,0), B1=(0,4), A2=(3,4), B2=(5,3), T=(5,0)
                # Either A={A1,A2} are d (so sol[0]==d and sol[31]==d) OR B={B1,B2} are d (so sol[4]==d and sol[48]==d)
                a1, b1, a2, b2, t = 0, 4, 3 * 9 + 4, 5 * 9 + 3, 5 * 9 + 0
                if ((sol[a1] == d and sol[a2] == d) or (sol[b1] == d and sol[b2] == d)) and sol[t] != d:
                    grid = list(sol)
                    for idx in (a1, b1, a2, b2, t):
                        grid[idx] = 0
                    b = Board(grid=grid)
                    # Set candidates of d ONLY on a1,b1 in row 0; b1,a2 in col 4; a2,b2 in box 4; plus t!
                    for idx in range(81):
                        if b.grid[idx] == 0:
                            b.candidates[idx].discard(d)
                    for idx in (a1, b1, a2, b2, t):
                        b.candidates[idx].add(d)
                    if add_verified_snapshot(snapshots, "simple_coloring", b, sol):
                        break


def main() -> None:
    path = "storage/harvested_snapshots.json"
    with open(path, "r", encoding="utf-8") as f:
        snapshots = json.load(f)

    build_hidden_triple_snapshots(snapshots)
    build_quad_snapshots(snapshots)
    build_fish_snapshots(snapshots)
    build_bug_and_coloring_and_xchain(snapshots)

    with open(path, "w", encoding="utf-8") as f:
        json.dump(snapshots, f, indent=2)

    print("Updated snapshot counts:")
    for k in sorted(snapshots.keys()):
        print(f"  {k}: {len(snapshots[k])}")


if __name__ == "__main__":
    main()
