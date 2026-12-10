# Sudoku Mastery — Technique Teacher & Practice Trainer

A static web application for learning and practicing **26 Sudoku techniques across 5 tiers**—from *Full House* and *Hidden Singles* to *X-Wing*, *Wings*, *Unique Rectangles*, *Simple Coloring*, and *Alternating Inference Chains (AIC)*.

- **Frontend (`public/`):** Pure HTML/CSS/JS running all 26 technique detectors, multi-hint scanning, and exercise validation directly in the browser.
- **Puzzle Bank:** Reads from a Supabase `sudoku_puzzles` table when configured (`public/js/config.js`), or falls back automatically to `public/data/puzzles_fallback.json`.
- **Progress (`localStorage`):** No login required—lesson progress, bookmarks, auto-notes, and solve logs stay in the browser.

---

## Project Layout

```text
sudoku-teacher/
├── public/                      # Static website (HTML, CSS, JS, JSON data)
│   ├── index.html
│   ├── css/style.css
│   ├── js/
│   │   ├── app.js               # UI & localStorage persistence
│   │   ├── engine.js            # 26-technique JS solver & hint engine
│   │   └── config.example.js    # Copy to config.js for Supabase (optional)
│   └── data/
│       ├── lessons.json         # 26 lessons + verified exercises
│       └── puzzles_fallback.json# Built-in verified puzzles
├── src/
│   └── worker.mjs               # Cloudflare Worker for /sudoku subpath
├── engine/                      # Python puzzle generator & logical grader (PC-only)
├── tools/
│   └── generate_puzzles.py      # Generate & upload verified puzzles to Supabase
├── supabase/
│   └── schema.sql               # Postgres table & RLS policy
├── tests/
│   ├── test_js_engine.mjs       # JS engine + all 26 lessons/exercises
│   ├── test_worker.mjs          # Cloudflare Worker /sudoku routing
│   └── test_python_generator.py # Python generator & grader
├── wrangler.example.jsonc       # Copy to wrangler.jsonc for Cloudflare deploy
└── run_sudoku_teacher.bat       # Windows local launcher
```

---

## Run Locally

Double-click `run_sudoku_teacher.bat` or run:

```cmd
python -m http.server 5000 --bind 127.0.0.1 --directory public
```

Open `http://127.0.0.1:5000`.

---

## Run Tests

```cmd
node tests\test_js_engine.mjs
node tests\test_worker.mjs
.\venv\Scripts\python.exe -m pytest -v
```

---

## Optional: Deploy to Cloudflare + Supabase

1. **Supabase:** Run `supabase/schema.sql` in your SQL Editor, copy `public/js/config.example.js` to `public/js/config.js`, and add your URL + publishable key.
   To generate & upload more puzzles from your PC, copy `.env.example` to `.env` with your `SUPABASE_SERVICE_ROLE_KEY` and run:
   ```cmd
   .\venv\Scripts\python.exe tools\generate_puzzles.py --difficulty expert --count 10 --upload
   ```
2. **Cloudflare Workers:** Copy `wrangler.example.jsonc` to `wrangler.jsonc`, set your route/domain, and run:
   ```cmd
   npm install
   npx wrangler login
   npx wrangler deploy
   ```
