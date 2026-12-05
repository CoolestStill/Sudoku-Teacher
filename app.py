"""Flask application for the Sudoku Teacher & Practice Trainer."""

from __future__ import annotations

import os
from typing import Dict, List

from flask import Flask, jsonify, render_template, request

from curriculum.lessons import (
    CURRICULUM,
    get_lesson,
    get_lessons_summary,
    validate_exercise,
)
from engine.board import Board
from engine.generator import DIFFICULTIES, get_puzzle
from engine.solver import count_solutions, find_all_hints, grade_puzzle, solve_backtrack
from storage.db import Database

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "storage", "app.db")
BANK_PATH = os.path.join(BASE_DIR, "storage", "puzzles.json")

app = Flask(__name__)
db = Database(DB_PATH)


def _sync_curriculum_to_db() -> None:
    for lesson in CURRICULUM:
        db.ensure_lesson_row(
            str(lesson["id"]),
            int(lesson["tier"]),  # type: ignore[arg-type]
            len(lesson["exercises"]),  # type: ignore[arg-type]
        )


_sync_curriculum_to_db()


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/dashboard", methods=["GET"])
def api_dashboard():
    profile = db.get_profile()
    analytics = db.get_analytics()
    progress = db.get_all_progress()
    total_lessons = len(CURRICULUM)
    read_lessons = sum(1 for p in progress.values() if p.get("lesson_read"))
    total_ex = sum(int(p.get("exercises_total", 0)) for p in progress.values())
    passed_ex = sum(int(p.get("exercises_passed", 0)) for p in progress.values())
    return jsonify(
        {
            "profile": profile,
            "analytics": analytics,
            "summary": {
                "total_lessons": total_lessons,
                "read_lessons": read_lessons,
                "total_exercises": total_ex,
                "passed_exercises": passed_ex,
            },
        }
    )


@app.route("/api/profile", methods=["POST"])
def api_profile():
    data = request.get_json(silent=True) or {}
    profile = db.update_profile(
        username=data.get("username"),
        auto_candidates=data.get("auto_candidates"),
    )
    return jsonify({"profile": profile})


@app.route("/api/lessons", methods=["GET"])
def api_lessons():
    progress = db.get_all_progress()
    items = []
    for item in get_lessons_summary():
        p = progress.get(str(item["id"]), {})
        items.append(
            {
                **item,
                "lesson_read": bool(p.get("lesson_read", 0)),
                "exercises_passed": int(p.get("exercises_passed", 0)),
                "bookmarked": bool(p.get("bookmarked", 0)),
            }
        )
    return jsonify({"lessons": items})


@app.route("/api/lessons/<technique_id>", methods=["GET"])
def api_lesson_detail(technique_id: str):
    lesson = get_lesson(technique_id)
    if lesson is None:
        return jsonify({"error": "Lesson not found"}), 404

    db.mark_lesson_read(technique_id)
    progress = db.get_all_progress().get(technique_id, {})

    sanitized_exercises = [
        {
            "exercise_id": ex["exercise_id"],
            "index": ex["index"],
            "prompt": ex["prompt"],
            "action_type": ex["action_type"],
            "expected_count": ex["expected_count"],
            "state": ex["state"],
        }
        for ex in lesson["exercises"]  # type: ignore[attr-defined]
    ]

    return jsonify(
        {
            "lesson": {
                "id": lesson["id"],
                "name": lesson["name"],
                "tier": lesson["tier"],
                "tier_label": lesson["tier_label"],
                "summary": lesson["summary"],
                "how_to_spot": lesson["how_to_spot"],
                "key_rule": lesson["key_rule"],
                "common_trap": lesson["common_trap"],
                "example": lesson["example"],
                "exercises": sanitized_exercises,
                "progress": {
                    "lesson_read": bool(progress.get("lesson_read", 1)),
                    "exercises_passed": int(progress.get("exercises_passed", 0)),
                    "bookmarked": bool(progress.get("bookmarked", 0)),
                },
            }
        }
    )


@app.route("/api/lessons/<technique_id>/bookmark", methods=["POST"])
def api_toggle_bookmark(technique_id: str):
    if get_lesson(technique_id) is None:
        return jsonify({"error": "Lesson not found"}), 404
    bookmarked = db.toggle_bookmark(technique_id)
    return jsonify({"technique_id": technique_id, "bookmarked": bookmarked})


@app.route("/api/exercises/check", methods=["POST"])
def api_exercise_check():
    data = request.get_json(silent=True) or {}
    technique_id = str(data.get("technique_id", ""))
    exercise_index = int(data.get("exercise_index", 0))
    placements = data.get("placements") or []
    eliminations = data.get("eliminations") or []
    passed_set = data.get("passed_indices") or []

    res = validate_exercise(
        technique_id=technique_id,
        exercise_index=exercise_index,
        placements=placements,
        eliminations=eliminations,
    )
    if res.get("correct"):
        new_passed = len(set(passed_set) | {exercise_index})
        db.record_exercise_pass(technique_id, new_passed)
    return jsonify(res)


@app.route("/api/exercises/hint", methods=["POST"])
def api_exercise_hint():
    data = request.get_json(silent=True) or {}
    technique_id = str(data.get("technique_id", ""))
    exercise_index = int(data.get("exercise_index", 0))
    lesson = get_lesson(technique_id)
    if lesson is None:
        return jsonify({"error": "Unknown technique"}), 404
    exercises: List[Dict[str, object]] = lesson["exercises"]  # type: ignore[assignment]
    if not (1 <= exercise_index <= len(exercises)):
        return jsonify({"error": "Unknown exercise"}), 404
    return jsonify({"step": exercises[exercise_index - 1]["reference_step"]})


@app.route("/api/techniques/search", methods=["GET"])
def api_search_techniques():
    q = (request.args.get("q") or "").strip().lower()
    progress = db.get_all_progress()
    results = []
    for item in get_lessons_summary():
        haystack = f"{item['name']} {item['tier_label']} {item['summary']}".lower()
        if not q or q in haystack:
            p = progress.get(str(item["id"]), {})
            results.append(
                {
                    **item,
                    "bookmarked": bool(p.get("bookmarked", 0)),
                    "exercises_passed": int(p.get("exercises_passed", 0)),
                }
            )
    return jsonify({"results": results})


@app.route("/api/practice/new", methods=["POST"])
def api_practice_new():
    data = request.get_json(silent=True) or {}
    custom = data.get("custom_puzzle")
    if custom:
        try:
            board = Board.from_string(str(custom))
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 400
        if count_solutions(board.grid, limit=2) != 1:
            return jsonify({"error": "Custom puzzle does not have a unique solution."}), 400
        sol = solve_backtrack(board.grid)
        info = grade_puzzle(board.grid)
        return jsonify(
            {
                "puzzle": board.to_string(),
                "solution": "".join(map(str, sol or [])),
                "difficulty": info.get("difficulty", "custom"),
                "max_tier": info.get("max_tier", 1),
                "clues": sum(1 for v in board.grid if v != 0),
                "state": board.to_state_dict(),
            }
        )

    difficulty = str(data.get("difficulty", "medium")).lower()
    if difficulty not in DIFFICULTIES:
        difficulty = "medium"
    entry = get_puzzle(difficulty, bank_path=BANK_PATH)
    board = Board.from_string(str(entry["puzzle"]))
    return jsonify(
        {
            "puzzle": entry["puzzle"],
            "solution": entry["solution"],
            "difficulty": entry["difficulty"],
            "max_tier": entry["max_tier"],
            "clues": entry["clues"],
            "state": board.to_state_dict(),
        }
    )


@app.route("/api/practice/hints", methods=["POST"])
def api_practice_hints():
    data = request.get_json(silent=True) or {}
    raw_state = data.get("state")
    if not raw_state:
        return jsonify({"error": "Missing board state"}), 400

    board = Board.from_state_dict(raw_state)
    solution_str = data.get("solution")

    # Check if user placed a wrong digit or stripped a true candidate
    if solution_str and len(str(solution_str)) == 81:
        sol_digits = [int(ch) for ch in str(solution_str)]
        wrong_cells = [
            i
            for i in range(81)
            if board.grid[i] != 0 and board.grid[i] != sol_digits[i]
        ]
        if wrong_cells:
            return jsonify(
                {
                    "hints": [],
                    "warning": f"There is an incorrect digit at R{wrong_cells[0]//9 + 1}C{wrong_cells[0]%9 + 1}. Fix or undo it before requesting technique hints.",
                    "conflict_cells": wrong_cells,
                }
            )
        missing_true_cands = [
            i
            for i in range(81)
            if board.grid[i] == 0 and sol_digits[i] not in board.candidates[i]
        ]
        if missing_true_cands:
            # Recompute clean candidates automatically for hint evaluation while alerting user
            clean_board = Board(grid=board.grid, givens=board.givens)
            hints = find_all_hints(
                clean_board, max_tier=5, max_per_technique=2, max_total=12
            )
            return jsonify(
                {
                    "hints": [h.to_dict() for h in hints],
                    "warning": "Some true pencil-mark candidates were missing; hints below were evaluated against legal board candidates.",
                    "missing_candidate_cells": missing_true_cands,
                    "multiple_available": len({h.technique_id for h in hints}) > 1,
                }
            )

    if board.has_conflicts():
        return jsonify(
            {
                "hints": [],
                "warning": "Current board state has duplicate digits or empty candidate cells. Undo or reset candidates.",
            }
        )

    hints = find_all_hints(
        board, max_tier=5, max_per_technique=2, max_total=12, include_higher_tiers=True
    )
    distinct_techniques = len({h.technique_id for h in hints})
    return jsonify(
        {
            "hints": [h.to_dict() for h in hints],
            "count": len(hints),
            "distinct_techniques": distinct_techniques,
            "multiple_available": len(hints) > 1,
        }
    )


@app.route("/api/practice/apply-hint", methods=["POST"])
def api_apply_hint():
    data = request.get_json(silent=True) or {}
    board = Board.from_state_dict(data["state"])
    board.apply_hint(data["hint"])
    return jsonify({"state": board.to_state_dict(), "solved": board.is_solved()})


@app.route("/api/practice/complete", methods=["POST"])
def api_practice_complete():
    data = request.get_json(silent=True) or {}
    difficulty = str(data.get("difficulty", "medium"))
    seconds_taken = int(data.get("seconds_taken", 60))
    hints_used = int(data.get("hints_used", 0))
    mistakes = int(data.get("mistakes", 0))
    db.record_solve(difficulty, seconds_taken, hints_used, mistakes)
    return jsonify({"ok": True, "profile": db.get_profile(), "analytics": db.get_analytics()})


if __name__ == "__main__":
    app.run(debug=True, port=5000)
