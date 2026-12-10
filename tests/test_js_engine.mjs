/**
 * Node.js verification suite for public/js/engine.js against exported lessons.json and puzzles_fallback.json.
 */
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { createRequire } from "node:module";

const require = createRequire(import.meta.url);
const __dirname = path.dirname(fileURLToPath(import.meta.url));
const root = path.dirname(__dirname);

const engine = require(path.join(root, "public", "js", "engine.js"));
const {
  Board,
  PEERS,
  sees,
  detectTechnique,
  findAllHints,
  countSolutions,
  solveBacktrack,
  validateExercise,
} = engine;

// 1. Peer symmetry
for (let i = 0; i < 81; i++) {
  assert.equal(PEERS[i].has(i), false);
  assert.equal(PEERS[i].size, 20);
  for (const p of PEERS[i]) {
    assert.equal(PEERS[p].has(i), true);
    assert.equal(sees(i, p), true);
  }
}

// 2. UR 4-box rejection
{
  const b = new Board();
  for (const idx of [0, 3, 27]) b.candidates[idx] = new Set([1, 2]);
  b.candidates[30] = new Set([1, 2, 5]);
  assert.deepEqual(detectTechnique(b, "unique_rectangle"), []);
}

// 3. Multi-technique simultaneous discovery
{
  const b = new Board();
  b.candidates[0] = new Set([1, 2]);
  b.candidates[1] = new Set([1, 2]);
  b.candidates[2] = new Set([1, 2, 5]);
  for (let idx = 54; idx < 81; idx++) b.candidates[idx].delete(9);
  b.candidates[6 * 9 + 6].add(9);
  b.candidates[6 * 9 + 7].add(9);
  b.candidates[6 * 9 + 0].add(9);

  const hints = findAllHints(b, { maxTier: 5, includeHigherTiers: true });
  const tids = new Set(hints.map((h) => h.technique_id));
  assert.equal(tids.has("naked_pair"), true);
  assert.equal(tids.has("pointing"), true);
}

// 4. All 26 lessons & exercises parity
const lessonsData = JSON.parse(
  fs.readFileSync(path.join(root, "public", "data", "lessons.json"), "utf8")
);
assert.equal(lessonsData.lessons.length, 26);

for (const lesson of lessonsData.lessons) {
  assert.ok(lesson.example, `Missing example for ${lesson.id}`);
  const exBoard = Board.fromState(lesson.example.state);
  const exSteps = detectTechnique(exBoard, lesson.id);
  assert.ok(exSteps.length > 0, `JS example detection failed for ${lesson.id}`);

  assert.ok(lesson.exercises.length >= 2, `Need >=2 exercises for ${lesson.id}`);
  for (const ex of lesson.exercises) {
    const b = Board.fromState(ex.state);
    const detected = detectTechnique(b, lesson.id);
    assert.ok(detected.length > 0, `JS exercise ${ex.exercise_id} failed for ${lesson.id}`);

    const ref = ex.reference_step;
    const res =
      ex.action_type === "place"
        ? validateExercise(lesson, ex.index, ref.placements, [])
        : validateExercise(lesson, ex.index, [], ref.eliminations);
    assert.equal(res.correct, true, `Validation failed for ${ex.exercise_id}: ${res.message}`);
  }
}

// 5. Fallback puzzle bank uniqueness & JS logical solvability
const bank = JSON.parse(
  fs.readFileSync(path.join(root, "public", "data", "puzzles_fallback.json"), "utf8")
);
for (const diff of ["beginner", "easy", "medium", "hard", "expert", "master"]) {
  assert.ok(bank[diff].length >= 3, `Expected >=3 puzzles for ${diff}`);
  for (const entry of bank[diff]) {
    const b = Board.fromString(entry.puzzle);
    assert.equal(countSolutions(b.grid, 2), 1);
    const sol = solveBacktrack(b.grid);
    assert.equal(sol.join(""), entry.solution);

    // Solve logically with JS engine
    const sim = b.clone();
    for (let stepIdx = 0; stepIdx < 500 && !sim.isSolved(); stepIdx++) {
      const hints = findAllHints(sim, { maxTier: 5, maxPerTechnique: 1, maxTotal: 1, includeHigherTiers: false });
      assert.ok(hints.length > 0, `JS solver got stuck on ${diff} puzzle`);
      sim.applyHint(hints[0]);
    }
    assert.equal(sim.isSolved(), true, `JS logical solve incomplete for ${diff}`);
    assert.equal(sim.toString(), entry.solution);
  }
}

console.log("ALL JS ENGINE TESTS PASSED (26 lessons, exercises, and full logical solves)");
