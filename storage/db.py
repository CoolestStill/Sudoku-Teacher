"""SQLite persistence for user profile, lesson progress, bookmarks, and analytics."""

from __future__ import annotations

import os
import sqlite3
from datetime import datetime, timedelta
from typing import Dict, List


class Database:
    def __init__(self, db_path: str) -> None:
        self.db_path = db_path
        os.makedirs(os.path.dirname(db_path), exist_ok=True)
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_schema(self) -> None:
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS user_profile (
                    id INTEGER PRIMARY KEY CHECK (id = 1),
                    username TEXT NOT NULL DEFAULT 'player_01',
                    total_seconds INTEGER NOT NULL DEFAULT 0,
                    puzzles_solved INTEGER NOT NULL DEFAULT 0,
                    auto_candidates INTEGER NOT NULL DEFAULT 1
                );

                INSERT OR IGNORE INTO user_profile (id, username, total_seconds, puzzles_solved, auto_candidates)
                VALUES (1, 'player_01', 0, 0, 1);

                CREATE TABLE IF NOT EXISTS solve_logs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    difficulty TEXT NOT NULL,
                    seconds_taken INTEGER NOT NULL,
                    hints_used INTEGER NOT NULL DEFAULT 0,
                    mistakes INTEGER NOT NULL DEFAULT 0,
                    solved_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS lesson_progress (
                    technique_id TEXT PRIMARY KEY,
                    tier INTEGER NOT NULL,
                    lesson_read INTEGER NOT NULL DEFAULT 0,
                    exercises_passed INTEGER NOT NULL DEFAULT 0,
                    exercises_total INTEGER NOT NULL DEFAULT 0,
                    bookmarked INTEGER NOT NULL DEFAULT 0,
                    updated_at TEXT NOT NULL
                );
                """
            )

    def get_profile(self) -> Dict[str, object]:
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM user_profile WHERE id = 1").fetchone()
            return dict(row)

    def update_profile(
        self, username: str | None = None, auto_candidates: bool | None = None
    ) -> Dict[str, object]:
        with self._connect() as conn:
            if username is not None:
                clean = username.strip()[:24] or "player_01"
                conn.execute("UPDATE user_profile SET username = ? WHERE id = 1", (clean,))
            if auto_candidates is not None:
                conn.execute(
                    "UPDATE user_profile SET auto_candidates = ? WHERE id = 1",
                    (1 if auto_candidates else 0,),
                )
        return self.get_profile()

    def record_solve(
        self, difficulty: str, seconds_taken: int, hints_used: int, mistakes: int
    ) -> None:
        now = datetime.now().isoformat(timespec="seconds")
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO solve_logs (difficulty, seconds_taken, hints_used, mistakes, solved_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (difficulty, max(1, seconds_taken), hints_used, mistakes, now),
            )
            conn.execute(
                """
                UPDATE user_profile
                SET total_seconds = total_seconds + ?, puzzles_solved = puzzles_solved + 1
                WHERE id = 1
                """,
                (max(1, seconds_taken),),
            )

    def ensure_lesson_row(self, technique_id: str, tier: int, exercises_total: int) -> None:
        now = datetime.now().isoformat(timespec="seconds")
        with self._connect() as conn:
            conn.execute(
                """
                INSERT OR IGNORE INTO lesson_progress
                (technique_id, tier, lesson_read, exercises_passed, exercises_total, bookmarked, updated_at)
                VALUES (?, ?, 0, 0, ?, 0, ?)
                """,
                (technique_id, tier, exercises_total, now),
            )
            conn.execute(
                """
                UPDATE lesson_progress SET exercises_total = ?, tier = ? WHERE technique_id = ?
                """,
                (exercises_total, tier, technique_id),
            )

    def mark_lesson_read(self, technique_id: str) -> None:
        now = datetime.now().isoformat(timespec="seconds")
        with self._connect() as conn:
            conn.execute(
                "UPDATE lesson_progress SET lesson_read = 1, updated_at = ? WHERE technique_id = ?",
                (now, technique_id),
            )

    def record_exercise_pass(self, technique_id: str, passed_count: int) -> None:
        now = datetime.now().isoformat(timespec="seconds")
        with self._connect() as conn:
            conn.execute(
                """
                UPDATE lesson_progress
                SET exercises_passed = MAX(exercises_passed, ?),
                    lesson_read = 1,
                    updated_at = ?
                WHERE technique_id = ?
                """,
                (passed_count, now, technique_id),
            )

    def toggle_bookmark(self, technique_id: str) -> bool:
        now = datetime.now().isoformat(timespec="seconds")
        with self._connect() as conn:
            row = conn.execute(
                "SELECT bookmarked FROM lesson_progress WHERE technique_id = ?",
                (technique_id,),
            ).fetchone()
            new_val = 0 if (row and row["bookmarked"]) else 1
            conn.execute(
                "UPDATE lesson_progress SET bookmarked = ?, updated_at = ? WHERE technique_id = ?",
                (new_val, now, technique_id),
            )
            return bool(new_val)

    def get_all_progress(self) -> Dict[str, Dict[str, object]]:
        with self._connect() as conn:
            rows = conn.execute("SELECT * FROM lesson_progress").fetchall()
            return {row["technique_id"]: dict(row) for row in rows}

    def get_analytics(self) -> Dict[str, object]:
        """Compute 5-day comparison (This Week vs Last Week) and Tier mastery."""
        today = datetime.now().date()
        this_week = [0] * 5
        last_week = [0] * 5
        with self._connect() as conn:
            logs = conn.execute("SELECT solved_at, seconds_taken FROM solve_logs").fetchall()
            for row in logs:
                try:
                    dt = datetime.fromisoformat(str(row["solved_at"])).date()
                except ValueError:
                    continue
                delta = (today - dt).days
                if 0 <= delta < 5:
                    this_week[4 - delta] += 1
                elif 5 <= delta < 10:
                    last_week[9 - delta] += 1

            prog = conn.execute("SELECT * FROM lesson_progress").fetchall()
            tier_stats: Dict[int, Dict[str, int]] = {
                t: {"passed": 0, "total": 0, "read": 0, "lessons": 0}
                for t in range(1, 6)
            }
            for r in prog:
                t = int(r["tier"])
                if t in tier_stats:
                    tier_stats[t]["lessons"] += 1
                    tier_stats[t]["read"] += int(r["lesson_read"])
                    tier_stats[t]["passed"] += int(r["exercises_passed"])
                    tier_stats[t]["total"] += int(r["exercises_total"])

        tier_metrics = []
        for t in range(1, 6):
            st = tier_stats[t]
            total_pts = st["total"] + st["lessons"]
            earned_pts = st["passed"] + st["read"]
            pct = round((earned_pts / total_pts) * 100) if total_pts > 0 else 0
            tier_metrics.append(
                {
                    "tier": t,
                    "pct": pct,
                    "passed": st["passed"],
                    "total": st["total"],
                }
            )

        labels = [(today - timedelta(days=4 - i)).strftime("%a") for i in range(5)]
        return {
            "labels": labels,
            "this_week": this_week,
            "last_week": last_week,
            "tier_metrics": tier_metrics,
        }
