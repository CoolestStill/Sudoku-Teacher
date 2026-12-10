/* Sudoku Mastery — Static Client-Side App (Cloudflare + Supabase + localStorage) */
(() => {
  const {
    Board,
    findAllHints,
    countSolutions,
    solveBacktrack,
    validateExercise,
  } = window.SudokuEngine;

  const CFG = window.SUDOKU_CONFIG || {};
  const STORAGE_KEY = "sudoku_mastery_local_v1";

  const TIER_NAMES = {
    1: "Tier 1 • Fundamentals",
    2: "Tier 2 • Intersections & Subsets",
    3: "Tier 3 • Fish & Patterns",
    4: "Tier 4 • Wings & Uniqueness",
    5: "Tier 5 • Chains & Coloring",
  };

  function loadLocalStore() {
    try {
      const raw = localStorage.getItem(STORAGE_KEY);
      if (raw) {
        const parsed = JSON.parse(raw);
        return {
          autoNotes: parsed.autoNotes !== undefined ? Boolean(parsed.autoNotes) : true,
          lessonsRead: parsed.lessonsRead || {},
          exercisesPassed: parsed.exercisesPassed || {},
          bookmarks: parsed.bookmarks || {},
          solveLogs: parsed.solveLogs || [],
          recentPuzzles: parsed.recentPuzzles || [],
        };
      }
    } catch (_) {
      // Ignore corrupted localStorage
    }
    return {
      autoNotes: true,
      lessonsRead: {},
      exercisesPassed: {},
      bookmarks: {},
      solveLogs: [],
      recentPuzzles: [],
    };
  }

  function saveLocalStore() {
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(store));
    } catch (_) {
      // Ignore quota errors
    }
  }

  const store = loadLocalStore();

  const state = {
    mode: "practice",
    overviewOpen: false,
    difficulty: "medium",
    autoNotes: store.autoNotes,
    pencilMode: false,
    selectedCell: 40,

    lessons: [],
    lessonById: {},
    fallbackBank: null,
    puzzleCacheByDiff: {},

    practice: {
      puzzle: "",
      solution: "",
      board: null,
      history: [],
      hints: [],
      activeHintIdx: 0,
      seconds: 0,
      hintsUsed: 0,
      mistakes: 0,
      completed: false,
      timerId: null,
    },

    currentLessonId: "full_house",
    currentLesson: null,
    activeExerciseIdx: 1,
    exBoard: null,
    exUserPlacements: {},
    exUserElims: {},
    exHintStep: null,
  };

  const $ = (id) => document.getElementById(id);

  function showToast(msg, duration = 2600) {
    const el = $("board-toast");
    el.textContent = msg;
    el.classList.remove("hidden");
    clearTimeout(showToast._t);
    showToast._t = setTimeout(() => el.classList.add("hidden"), duration);
  }

  function formatTime(sec) {
    const m = String(Math.floor(sec / 60)).padStart(2, "0");
    const s = String(sec % 60).padStart(2, "0");
    return `${m}:${s}`;
  }

  function cloneBoardState(b) {
    return {
      grid: [...b.grid],
      candidates: b.candidates.map((c) => [...c]),
      givens: [...b.givens],
    };
  }

  function cellRC(idx) {
    return [Math.floor(idx / 9), idx % 9];
  }

  function cellBox(idx) {
    const [r, c] = cellRC(idx);
    return Math.floor(r / 3) * 3 + Math.floor(c / 3);
  }

  function sharesHouse(a, b) {
    if (a === b) return false;
    const [ra, ca] = cellRC(a);
    const [rb, cb] = cellRC(b);
    return ra === rb || ca === cb || cellBox(a) === cellBox(b);
  }

  // ---------- Stats & LocalStorage ----------
  function refreshStatsUI() {
    $("btn-auto-notes").classList.toggle("active", state.autoNotes);
    $("btn-auto-notes").textContent = `Auto Notes: ${state.autoNotes ? "ON" : "OFF"}`;

    const totalLessons = state.lessons.length || 26;
    const readCount = state.lessons.filter((l) => store.lessonsRead[l.id]).length;
    let totalEx = 0;
    let passedEx = 0;
    state.lessons.forEach((l) => {
      totalEx += (l.exercises || []).length;
      passedEx += (store.exercisesPassed[l.id] || []).length;
    });

    $("overview-stats-line").textContent =
      `${store.solveLogs.length} puzzles solved • ${readCount}/${totalLessons} lessons read • ${passedEx}/${totalEx} exercises passed`;
  }

  // ---------- Puzzle Fetching (Supabase + Fallback) ----------
  async function fetchPuzzlesFromSupabase(difficulty) {
    if (!CFG.supabaseUrl || !CFG.supabasePublishableKey) return [];
    const table = CFG.puzzlesTable || "sudoku_puzzles";
    const url =
      `${CFG.supabaseUrl.replace(/\/$/, "")}/rest/v1/${table}` +
      `?difficulty=eq.${encodeURIComponent(difficulty)}` +
      `&select=puzzle,solution,difficulty,max_tier,clues&limit=60`;
    try {
      const resp = await fetch(url, {
        headers: {
          apikey: CFG.supabasePublishableKey,
          Authorization: `Bearer ${CFG.supabasePublishableKey}`,
        },
      });
      if (!resp.ok) return [];
      const rows = await resp.json();
      return Array.isArray(rows) ? rows : [];
    } catch (_) {
      return [];
    }
  }

  async function ensureFallbackBank() {
    if (state.fallbackBank) return state.fallbackBank;
    const resp = await fetch("data/puzzles_fallback.json");
    state.fallbackBank = await resp.json();
    return state.fallbackBank;
  }

  async function pickPuzzleForDifficulty(difficulty) {
    if (!state.puzzleCacheByDiff[difficulty]) {
      const [remote, fb] = await Promise.all([
        fetchPuzzlesFromSupabase(difficulty),
        ensureFallbackBank().catch(() => ({})),
      ]);
      const localRows = (fb && fb[difficulty]) || [];
      const seen = new Set();
      const merged = [];
      for (const r of [...remote, ...localRows]) {
        if (r && r.puzzle && !seen.has(r.puzzle)) {
          seen.add(r.puzzle);
          merged.push(r);
        }
      }
      state.puzzleCacheByDiff[difficulty] = {
        source: remote.length > 0 ? "supabase+local" : "local",
        rows: merged,
      };
    }
    const bucket = state.puzzleCacheByDiff[difficulty];
    const rows = bucket.rows || [];
    if (!rows.length) {
      const fb = await ensureFallbackBank();
      const alt = fb[difficulty] || fb.medium || [];
      return alt[Math.floor(Math.random() * alt.length)];
    }

    const recentSet = new Set(store.recentPuzzles.slice(-30));
    const fresh = rows.filter((r) => !recentSet.has(r.puzzle));
    const pool = fresh.length ? fresh : rows;
    return pool[Math.floor(Math.random() * pool.length)];
  }

  // ---------- Grid Rendering ----------
  function buildGridDOM() {
    const gridEl = $("sudoku-grid");
    gridEl.innerHTML = "";
    for (let i = 0; i < 81; i++) {
      const [r, c] = cellRC(i);
      const cell = document.createElement("div");
      cell.className = "cell";
      cell.dataset.idx = String(i);
      cell.dataset.row = String(r);
      cell.dataset.col = String(c);
      cell.addEventListener("click", (e) => {
        state.selectedCell = i;
        const candTarget = e.target.closest(".cand");
        if (candTarget && candTarget.dataset.digit) {
          const d = Number(candTarget.dataset.digit);
          if (state.mode === "exercises") {
            const ex = getCurrentExercise();
            if (ex && ex.action_type === "eliminate") {
              toggleExerciseElim(i, d);
              return;
            }
          } else if (state.mode === "practice" && state.pencilMode) {
            togglePracticeCandidate(i, d);
            return;
          }
        }
        renderBoard();
      });
      gridEl.appendChild(cell);
    }
  }

  function getActiveBoardAndStep() {
    if (state.mode === "practice") {
      return {
        board: state.practice.board,
        step: state.practice.hints[state.practice.activeHintIdx] || null,
      };
    }
    if (state.mode === "lessons" && state.currentLesson && state.currentLesson.example) {
      return {
        board: state.currentLesson.example.state,
        step: state.currentLesson.example.step,
      };
    }
    if (state.mode === "exercises") {
      return {
        board: state.exBoard,
        step: state.exHintStep,
      };
    }
    return { board: null, step: null };
  }

  function renderBoard() {
    const { board, step } = getActiveBoardAndStep();
    if (!board) return;

    const sel = state.selectedCell;
    const selVal = sel !== null ? board.grid[sel] : 0;

    const cellRole = {};
    const candRoles = {};
    if (step) {
      (step.focus_cells || []).forEach((c) => {
        cellRole[c] = "pivot";
      });
      (step.highlight_candidates || []).forEach((hc) => {
        const c = hc.cell;
        const role = hc.role || "pivot";
        if (role === "wing" || role === "target" || role === "pivot") {
          cellRole[c] = role;
        }
        (hc.digits || []).forEach((d) => {
          candRoles[`${c}-${d}`] = role;
        });
      });
    }

    const cells = $("sudoku-grid").children;
    for (let i = 0; i < 81; i++) {
      const el = cells[i];
      el.className = "cell";
      if (board.givens[i]) el.classList.add("given");
      if (i === sel) el.classList.add("selected");
      else if (sel !== null && sharesHouse(i, sel)) el.classList.add("peer-highlight");

      let val = board.grid[i];
      if (state.mode === "exercises" && val === 0 && state.exUserPlacements[i]) {
        val = state.exUserPlacements[i];
      }

      if (selVal !== 0 && val === selVal) el.classList.add("same-digit");
      if (cellRole[i]) el.classList.add(`hint-${cellRole[i]}`);

      if (
        state.mode === "practice" &&
        val !== 0 &&
        !board.givens[i] &&
        state.practice.solution &&
        val !== Number(state.practice.solution[i])
      ) {
        el.classList.add("error-cell");
      }

      if (val !== 0) {
        el.innerHTML = `<span class="cell-value">${val}</span>`;
      } else {
        const cands = new Set(board.candidates[i] || []);
        const userElimSet =
          state.mode === "exercises" ? state.exUserElims[i] || new Set() : new Set();

        let html = '<div class="cands-grid">';
        for (let d = 1; d <= 9; d++) {
          if (!cands.has(d)) {
            html += `<span class="cand"></span>`;
            continue;
          }
          const classes = ["cand"];
          const hr = candRoles[`${i}-${d}`];
          if (hr) classes.push(`cand-${hr}`);
          else if (selVal !== 0 && d === selVal) classes.push("cand-match");
          if (userElimSet.has(d)) classes.push("cand-user-elim");
          html += `<span class="${classes.join(" ")}" data-digit="${d}">${d}</span>`;
        }
        html += "</div>";
        el.innerHTML = html;
      }
    }
  }

  // ---------- Practice Mode ----------
  async function startPractice(difficulty = state.difficulty, customPuzzle = null) {
    state.difficulty = difficulty;
    document.querySelectorAll(".diff-pill").forEach((btn) => {
      btn.classList.toggle("active", btn.dataset.diff === difficulty);
    });

    let entry;
    if (customPuzzle) {
      const b = Board.fromString(customPuzzle);
      if (countSolutions(b.grid, 2) !== 1) {
        throw new Error("Custom puzzle does not have a unique solution.");
      }
      const sol = solveBacktrack(b.grid);
      entry = {
        puzzle: b.toString(),
        solution: sol.join(""),
        difficulty: "custom",
        clues: b.grid.filter((x) => x !== 0).length,
      };
    } else {
      entry = await pickPuzzleForDifficulty(difficulty);
    }

    const boardObj = Board.fromString(entry.puzzle);
    const boardState = boardObj.toState();
    if (!state.autoNotes) {
      boardState.candidates = Array.from({ length: 81 }, () => []);
    }

    clearInterval(state.practice.timerId);
    state.practice = {
      puzzle: entry.puzzle,
      solution: entry.solution,
      board: boardState,
      history: [],
      hints: [],
      activeHintIdx: 0,
      seconds: 0,
      hintsUsed: 0,
      mistakes: 0,
      completed: false,
      timerId: setInterval(() => {
        if (state.mode === "practice" && !state.practice.completed) {
          state.practice.seconds += 1;
          $("game-timer").textContent = formatTime(state.practice.seconds);
        }
      }, 1000),
    };

    updatePracticeUI();
    renderBoard();
    showToast(`Started ${String(entry.difficulty).toUpperCase()} puzzle (${entry.clues} clues)`);
  }

  function updatePracticeUI() {
    const p = state.practice;
    const capDiff = state.difficulty.charAt(0).toUpperCase() + state.difficulty.slice(1);
    $("session-label").textContent = `${capDiff} Puzzle`;
    $("game-timer").textContent = formatTime(p.seconds);
    const filled = p.board ? p.board.grid.filter((x) => x !== 0).length : 0;
    $("game-meta").textContent = `Filled: ${filled}/81 • Hints: ${p.hintsUsed} • Mistakes: ${p.mistakes}`;

    const hasHints = p.hints.length > 0;
    $("hint-empty-msg").classList.toggle("hidden", hasHints);
    $("multi-hint-panel").classList.toggle("hidden", !hasHints);

    if (hasHints) {
      const distinct = new Set(p.hints.map((h) => h.technique_id)).size;
      $("live-badge-text").textContent = `${p.hints.length} HINTS (${distinct} TECH${distinct > 1 ? "S" : ""})`;
      $("btn-primary-cta").textContent = "Apply Selected Step";
      renderHintTabs();
    } else {
      $("live-badge-text").textContent = p.completed ? "SOLVED" : "READY";
      $("btn-primary-cta").textContent = "Reveal Technique (H)";
    }
  }

  function renderHintTabs() {
    const tabsEl = $("hint-tabs");
    tabsEl.innerHTML = "";
    const hints = state.practice.hints;
    hints.forEach((h, idx) => {
      const btn = document.createElement("button");
      btn.className = `hint-tab-btn${idx === state.practice.activeHintIdx ? " active" : ""}`;
      btn.textContent = `${idx + 1}. ${h.name}`;
      btn.addEventListener("click", () => {
        state.practice.activeHintIdx = idx;
        renderHintTabs();
        renderBoard();
      });
      tabsEl.appendChild(btn);
    });
    const active = hints[state.practice.activeHintIdx];
    $("hint-explanation").textContent = active ? active.explanation : "";
  }

  function requestPracticeHints() {
    if (state.mode !== "practice" || !state.practice.board) return;
    const p = state.practice;
    const board = Board.fromState(p.board);

    if (p.solution && p.solution.length === 81) {
      for (let i = 0; i < 81; i++) {
        if (board.grid[i] !== 0 && board.grid[i] !== Number(p.solution[i])) {
          showToast(`Incorrect digit at R${Math.floor(i / 9) + 1}C${(i % 9) + 1}. Fix or undo it first.`, 3500);
          p.hints = [];
          updatePracticeUI();
          renderBoard();
          return;
        }
      }
      let missingTrue = false;
      for (let i = 0; i < 81; i++) {
        if (board.grid[i] === 0 && !board.candidates[i].has(Number(p.solution[i]))) {
          missingTrue = true;
          break;
        }
      }
      if (missingTrue) {
        const cleanBoard = new Board(board.grid, null, board.givens);
        p.hints = findAllHints(cleanBoard, { maxTier: 5, maxPerTechnique: 2, maxTotal: 12 });
        p.activeHintIdx = 0;
        showToast("Some true pencil marks were missing; hints evaluated against legal candidates.", 3500);
        updatePracticeUI();
        renderBoard();
        return;
      }
    }

    if (board.hasConflicts()) {
      showToast("Board has conflicts or empty candidate cells. Undo or Rebuild Notes.", 3200);
      return;
    }

    p.hints = findAllHints(board, { maxTier: 5, maxPerTechnique: 2, maxTotal: 12 });
    p.activeHintIdx = 0;
    if (!p.hints.length) {
      showToast("No logical techniques found — try Rebuild Notes.");
    }
    updatePracticeUI();
    renderBoard();
  }

  function applyActiveHint() {
    const p = state.practice;
    const hint = p.hints[p.activeHintIdx];
    if (!hint) return;
    p.history.push(cloneBoardState(p.board));
    const board = Board.fromState(p.board);
    board.applyHint(hint);
    p.board = board.toState();
    p.hintsUsed += 1;
    p.hints = [];
    p.activeHintIdx = 0;
    updatePracticeUI();
    renderBoard();
    if (board.isSolved()) {
      finishPracticePuzzle();
    }
  }

  function finishPracticePuzzle() {
    const p = state.practice;
    if (p.completed) return;
    p.completed = true;
    clearInterval(p.timerId);

    store.solveLogs.push({
      difficulty: state.difficulty,
      seconds: p.seconds,
      hintsUsed: p.hintsUsed,
      mistakes: p.mistakes,
      solvedAt: new Date().toISOString(),
    });
    if (p.puzzle) {
      store.recentPuzzles = [...store.recentPuzzles.slice(-49), p.puzzle];
    }
    saveLocalStore();
    refreshStatsUI();
    updatePracticeUI();
    showToast(`Puzzle Solved in ${formatTime(p.seconds)}!`, 4000);
  }

  function placePracticeDigit(cell, digit) {
    const p = state.practice;
    if (!p.board || p.board.givens[cell] || p.completed) return;
    p.history.push(cloneBoardState(p.board));
    p.hints = [];

    if (p.board.grid[cell] === digit) {
      p.board.grid[cell] = 0;
      rebuildNotesIfAuto();
    } else {
      p.board.grid[cell] = digit;
      p.board.candidates[cell] = [];
      if (p.solution && digit !== Number(p.solution[cell])) {
        p.mistakes += 1;
      } else if (state.autoNotes) {
        for (let i = 0; i < 81; i++) {
          if (sharesHouse(i, cell)) {
            p.board.candidates[i] = p.board.candidates[i].filter((d) => d !== digit);
          }
        }
      }
    }

    updatePracticeUI();
    renderBoard();

    if (
      p.board.grid.every((v) => v !== 0) &&
      p.solution &&
      p.board.grid.join("") === p.solution
    ) {
      finishPracticePuzzle();
    }
  }

  function togglePracticeCandidate(cell, digit) {
    const p = state.practice;
    if (!p.board || p.board.grid[cell] !== 0) return;
    p.history.push(cloneBoardState(p.board));
    p.hints = [];
    const list = p.board.candidates[cell];
    if (list.includes(digit)) {
      p.board.candidates[cell] = list.filter((d) => d !== digit);
    } else {
      p.board.candidates[cell] = [...list, digit].sort((a, b) => a - b);
    }
    updatePracticeUI();
    renderBoard();
  }

  function rebuildNotesIfAuto() {
    const b = state.practice.board;
    if (!b) return;
    for (let i = 0; i < 81; i++) {
      if (b.grid[i] !== 0) {
        b.candidates[i] = [];
      } else {
        const used = new Set();
        for (let j = 0; j < 81; j++) {
          if (sharesHouse(i, j) && b.grid[j] !== 0) used.add(b.grid[j]);
        }
        b.candidates[i] = [1, 2, 3, 4, 5, 6, 7, 8, 9].filter((d) => !used.has(d));
      }
    }
  }

  function undoPractice() {
    const p = state.practice;
    if (!p.history.length) return;
    p.board = p.history.pop();
    p.hints = [];
    updatePracticeUI();
    renderBoard();
  }

  // ---------- Lessons & Exercises Mode ----------
  function renderOverview() {
    const wrap = $("overview-tiers");
    wrap.innerHTML = "";
    for (let t = 1; t <= 5; t++) {
      const col = document.createElement("div");
      col.className = "overview-tier-col";
      col.innerHTML = `<div class="overview-tier-title">${TIER_NAMES[t]}</div>`;
      state.lessons
        .filter((l) => l.tier === t)
        .forEach((l) => {
          const passed = (store.exercisesPassed[l.id] || []).length;
          const total = (l.exercises || []).length;
          const btn = document.createElement("button");
          btn.className = "overview-tech-btn";
          btn.innerHTML = `
            <span>${l.name}</span>
            <span class="overview-badge">${passed}/${total}</span>
          `;
          btn.addEventListener("click", () => {
            toggleOverview(false);
            openLesson(l.id, "lessons");
          });
          col.appendChild(btn);
        });
      wrap.appendChild(col);
    }
  }

  function openLesson(techniqueId, targetMode = "lessons") {
    const l = state.lessonById[techniqueId];
    if (!l) return;

    store.lessonsRead[techniqueId] = true;
    saveLocalStore();

    state.currentLessonId = techniqueId;
    state.currentLesson = l;
    state.activeExerciseIdx = 1;
    state.exHintStep = null;
    state.exUserElims = {};
    state.exUserPlacements = {};

    const passedCount = (store.exercisesPassed[techniqueId] || []).length;
    $("lesson-tier-badge").textContent = `Tier ${l.tier} • ${l.tier_label}`;
    $("lesson-progress-badge").textContent = `${passedCount}/${(l.exercises || []).length} Passed`;
    $("lesson-title").textContent = l.name;
    $("lesson-summary").textContent = l.summary;
    $("lesson-spot").textContent = l.how_to_spot;
    $("lesson-rule").textContent = l.key_rule;
    $("lesson-trap").textContent = l.common_trap;
    $("lesson-example-text").textContent = l.example ? l.example.step.explanation : l.summary;

    const bm = Boolean(store.bookmarks[techniqueId]);
    $("btn-bookmark").classList.toggle("active", bm);
    $("btn-bookmark").textContent = bm ? "★" : "☆";

    if (targetMode === "exercises") {
      loadExerciseIntoBoard(1);
    }
    setMode(targetMode);
    refreshStatsUI();
    renderOverview();
  }

  function getCurrentExercise() {
    if (!state.currentLesson) return null;
    return (state.currentLesson.exercises || [])[state.activeExerciseIdx - 1] || null;
  }

  function loadExerciseIntoBoard(exIdx) {
    if (!state.currentLesson) return;
    const ex = (state.currentLesson.exercises || [])[exIdx - 1];
    if (!ex) return;
    state.activeExerciseIdx = exIdx;
    state.exBoard = cloneBoardState(ex.state);
    state.exUserElims = {};
    state.exUserPlacements = {};
    state.exHintStep = null;
    updateCurriculumUI();
    renderBoard();
  }

  function toggleExerciseElim(cell, digit) {
    if (!state.exBoard || state.exBoard.grid[cell] !== 0) return;
    if (!(state.exBoard.candidates[cell] || []).includes(digit)) return;
    if (!state.exUserElims[cell]) state.exUserElims[cell] = new Set();
    if (state.exUserElims[cell].has(digit)) state.exUserElims[cell].delete(digit);
    else state.exUserElims[cell].add(digit);
    renderBoard();
  }

  function setExercisePlacement(cell, digit) {
    if (!state.exBoard || state.exBoard.grid[cell] !== 0) return;
    if (state.exUserPlacements[cell] === digit) delete state.exUserPlacements[cell];
    else state.exUserPlacements = { [cell]: digit };
    renderBoard();
  }

  function checkCurrentExercise() {
    const ex = getCurrentExercise();
    if (!ex || !state.currentLesson) return;
    const placements = Object.entries(state.exUserPlacements).map(([c, d]) => ({
      cell: Number(c),
      digit: Number(d),
    }));
    const eliminations = Object.entries(state.exUserElims)
      .map(([c, set]) => ({ cell: Number(c), digits: [...set] }))
      .filter((e) => e.digits.length > 0);

    const res = validateExercise(
      state.currentLesson,
      state.activeExerciseIdx,
      placements,
      eliminations
    );

    if (res.correct) {
      const prev = new Set(store.exercisesPassed[state.currentLessonId] || []);
      prev.add(state.activeExerciseIdx);
      store.exercisesPassed[state.currentLessonId] = Array.from(prev);
      saveLocalStore();

      state.exHintStep = res.step;
      $("exercise-hint-text").textContent = res.message;
      $("exercise-hint-text").classList.remove("hidden");
      $("lesson-progress-badge").textContent =
        `${prev.length}/${(state.currentLesson.exercises || []).length} Passed`;
      showToast("Correct! Well spotted.", 3000);
      refreshStatsUI();
      renderOverview();
      updateCurriculumUI();
      renderBoard();
    } else {
      showToast(res.message, 3200);
    }
  }

  function showExercisePatternHint() {
    const ex = getCurrentExercise();
    if (!ex || !ex.reference_step) return;
    state.exHintStep = ex.reference_step;
    $("exercise-hint-text").textContent = ex.reference_step.explanation;
    $("exercise-hint-text").classList.remove("hidden");
    renderBoard();
  }

  function updateCurriculumUI() {
    const l = state.currentLesson;
    if (!l) return;

    const stepPills = $("exercise-step-pills");
    stepPills.innerHTML = "";
    const passedSet = new Set(store.exercisesPassed[l.id] || []);

    const exBtn = document.createElement("button");
    exBtn.className = `step-pill${state.mode === "lessons" ? " active" : ""}`;
    exBtn.textContent = "Guided Example";
    exBtn.addEventListener("click", () => setMode("lessons"));
    stepPills.appendChild(exBtn);

    (l.exercises || []).forEach((ex) => {
      const btn = document.createElement("button");
      const isDone = passedSet.has(ex.index);
      btn.className = `step-pill${state.mode === "exercises" && state.activeExerciseIdx === ex.index ? " active" : ""}${isDone ? " done" : ""}`;
      btn.textContent = `Exercise ${ex.index}${isDone ? " ✓" : ""}`;
      btn.addEventListener("click", () => {
        loadExerciseIntoBoard(ex.index);
        setMode("exercises");
      });
      stepPills.appendChild(btn);
    });

    const isLesson = state.mode === "lessons";
    $("lesson-reading-box").classList.toggle("hidden", !isLesson);
    $("exercise-action-box").classList.toggle("hidden", isLesson);

    if (isLesson) {
      $("btn-curriculum-cta").textContent = "Start Exercises";
    } else {
      const ex = getCurrentExercise();
      $("exercise-prompt").textContent = ex
        ? `${ex.prompt} (${ex.action_type === "place" ? "Select a cell and choose the digit" : "Click candidates on the board to mark them for removal"})`
        : "";
      $("exercise-numpad-wrap").classList.toggle("hidden", !ex || ex.action_type !== "place");
      if (!state.exHintStep) $("exercise-hint-text").classList.add("hidden");
      $("btn-curriculum-cta").textContent = "Check Answer";
    }
  }

  // ---------- Mode Switching ----------
  function setMode(mode) {
    state.mode = mode;
    document.querySelectorAll(".mode-tab").forEach((t) => {
      t.classList.toggle("active", t.dataset.mode === mode);
    });

    const isPractice = mode === "practice";
    $("practice-panel").classList.toggle("hidden", !isPractice);
    $("curriculum-panel").classList.toggle("hidden", isPractice);

    if (!isPractice && !state.currentLesson) {
      openLesson(state.currentLessonId, mode);
      return;
    }

    if (mode === "exercises" && !state.exBoard) {
      loadExerciseIntoBoard(1);
    }

    if (isPractice) updatePracticeUI();
    else updateCurriculumUI();
    renderBoard();
  }

  function toggleOverview(force = null) {
    state.overviewOpen = force !== null ? force : !state.overviewOpen;
    $("overview-panel").classList.toggle("hidden", !state.overviewOpen);
    $("board-workspace").classList.toggle("hidden", state.overviewOpen);
    $("btn-overview").classList.toggle("active", state.overviewOpen);
  }

  function stepLesson(delta) {
    if (!state.lessons.length) return;
    const idx = state.lessons.findIndex((l) => l.id === state.currentLessonId);
    const nextIdx = (idx + delta + state.lessons.length) % state.lessons.length;
    openLesson(state.lessons[nextIdx].id, state.mode === "practice" ? "lessons" : state.mode);
  }

  function handleDigitInput(digit) {
    const sel = state.selectedCell;
    if (sel === null) return;
    if (state.mode === "practice") {
      if (state.pencilMode) togglePracticeCandidate(sel, digit);
      else placePracticeDigit(sel, digit);
    } else if (state.mode === "exercises") {
      const ex = getCurrentExercise();
      if (!ex) return;
      if (ex.action_type === "place") setExercisePlacement(sel, digit);
      else toggleExerciseElim(sel, digit);
    }
  }

  function bindEvents() {
    $("btn-overview").addEventListener("click", () => toggleOverview());
    $("close-overview").addEventListener("click", () => toggleOverview(false));

    document.querySelectorAll(".mode-tab").forEach((btn) => {
      btn.addEventListener("click", () => {
        toggleOverview(false);
        setMode(btn.dataset.mode);
      });
    });

    document.querySelectorAll(".diff-pill").forEach((btn) => {
      btn.addEventListener("click", () => startPractice(btn.dataset.diff));
    });

    $("btn-new-puzzle").addEventListener("click", () => startPractice(state.difficulty));
    $("btn-recalc-cands").addEventListener("click", () => {
      if (state.mode !== "practice") return;
      state.practice.history.push(cloneBoardState(state.practice.board));
      rebuildNotesIfAuto();
      renderBoard();
      showToast("Rebuilt all legal pencil marks.");
    });

    $("btn-auto-notes").addEventListener("click", () => {
      state.autoNotes = !state.autoNotes;
      store.autoNotes = state.autoNotes;
      saveLocalStore();
      refreshStatsUI();
      if (state.mode === "practice" && state.autoNotes) {
        rebuildNotesIfAuto();
        renderBoard();
      }
    });

    $("btn-bookmark").addEventListener("click", () => {
      if (!state.currentLessonId) return;
      const next = !store.bookmarks[state.currentLessonId];
      store.bookmarks[state.currentLessonId] = next;
      saveLocalStore();
      $("btn-bookmark").classList.toggle("active", next);
      $("btn-bookmark").textContent = next ? "★" : "☆";
      showToast(next ? "Bookmarked lesson!" : "Removed bookmark.");
    });

    $("rail-pencil").addEventListener("click", () => {
      state.pencilMode = !state.pencilMode;
      $("rail-pencil").classList.toggle("active", state.pencilMode);
      showToast(state.pencilMode ? "Pencil Mode ON" : "Digit Entry Mode ON");
    });

    $("rail-undo").addEventListener("click", undoPractice);
    $("rail-reset").addEventListener("click", () => startPractice(state.difficulty));

    $("btn-primary-cta").addEventListener("click", () => {
      if (state.practice.hints.length > 0) applyActiveHint();
      else requestPracticeHints();
    });

    $("btn-curriculum-cta").addEventListener("click", () => {
      if (state.mode === "lessons") {
        loadExerciseIntoBoard(1);
        setMode("exercises");
      } else {
        checkCurrentExercise();
      }
    });

    $("btn-prev-lesson").addEventListener("click", () => stepLesson(-1));
    $("btn-next-lesson").addEventListener("click", () => stepLesson(1));
    $("btn-show-ex-hint").addEventListener("click", showExercisePatternHint);
    $("btn-clear-marks").addEventListener("click", () => {
      state.exUserElims = {};
      state.exUserPlacements = {};
      state.exHintStep = null;
      $("exercise-hint-text").classList.add("hidden");
      renderBoard();
    });

    document.querySelectorAll(".num-btn").forEach((btn) => {
      btn.addEventListener("click", () => handleDigitInput(Number(btn.dataset.num)));
    });

    $("btn-custom-puzzle").addEventListener("click", () => {
      $("custom-modal-err").classList.add("hidden");
      $("custom-modal").classList.remove("hidden");
    });
    $("btn-cancel-custom").addEventListener("click", () => {
      $("custom-modal").classList.add("hidden");
    });
    $("btn-load-custom").addEventListener("click", async () => {
      const raw = $("custom-puzzle-input").value.trim();
      try {
        await startPractice("medium", raw);
        $("custom-modal").classList.add("hidden");
      } catch (err) {
        $("custom-modal-err").textContent = err.message;
        $("custom-modal-err").classList.remove("hidden");
      }
    });

    const searchInput = $("tech-search-input");
    const dropdown = $("search-results-dropdown");
    searchInput.addEventListener("input", () => {
      const q = searchInput.value.trim().toLowerCase();
      if (!q) {
        dropdown.classList.add("hidden");
        return;
      }
      const matches = state.lessons.filter((l) =>
        `${l.name} ${l.tier_label} ${l.summary}`.toLowerCase().includes(q)
      );
      dropdown.innerHTML = "";
      if (!matches.length) {
        dropdown.innerHTML = `<div class="search-item">No matching technique</div>`;
      } else {
        matches.slice(0, 8).forEach((item) => {
          const b = document.createElement("button");
          b.className = "search-item";
          b.innerHTML = `<span>${item.name}</span><span class="search-tier">T${item.tier}</span>`;
          b.addEventListener("click", () => {
            dropdown.classList.add("hidden");
            searchInput.value = "";
            toggleOverview(false);
            openLesson(item.id, "lessons");
          });
          dropdown.appendChild(b);
        });
      }
      dropdown.classList.remove("hidden");
    });

    document.addEventListener("click", (e) => {
      if (!e.target.closest(".search-wrap")) dropdown.classList.add("hidden");
    });

    document.addEventListener("keydown", (e) => {
      if (document.activeElement && ["INPUT", "TEXTAREA"].includes(document.activeElement.tagName)) {
        return;
      }
      if (e.key >= "1" && e.key <= "9") {
        handleDigitInput(Number(e.key));
      } else if (e.key === "Backspace" || e.key === "Delete" || e.key === "0") {
        if (state.mode === "practice" && state.selectedCell !== null) {
          const cur = state.practice.board.grid[state.selectedCell];
          if (cur !== 0) placePracticeDigit(state.selectedCell, cur);
        }
      } else if (e.key.toLowerCase() === "p") {
        if (state.mode === "practice") $("rail-pencil").click();
      } else if (e.key.toLowerCase() === "h") {
        if (state.mode === "practice") requestPracticeHints();
        else if (state.mode === "exercises") showExercisePatternHint();
      } else if (e.key.toLowerCase() === "z") {
        if (state.mode === "practice") undoPractice();
      } else if (["ArrowUp", "ArrowDown", "ArrowLeft", "ArrowRight"].includes(e.key)) {
        e.preventDefault();
        const cur = state.selectedCell ?? 40;
        let [r, c] = cellRC(cur);
        if (e.key === "ArrowUp") r = (r + 8) % 9;
        if (e.key === "ArrowDown") r = (r + 1) % 9;
        if (e.key === "ArrowLeft") c = (c + 8) % 9;
        if (e.key === "ArrowRight") c = (c + 1) % 9;
        state.selectedCell = r * 9 + c;
        renderBoard();
      }
    });
  }

  async function init() {
    buildGridDOM();
    bindEvents();

    const resp = await fetch("data/lessons.json");
    const data = await resp.json();
    state.lessons = data.lessons || [];
    state.lessonById = Object.fromEntries(state.lessons.map((l) => [l.id, l]));

    refreshStatsUI();
    renderOverview();
    await startPractice("medium");
  }

  init();
})();
