# Sudoku Mastery — Technique Teacher & Practice Trainer

A pure client-side static web application for learning and practicing **26 Sudoku techniques across 5 tiers**—from *Full House* and *Hidden Singles* to *X-Wing*, *Wings*, *Unique Rectangles*, *Simple Coloring*, and *Alternating Inference Chains (AIC)*.

- **100% Browser Engine (`public/js/engine.js`):** Multi-technique hint discovery, candidate highlights, exercise validation, and custom puzzle checking run locally in JavaScript with no backend server.
- **133 Verified Puzzles + Optional Supabase:** Ships with 133 logically graded puzzles (`public/data/puzzles_fallback.json`) across 6 difficulties (`Beginner`–`Master`), and optionally merges in additional puzzles from a Supabase `sudoku_puzzles` table (`public/js/config.js`).
- **Local Progress (`localStorage`):** No login required—lesson progress, bookmarks, auto-notes, and solve logs stay in your browser.

---

## Project Layout

```text
sudoku-teacher/
├── public/
│   ├── index.html
│   ├── css/style.css
│   ├── js/
│   │   ├── app.js               # UI, puzzle loader & localStorage persistence
│   │   ├── engine.js            # 26-technique solver, multi-hint finder & validator
│   │   └── config.example.js    # Copy to config.js for Supabase (optional)
│   └── data/
│       ├── lessons.json         # 26 lessons + verified exercises
│       └── puzzles_fallback.json# 133 verified puzzles (Beginner to Master)
├── src/
│   └── worker.mjs               # Cloudflare Worker for /sudoku subpath routing
├── supabase/
│   └── schema.sql               # Optional Postgres table & RLS policy
├── tests/
│   ├── test_js_engine.mjs       # Verifies all 26 lessons, exercises & 133 puzzles
│   └── test_worker.mjs          # Verifies /sudoku subpath routing
├── wrangler.example.jsonc       # Copy to wrangler.jsonc for Cloudflare deploy
└── run_sudoku_teacher.bat       # Windows local launcher
```

---

## Run Locally & Test

```cmd
python -m http.server 5000 --bind 127.0.0.1 --directory public
```

Run automated tests with Node.js:
```cmd
node tests\test_js_engine.mjs
node tests\test_worker.mjs
```

---

## Deploy to Cloudflare Workers

1. Copy `wrangler.example.jsonc` to `wrangler.jsonc` and set your domain/route (or remove `routes` to deploy to `workers.dev`).
2. *(Optional)* Run `supabase/schema.sql` in Supabase and copy `public/js/config.example.js` to `public/js/config.js`.
3. Deploy:
   ```cmd
   npm install
   npx wrangler login
   npx wrangler deploy
   ```
