"""Core data structures for Sudoku solver hints, steps, and curriculum."""

from dataclasses import dataclass, field
from typing import Dict, List, Literal, Optional


TIER_LABELS: Dict[int, str] = {
    1: "Fundamentals",
    2: "Intersections & Subsets",
    3: "Fish & Single-Digit Patterns",
    4: "Wings & Uniqueness",
    5: "Chains & Coloring",
}


@dataclass
class HintStep:
    """Represents one logical deduction discovered by a human-style technique."""

    technique_id: str
    name: str
    tier: int
    action_type: Literal["place", "eliminate"]
    placements: List[Dict[str, int]] = field(default_factory=list)
    eliminations: List[Dict[str, object]] = field(default_factory=list)
    focus_cells: List[int] = field(default_factory=list)
    highlight_candidates: List[Dict[str, object]] = field(default_factory=list)
    explanation: str = ""

    @property
    def tier_label(self) -> str:
        return TIER_LABELS.get(self.tier, "Unknown")

    def signature(self) -> tuple:
        """Canonical outcome signature used to deduplicate identical deductions."""
        places = tuple(sorted((p["cell"], p["digit"]) for p in self.placements))
        elims = tuple(
            sorted(
                (e["cell"], tuple(sorted(e["digits"])))
                for e in self.eliminations
                if e.get("digits")
            )
        )
        return (self.technique_id, self.action_type, places, elims)

    def outcome_signature(self) -> tuple:
        """Pure effect signature (ignoring technique_id) for grouping."""
        places = tuple(sorted((p["cell"], p["digit"]) for p in self.placements))
        elims = tuple(
            sorted(
                (e["cell"], tuple(sorted(e["digits"])))
                for e in self.eliminations
                if e.get("digits")
            )
        )
        return (self.action_type, places, elims)

    def to_dict(self) -> Dict[str, object]:
        return {
            "technique_id": self.technique_id,
            "name": self.name,
            "tier": self.tier,
            "tier_label": self.tier_label,
            "action_type": self.action_type,
            "placements": self.placements,
            "eliminations": self.eliminations,
            "focus_cells": self.focus_cells,
            "highlight_candidates": self.highlight_candidates,
            "explanation": self.explanation,
        }
