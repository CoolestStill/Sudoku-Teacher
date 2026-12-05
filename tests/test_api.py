"""Flask API integration tests for Sudoku Teacher."""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pytest
import app as app_module
from storage.db import Database


@pytest.fixture
def client(tmp_path, monkeypatch):
    test_db = Database(str(tmp_path / "test.db"))
    monkeypatch.setattr(app_module, "db", test_db)
    app_module._sync_curriculum_to_db()
    app_module.app.config["TESTING"] = True
    with app_module.app.test_client() as c:
        yield c


def test_index_and_dashboard(client):
    resp = client.get("/")
    assert resp.status_code == 200
    assert b"Sudoku Mastery" in resp.data

    dash = client.get("/api/dashboard").get_json()
    assert dash["summary"]["total_lessons"] == 26
    assert len(dash["analytics"]["tier_metrics"]) == 5


def test_lessons_search_and_exercise_flow(client):
    lessons = client.get("/api/lessons").get_json()["lessons"]
    assert len(lessons) == 26

    search = client.get("/api/techniques/search?q=wing").get_json()["results"]
    names = {r["id"] for r in search}
    assert "x_wing" in names
    assert "xy_wing" in names

    detail = client.get("/api/lessons/x_wing").get_json()["lesson"]
    assert detail["example"] is not None
    assert len(detail["exercises"]) >= 2

    hint_resp = client.post(
        "/api/exercises/hint",
        json={"technique_id": "x_wing", "exercise_index": 1},
    ).get_json()
    step = hint_resp["step"]

    check = client.post(
        "/api/exercises/check",
        json={
            "technique_id": "x_wing",
            "exercise_index": 1,
            "eliminations": step["eliminations"],
            "passed_indices": [],
        },
    ).get_json()
    assert check["correct"] is True


def test_practice_and_multi_technique_hints(client):
    new_game = client.post("/api/practice/new", json={"difficulty": "expert"}).get_json()
    assert len(new_game["puzzle"]) == 81
    assert len(new_game["solution"]) == 81

    hints_resp = client.post(
        "/api/practice/hints",
        json={"state": new_game["state"], "solution": new_game["solution"]},
    ).get_json()
    assert len(hints_resp["hints"]) >= 1

    first_hint = hints_resp["hints"][0]
    applied = client.post(
        "/api/practice/apply-hint",
        json={"state": new_game["state"], "hint": first_hint},
    ).get_json()
    assert "state" in applied
