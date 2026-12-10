/**
 * Pure JavaScript Sudoku Engine:
 * - Candidate-aware Board
 * - All 26 human-style logical detectors (Tier 1 to Tier 5)
 * - Multi-technique hint finder
 * - MRV backtracking uniqueness verifier & exercise validator
 */
(function (root) {
  "use strict";

  const TIER_LABELS = {
    1: "Fundamentals",
    2: "Intersections & Subsets",
    3: "Fish & Single-Digit Patterns",
    4: "Wings & Uniqueness",
    5: "Chains & Coloring",
  };

  const ROWS = Array.from({ length: 9 }, (_, r) =>
    Array.from({ length: 9 }, (__, c) => r * 9 + c)
  );
  const COLS = Array.from({ length: 9 }, (_, c) =>
    Array.from({ length: 9 }, (__, r) => r * 9 + c)
  );
  const BOXES = Array.from({ length: 9 }, (_, b) => {
    const out = [];
    const br = Math.floor(b / 3) * 3;
    const bc = (b % 3) * 3;
    for (let dr = 0; dr < 3; dr++) {
      for (let dc = 0; dc < 3; dc++) {
        out.push((br + dr) * 9 + (bc + dc));
      }
    }
    return out;
  });

  const ALL_UNITS = [
    ...ROWS.map((cells, idx) => ["row", idx, cells]),
    ...COLS.map((cells, idx) => ["col", idx, cells]),
    ...BOXES.map((cells, idx) => ["box", idx, cells]),
  ];

  function cellRC(idx) {
    return [Math.floor(idx / 9), idx % 9];
  }

  function cellBox(idx) {
    const [r, c] = cellRC(idx);
    return Math.floor(r / 3) * 3 + Math.floor(c / 3);
  }

  function cellName(idx) {
    return `R${Math.floor(idx / 9) + 1}C${(idx % 9) + 1}`;
  }

  function unitLabel(utype, uidx) {
    if (utype === "row") return `Row ${uidx + 1}`;
    if (utype === "col") return `Column ${uidx + 1}`;
    return `Box ${uidx + 1}`;
  }

  const PEERS = Array.from({ length: 81 }, (_, i) => {
    const s = new Set([...ROWS[Math.floor(i / 9)], ...COLS[i % 9], ...BOXES[cellBox(i)]]);
    s.delete(i);
    return s;
  });

  function sees(a, b) {
    return a !== b && PEERS[a].has(b);
  }

  function commonPeers(cells) {
    if (!cells.length) return [];
    const out = [];
    for (const p of PEERS[cells[0]]) {
      let ok = true;
      for (let i = 1; i < cells.length; i++) {
        if (!PEERS[cells[i]].has(p)) {
          ok = false;
          break;
        }
      }
      if (ok) out.push(p);
    }
    return out.sort((a, b) => a - b);
  }

  function combinations(arr, k) {
    const res = [];
    function rec(start, cur) {
      if (cur.length === k) {
        res.push([...cur]);
        return;
      }
      for (let i = start; i <= arr.length - (k - cur.length); i++) {
        cur.push(arr[i]);
        rec(i + 1, cur);
        cur.pop();
      }
    }
    rec(0, []);
    return res;
  }

  function setUnion(sets) {
    const u = new Set();
    for (const s of sets) {
      for (const v of s) u.add(v);
    }
    return u;
  }

  function sortedArr(iterable) {
    return Array.from(iterable).sort((a, b) => a - b);
  }

  class Board {
    constructor(grid = null, candidates = null, givens = null) {
      this.grid = grid ? [...grid] : new Array(81).fill(0);
      this.givens = givens ? [...givens] : this.grid.map((v) => v !== 0);
      if (candidates) {
        this.candidates = candidates.map((c) => new Set(c));
      } else {
        this.candidates = Array.from({ length: 81 }, () => new Set());
        this.resetCandidates();
      }
    }

    static fromString(s) {
      const cleaned = s
        .trim()
        .split("")
        .filter((ch) => "0123456789.".includes(ch));
      if (cleaned.length !== 81) {
        throw new Error(`Expected 81 cells, got ${cleaned.length}`);
      }
      const grid = cleaned.map((ch) => (ch === "0" || ch === "." ? 0 : Number(ch)));
      return new Board(grid);
    }

    static fromState(data) {
      return new Board(
        data.grid,
        data.candidates || null,
        data.givens || null
      );
    }

    toState() {
      return {
        grid: [...this.grid],
        candidates: this.candidates.map((c) => sortedArr(c)),
        givens: [...this.givens],
      };
    }

    toString() {
      return this.grid.join("");
    }

    clone() {
      return new Board(this.grid, this.candidates, this.givens);
    }

    resetCandidates() {
      for (let idx = 0; idx < 81; idx++) {
        if (this.grid[idx] !== 0) {
          this.candidates[idx] = new Set();
        } else {
          const used = new Set();
          for (const p of PEERS[idx]) {
            if (this.grid[p] !== 0) used.add(this.grid[p]);
          }
          const s = new Set();
          for (let d = 1; d <= 9; d++) {
            if (!used.has(d)) s.add(d);
          }
          this.candidates[idx] = s;
        }
      }
    }

    place(idx, digit) {
      this.grid[idx] = digit;
      this.candidates[idx] = new Set();
      for (const p of PEERS[idx]) {
        this.candidates[p].delete(digit);
      }
    }

    eliminate(idx, digit) {
      return this.candidates[idx].delete(digit);
    }

    applyHint(step) {
      for (const p of step.placements || []) {
        this.place(Number(p.cell), Number(p.digit));
      }
      for (const e of step.eliminations || []) {
        const c = Number(e.cell);
        for (const d of e.digits || []) {
          this.eliminate(c, Number(d));
        }
      }
    }

    isSolved() {
      if (this.grid.some((v) => v === 0)) return false;
      for (const [, , unit] of ALL_UNITS) {
        const s = new Set(unit.map((i) => this.grid[i]));
        if (s.size !== 9) return false;
      }
      return true;
    }

    hasConflicts() {
      for (const [, , unit] of ALL_UNITS) {
        const seen = new Set();
        for (const i of unit) {
          const v = this.grid[i];
          if (v !== 0) {
            if (seen.has(v)) return true;
            seen.add(v);
          }
        }
      }
      for (let i = 0; i < 81; i++) {
        if (this.grid[i] === 0 && this.candidates[i].size === 0) return true;
      }
      return false;
    }

    cellsWithCandidateInUnit(unit, digit) {
      const out = [];
      for (const i of unit) {
        if (this.grid[i] === 0 && this.candidates[i].has(digit)) out.push(i);
      }
      return out;
    }
  }

  function makeStep({
    technique_id,
    name,
    tier,
    action_type,
    placements = [],
    eliminations = [],
    focus_cells = [],
    highlight_candidates = [],
    explanation = "",
  }) {
    return {
      technique_id,
      name,
      tier,
      tier_label: TIER_LABELS[tier] || "Unknown",
      action_type,
      placements,
      eliminations,
      focus_cells,
      highlight_candidates,
      explanation,
    };
  }

  function stepSignature(step) {
    const places = (step.placements || [])
      .map((p) => `${p.cell}:${p.digit}`)
      .sort()
      .join(",");
    const elims = (step.eliminations || [])
      .filter((e) => e.digits && e.digits.length)
      .map((e) => `${e.cell}:${sortedArr(e.digits).join("+")}`)
      .sort()
      .join(",");
    return `${step.technique_id}|${step.action_type}|${places}|${elims}`;
  }

  function outcomeSignature(step) {
    const places = (step.placements || [])
      .map((p) => `${p.cell}:${p.digit}`)
      .sort()
      .join(",");
    const elims = (step.eliminations || [])
      .filter((e) => e.digits && e.digits.length)
      .map((e) => `${e.cell}:${sortedArr(e.digits).join("+")}`)
      .sort()
      .join(",");
    return `${step.action_type}|${places}|${elims}`;
  }

  // ==================== TIER 1 ====================
  function detectFullHouse(board) {
    const hints = [];
    for (const [utype, uidx, unit] of ALL_UNITS) {
      const empty = unit.filter((c) => board.grid[c] === 0);
      if (empty.length !== 1) continue;
      const target = empty[0];
      const present = new Set(unit.filter((c) => board.grid[c] !== 0).map((c) => board.grid[c]));
      const missing = [];
      for (let d = 1; d <= 9; d++) if (!present.has(d)) missing.push(d);
      if (missing.length !== 1) continue;
      const digit = missing[0];
      if (!board.candidates[target].has(digit)) continue;
      hints.push(
        makeStep({
          technique_id: "full_house",
          name: "Full House",
          tier: 1,
          action_type: "place",
          placements: [{ cell: target, digit }],
          focus_cells: [...unit],
          highlight_candidates: [{ cell: target, digits: [digit], role: "target" }],
          explanation: `${unitLabel(utype, uidx)} has 8 of 9 digits filled. Only ${digit} is missing, so ${cellName(target)} must be ${digit}.`,
        })
      );
    }
    return hints;
  }

  function detectNakedSingle(board) {
    const hints = [];
    for (let idx = 0; idx < 81; idx++) {
      if (board.grid[idx] === 0 && board.candidates[idx].size === 1) {
        const digit = sortedArr(board.candidates[idx])[0];
        hints.push(
          makeStep({
            technique_id: "naked_single",
            name: "Naked Single",
            tier: 1,
            action_type: "place",
            placements: [{ cell: idx, digit }],
            focus_cells: [idx],
            highlight_candidates: [{ cell: idx, digits: [digit], role: "target" }],
            explanation: `${cellName(idx)} has only one remaining candidate: ${digit}.`,
          })
        );
      }
    }
    return hints;
  }

  function detectHiddenSingle(board) {
    const hints = [];
    for (const [utype, uidx, unit] of ALL_UNITS) {
      const placed = new Set(unit.filter((c) => board.grid[c] !== 0).map((c) => board.grid[c]));
      for (let digit = 1; digit <= 9; digit++) {
        if (placed.has(digit)) continue;
        const cells = board.cellsWithCandidateInUnit(unit, digit);
        if (cells.length === 1) {
          const target = cells[0];
          hints.push(
            makeStep({
              technique_id: "hidden_single",
              name: "Hidden Single",
              tier: 1,
              action_type: "place",
              placements: [{ cell: target, digit }],
              focus_cells: [...unit],
              highlight_candidates: [{ cell: target, digits: [digit], role: "target" }],
              explanation: `In ${unitLabel(utype, uidx)}, ${digit} can only go in ${cellName(target)}.`,
            })
          );
        }
      }
    }
    return hints;
  }

  // ==================== TIER 2 ====================
  function detectPointing(board) {
    const hints = [];
    for (let b = 0; b < 9; b++) {
      const boxCells = BOXES[b];
      const boxSet = new Set(boxCells);
      for (let digit = 1; digit <= 9; digit++) {
        const cells = board.cellsWithCandidateInUnit(boxCells, digit);
        if (cells.length < 2) continue;
        const rows = new Set(cells.map((c) => cellRC(c)[0]));
        const cols = new Set(cells.map((c) => cellRC(c)[1]));
        if (rows.size === 1) {
          const r = Array.from(rows)[0];
          const outside = ROWS[r].filter(
            (c) => !boxSet.has(c) && board.grid[c] === 0 && board.candidates[c].has(digit)
          );
          if (outside.length) {
            const kind = cells.length === 2 ? "Pair" : "Triple";
            hints.push(
              makeStep({
                technique_id: "pointing",
                name: `Pointing ${kind}`,
                tier: 2,
                action_type: "eliminate",
                eliminations: outside.map((c) => ({ cell: c, digits: [digit] })),
                focus_cells: cells,
                highlight_candidates: [
                  ...cells.map((c) => ({ cell: c, digits: [digit], role: "pivot" })),
                  ...outside.map((c) => ({ cell: c, digits: [digit], role: "eliminate" })),
                ],
                explanation: `In Box ${b + 1}, all candidates for ${digit} (${cells.map(cellName).join(", ")}) lie in Row ${r + 1}. Eliminate ${digit} from ${outside.map(cellName).join(", ")}.`,
              })
            );
          }
        }
        if (cols.size === 1) {
          const col = Array.from(cols)[0];
          const outside = COLS[col].filter(
            (c) => !boxSet.has(c) && board.grid[c] === 0 && board.candidates[c].has(digit)
          );
          if (outside.length) {
            const kind = cells.length === 2 ? "Pair" : "Triple";
            hints.push(
              makeStep({
                technique_id: "pointing",
                name: `Pointing ${kind}`,
                tier: 2,
                action_type: "eliminate",
                eliminations: outside.map((c) => ({ cell: c, digits: [digit] })),
                focus_cells: cells,
                highlight_candidates: [
                  ...cells.map((c) => ({ cell: c, digits: [digit], role: "pivot" })),
                  ...outside.map((c) => ({ cell: c, digits: [digit], role: "eliminate" })),
                ],
                explanation: `In Box ${b + 1}, all candidates for ${digit} (${cells.map(cellName).join(", ")}) lie in Column ${col + 1}. Eliminate ${digit} from ${outside.map(cellName).join(", ")}.`,
              })
            );
          }
        }
      }
    }
    return hints;
  }

  function detectBoxLineReduction(board) {
    const hints = [];
    const lines = [
      ...ROWS.map((u, i) => ["row", i, u]),
      ...COLS.map((u, i) => ["col", i, u]),
    ];
    for (const [utype, uidx, unit] of lines) {
      const unitSet = new Set(unit);
      for (let digit = 1; digit <= 9; digit++) {
        const cells = board.cellsWithCandidateInUnit(unit, digit);
        if (cells.length < 2) continue;
        const boxes = new Set(cells.map(cellBox));
        if (boxes.size === 1) {
          const b = Array.from(boxes)[0];
          const outside = BOXES[b].filter(
            (c) => !unitSet.has(c) && board.grid[c] === 0 && board.candidates[c].has(digit)
          );
          if (outside.length) {
            hints.push(
              makeStep({
                technique_id: "box_line_reduction",
                name: "Box-Line Reduction",
                tier: 2,
                action_type: "eliminate",
                eliminations: outside.map((c) => ({ cell: c, digits: [digit] })),
                focus_cells: cells,
                highlight_candidates: [
                  ...cells.map((c) => ({ cell: c, digits: [digit], role: "pivot" })),
                  ...outside.map((c) => ({ cell: c, digits: [digit], role: "eliminate" })),
                ],
                explanation: `In ${unitLabel(utype, uidx)}, ${digit} only appears in Box ${b + 1} (${cells.map(cellName).join(", ")}). Eliminate ${digit} from ${outside.map(cellName).join(", ")}.`,
              })
            );
          }
        }
      }
    }
    return hints;
  }

  function detectNakedSubsets(board, size) {
    const techMap = {
      2: ["naked_pair", "Naked Pair"],
      3: ["naked_triple", "Naked Triple"],
      4: ["naked_quad", "Naked Quad"],
    };
    const [tid, tname] = techMap[size];
    const hints = [];

    for (const [utype, uidx, unit] of ALL_UNITS) {
      const eligible = unit.filter(
        (c) => board.grid[c] === 0 && board.candidates[c].size >= 2 && board.candidates[c].size <= size
      );
      if (eligible.length < size) continue;
      for (const combo of combinations(eligible, size)) {
        const union = setUnion(combo.map((c) => board.candidates[c]));
        if (union.size !== size) continue;

        let decomposable = false;
        for (let subSize = 2; subSize < size && !decomposable; subSize++) {
          for (const sub of combinations(combo, subSize)) {
            if (setUnion(sub.map((sc) => board.candidates[sc])).size <= subSize) {
              decomposable = true;
              break;
            }
          }
        }
        if (decomposable) continue;

        const comboSet = new Set(combo);
        const eliminations = [];
        const elimHl = [];
        for (const other of unit) {
          if (comboSet.has(other) || board.grid[other] !== 0) continue;
          const overlap = sortedArr(board.candidates[other]).filter((d) => union.has(d));
          if (overlap.length) {
            eliminations.push({ cell: other, digits: overlap });
            elimHl.push({ cell: other, digits: overlap, role: "eliminate" });
          }
        }
        if (eliminations.length) {
          const dStr = sortedArr(union).join(", ");
          hints.push(
            makeStep({
              technique_id: tid,
              name: tname,
              tier: 2,
              action_type: "eliminate",
              eliminations,
              focus_cells: combo,
              highlight_candidates: [
                ...combo.map((c) => ({ cell: c, digits: sortedArr(board.candidates[c]), role: "pivot" })),
                ...elimHl,
              ],
              explanation: `In ${unitLabel(utype, uidx)}, cells ${combo.map(cellName).join(", ")} only contain {${dStr}}. Remove those digits from other cells in ${unitLabel(utype, uidx)}.`,
            })
          );
        }
      }
    }
    return hints;
  }

  function detectHiddenSubsets(board, size) {
    const techMap = {
      2: ["hidden_pair", "Hidden Pair"],
      3: ["hidden_triple", "Hidden Triple"],
      4: ["hidden_quad", "Hidden Quad"],
    };
    const [tid, tname] = techMap[size];
    const hints = [];

    for (const [utype, uidx, unit] of ALL_UNITS) {
      const digitCells = new Map();
      for (let d = 1; d <= 9; d++) {
        const cells = board.cellsWithCandidateInUnit(unit, d);
        if (cells.length >= 2 && cells.length <= size) digitCells.set(d, cells);
      }
      if (digitCells.size < size) continue;

      for (const digits of combinations(sortedArr(digitCells.keys()), size)) {
        const cellsUnion = new Set();
        for (const d of digits) {
          for (const c of digitCells.get(d)) cellsUnion.add(c);
        }
        if (cellsUnion.size !== size) continue;

        let decomposable = false;
        for (let subSize = 1; subSize < size && !decomposable; subSize++) {
          for (const subDigits of combinations(digits, subSize)) {
            const subCells = new Set();
            for (const sd of subDigits) {
              for (const c of digitCells.get(sd)) subCells.add(c);
            }
            if (subCells.size <= subSize) {
              decomposable = true;
              break;
            }
          }
        }
        if (decomposable) continue;

        const digitsSet = new Set(digits);
        const orderedCells = sortedArr(cellsUnion);
        const eliminations = [];
        const highlights = [];
        for (const c of orderedCells) {
          const extra = sortedArr(board.candidates[c]).filter((d) => !digitsSet.has(d));
          if (extra.length) {
            eliminations.push({ cell: c, digits: extra });
            highlights.push({ cell: c, digits: extra, role: "eliminate" });
          }
          const kept = sortedArr(board.candidates[c]).filter((d) => digitsSet.has(d));
          if (kept.length) highlights.push({ cell: c, digits: kept, role: "pivot" });
        }
        if (eliminations.length) {
          hints.push(
            makeStep({
              technique_id: tid,
              name: tname,
              tier: 2,
              action_type: "eliminate",
              eliminations,
              focus_cells: orderedCells,
              highlight_candidates: highlights,
              explanation: `In ${unitLabel(utype, uidx)}, digits {${digits.join(", ")}} appear only in ${orderedCells.map(cellName).join(", ")}. Strip all other candidates from those cells.`,
            })
          );
        }
      }
    }
    return hints;
  }

  // ==================== TIER 3 ====================
  function detectFish(board, size) {
    const techMap = {
      2: ["x_wing", "X-Wing"],
      3: ["swordfish", "Swordfish"],
      4: ["jellyfish", "Jellyfish"],
    };
    const [tid, tname] = techMap[size];
    const hints = [];

    for (let digit = 1; digit <= 9; digit++) {
      // Row-based
      const rowCols = new Map();
      for (let r = 0; r < 9; r++) {
        const cols = new Set(board.cellsWithCandidateInUnit(ROWS[r], digit).map((c) => cellRC(c)[1]));
        if (cols.size >= 2 && cols.size <= size) rowCols.set(r, cols);
      }
      if (rowCols.size >= size) {
        for (const baseRows of combinations(sortedArr(rowCols.keys()), size)) {
          const coverCols = setUnion(baseRows.map((r) => rowCols.get(r)));
          if (coverCols.size !== size) continue;
          let decomposable = false;
          for (let subSz = 2; subSz < size && !decomposable; subSz++) {
            for (const subRows of combinations(baseRows, subSz)) {
              if (setUnion(subRows.map((sr) => rowCols.get(sr))).size <= subSz) {
                decomposable = true;
                break;
              }
            }
          }
          if (decomposable) continue;

          const baseSet = new Set(baseRows);
          const sortedCover = sortedArr(coverCols);
          const eliminations = [];
          const elimHl = [];
          for (let rr = 0; rr < 9; rr++) {
            if (baseSet.has(rr)) continue;
            for (const cc of sortedCover) {
              const idx = rr * 9 + cc;
              if (board.grid[idx] === 0 && board.candidates[idx].has(digit)) {
                eliminations.push({ cell: idx, digits: [digit] });
                elimHl.push({ cell: idx, digits: [digit], role: "eliminate" });
              }
            }
          }
          if (eliminations.length) {
            const patternCells = [];
            for (const r of baseRows) {
              for (const c of sortedArr(rowCols.get(r))) patternCells.push(r * 9 + c);
            }
            hints.push(
              makeStep({
                technique_id: tid,
                name: tname,
                tier: 3,
                action_type: "eliminate",
                eliminations,
                focus_cells: patternCells,
                highlight_candidates: [
                  ...patternCells.map((idx) => ({ cell: idx, digits: [digit], role: "pivot" })),
                  ...elimHl,
                ],
                explanation: `${tname} on digit ${digit}: in Rows ${baseRows.map((r) => r + 1).join(", ")}, ${digit} is restricted to Columns ${sortedCover.map((c) => c + 1).join(", ")}. Eliminate ${digit} from other rows in those columns.`,
              })
            );
          }
        }
      }

      // Col-based
      const colRows = new Map();
      for (let c = 0; c < 9; c++) {
        const rows = new Set(board.cellsWithCandidateInUnit(COLS[c], digit).map((i) => cellRC(i)[0]));
        if (rows.size >= 2 && rows.size <= size) colRows.set(c, rows);
      }
      if (colRows.size >= size) {
        for (const baseCols of combinations(sortedArr(colRows.keys()), size)) {
          const coverRows = setUnion(baseCols.map((c) => colRows.get(c)));
          if (coverRows.size !== size) continue;
          let decomposable = false;
          for (let subSz = 2; subSz < size && !decomposable; subSz++) {
            for (const subCols of combinations(baseCols, subSz)) {
              if (setUnion(subCols.map((sc) => colRows.get(sc))).size <= subSz) {
                decomposable = true;
                break;
              }
            }
          }
          if (decomposable) continue;

          const baseSet = new Set(baseCols);
          const sortedCover = sortedArr(coverRows);
          const eliminations = [];
          const elimHl = [];
          for (let cc = 0; cc < 9; cc++) {
            if (baseSet.has(cc)) continue;
            for (const rr of sortedCover) {
              const idx = rr * 9 + cc;
              if (board.grid[idx] === 0 && board.candidates[idx].has(digit)) {
                eliminations.push({ cell: idx, digits: [digit] });
                elimHl.push({ cell: idx, digits: [digit], role: "eliminate" });
              }
            }
          }
          if (eliminations.length) {
            const patternCells = [];
            for (const c of baseCols) {
              for (const r of sortedArr(colRows.get(c))) patternCells.push(r * 9 + c);
            }
            hints.push(
              makeStep({
                technique_id: tid,
                name: tname,
                tier: 3,
                action_type: "eliminate",
                eliminations,
                focus_cells: patternCells,
                highlight_candidates: [
                  ...patternCells.map((idx) => ({ cell: idx, digits: [digit], role: "pivot" })),
                  ...elimHl,
                ],
                explanation: `${tname} on digit ${digit}: in Columns ${baseCols.map((c) => c + 1).join(", ")}, ${digit} is restricted to Rows ${sortedCover.map((r) => r + 1).join(", ")}. Eliminate ${digit} from other columns in those rows.`,
              })
            );
          }
        }
      }
    }
    return hints;
  }

  function detectSkyscraper(board) {
    const hints = [];
    for (let digit = 1; digit <= 9; digit++) {
      const rowPairs = [];
      for (let r = 0; r < 9; r++) {
        const cells = board.cellsWithCandidateInUnit(ROWS[r], digit);
        if (cells.length === 2) rowPairs.push([r, cells]);
      }
      for (const [[r1, c1s], [r2, c2s]] of combinations(rowPairs, 2)) {
        const cols1 = new Set(c1s.map((c) => cellRC(c)[1]));
        const cols2 = new Set(c2s.map((c) => cellRC(c)[1]));
        const shared = Array.from(cols1).filter((c) => cols2.has(c));
        if (shared.length !== 1) continue;
        const sc = shared[0];
        const base1 = r1 * 9 + sc;
        const base2 = r2 * 9 + sc;
        const roof1 = c1s[0] === base1 ? c1s[1] : c1s[0];
        const roof2 = c2s[0] === base2 ? c2s[1] : c2s[0];
        const pat = new Set([base1, base2, roof1, roof2]);
        const targets = commonPeers([roof1, roof2]).filter(
          (p) => !pat.has(p) && board.grid[p] === 0 && board.candidates[p].has(digit)
        );
        if (targets.length) {
          hints.push(
            makeStep({
              technique_id: "skyscraper",
              name: "Skyscraper",
              tier: 3,
              action_type: "eliminate",
              eliminations: targets.map((t) => ({ cell: t, digits: [digit] })),
              focus_cells: [base1, base2, roof1, roof2],
              highlight_candidates: [
                { cell: base1, digits: [digit], role: "pivot" },
                { cell: base2, digits: [digit], role: "pivot" },
                { cell: roof1, digits: [digit], role: "wing" },
                { cell: roof2, digits: [digit], role: "wing" },
                ...targets.map((t) => ({ cell: t, digits: [digit], role: "eliminate" })),
              ],
              explanation: `Skyscraper on ${digit}: Rows ${r1 + 1} and ${r2 + 1} align on Column ${sc + 1}. At least one of ${cellName(roof1)} or ${cellName(roof2)} must be ${digit}, eliminating ${digit} from ${targets.map(cellName).join(", ")}.`,
            })
          );
        }
      }

      const colPairs = [];
      for (let c = 0; c < 9; c++) {
        const cells = board.cellsWithCandidateInUnit(COLS[c], digit);
        if (cells.length === 2) colPairs.push([c, cells]);
      }
      for (const [[c1, r1s], [c2, r2s]] of combinations(colPairs, 2)) {
        const rows1 = new Set(r1s.map((x) => cellRC(x)[0]));
        const rows2 = new Set(r2s.map((x) => cellRC(x)[0]));
        const shared = Array.from(rows1).filter((r) => rows2.has(r));
        if (shared.length !== 1) continue;
        const sr = shared[0];
        const base1 = sr * 9 + c1;
        const base2 = sr * 9 + c2;
        const roof1 = r1s[0] === base1 ? r1s[1] : r1s[0];
        const roof2 = r2s[0] === base2 ? r2s[1] : r2s[0];
        const pat = new Set([base1, base2, roof1, roof2]);
        const targets = commonPeers([roof1, roof2]).filter(
          (p) => !pat.has(p) && board.grid[p] === 0 && board.candidates[p].has(digit)
        );
        if (targets.length) {
          hints.push(
            makeStep({
              technique_id: "skyscraper",
              name: "Skyscraper",
              tier: 3,
              action_type: "eliminate",
              eliminations: targets.map((t) => ({ cell: t, digits: [digit] })),
              focus_cells: [base1, base2, roof1, roof2],
              highlight_candidates: [
                { cell: base1, digits: [digit], role: "pivot" },
                { cell: base2, digits: [digit], role: "pivot" },
                { cell: roof1, digits: [digit], role: "wing" },
                { cell: roof2, digits: [digit], role: "wing" },
                ...targets.map((t) => ({ cell: t, digits: [digit], role: "eliminate" })),
              ],
              explanation: `Skyscraper on ${digit}: Columns ${c1 + 1} and ${c2 + 1} align on Row ${sr + 1}. At least one of ${cellName(roof1)} or ${cellName(roof2)} must be ${digit}, eliminating ${digit} from ${targets.map(cellName).join(", ")}.`,
            })
          );
        }
      }
    }
    return hints;
  }

  function detectTwoStringKite(board) {
    const hints = [];
    for (let digit = 1; digit <= 9; digit++) {
      const rowPairs = ROWS.map((u) => board.cellsWithCandidateInUnit(u, digit)).filter((p) => p.length === 2);
      const colPairs = COLS.map((u) => board.cellsWithCandidateInUnit(u, digit)).filter((p) => p.length === 2);
      for (const rp of rowPairs) {
        for (const cp of colPairs) {
          if (rp.some((x) => cp.includes(x))) continue;
          for (const [rIn, rOut] of [[rp[0], rp[1]], [rp[1], rp[0]]]) {
            for (const [cIn, cOut] of [[cp[0], cp[1]], [cp[1], cp[0]]]) {
              if (cellBox(rIn) !== cellBox(cIn)) continue;
              const pat = new Set([rIn, rOut, cIn, cOut]);
              const targets = commonPeers([rOut, cOut]).filter(
                (p) => !pat.has(p) && board.grid[p] === 0 && board.candidates[p].has(digit)
              );
              if (targets.length) {
                hints.push(
                  makeStep({
                    technique_id: "two_string_kite",
                    name: "2-String Kite",
                    tier: 3,
                    action_type: "eliminate",
                    eliminations: targets.map((t) => ({ cell: t, digits: [digit] })),
                    focus_cells: [rOut, rIn, cIn, cOut],
                    highlight_candidates: [
                      { cell: rIn, digits: [digit], role: "pivot" },
                      { cell: cIn, digits: [digit], role: "pivot" },
                      { cell: rOut, digits: [digit], role: "wing" },
                      { cell: cOut, digits: [digit], role: "wing" },
                      ...targets.map((t) => ({ cell: t, digits: [digit], role: "eliminate" })),
                    ],
                    explanation: `2-String Kite on ${digit}: row link ${cellName(rOut)}–${cellName(rIn)} and column link ${cellName(cIn)}–${cellName(cOut)} meet in Box ${cellBox(rIn) + 1}. Eliminate ${digit} from ${targets.map(cellName).join(", ")}.`,
                  })
                );
              }
            }
          }
        }
      }
    }
    return hints;
  }

  function detectEmptyRectangle(board) {
    const hints = [];
    for (let digit = 1; digit <= 9; digit++) {
      const rowPairs = ROWS.map((u, r) => [r, board.cellsWithCandidateInUnit(u, digit)]).filter(([, p]) => p.length === 2);
      const colPairs = COLS.map((u, c) => [c, board.cellsWithCandidateInUnit(u, digit)]).filter(([, p]) => p.length === 2);
      for (let b = 0; b < 9; b++) {
        const boxCells = board.cellsWithCandidateInUnit(BOXES[b], digit);
        if (boxCells.length < 2) continue;
        if (new Set(boxCells.map((x) => cellRC(x)[0])).size < 2) continue;
        if (new Set(boxCells.map((x) => cellRC(x)[1])).size < 2) continue;

        for (const anchor of BOXES[b]) {
          const [erR, erC] = cellRC(anchor);
          if (!boxCells.every((x) => cellRC(x)[0] === erR || cellRC(x)[1] === erC)) continue;

          for (const [r2, rp] of rowPairs) {
            if (cellBox(rp[0]) === b || cellBox(rp[1]) === b) continue;
            for (const [p1, p2] of [[rp[0], rp[1]], [rp[1], rp[0]]]) {
              if (cellRC(p1)[1] !== erC) continue;
              const target = erR * 9 + cellRC(p2)[1];
              if (cellBox(target) !== b && board.grid[target] === 0 && board.candidates[target].has(digit)) {
                hints.push(
                  makeStep({
                    technique_id: "empty_rectangle",
                    name: "Empty Rectangle",
                    tier: 3,
                    action_type: "eliminate",
                    eliminations: [{ cell: target, digits: [digit] }],
                    focus_cells: [...boxCells, p1, p2],
                    highlight_candidates: [
                      ...boxCells.map((x) => ({ cell: x, digits: [digit], role: "pivot" })),
                      { cell: p1, digits: [digit], role: "wing" },
                      { cell: p2, digits: [digit], role: "wing" },
                      { cell: target, digits: [digit], role: "eliminate" },
                    ],
                    explanation: `Empty Rectangle on ${digit} in Box ${b + 1} paired with strong link ${cellName(p1)}–${cellName(p2)} in Row ${r2 + 1}: eliminate ${digit} from ${cellName(target)}.`,
                  })
                );
              }
            }
          }

          for (const [c2, cp] of colPairs) {
            if (cellBox(cp[0]) === b || cellBox(cp[1]) === b) continue;
            for (const [p1, p2] of [[cp[0], cp[1]], [cp[1], cp[0]]]) {
              if (cellRC(p1)[0] !== erR) continue;
              const target = cellRC(p2)[0] * 9 + erC;
              if (cellBox(target) !== b && board.grid[target] === 0 && board.candidates[target].has(digit)) {
                hints.push(
                  makeStep({
                    technique_id: "empty_rectangle",
                    name: "Empty Rectangle",
                    tier: 3,
                    action_type: "eliminate",
                    eliminations: [{ cell: target, digits: [digit] }],
                    focus_cells: [...boxCells, p1, p2],
                    highlight_candidates: [
                      ...boxCells.map((x) => ({ cell: x, digits: [digit], role: "pivot" })),
                      { cell: p1, digits: [digit], role: "wing" },
                      { cell: p2, digits: [digit], role: "wing" },
                      { cell: target, digits: [digit], role: "eliminate" },
                    ],
                    explanation: `Empty Rectangle on ${digit} in Box ${b + 1} paired with strong link ${cellName(p1)}–${cellName(p2)} in Column ${c2 + 1}: eliminate ${digit} from ${cellName(target)}.`,
                  })
                );
              }
            }
          }
        }
      }
    }
    return hints;
  }

  // ==================== TIER 4 ====================
  function detectXYWing(board) {
    const hints = [];
    const bivalues = [];
    for (let i = 0; i < 81; i++) {
      if (board.grid[i] === 0 && board.candidates[i].size === 2) bivalues.push(i);
    }
    const biSet = new Set(bivalues);

    for (const pivot of bivalues) {
      const [a, b] = sortedArr(board.candidates[pivot]);
      const peerBi = sortedArr(PEERS[pivot]).filter((p) => biSet.has(p));
      for (const [w1, w2] of combinations(peerBi, 2)) {
        const c1 = board.candidates[w1];
        const c2 = board.candidates[w2];
        if (c1.size !== 2 || c2.size !== 2) continue;
        const ok =
          (c1.has(a) && !c1.has(b) && c2.has(b) && !c2.has(a)) ||
          (c1.has(b) && !c1.has(a) && c2.has(a) && !c2.has(b));
        if (!ok) continue;
        const zList = sortedArr(c1).filter((d) => c2.has(d) && d !== a && d !== b);
        if (zList.length !== 1) continue;
        const z = zList[0];
        const targets = commonPeers([w1, w2]).filter(
          (t) => t !== pivot && t !== w1 && t !== w2 && board.grid[t] === 0 && board.candidates[t].has(z)
        );
        if (targets.length) {
          hints.push(
            makeStep({
              technique_id: "xy_wing",
              name: "XY-Wing",
              tier: 4,
              action_type: "eliminate",
              eliminations: targets.map((t) => ({ cell: t, digits: [z] })),
              focus_cells: [pivot, w1, w2],
              highlight_candidates: [
                { cell: pivot, digits: [a, b], role: "pivot" },
                { cell: w1, digits: sortedArr(c1), role: "wing" },
                { cell: w2, digits: sortedArr(c2), role: "wing" },
                ...targets.map((t) => ({ cell: t, digits: [z], role: "eliminate" })),
              ],
              explanation: `XY-Wing: Pivot ${cellName(pivot)} (${a}/${b}) connects to wings ${cellName(w1)} and ${cellName(w2)}. Eliminate ${z} from ${targets.map(cellName).join(", ")}.`,
            })
          );
        }
      }
    }
    return hints;
  }

  function detectXYZWing(board) {
    const hints = [];
    const biSet = new Set();
    const triList = [];
    for (let i = 0; i < 81; i++) {
      if (board.grid[i] !== 0) continue;
      if (board.candidates[i].size === 2) biSet.add(i);
      else if (board.candidates[i].size === 3) triList.push(i);
    }

    for (const pivot of triList) {
      const pc = board.candidates[pivot];
      const peerBi = sortedArr(PEERS[pivot]).filter(
        (p) => biSet.has(p) && sortedArr(board.candidates[p]).every((d) => pc.has(d))
      );
      for (const [w1, w2] of combinations(peerBi, 2)) {
        const c1 = board.candidates[w1];
        const c2 = board.candidates[w2];
        const shared = sortedArr(c1).filter((d) => c2.has(d));
        if (shared.length !== 1) continue;
        const z = shared[0];
        const targets = commonPeers([pivot, w1, w2]).filter(
          (t) => board.grid[t] === 0 && board.candidates[t].has(z)
        );
        if (targets.length) {
          hints.push(
            makeStep({
              technique_id: "xyz_wing",
              name: "XYZ-Wing",
              tier: 4,
              action_type: "eliminate",
              eliminations: targets.map((t) => ({ cell: t, digits: [z] })),
              focus_cells: [pivot, w1, w2],
              highlight_candidates: [
                { cell: pivot, digits: sortedArr(pc), role: "pivot" },
                { cell: w1, digits: sortedArr(c1), role: "wing" },
                { cell: w2, digits: sortedArr(c2), role: "wing" },
                ...targets.map((t) => ({ cell: t, digits: [z], role: "eliminate" })),
              ],
              explanation: `XYZ-Wing: Pivot ${cellName(pivot)} and wings ${cellName(w1)}, ${cellName(w2)} all share ${z}. Eliminate ${z} from ${targets.map(cellName).join(", ")}.`,
            })
          );
        }
      }
    }
    return hints;
  }

  function detectWWing(board) {
    const hints = [];
    const byPair = new Map();
    for (let i = 0; i < 81; i++) {
      if (board.grid[i] === 0 && board.candidates[i].size === 2) {
        const key = sortedArr(board.candidates[i]).join(",");
        if (!byPair.has(key)) byPair.set(key, []);
        byPair.get(key).push(i);
      }
    }
    const strongLinks = new Map();
    for (let d = 1; d <= 9; d++) strongLinks.set(d, []);
    for (const [utype, uidx, unit] of ALL_UNITS) {
      for (let d = 1; d <= 9; d++) {
        const cells = board.cellsWithCandidateInUnit(unit, d);
        if (cells.length === 2) strongLinks.get(d).push([cells[0], cells[1], utype, uidx]);
      }
    }

    for (const [key, cells] of byPair.entries()) {
      if (cells.length < 2) continue;
      const [a, b] = key.split(",").map(Number);
      for (const [c1, c2] of combinations(cells, 2)) {
        if (sees(c1, c2)) continue;
        for (const [linkDigit, elimDigit] of [[a, b], [b, a]]) {
          for (const [l1, l2, utype, uidx] of strongLinks.get(linkDigit)) {
            if (l1 === c1 || l1 === c2 || l2 === c1 || l2 === c2) continue;
            let pairOrder = null;
            if (sees(c1, l1) && sees(c2, l2)) pairOrder = [l1, l2];
            else if (sees(c1, l2) && sees(c2, l1)) pairOrder = [l2, l1];
            if (!pairOrder) continue;

            const targets = commonPeers([c1, c2]).filter(
              (t) => board.grid[t] === 0 && board.candidates[t].has(elimDigit)
            );
            if (targets.length) {
              hints.push(
                makeStep({
                  technique_id: "w_wing",
                  name: "W-Wing",
                  tier: 4,
                  action_type: "eliminate",
                  eliminations: targets.map((t) => ({ cell: t, digits: [elimDigit] })),
                  focus_cells: [c1, c2, pairOrder[0], pairOrder[1]],
                  highlight_candidates: [
                    { cell: c1, digits: [a, b], role: "pivot" },
                    { cell: c2, digits: [a, b], role: "pivot" },
                    { cell: pairOrder[0], digits: [linkDigit], role: "wing" },
                    { cell: pairOrder[1], digits: [linkDigit], role: "wing" },
                    ...targets.map((t) => ({ cell: t, digits: [elimDigit], role: "eliminate" })),
                  ],
                  explanation: `W-Wing: ${cellName(c1)} and ${cellName(c2)} ({${a}, ${b}}) are linked by strong link on ${linkDigit} in ${unitLabel(utype, uidx)}. Eliminate ${elimDigit} from ${targets.map(cellName).join(", ")}.`,
                })
              );
            }
          }
        }
      }
    }
    return hints;
  }

  function detectUniqueRectangles(board) {
    const hints = [];
    const idxList = [0, 1, 2, 3, 4, 5, 6, 7, 8];
    for (const [r1, r2] of combinations(idxList, 2)) {
      for (const [c1, c2] of combinations(idxList, 2)) {
        const rect = [r1 * 9 + c1, r1 * 9 + c2, r2 * 9 + c1, r2 * 9 + c2];
        if (rect.some((x) => board.grid[x] !== 0)) continue;
        if (new Set(rect.map(cellBox)).size !== 2) continue;

        const common = sortedArr(board.candidates[rect[0]]).filter((d) =>
          rect.every((x) => board.candidates[x].has(d))
        );
        if (common.length < 2) continue;

        for (const [a, b] of combinations(common, 2)) {
          const floor = rect.filter(
            (x) => board.candidates[x].size === 2 && board.candidates[x].has(a) && board.candidates[x].has(b)
          );
          const roof = rect.filter((x) => !floor.includes(x));

          if (floor.length === 3 && roof.length === 1) {
            const rc = roof[0];
            hints.push(
              makeStep({
                technique_id: "unique_rectangle",
                name: "Unique Rectangle (Type 1)",
                tier: 4,
                action_type: "eliminate",
                eliminations: [{ cell: rc, digits: [a, b] }],
                focus_cells: rect,
                highlight_candidates: [
                  ...floor.map((x) => ({ cell: x, digits: [a, b], role: "pivot" })),
                  { cell: rc, digits: [a, b], role: "eliminate" },
                ],
                explanation: `Unique Rectangle Type 1 on {${a}, ${b}}: three corners hold only {${a}, ${b}}. To preserve uniqueness, eliminate ${a} and ${b} from ${cellName(rc)}.`,
              })
            );
            continue;
          }

          if (floor.length === 2 && roof.length === 2) {
            const [rf1, rf2] = roof;
            const extra1 = sortedArr(board.candidates[rf1]).filter((d) => d !== a && d !== b);
            const extra2 = sortedArr(board.candidates[rf2]).filter((d) => d !== a && d !== b);
            const sharedUnits = ALL_UNITS.filter(
              ([, , u]) => u.includes(rf1) && u.includes(rf2)
            );
            if (!sharedUnits.length) continue;

            if (extra1.length === 1 && extra2.length === 1 && extra1[0] === extra2[0]) {
              const xd = extra1[0];
              const targets = commonPeers([rf1, rf2]).filter(
                (t) => !rect.includes(t) && board.grid[t] === 0 && board.candidates[t].has(xd)
              );
              if (targets.length) {
                hints.push(
                  makeStep({
                    technique_id: "unique_rectangle",
                    name: "Unique Rectangle (Type 2)",
                    tier: 4,
                    action_type: "eliminate",
                    eliminations: targets.map((t) => ({ cell: t, digits: [xd] })),
                    focus_cells: rect,
                    highlight_candidates: [
                      ...floor.map((x) => ({ cell: x, digits: [a, b], role: "pivot" })),
                      { cell: rf1, digits: [xd], role: "wing" },
                      { cell: rf2, digits: [xd], role: "wing" },
                      ...targets.map((t) => ({ cell: t, digits: [xd], role: "eliminate" })),
                    ],
                    explanation: `Unique Rectangle Type 2 on {${a}, ${b}}: roof cells ${cellName(rf1)} and ${cellName(rf2)} share extra digit ${xd}. Eliminate ${xd} from ${targets.map(cellName).join(", ")}.`,
                  })
                );
              }
            }

            for (const [utype, uidx, unit] of sharedUnits) {
              const cellsA = board.cellsWithCandidateInUnit(unit, a);
              const cellsB = board.cellsWithCandidateInUnit(unit, b);
              const isRoofPair = (arr) =>
                arr.length === 2 && arr.includes(rf1) && arr.includes(rf2);
              if (isRoofPair(cellsA) && !isRoofPair(cellsB)) {
                hints.push(
                  makeStep({
                    technique_id: "unique_rectangle",
                    name: "Unique Rectangle (Type 4)",
                    tier: 4,
                    action_type: "eliminate",
                    eliminations: [{ cell: rf1, digits: [b] }, { cell: rf2, digits: [b] }],
                    focus_cells: rect,
                    highlight_candidates: [
                      ...floor.map((x) => ({ cell: x, digits: [a, b], role: "pivot" })),
                      { cell: rf1, digits: [a], role: "wing" },
                      { cell: rf2, digits: [a], role: "wing" },
                      { cell: rf1, digits: [b], role: "eliminate" },
                      { cell: rf2, digits: [b], role: "eliminate" },
                    ],
                    explanation: `Unique Rectangle Type 4 on {${a}, ${b}}: in ${unitLabel(utype, uidx)}, ${a} is locked into ${cellName(rf1)}/${cellName(rf2)}, so eliminate ${b} from both roof cells.`,
                  })
                );
              } else if (isRoofPair(cellsB) && !isRoofPair(cellsA)) {
                hints.push(
                  makeStep({
                    technique_id: "unique_rectangle",
                    name: "Unique Rectangle (Type 4)",
                    tier: 4,
                    action_type: "eliminate",
                    eliminations: [{ cell: rf1, digits: [a] }, { cell: rf2, digits: [a] }],
                    focus_cells: rect,
                    highlight_candidates: [
                      ...floor.map((x) => ({ cell: x, digits: [a, b], role: "pivot" })),
                      { cell: rf1, digits: [b], role: "wing" },
                      { cell: rf2, digits: [b], role: "wing" },
                      { cell: rf1, digits: [a], role: "eliminate" },
                      { cell: rf2, digits: [a], role: "eliminate" },
                    ],
                    explanation: `Unique Rectangle Type 4 on {${a}, ${b}}: in ${unitLabel(utype, uidx)}, ${b} is locked into ${cellName(rf1)}/${cellName(rf2)}, so eliminate ${a} from both roof cells.`,
                  })
                );
              }
            }

            const extraUnion = new Set([...extra1, ...extra2]);
            if (extraUnion.size >= 2) {
              const rectSet = new Set(rect);
              for (const [utype, uidx, unit] of sharedUnits) {
                const othersAll = unit.filter(
                  (c) => !rectSet.has(c) && board.grid[c] === 0 && board.candidates[c].size >= 2
                );
                for (const k of [1, 2]) {
                  if (othersAll.length < k) continue;
                  for (const others of combinations(othersAll, k)) {
                    const subUnion = new Set(extraUnion);
                    for (const oc of others) {
                      for (const d of board.candidates[oc]) subUnion.add(d);
                    }
                    if (subUnion.size !== k + 1) continue;
                    const othersSet = new Set(others);
                    const elims = [];
                    const elimHl = [];
                    for (const target of unit) {
                      if (rectSet.has(target) || othersSet.has(target) || board.grid[target] !== 0) continue;
                      const rem = sortedArr(board.candidates[target]).filter((d) => subUnion.has(d));
                      if (rem.length) {
                        elims.push({ cell: target, digits: rem });
                        elimHl.push({ cell: target, digits: rem, role: "eliminate" });
                      }
                    }
                    if (elims.length) {
                      hints.push(
                        makeStep({
                          technique_id: "unique_rectangle",
                          name: "Unique Rectangle (Type 3)",
                          tier: 4,
                          action_type: "eliminate",
                          eliminations: elims,
                          focus_cells: [...rect, ...others],
                          highlight_candidates: [
                            ...floor.map((x) => ({ cell: x, digits: [a, b], role: "pivot" })),
                            { cell: rf1, digits: extra1, role: "wing" },
                            { cell: rf2, digits: extra2, role: "wing" },
                            ...others.map((oc) => ({ cell: oc, digits: sortedArr(board.candidates[oc]), role: "wing" })),
                            ...elimHl,
                          ],
                          explanation: `Unique Rectangle Type 3 on {${a}, ${b}}: roof extras form pseudo-subset {${sortedArr(subUnion).join(", ")}} with ${others.map(cellName).join(", ")} in ${unitLabel(utype, uidx)}.`,
                        })
                      );
                    }
                  }
                }
              }
            }
          }
        }
      }
    }
    return hints;
  }

  // ==================== TIER 5 ====================
  function detectBugPlusOne(board) {
    const trivalues = [];
    for (let i = 0; i < 81; i++) {
      if (board.grid[i] !== 0) continue;
      const cnt = board.candidates[i].size;
      if (cnt === 3) trivalues.push(i);
      else if (cnt !== 2) return [];
    }
    if (trivalues.length !== 1) return [];
    const target = trivalues[0];
    const [r, c] = cellRC(target);
    const b = cellBox(target);
    for (const d of sortedArr(board.candidates[target])) {
      const rc = board.cellsWithCandidateInUnit(ROWS[r], d).length;
      const cc = board.cellsWithCandidateInUnit(COLS[c], d).length;
      const bc = board.cellsWithCandidateInUnit(BOXES[b], d).length;
      if (rc === 3 && cc === 3 && bc === 3) {
        return [
          makeStep({
            technique_id: "bug_plus_one",
            name: "BUG+1",
            tier: 5,
            action_type: "place",
            placements: [{ cell: target, digit: d }],
            focus_cells: [target],
            highlight_candidates: [{ cell: target, digits: [d], role: "target" }],
            explanation: `BUG+1: Every unsolved cell has 2 candidates except ${cellName(target)}. Placing ${d} (appearing 3 times in its row, column, and box) prevents a two-solution BUG.`,
          }),
        ];
      }
    }
    return [];
  }

  function detectSimpleColoring(board) {
    const hints = [];
    for (let digit = 1; digit <= 9; digit++) {
      const adj = new Map();
      for (const [, , unit] of ALL_UNITS) {
        const cells = board.cellsWithCandidateInUnit(unit, digit);
        if (cells.length === 2) {
          const [u, v] = cells;
          if (!adj.has(u)) adj.set(u, new Set());
          if (!adj.has(v)) adj.set(v, new Set());
          adj.get(u).add(v);
          adj.get(v).add(u);
        }
      }
      const visited = new Set();
      for (const start of sortedArr(adj.keys())) {
        if (visited.has(start)) continue;
        const colors = new Map([[start, 0]]);
        const queue = [start];
        const comp = [];
        let bipartite = true;
        while (queue.length) {
          const cur = queue.shift();
          visited.add(cur);
          comp.push(cur);
          for (const nxt of sortedArr(adj.get(cur) || [])) {
            if (!colors.has(nxt)) {
              colors.set(nxt, 1 - colors.get(cur));
              queue.push(nxt);
            } else if (colors.get(nxt) === colors.get(cur)) {
              bipartite = false;
            }
          }
        }
        if (comp.length < 3 || !bipartite) continue;
        const colorA = sortedArr(Array.from(colors.entries()).filter(([, col]) => col === 0).map(([c]) => c));
        const colorB = sortedArr(Array.from(colors.entries()).filter(([, col]) => col === 1).map(([c]) => c));

        let wrapFound = false;
        for (const [bad, good, label] of [[colorA, colorB, "Color A"], [colorB, colorA, "Color B"]]) {
          let conflict = false;
          for (let i = 0; i < bad.length && !conflict; i++) {
            for (let j = i + 1; j < bad.length; j++) {
              if (sees(bad[i], bad[j])) {
                conflict = true;
                break;
              }
            }
          }
          if (conflict) {
            wrapFound = true;
            hints.push(
              makeStep({
                technique_id: "simple_coloring",
                name: "Simple Coloring (Wrap)",
                tier: 5,
                action_type: "eliminate",
                eliminations: bad.map((c) => ({ cell: c, digits: [digit] })),
                focus_cells: comp,
                highlight_candidates: [
                  ...bad.map((c) => ({ cell: c, digits: [digit], role: "eliminate" })),
                  ...good.map((c) => ({ cell: c, digits: [digit], role: "chain_a" })),
                ],
                explanation: `Simple Coloring on ${digit}: two ${label} cells see each other. All ${label} cells (${bad.map(cellName).join(", ")}) cannot be ${digit}.`,
              })
            );
          }
        }
        if (wrapFound) continue;

        const compSet = new Set(comp);
        const trapped = [];
        for (let t = 0; t < 81; t++) {
          if (compSet.has(t) || board.grid[t] !== 0 || !board.candidates[t].has(digit)) continue;
          if (colorA.some((a) => sees(t, a)) && colorB.some((b) => sees(t, b))) trapped.push(t);
        }
        if (trapped.length) {
          hints.push(
            makeStep({
              technique_id: "simple_coloring",
              name: "Simple Coloring (Trap)",
              tier: 5,
              action_type: "eliminate",
              eliminations: trapped.map((t) => ({ cell: t, digits: [digit] })),
              focus_cells: comp,
              highlight_candidates: [
                ...colorA.map((c) => ({ cell: c, digits: [digit], role: "chain_a" })),
                ...colorB.map((c) => ({ cell: c, digits: [digit], role: "chain_b" })),
                ...trapped.map((t) => ({ cell: t, digits: [digit], role: "eliminate" })),
              ],
              explanation: `Simple Coloring on ${digit}: ${trapped.map(cellName).join(", ")} see both chain colors, eliminating ${digit}.`,
            })
          );
        }
      }
    }
    return hints;
  }

  function detectXChain(board, maxLinks = 5) {
    const hints = [];
    const seenOutcomes = new Set();
    for (let digit = 1; digit <= 9; digit++) {
      const strong = new Map();
      for (const [, , unit] of ALL_UNITS) {
        const cells = board.cellsWithCandidateInUnit(unit, digit);
        if (cells.length === 2) {
          const [u, v] = cells;
          if (!strong.has(u)) strong.set(u, new Set());
          if (!strong.has(v)) strong.set(v, new Set());
          strong.get(u).add(v);
          strong.get(v).add(u);
        }
      }
      if (!strong.size) continue;
      const allCandCells = [];
      for (let i = 0; i < 81; i++) {
        if (board.grid[i] === 0 && board.candidates[i].has(digit)) allCandCells.push(i);
      }
      const weak = new Map();
      for (const c of allCandCells) {
        weak.set(c, allCandCells.filter((p) => p !== c && sees(c, p)));
      }

      for (const start of sortedArr(strong.keys())) {
        const queue = [[start, [start], true]];
        while (queue.length) {
          const [cur, path, needStrong] = queue.shift();
          const links = path.length - 1;
          if (links >= 3 && !needStrong && start < cur) {
            const pathSet = new Set(path);
            const targets = commonPeers([start, cur]).filter(
              (t) => !pathSet.has(t) && board.grid[t] === 0 && board.candidates[t].has(digit)
            );
            if (targets.length) {
              const sig = `${digit}|${targets.join(",")}`;
              if (!seenOutcomes.has(sig)) {
                seenOutcomes.add(sig);
                hints.push(
                  makeStep({
                    technique_id: "x_chain",
                    name: "X-Chain",
                    tier: 5,
                    action_type: "eliminate",
                    eliminations: targets.map((t) => ({ cell: t, digits: [digit] })),
                    focus_cells: path,
                    highlight_candidates: [
                      ...path.map((c, idx) => ({
                        cell: c,
                        digits: [digit],
                        role: idx % 2 === 0 ? "chain_a" : "chain_b",
                      })),
                      ...targets.map((t) => ({ cell: t, digits: [digit], role: "eliminate" })),
                    ],
                    explanation: `X-Chain on ${digit} (${path.map(cellName).join(" → ")}): at least one endpoint must be ${digit}, eliminating ${digit} from ${targets.map(cellName).join(", ")}.`,
                  })
                );
              }
            }
          }
          if (links >= maxLinks) continue;
          const nexts = needStrong ? sortedArr(strong.get(cur) || []) : weak.get(cur) || [];
          for (const nxt of nexts) {
            if (!path.includes(nxt)) queue.push([nxt, [...path, nxt], !needStrong]);
          }
          if (hints.length >= 8) return hints;
        }
      }
    }
    return hints;
  }

  function detectXYChain(board, maxCells = 6) {
    const hints = [];
    const seenOutcomes = new Set();
    const bivalues = [];
    for (let i = 0; i < 81; i++) {
      if (board.grid[i] === 0 && board.candidates[i].size === 2) bivalues.push(i);
    }
    const biSet = new Set(bivalues);
    const biPeers = new Map();
    for (const c of bivalues) biPeers.set(c, sortedArr(PEERS[c]).filter((p) => biSet.has(p)));

    for (const start of bivalues) {
      const cands = sortedArr(board.candidates[start]);
      for (const targetDigit of cands) {
        const nextDigit = targetDigit === cands[0] ? cands[1] : cands[0];
        const queue = [[start, nextDigit, [start]]];
        while (queue.length) {
          const [cur, linkD, path] = queue.shift();
          for (const nxt of biPeers.get(cur) || []) {
            if (path.includes(nxt)) continue;
            const nxtCands = board.candidates[nxt];
            if (!nxtCands.has(linkD)) continue;
            const otherD = sortedArr(nxtCands).find((d) => d !== linkD);
            const newPath = [...path, nxt];
            if (otherD === targetDigit && newPath.length >= 4 && start < nxt) {
              const pathSet = new Set(newPath);
              const targets = commonPeers([start, nxt]).filter(
                (t) => !pathSet.has(t) && board.grid[t] === 0 && board.candidates[t].has(targetDigit)
              );
              if (targets.length) {
                const sig = `${targetDigit}|${targets.join(",")}`;
                if (!seenOutcomes.has(sig)) {
                  seenOutcomes.add(sig);
                  hints.push(
                    makeStep({
                      technique_id: "xy_chain",
                      name: "XY-Chain",
                      tier: 5,
                      action_type: "eliminate",
                      eliminations: targets.map((t) => ({ cell: t, digits: [targetDigit] })),
                      focus_cells: newPath,
                      highlight_candidates: [
                        ...newPath.map((c, idx) => ({
                          cell: c,
                          digits: sortedArr(board.candidates[c]),
                          role: idx === 0 || idx === newPath.length - 1 ? "chain_a" : "chain_b",
                        })),
                        ...targets.map((t) => ({ cell: t, digits: [targetDigit], role: "eliminate" })),
                      ],
                      explanation: `XY-Chain (${newPath.map(cellName).join(" → ")}): at least one endpoint (${cellName(start)} or ${cellName(nxt)}) must be ${targetDigit}, eliminating ${targetDigit} from ${targets.map(cellName).join(", ")}.`,
                    })
                  );
                }
              }
            }
            if (newPath.length < maxCells) queue.push([nxt, otherD, newPath]);
            if (hints.length >= 8) return hints;
          }
        }
      }
    }
    return hints;
  }

  function detectAIC(board, maxLinks = 5) {
    const hints = [];
    const seenOutcomes = new Set();
    const strong = new Map();
    const weak = new Map();
    const key = (c, d) => `${c}:${d}`;
    const parseKey = (k) => k.split(":").map(Number);

    function addEdge(map, a, b) {
      if (!map.has(a)) map.set(a, new Set());
      if (!map.has(b)) map.set(b, new Set());
      map.get(a).add(b);
      map.get(b).add(a);
    }

    for (let c = 0; c < 81; c++) {
      if (board.grid[c] !== 0) continue;
      const cands = sortedArr(board.candidates[c]);
      if (cands.length === 2) addEdge(strong, key(c, cands[0]), key(c, cands[1]));
      for (let i = 0; i < cands.length; i++) {
        for (let j = i + 1; j < cands.length; j++) {
          addEdge(weak, key(c, cands[i]), key(c, cands[j]));
        }
      }
    }

    for (const [, , unit] of ALL_UNITS) {
      for (let d = 1; d <= 9; d++) {
        const cells = board.cellsWithCandidateInUnit(unit, d);
        if (cells.length === 2) addEdge(strong, key(cells[0], d), key(cells[1], d));
        if (cells.length >= 2) {
          for (let i = 0; i < cells.length; i++) {
            for (let j = i + 1; j < cells.length; j++) {
              addEdge(weak, key(cells[i], d), key(cells[j], d));
            }
          }
        }
      }
    }

    const startKeys = Array.from(strong.keys()).sort();
    for (const start of startKeys) {
      const [c0, d0] = parseKey(start);
      const queue = [[start, [start], true]];
      while (queue.length) {
        const [cur, path, needStrong] = queue.shift();
        const links = path.length - 1;
        if (links >= 3 && !needStrong) {
          const [ck, dk] = parseKey(cur);
          if (d0 === dk && c0 < ck) {
            const targets = commonPeers([c0, ck]).filter(
              (t) => board.grid[t] === 0 && board.candidates[t].has(d0)
            );
            if (targets.length) {
              const sig = `t1|${d0}|${targets.join(",")}`;
              if (!seenOutcomes.has(sig)) {
                seenOutcomes.add(sig);
                const parsedPath = path.map(parseKey);
                hints.push(
                  makeStep({
                    technique_id: "aic",
                    name: "Alternating Inference Chain (AIC)",
                    tier: 5,
                    action_type: "eliminate",
                    eliminations: targets.map((t) => ({ cell: t, digits: [d0] })),
                    focus_cells: sortedArr(new Set(parsedPath.map(([c]) => c))),
                    highlight_candidates: [
                      ...parsedPath.map(([c, d], idx) => ({
                        cell: c,
                        digits: [d],
                        role: idx % 2 === 0 ? "chain_a" : "chain_b",
                      })),
                      ...targets.map((t) => ({ cell: t, digits: [d0], role: "eliminate" })),
                    ],
                    explanation: `AIC Type 1: Alternating chain proves ${cellName(c0)}=${d0} or ${cellName(ck)}=${d0}, eliminating ${d0} from ${targets.map(cellName).join(", ")}.`,
                  })
                );
              }
            }
          } else if (d0 !== dk && start < cur) {
            if (c0 === ck) {
              const others = sortedArr(board.candidates[c0]).filter((d) => d !== d0 && d !== dk);
              if (others.length) {
                const sig = `t2s|${c0}|${others.join(",")}`;
                if (!seenOutcomes.has(sig)) {
                  seenOutcomes.add(sig);
                  const parsedPath = path.map(parseKey);
                  hints.push(
                    makeStep({
                      technique_id: "aic",
                      name: "Alternating Inference Chain (AIC)",
                      tier: 5,
                      action_type: "eliminate",
                      eliminations: [{ cell: c0, digits: others }],
                      focus_cells: sortedArr(new Set(parsedPath.map(([c]) => c))),
                      highlight_candidates: [
                        ...parsedPath.map(([c, d], idx) => ({
                          cell: c,
                          digits: [d],
                          role: idx % 2 === 0 ? "chain_a" : "chain_b",
                        })),
                        { cell: c0, digits: others, role: "eliminate" },
                      ],
                      explanation: `AIC Discontinuous Loop: ${cellName(c0)} must be ${d0} or ${dk}, eliminating ${others.join(", ")} from ${cellName(c0)}.`,
                    })
                  );
                }
              }
            } else if (sees(c0, ck)) {
              const elims = [];
              const hl = [];
              if (board.candidates[c0].has(dk)) {
                elims.push({ cell: c0, digits: [dk] });
                hl.push({ cell: c0, digits: [dk], role: "eliminate" });
              }
              if (board.candidates[ck].has(d0)) {
                elims.push({ cell: ck, digits: [d0] });
                hl.push({ cell: ck, digits: [d0], role: "eliminate" });
              }
              if (elims.length) {
                const sig = `t2d|${c0}:${dk}|${ck}:${d0}`;
                if (!seenOutcomes.has(sig)) {
                  seenOutcomes.add(sig);
                  const parsedPath = path.map(parseKey);
                  hints.push(
                    makeStep({
                      technique_id: "aic",
                      name: "Alternating Inference Chain (AIC)",
                      tier: 5,
                      action_type: "eliminate",
                      eliminations: elims,
                      focus_cells: sortedArr(new Set(parsedPath.map(([c]) => c))),
                      highlight_candidates: [
                        ...parsedPath.map(([c, d], idx) => ({
                          cell: c,
                          digits: [d],
                          role: idx % 2 === 0 ? "chain_a" : "chain_b",
                        })),
                        ...hl,
                      ],
                      explanation: `AIC Type 2: Since ${cellName(c0)}=${d0} or ${cellName(ck)}=${dk}, ${cellName(c0)} cannot be ${dk} and ${cellName(ck)} cannot be ${d0}.`,
                    })
                  );
                }
              }
            }
          }
        }
        if (links >= maxLinks) continue;
        const map = needStrong ? strong : weak;
        const nexts = Array.from(map.get(cur) || []).sort();
        for (const nxt of nexts) {
          if (!path.includes(nxt)) queue.push([nxt, [...path, nxt], !needStrong]);
        }
        if (hints.length >= 8) return hints;
      }
    }
    return hints;
  }

  // ==================== REGISTRY & SOLVER ====================
  const TECHNIQUE_DETECTORS = [
    ["full_house", 1, detectFullHouse],
    ["naked_single", 1, detectNakedSingle],
    ["hidden_single", 1, detectHiddenSingle],
    ["pointing", 2, detectPointing],
    ["box_line_reduction", 2, detectBoxLineReduction],
    ["naked_pair", 2, (b) => detectNakedSubsets(b, 2)],
    ["hidden_pair", 2, (b) => detectHiddenSubsets(b, 2)],
    ["naked_triple", 2, (b) => detectNakedSubsets(b, 3)],
    ["hidden_triple", 2, (b) => detectHiddenSubsets(b, 3)],
    ["naked_quad", 2, (b) => detectNakedSubsets(b, 4)],
    ["hidden_quad", 2, (b) => detectHiddenSubsets(b, 4)],
    ["x_wing", 3, (b) => detectFish(b, 2)],
    ["skyscraper", 3, detectSkyscraper],
    ["two_string_kite", 3, detectTwoStringKite],
    ["empty_rectangle", 3, detectEmptyRectangle],
    ["swordfish", 3, (b) => detectFish(b, 3)],
    ["jellyfish", 3, (b) => detectFish(b, 4)],
    ["xy_wing", 4, detectXYWing],
    ["xyz_wing", 4, detectXYZWing],
    ["w_wing", 4, detectWWing],
    ["unique_rectangle", 4, detectUniqueRectangles],
    ["bug_plus_one", 5, detectBugPlusOne],
    ["simple_coloring", 5, detectSimpleColoring],
    ["x_chain", 5, detectXChain],
    ["xy_chain", 5, detectXYChain],
    ["aic", 5, detectAIC],
  ];

  const DETECTOR_BY_ID = Object.fromEntries(
    TECHNIQUE_DETECTORS.map(([id, , fn]) => [id, fn])
  );

  function detectTechnique(board, techniqueId) {
    const fn = DETECTOR_BY_ID[techniqueId];
    return fn ? fn(board) : [];
  }

  function findAllHints(
    board,
    { maxTier = 5, maxPerTechnique = 2, maxTotal = 12, includeHigherTiers = true } = {}
  ) {
    const results = [];
    const seenSigs = new Set();
    const seenOutcomes = new Set();

    for (const [tid, tier, fn] of TECHNIQUE_DETECTORS) {
      if (tier > maxTier) continue;
      if (!includeHigherTiers && results.length && tier > results[0].tier) break;
      const steps = fn(board);
      let countForTid = 0;
      for (const step of steps) {
        const sig = stepSignature(step);
        const outSig = outcomeSignature(step);
        if (seenSigs.has(sig)) continue;
        if (tid === "aic" && seenOutcomes.has(outSig)) continue;
        seenSigs.add(sig);
        seenOutcomes.add(outSig);
        results.push(step);
        countForTid += 1;
        if (countForTid >= maxPerTechnique) break;
      }
      if (results.length >= maxTotal) break;
    }
    return results.slice(0, maxTotal);
  }

  function solveBacktrack(grid) {
    const work = [...grid];
    const allMask = (1 << 9) - 1;
    const rowUsed = new Array(9).fill(0);
    const colUsed = new Array(9).fill(0);
    const boxUsed = new Array(9).fill(0);

    for (let idx = 0; idx < 81; idx++) {
      const val = work[idx];
      if (val !== 0) {
        const bit = 1 << (val - 1);
        const [r, c] = cellRC(idx);
        const b = cellBox(idx);
        if ((rowUsed[r] & bit) || (colUsed[c] & bit) || (boxUsed[b] & bit)) return null;
        rowUsed[r] |= bit;
        colUsed[c] |= bit;
        boxUsed[b] |= bit;
      }
    }

    const empties = [];
    for (let i = 0; i < 81; i++) if (work[i] === 0) empties.push(i);

    function dfs() {
      let bestIdx = -1;
      let bestMask = 0;
      let bestCount = 10;
      for (const idx of empties) {
        if (work[idx] !== 0) continue;
        const [r, c] = cellRC(idx);
        const b = cellBox(idx);
        const avail = allMask & ~(rowUsed[r] | colUsed[c] | boxUsed[b]);
        let cnt = 0;
        for (let t = avail; t; t &= t - 1) cnt++;
        if (cnt === 0) return false;
        if (cnt < bestCount) {
          bestCount = cnt;
          bestIdx = idx;
          bestMask = avail;
          if (cnt === 1) break;
        }
      }
      if (bestIdx === -1) return true;

      const [r, c] = cellRC(bestIdx);
      const b = cellBox(bestIdx);
      for (let d = 1; d <= 9; d++) {
        const bit = 1 << (d - 1);
        if (!(bestMask & bit)) continue;
        work[bestIdx] = d;
        rowUsed[r] |= bit;
        colUsed[c] |= bit;
        boxUsed[b] |= bit;
        if (dfs()) return true;
        work[bestIdx] = 0;
        rowUsed[r] &= ~bit;
        colUsed[c] &= ~bit;
        boxUsed[b] &= ~bit;
      }
      return false;
    }

    return dfs() ? work : null;
  }

  function countSolutions(grid, limit = 2) {
    const work = [...grid];
    const allMask = (1 << 9) - 1;
    const rowUsed = new Array(9).fill(0);
    const colUsed = new Array(9).fill(0);
    const boxUsed = new Array(9).fill(0);

    for (let idx = 0; idx < 81; idx++) {
      const val = work[idx];
      if (val !== 0) {
        const bit = 1 << (val - 1);
        const [r, c] = cellRC(idx);
        const b = cellBox(idx);
        if ((rowUsed[r] & bit) || (colUsed[c] & bit) || (boxUsed[b] & bit)) return 0;
        rowUsed[r] |= bit;
        colUsed[c] |= bit;
        boxUsed[b] |= bit;
      }
    }

    const empties = [];
    for (let i = 0; i < 81; i++) if (work[i] === 0) empties.push(i);
    let found = 0;

    function dfs() {
      if (found >= limit) return;
      let bestIdx = -1;
      let bestMask = 0;
      let bestCount = 10;
      for (const idx of empties) {
        if (work[idx] !== 0) continue;
        const [r, c] = cellRC(idx);
        const b = cellBox(idx);
        const avail = allMask & ~(rowUsed[r] | colUsed[c] | boxUsed[b]);
        let cnt = 0;
        for (let t = avail; t; t &= t - 1) cnt++;
        if (cnt === 0) return;
        if (cnt < bestCount) {
          bestCount = cnt;
          bestIdx = idx;
          bestMask = avail;
          if (cnt === 1) break;
        }
      }
      if (bestIdx === -1) {
        found++;
        return;
      }

      const [r, c] = cellRC(bestIdx);
      const b = cellBox(bestIdx);
      for (let d = 1; d <= 9; d++) {
        const bit = 1 << (d - 1);
        if (!(bestMask & bit)) continue;
        work[bestIdx] = d;
        rowUsed[r] |= bit;
        colUsed[c] |= bit;
        boxUsed[b] |= bit;
        dfs();
        work[bestIdx] = 0;
        rowUsed[r] &= ~bit;
        colUsed[c] &= ~bit;
        boxUsed[b] &= ~bit;
        if (found >= limit) return;
      }
    }

    dfs();
    return found;
  }

  function validateExercise(lesson, exerciseIndex, placements = [], eliminations = []) {
    const ex = (lesson.exercises || [])[exerciseIndex - 1];
    if (!ex) return { correct: false, message: "Unknown exercise." };

    const board = Board.fromState(ex.state);
    const validSteps = detectTechnique(board, lesson.id);

    if (ex.action_type === "place") {
      const userSig = placements
        .map((p) => `${Number(p.cell)}:${Number(p.digit)}`)
        .sort()
        .join(",");
      if (!userSig) {
        return { correct: false, message: "Select a cell and enter the forced digit first." };
      }
      for (const step of validSteps) {
        const stepSig = step.placements
          .map((p) => `${p.cell}:${p.digit}`)
          .sort()
          .join(",");
        if (userSig === stepSig) {
          return { correct: true, message: "Spot on! " + step.explanation, step };
        }
      }
      return {
        correct: false,
        message: `Not quite — look closely for ${lesson.name} and try again.`,
      };
    }

    const userMap = new Map();
    for (const e of eliminations) {
      const c = Number(e.cell);
      if (!userMap.has(c)) userMap.set(c, new Set());
      for (const d of e.digits || []) userMap.get(c).add(Number(d));
    }
    const userSig = Array.from(userMap.entries())
      .filter(([, s]) => s.size > 0)
      .map(([c, s]) => `${c}:${sortedArr(s).join("+")}`)
      .sort()
      .join(",");

    if (!userSig) {
      return { correct: false, message: "Click at least one candidate to mark for elimination." };
    }

    for (const step of validSteps) {
      const stepSig = step.eliminations
        .filter((e) => e.digits && e.digits.length)
        .map((e) => `${e.cell}:${sortedArr(e.digits).join("+")}`)
        .sort()
        .join(",");
      if (userSig === stepSig) {
        return { correct: true, message: "Exact match! " + step.explanation, step };
      }
    }

    const userFlat = new Set();
    for (const [c, s] of userMap.entries()) {
      for (const d of s) userFlat.add(`${c}:${d}`);
    }
    for (const step of validSteps) {
      const stepFlat = new Set();
      for (const e of step.eliminations) {
        for (const d of e.digits) stepFlat.add(`${e.cell}:${d}`);
      }
      const isSubset =
        userFlat.size < stepFlat.size &&
        Array.from(userFlat).every((k) => stepFlat.has(k));
      if (isSubset) {
        return {
          correct: false,
          message: `You found ${userFlat.size} of ${stepFlat.size} eliminations for this ${lesson.name} — keep going!`,
        };
      }
    }

    return {
      correct: false,
      message: `Those eliminations don't match a valid ${lesson.name} here. Check the pattern cells carefully.`,
    };
  }

  const api = {
    TIER_LABELS,
    PEERS,
    Board,
    sees,
    cellName,
    detectTechnique,
    findAllHints,
    solveBacktrack,
    countSolutions,
    validateExercise,
  };

  if (typeof module !== "undefined" && module.exports) {
    module.exports = api;
  } else {
    root.SudokuEngine = api;
  }
})(typeof window !== "undefined" ? window : globalThis);
