"""Structured Sudoku Curriculum (Tier 1 to Tier 5) with verified examples and exercises."""

from __future__ import annotations

import json
import os
from typing import Dict, List, Optional

from engine.board import Board
from engine.solver import detect_technique
from engine.types import TIER_LABELS

SNAPSHOTS_PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "storage",
    "harvested_snapshots.json",
)

LESSON_SPECS: List[Dict[str, object]] = [
    # --- TIER 1: FUNDAMENTALS ---
    {
        "id": "full_house",
        "name": "Full House (Last Digit)",
        "tier": 1,
        "summary": "When a row, column, or 3x3 box has 8 digits already placed, the 9th empty cell must take the single missing digit.",
        "how_to_spot": "Scan almost-complete houses first. Whenever you place a digit, immediately check if its row, column, or box now has 8 filled cells.",
        "key_rule": "8 filled cells in one house -> 1 remaining digit.",
        "common_trap": "Skipping a box with 8 cells while hunting for harder patterns elsewhere.",
    },
    {
        "id": "naked_single",
        "name": "Naked Single",
        "tier": 1,
        "summary": "A cell that has only one legal candidate left because all other 8 digits appear in its row, column, or box.",
        "how_to_spot": "Check cells in crowded intersections (where a dense row, column, and box meet) or watch your pencil marks for singletons.",
        "key_rule": "Cell has 1 candidate -> place that digit immediately.",
        "common_trap": "Missing a peer in the diagonal corner of the same 3x3 box.",
    },
    {
        "id": "hidden_single",
        "name": "Hidden Single",
        "tier": 1,
        "summary": "A digit that can only fit in one single cell within a row, column, or box — even if that cell still has other candidates.",
        "how_to_spot": "Scan digits 1–9 through bands (3 boxes at a time). Cross-hatching lines quickly isolate single valid spots in a box.",
        "key_rule": "Digit appears in only 1 cell of a house -> place it there.",
        "common_trap": "Looking only at cell candidate counts instead of scanning digit-by-digit across houses.",
    },
    # --- TIER 2: INTERSECTIONS & SUBSETS ---
    {
        "id": "pointing",
        "name": "Pointing Pairs & Triples",
        "tier": 2,
        "summary": "When all candidates for a digit inside a 3x3 box lie along a single row or column, that digit cannot appear anywhere else in that row or column.",
        "how_to_spot": "When cross-hatching a digit into a box leaves 2 or 3 aligned cells in one line, immediately project that line outward.",
        "key_rule": "Box-confined line -> eliminate outside the box along that line.",
        "common_trap": "Forgetting to check whether the digit ALSO appears elsewhere in the box before eliminating along the line.",
    },
    {
        "id": "box_line_reduction",
        "name": "Box-Line Reduction (Claiming)",
        "tier": 2,
        "summary": "The reverse of Pointing: when all candidates for a digit in a row or column fall inside one single 3x3 box, eliminate that digit from all other cells in that box.",
        "how_to_spot": "Scan a row or column for a digit whose candidates only appear within one 3-cell chute of a box.",
        "key_rule": "Line-confined box -> eliminate from the rest of the box.",
        "common_trap": "Mixing up direction: Pointing goes Box -> Line; Claiming goes Line -> Box.",
    },
    {
        "id": "naked_pair",
        "name": "Naked Pair",
        "tier": 2,
        "summary": "Two cells in the same house that contain only the exact same two candidates {A, B}. Those two digits are locked into those two cells.",
        "how_to_spot": "Scan houses for identical 2-candidate (bivalue) cells.",
        "key_rule": "2 cells with {A, B} in one house -> remove A and B from all other cells in that house.",
        "common_trap": "Applying the elimination across the wrong house when the two cells only share a row, not a box.",
    },
    {
        "id": "hidden_pair",
        "name": "Hidden Pair",
        "tier": 2,
        "summary": "Two digits in a house that only appear in the exact same two cells, even though those cells hold extra clutter candidates.",
        "how_to_spot": "Compare candidate counts per digit in a house: find two digits that each appear exactly twice, in the same two cells.",
        "key_rule": "2 digits confined to 2 cells -> strip all OTHER candidates from those 2 cells.",
        "common_trap": "Removing the pair digits instead of removing the extra clutter candidates inside the two cells.",
    },
    {
        "id": "naked_triple",
        "name": "Naked Triple",
        "tier": 2,
        "summary": "Three cells in a house whose combined candidate set has only 3 digits total (e.g., {1,2}, {2,3}, {1,3}).",
        "how_to_spot": "Look for three cells in a house that each have 2 or 3 candidates drawn from the same 3-digit pool.",
        "key_rule": "3 cells using at most 3 digits -> remove those 3 digits from all other cells in that house.",
        "common_trap": "Assuming every cell in a Naked Triple must contain all 3 candidates — bivalue subsets like {1,2}, {2,3}, {1,3} qualify!",
    },
    {
        "id": "hidden_triple",
        "name": "Hidden Triple",
        "tier": 2,
        "summary": "Three digits in a house that appear only within the same three cells.",
        "how_to_spot": "Look for three digits in a house that each have 2–3 occurrences and share the exact same 3-cell footprint.",
        "key_rule": "3 digits confined to 3 cells -> strip all other candidates from those 3 cells.",
        "common_trap": "Overlooking a Hidden Triple because each cell doesn't carry all three digits.",
    },
    {
        "id": "naked_quad",
        "name": "Naked Quad",
        "tier": 2,
        "summary": "Four cells in a house whose combined candidate union contains exactly 4 digits.",
        "how_to_spot": "Usually easiest to spot when a house has 5 empty cells and one extra cell holds a 5th digit, or as the complement of a Hidden Subset.",
        "key_rule": "4 cells sharing at most 4 digits -> remove those 4 digits from remaining cells in the house.",
        "common_trap": "Accidental Naked Pair inside the 4 cells — verify no smaller subset already locks part of the digits.",
    },
    {
        "id": "hidden_quad",
        "name": "Hidden Quad",
        "tier": 2,
        "summary": "Four digits in a house that are restricted exclusively to the same four cells.",
        "how_to_spot": "Spot the complement: in a house with 6 empty cells, if 2 cells share no candidates with 4 locked digits, those 4 digits form a Hidden Quad.",
        "key_rule": "4 digits confined to 4 cells -> remove all other candidates from those 4 cells.",
        "common_trap": "Spending too long hunting Quads when a Naked Pair on the complementary cells does the exact same work faster.",
    },
    # --- TIER 3: FISH & SINGLE-DIGIT PATTERNS ---
    {
        "id": "x_wing",
        "name": "X-Wing",
        "tier": 3,
        "summary": "A digit appears in exactly 2 columns in two different rows, and those 2 columns align vertically, forming a rectangle.",
        "how_to_spot": "Filter/highlight one digit at a time and scan for rows with exactly 2 candidates forming a rectangle (or columns with 2 candidates).",
        "key_rule": "Aligned 2x2 base rows -> eliminate the digit from all OTHER rows in those 2 columns (and vice versa).",
        "common_trap": "Eliminating along the base rows instead of the perpendicular cover columns!",
    },
    {
        "id": "skyscraper",
        "name": "Skyscraper",
        "tier": 3,
        "summary": "A shifted X-Wing: two rows (or columns) each have 2 candidates for a digit, sharing one aligned column while the other two ends are misaligned.",
        "how_to_spot": "Highlight one digit's conjugate pairs (rows/cols with 2 spots). If two pairs share one column/row and differ in the other, you have a Skyscraper.",
        "key_rule": "At least one of the two unaligned 'roof' cells must hold the digit -> eliminate from any cell seeing BOTH roofs.",
        "common_trap": "Checking peers of the aligned base cells instead of the two unaligned roof endpoints.",
    },
    {
        "id": "two_string_kite",
        "name": "2-String Kite",
        "tier": 3,
        "summary": "One row conjugate pair and one column conjugate pair for the same digit connect inside a shared 3x3 box.",
        "how_to_spot": "Find a box containing one end of a 2-cell row link and one end of a 2-cell column link (distinct cells) for the same digit.",
        "key_rule": "The two endpoints outside the box cannot both be false -> eliminate the digit from the cell seeing both outside endpoints.",
        "common_trap": "Using the same intersection cell for both strings — the box must connect two DISTINCT cells.",
    },
    {
        "id": "empty_rectangle",
        "name": "Empty Rectangle",
        "tier": 3,
        "summary": "Inside a box, a digit's candidates form an L-shape along one row and one column. Paired with an outside conjugate pair, it forces an elimination at the intersection.",
        "how_to_spot": "Find a box where a digit isn't in a single line, yet fits inside one row + one column cross. Follow one arm to an outside 2-cell strong link.",
        "key_rule": "If placing the digit at the target intersection eliminates both arms of the box, that target is impossible.",
        "common_trap": "Forgetting that the outside strong link must lie completely outside the Empty Rectangle box.",
    },
    {
        "id": "swordfish",
        "name": "Swordfish",
        "tier": 3,
        "summary": "The 3-line extension of X-Wing: 3 rows whose candidates for a digit fall within the same 3 columns (2–3 candidates per row).",
        "how_to_spot": "Scan a single digit for rows with 2 or 3 candidates whose column positions overlap into a 3-column set.",
        "key_rule": "3 base rows in 3 cover columns -> eliminate the digit from all other rows in those 3 columns.",
        "common_trap": "Including a row that actually has a 4th candidate outside the 3 cover columns.",
    },
    {
        "id": "jellyfish",
        "name": "Jellyfish",
        "tier": 3,
        "summary": "The 4-line extension of X-Wing/Swordfish: 4 rows whose candidates for a digit fall entirely inside 4 columns.",
        "how_to_spot": "Rare in practice — look for 4 sparse rows (2–4 candidates each) for one digit aligning into 4 columns.",
        "key_rule": "4 base rows in 4 cover columns -> eliminate the digit from other rows in those 4 columns.",
        "common_trap": "Missing that 2 or 3 of the lines actually form a simpler X-Wing or Swordfish.",
    },
    # --- TIER 4: WINGS & UNIQUENESS ---
    {
        "id": "xy_wing",
        "name": "XY-Wing",
        "tier": 4,
        "summary": "A bivalue pivot {A, B} sees two bivalue wings {A, Z} and {B, Z}. Regardless of whether the pivot is A or B, one wing must be Z.",
        "how_to_spot": "Pick a bivalue cell {A, B} as pivot and check its peers for two bivalue cells holding {A, Z} and {B, Z} sharing a common digit Z.",
        "key_rule": "Any cell seeing BOTH wings (it does not need to see the pivot) cannot be Z.",
        "common_trap": "Requiring the target cell to see the pivot — only seeing the two wings is required!",
    },
    {
        "id": "xyz_wing",
        "name": "XYZ-Wing",
        "tier": 4,
        "summary": "Like XY-Wing, but the pivot has 3 candidates {A, B, Z} and sees two wings {A, Z} and {B, Z}. Now Z could also live in the pivot.",
        "how_to_spot": "Check trivalue cells {A, B, Z} that see two bivalue subsets {A, Z} and {B, Z} (typically one wing is in the pivot's box and one in its line).",
        "key_rule": "Eliminate Z from cells that see ALL THREE cells (pivot + both wings).",
        "common_trap": "Eliminating Z from cells that only see the two wings but NOT the trivalue pivot.",
    },
    {
        "id": "w_wing",
        "name": "W-Wing",
        "tier": 4,
        "summary": "Two identical bivalue cells {A, B} that don't see each other are connected by a strong link (conjugate pair) on A, forcing one of them to be B.",
        "how_to_spot": "Find identical bivalue pairs {A, B} around the grid, then check if a row/col/box has only 2 places for A seeing those two cells.",
        "key_rule": "Strong link on A between the two {A, B} cells -> eliminate B from common peers of the two {A, B} cells.",
        "common_trap": "Eliminating A (the linking digit) instead of B (the non-linking digit).",
    },
    {
        "id": "unique_rectangle",
        "name": "Unique Rectangle (Types 1–4)",
        "tier": 4,
        "summary": "Valid Sudokus have 1 unique solution. Four corners across 2 rows, 2 cols, and EXACTLY 2 boxes cannot all collapse to {A, B}, or A and B could swap!",
        "how_to_spot": "Spot 2 or 3 bivalue cells {A, B} forming 3 corners of a rectangle across 2 boxes, then inspect the remaining roof cell(s).",
        "key_rule": "Type 1: remove A, B from single roof. Type 2: shared extra X -> remove X from common peers. Type 3: extra candidates form subset. Type 4: locked A in roof -> remove B.",
        "common_trap": "Applying Unique Rectangle across 4 different boxes — it ONLY works when the 4 corners span exactly 2 boxes!",
    },
    # --- TIER 5: CHAINS & COLORING ---
    {
        "id": "bug_plus_one",
        "name": "BUG+1",
        "tier": 5,
        "summary": "When every unsolved cell has 2 candidates EXCEPT one cell with 3 candidates, placing the digit appearing 3 times in its units prevents a deadly two-solution BUG.",
        "how_to_spot": "Late-game check: if the entire board is down to bivalue cells except a single trivalue cell, count its candidates in its row/col/box.",
        "key_rule": "Place the candidate in the trivalue cell that appears 3 times in its row, column, and box.",
        "common_trap": "Using BUG+1 when another cell still has 3+ candidates — ALL other unsolved cells must be bivalue.",
    },
    {
        "id": "simple_coloring",
        "name": "Simple Coloring (Singles Chains)",
        "tier": 5,
        "summary": "Follow conjugate pairs (2-cell strong links) for a single digit and alternate two colors (A and B). Either all A's are true or all B's are true.",
        "how_to_spot": "Pick a digit with many conjugate pairs and trace chains across rows, cols, and boxes.",
        "key_rule": "Color Wrap: if two same-color cells see each other, that entire color is false. Color Trap: any uncolored cell seeing both colors cannot be that digit.",
        "common_trap": "Coloring across weak links (3+ candidates in a house) — Simple Coloring ONLY links conjugate pairs!",
    },
    {
        "id": "x_chain",
        "name": "X-Chain",
        "tier": 5,
        "summary": "A single-digit chain alternating Strong (conjugate pair) and Weak (any peer) links, starting and ending with Strong links.",
        "how_to_spot": "Start from a conjugate pair on digit X, hop weakly to another conjugate pair, and end on a strong link.",
        "key_rule": "At least one endpoint of an odd-length Strong–Weak–...–Strong chain must be X -> eliminate X from common peers of both ends.",
        "common_trap": "Starting or ending the chain on a weak link — both ends MUST be strong links.",
    },
    {
        "id": "xy_chain",
        "name": "XY-Chain",
        "tier": 5,
        "summary": "A chain of bivalue cells where consecutive cells share a linking candidate, and both endpoints share target digit Z.",
        "how_to_spot": "Trace through connected bivalue cells: (Z,A) -> (A,B) -> (B,C) -> (C,Z). Look for two endpoints sharing Z that don't see each other.",
        "key_rule": "At least one endpoint must be Z -> eliminate Z from any cell seeing both endpoints.",
        "common_trap": "Jumping between two cells that don't actually share a row, column, or box.",
    },
    {
        "id": "aic",
        "name": "Alternating Inference Chain (AIC)",
        "tier": 5,
        "summary": "The master unification of all chains: nodes are (cell, digit) candidates linked by alternating Strong (bivalue / conjugate pair) and Weak (same cell / peer) links.",
        "how_to_spot": "Combine bivalue strong links (inside cells) with conjugate pair strong links (across houses) in one continuous alternating chain.",
        "key_rule": "Type 1: same digit endpoints -> eliminate from common peers. Type 2: different digits in seeing cells -> eliminate each endpoint's digit from the opposite cell.",
        "common_trap": "Losing track of link polarity: every odd link MUST be strong and every even link must be weak.",
    },
]


def _load_snapshots() -> Dict[str, List[Dict[str, object]]]:
    if not os.path.exists(SNAPSHOTS_PATH):
        return {}
    with open(SNAPSHOTS_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


def _build_curriculum() -> List[Dict[str, object]]:
    snapshots = _load_snapshots()
    lessons: List[Dict[str, object]] = []

    for spec in LESSON_SPECS:
        tid = str(spec["id"])
        tier = int(spec["tier"])  # type: ignore[arg-type]
        snaps = snapshots.get(tid, [])

        example = None
        exercises = []
        if snaps:
            ex0 = snaps[0]
            example = {
                "state": ex0["state"],
                "step": ex0["step"],
            }
            for idx, ex_snap in enumerate(snaps[1:], start=1):
                step = ex_snap["step"]
                action_type = step["action_type"]
                if action_type == "place":
                    prompt = (
                        f"Exercise {idx}: Apply {spec['name']} to find the forced digit placement."
                    )
                else:
                    elim_count = sum(len(e["digits"]) for e in step["eliminations"])
                    prompt = (
                        f"Exercise {idx}: Apply {spec['name']} to mark {elim_count} "
                        f"candidate elimination{'s' if elim_count != 1 else ''}."
                    )
                exercises.append(
                    {
                        "exercise_id": f"{tid}_{idx}",
                        "index": idx,
                        "prompt": prompt,
                        "action_type": action_type,
                        "expected_count": (
                            len(step["placements"])
                            if action_type == "place"
                            else sum(len(e["digits"]) for e in step["eliminations"])
                        ),
                        "state": ex_snap["state"],
                        "reference_step": step,
                    }
                )

        lessons.append(
            {
                **spec,
                "tier_label": TIER_LABELS[tier],
                "example": example,
                "exercises": exercises,
            }
        )
    return lessons


CURRICULUM: List[Dict[str, object]] = _build_curriculum()
LESSON_BY_ID: Dict[str, Dict[str, object]] = {
    str(lesson["id"]): lesson for lesson in CURRICULUM
}


def get_lessons_summary() -> List[Dict[str, object]]:
    return [
        {
            "id": l["id"],
            "name": l["name"],
            "tier": l["tier"],
            "tier_label": l["tier_label"],
            "summary": l["summary"],
            "exercises_count": len(l["exercises"]),  # type: ignore[arg-type]
        }
        for l in CURRICULUM
    ]


def get_lesson(technique_id: str) -> Optional[Dict[str, object]]:
    return LESSON_BY_ID.get(technique_id)


def validate_exercise(
    technique_id: str,
    exercise_index: int,
    placements: Optional[List[Dict[str, int]]] = None,
    eliminations: Optional[List[Dict[str, object]]] = None,
) -> Dict[str, object]:
    """Validate a user's exercise answer against ALL valid instances of the target technique."""
    lesson = LESSON_BY_ID.get(technique_id)
    if lesson is None:
        return {"correct": False, "message": "Unknown technique."}
    exercises: List[Dict[str, object]] = lesson["exercises"]  # type: ignore[assignment]
    if not (1 <= exercise_index <= len(exercises)):
        return {"correct": False, "message": "Unknown exercise."}

    ex = exercises[exercise_index - 1]
    board = Board.from_state_dict(ex["state"])  # type: ignore[arg-type]
    valid_steps = detect_technique(board, technique_id)
    ref_step = ex["reference_step"]

    if ex["action_type"] == "place":
        user_places = sorted(
            (int(p["cell"]), int(p["digit"])) for p in (placements or [])
        )
        if not user_places:
            return {
                "correct": False,
                "message": "Select a cell and enter the forced digit first.",
            }
        for step in valid_steps:
            step_places = sorted((p["cell"], p["digit"]) for p in step.placements)
            if user_places == step_places:
                return {
                    "correct": True,
                    "message": "Spot on! " + step.explanation,
                    "step": step.to_dict(),
                }
        return {
            "correct": False,
            "message": f"Not quite — look closely for {lesson['name']} and try again, or inspect the hint.",
        }

    # Elimination exercise
    user_elims: Dict[int, set[int]] = {}
    for e in eliminations or []:
        cell = int(e["cell"])
        for d in e.get("digits", []):  # type: ignore[union-attr]
            user_elims.setdefault(cell, set()).add(int(d))
    user_sig = tuple(
        sorted((c, tuple(sorted(ds))) for c, ds in user_elims.items() if ds)
    )
    if not user_sig:
        return {
            "correct": False,
            "message": "Mark at least one candidate to eliminate using Eliminate Mode.",
        }

    for step in valid_steps:
        step_sig = tuple(
            sorted(
                (e["cell"], tuple(sorted(e["digits"])))
                for e in step.eliminations
                if e.get("digits")
            )
        )
        if user_sig == step_sig:
            return {
                "correct": True,
                "message": "Exact match! " + step.explanation,
                "step": step.to_dict(),
            }

    # Partial feedback if user selected a subset of a valid elimination
    user_flat = {(c, d) for c, ds in user_elims.items() for d in ds}
    for step in valid_steps:
        step_flat = {
            (int(e["cell"]), int(d))
            for e in step.eliminations
            for d in e["digits"]
        }
        if user_flat < step_flat:
            return {
                "correct": False,
                "message": f"You found {len(user_flat)} of {len(step_flat)} eliminations for this {lesson['name']} — keep going!",
            }

    return {
        "correct": False,
        "message": f"Those eliminations don't match a valid {lesson['name']} here. Check the pattern cells carefully.",
        "expected_hint": ref_step["explanation"],  # optional, UI only shows if user asks
    }
