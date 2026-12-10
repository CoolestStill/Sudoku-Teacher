"""Generate & logically verify Sudoku puzzles on your PC and upload them to Supabase."""

from __future__ import annotations

import argparse
import json
import os
import sys
import urllib.error
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from engine.generator import DIFFICULTIES, generate_puzzle_for_difficulty, load_puzzle_bank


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


def upload_rows(supabase_url: str, service_key: str, rows: list[dict]) -> None:
    if not rows:
        return
    endpoint = f"{supabase_url.rstrip('/')}/rest/v1/sudoku_puzzles?on_conflict=puzzle"
    payload = json.dumps(rows).encode("utf-8")
    req = urllib.request.Request(
        endpoint,
        data=payload,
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
            print(f"Uploaded {len(rows)} puzzle(s) -> HTTP {resp.status}")
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"Supabase upload failed ({exc.code}): {body}") from exc


def main() -> None:
    parser = argparse.ArgumentParser(description="Upload verified puzzles to Supabase.")
    parser.add_argument(
        "--seed-existing",
        action="store_true",
        help="Upload puzzles from storage/puzzles.json",
    )
    parser.add_argument(
        "--generate",
        type=int,
        default=0,
        help="Number of NEW puzzles to generate per difficulty before uploading",
    )
    parser.add_argument(
        "--difficulty",
        choices=["all", *DIFFICULTIES],
        default="all",
        help="Which difficulty to generate when --generate > 0",
    )
    args = parser.parse_args()

    load_dotenv(os.path.join(ROOT, ".env"))
    url = os.environ.get("SUPABASE_URL", "").strip()
    key = os.environ.get("SUPABASE_SERVICE_ROLE_KEY", "").strip()
    if not url or not key or key.startswith("your_"):
        print("Error: set SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY in .env first.")
        sys.exit(1)

    rows: list[dict] = []
    if args.seed_existing:
        bank = load_puzzle_bank(os.path.join(ROOT, "storage", "puzzles.json"))
        for diff in DIFFICULTIES:
            for e in bank.get(diff, []):
                rows.append(
                    {
                        "puzzle": e["puzzle"],
                        "solution": e["solution"],
                        "difficulty": e["difficulty"],
                        "max_tier": int(e["max_tier"]),
                        "clues": int(e["clues"]),
                        "techniques_used": e.get("techniques_used", {}),
                    }
                )

    if args.generate > 0:
        diffs = list(DIFFICULTIES) if args.difficulty == "all" else [args.difficulty]
        for diff in diffs:
            print(f"Generating {args.generate} verified {diff} puzzle(s)...")
            for _ in range(args.generate):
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

    if not rows:
        print("Nothing to upload. Pass --seed-existing and/or --generate N.")
        return

    upload_rows(url, key, rows)


if __name__ == "__main__":
    main()
