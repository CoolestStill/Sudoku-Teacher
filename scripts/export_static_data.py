"""Export Python-verified curriculum and fallback puzzle bank into static JSON files under public/data/."""

import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from curriculum.lessons import CURRICULUM
from engine.generator import DIFFICULTIES, load_puzzle_bank


def main() -> None:
    out_dir = os.path.join(ROOT, "public", "data")
    os.makedirs(out_dir, exist_ok=True)

    lessons_path = os.path.join(out_dir, "lessons.json")
    with open(lessons_path, "w", encoding="utf-8") as f:
        json.dump({"lessons": CURRICULUM}, f, separators=(",", ":"))

    bank = load_puzzle_bank(os.path.join(ROOT, "storage", "puzzles.json"))
    compact_bank = {
        d: [
            {
                "puzzle": entry["puzzle"],
                "solution": entry["solution"],
                "difficulty": entry["difficulty"],
                "max_tier": entry["max_tier"],
                "clues": entry["clues"],
            }
            for entry in bank.get(d, [])
        ]
        for d in DIFFICULTIES
    }
    fallback_path = os.path.join(out_dir, "puzzles_fallback.json")
    with open(fallback_path, "w", encoding="utf-8") as f:
        json.dump(compact_bank, f, separators=(",", ":"))

    print(f"Exported {len(CURRICULUM)} lessons -> {lessons_path}")
    print(f"Exported fallback puzzles -> {fallback_path}")


if __name__ == "__main__":
    main()
