# Sudoku Mastery — Serverless Technique Teacher & Trainer

A 100% static web application for learning and practicing **26 Sudoku techniques across 5 tiers**—from *Full House* and *Hidden Singles* to *X-Wing*, *Wings*, *Unique Rectangles*, *Simple Coloring*, and *Alternating Inference Chains (AIC)*.

- **Frontend (`public/`)**: Pure HTML/CSS/JS deployable to **Cloudflare Workers Static Assets** (with optional subpath routing via `src/worker.mjs`).
- **In-Browser Engine (`public/js/engine.js`)**: Runs multi-technique hint discovery, candidate highlights, exercise validation, and custom puzzle verification directly in the browser.
- **Puzzle Bank**: Supports a Supabase read-only `sudoku_puzzles` table (`public/js/config.js`), with a built-in verified offline fallback (`public/data/puzzles_fallback.json`).
- **Local Progress (`localStorage`)**: No login required—lesson progress, bookmarks, auto-notes preference, and solve logs stay in the visitor's browser.

---

## Project Structure

```text
sudoku-teacher/
├── public/                        # Static web app
│   ├── index.html
│   ├── css/style.css
│   ├── js/
│   │   ├── config.example.js      # Copy to config.js for Supabase (optional)
│   │   ├── engine.js              # Full 26-technique JS solver & validator
│   │   └── app.js                 # UI, puzzle loader, & localStorage state
│   └── data/
│       ├── lessons.json           # 26 lessons + verified exercises
│       └── puzzles_fallback.json  # Built-in verified puzzle bank
├── src/
│   └── worker.mjs                 # Optional Cloudflare Worker for /sudoku subpath
├── engine/                        # Python generator, logical grader & detectors
├── curriculum/                    # Curriculum definitions
├── scripts/
│   ├── export_static_data.py      # Re-exports lessons.json & puzzles_fallback.json
│   └── upload_puzzles_supabase.py # Generates puzzles on your PC & uploads to Supabase
├── storage/                       # Python puzzle/snapshot seed data & scripts
├── supabase/migrations/           # Postgres schema & RLS policy for sudoku_puzzles
├── tests/
│   ├── test_engine_and_curriculum.py
│   ├── test_js_engine.mjs
│   └── test_worker.mjs
├── wrangler.example.jsonc         # Copy to wrangler.jsonc for Cloudflare deploy
└── run_sudoku_teacher.bat         # Windows one-click local launcher
```

---

## Run Locally

Double-click `run_sudoku_teacher.bat` or run:

```powershell
python -m http.server 5000 --bind 127.0.0.1 --directory public
```

Then open `http://127.0.0.1:5000`.

---

## Run Tests

```powershell
# Python engine & curriculum tests
.\venv\Scripts\python.exe -m pytest -v

# JavaScript engine parity tests (all 26 techniques & fallback puzzles)
node tests\test_js_engine.mjs

# Cloudflare Worker subpath routing tests
node tests\test_worker.mjs
```

---

## Optional: Deploy to Cloudflare Workers + Supabase

1. **Supabase (optional — works offline without it):**
   - Apply the SQL in `supabase/migrations/20261206000000_create_sudoku_puzzles.sql`.
   - Copy `public/js/config.example.js` to `public/js/config.js` and add your Supabase URL + publishable key.
   - To generate & upload more puzzles from your PC, copy `.env.example` to `.env`, add your `SUPABASE_SERVICE_ROLE_KEY`, and run:
     ```powershell
     .\venv\Scripts\python.exe scripts\upload_puzzles_supabase.py --generate 15 --difficulty expert
     ```
2. **Cloudflare Workers:**
   - Copy `wrangler.example.jsonc` to `wrangler.jsonc` and set your domain/route (or remove `routes` to use `workers.dev`).
   - Run:
     ```powershell
     npm install
     npx wrangler login
     npx wrangler deploy
     ```
