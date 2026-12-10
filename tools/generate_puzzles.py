"""Generate logically verified Sudoku puzzles on your PC and save to fallback JSON and/or Supabase."""

from __future__ import annotations

import argparse
import json
import os
import sys
import urllib.error
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from engine.generator import DIFFICULTIES, generate_puzzle_for_difficulty

FALLBACK_PATH = os.path.join(ROOT, "public", "data", "puzzles_fallback.json")


def load_dotenv(path: str) -> None:
    if not os.path.exists(path):
        return
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip())


def upload_to_supabase(supabase_url: str, service_key: str, rows: list[dict]) -> None:
    if not rows:
        return
    endpoint = f"{supabase_url.rstrip('/')}/rest/v1/sudoku_puzzles?on_conflict=puzzle"
    req = urllib.request.Request(
        endpoint,
        data=json.dumps(rows).encode("utf-8"),
        method="POST",
        headers={
            "apikey": service_key,
            "Authorization": f"Bearer {service_key}",
            "Content-Type": "application/json",
            "Prefer": "resolution=ignore-duplicates,return=minimal",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            print(f"Uploaded {len(rows)} puzzle(s) to Supabase -> HTTP {resp.status}")
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"Supabase upload failed ({exc.code}): {body}") from exc


def save_to_fallback(rows: list[dict]) -> None:
    if os.path.exists(FALLBACK_PATH):
        with open(FALLBACK_PATH, "r", encoding="utf-8") as f:
            bank = json.load(f)
    else:
        bank = {d: [] for d in DIFFICULTIES}

    existing = {e["puzzle"] for arr in bank.values() for e in arr}
    added = 0
    for r in rows:
        if r["puzzle"] in existing:
            continue
        existing.add(r["puzzle"])
        bank.setdefault(r["difficulty"], []).append(
            {
                "puzzle": r["puzzle"],
                "solution": r["solution"],
                "difficulty": r["difficulty"],
                "max_tier": r["max_tier"],
                "clues": r["clues"],
            }
        )
        added += 1

    with open(FALLBACK_PATH, "w", encoding="utf-8") as f:
        json.dump(bank, f, separators=(",", ":"))
    print(f"Added {added} puzzle(s) to {FALLBACK_PATH}")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Generate logically verified Sudoku puzzles."
    )
    parser.add_argument("--count", type=int, default=3, help="Puzzles per difficulty")
    parser.add_argument(
        "--difficulty",
        choices=["all", *DIFFICULTIES],
        default="medium",
        help="Target difficulty",
    )
    parser.add_argument(
        "--upload",
        action="store_true",
        help="Upload generated puzzles to Supabase (requires .env)",
    )
    parser.add_argument(
        "--save-local",
        action="store_true",
        help="Append generated puzzles to public/data/puzzles_fallback.json",
    )
    args = parser.parse_args()

    diffs = list(DIFFICULTIES) if args.difficulty == "all" else [args.difficulty]
    rows: list[dict] = []
    for diff in diffs:
        print(f"Generating {args.count} {diff} puzzle(s)...")
        for _ in range(args.count):
            entry = generate_puzzle_for_difficulty(diff, max_attempts=80)
            if entry:
                rows.append(
                    {
                        "puzzle": entry["puzzle"],
                        "solution": entry["solution"],
                        "difficulty": entry["difficulty"],
                        "max_tier": int(entry["max_tier"]),
                        "clues": int(entry["clues"]),
                        "techniques_used": entry.get("techniques_used", {}),
                    }
                )

    print(f"Generated {len(rows)} verified puzzle(s).")
    if args.save_local:
        save_to_fallback(rows)

    if args.upload:
        load_dotenv(os.path.join(ROOT, ".env"))
        url = os.environ.get("SUPABASE_URL", "").strip()
        key = os.environ.get("SUPABASE_SERVICE_ROLE_KEY", "").strip()
        if not url or not key or key.startswith("your_"):
            print("Set SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY in .env to upload.")
            sys.exit(1)
        upload_to_supabase(url, key, rows)


if __name__ == "__main__":
    main()
