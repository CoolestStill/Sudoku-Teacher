# Sudoku Mastery — Technique Teacher & Practice Trainer

A Flask-based Sudoku teacher and practice trainer built around a deterministic, human-style logical solver covering **26 techniques across 5 tiers**—from *Full House* and *Hidden Singles* to *X-Wing*, *Wings*, *Unique Rectangles*, *Simple Coloring*, and *Alternating Inference Chains (AIC)*.

## Key Features

- **26 Guided Technique Lessons + Verified Exercises**: Every technique includes how to spot it fast, the exact rule, common traps, a highlighted interactive example, and verified placement/elimination exercises.
- **Multi-Technique Practice Hint Engine**: When stuck in Practice mode (`Beginner` through `Master` or custom puzzles), the solver scans all detectors and surfaces **multiple valid inferences** simultaneously (when available) with visual candidate highlighting—teaching the reasoning instead of spoiling the answer.
- **Logical Difficulty Grading**: Puzzles are uniqueness-verified (exact 2-solution counter) and graded by the hardest logical technique required rather than clue count.
- **Minimalist Full-Page UI**: Clean dark-glass-on-teal workspace with keyboard shortcuts (`1–9`, Arrow keys, `P` pencil mode, `H` reveal technique, `Z` undo).

## Project Structure

```text
sudoku-teacher/
├── app.py                     # Flask application & JSON API
├── curriculum/
│   └── lessons.py             # 26-technique curriculum & exercise validator
├── engine/
│   ├── board.py               # Candidate-aware 9x9 board model
│   ├── generator.py           # Unique puzzle generator & bank loader
│   ├── solver.py              # Logical solver, multi-hint finder, MRV grader
│   ├── types.py               # HintStep & tier metadata
│   └── techniques/            # Tier 1–5 logical detectors
├── storage/
│   ├── db.py                  # SQLite persistence (local progress)
│   ├── puzzles.json           # Pre-seeded & logically graded puzzle bank
│   ├── harvested_snapshots.json
│   ├── seed_bank.py           # CLI helper to expand puzzles.json
│   └── supplement_snapshots.py
├── templates/index.html
├── static/
│   ├── css/style.css
│   └── js/app.js
├── tests/                     # Engine, curriculum, and Flask API tests
├── requirements.txt
└── run_sudoku_teacher.bat     # Windows one-click launcher
```

## Quick Start

```powershell
python -m venv venv
.\venv\Scripts\activate
pip install -r requirements.txt
python app.py
```

Then open `http://127.0.0.1:5000` (or double-click `run_sudoku_teacher.bat` on Windows).

## Running Tests

```powershell
pytest -v
```
