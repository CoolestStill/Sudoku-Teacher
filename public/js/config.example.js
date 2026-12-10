/**
 * Public Supabase configuration (safe for static frontend when RLS is SELECT-only).
 * Copy this file to config.js and fill in your Supabase project URL & publishable key,
 * or leave empty to use the built-in offline puzzle bank (data/puzzles_fallback.json).
 */
window.SUDOKU_CONFIG = {
  supabaseUrl: "",
  supabasePublishableKey: "",
  puzzlesTable: "sudoku_puzzles",
};
