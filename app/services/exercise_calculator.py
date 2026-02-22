from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Optional

from app.clients.sheets_client import GoogleSheetsClient
from app.config import get_settings


@dataclass
class ExerciseEntry:
    description: str
    calories_burned: float
    distance_miles: Optional[float] = None
    duration_minutes: Optional[float] = None


class ExerciseCalculator:
    """Estimate calories burned from natural language descriptions."""

    # Basic MET values for common activities (kcal/kg/hour)
    MET_LOOKUP = {
        "walk": 3.5,
        "run": 9.8,
        "bike": 7.5,
        "cycle": 7.5,
        "swim": 6.0,
        "yoga": 2.5,
        "lift": 6.0,
        "strength": 6.0,
    }

    def __init__(self, sheets: GoogleSheetsClient | None = None) -> None:
        self.sheets = sheets or GoogleSheetsClient()
        self.settings = get_settings()

    def estimate(self, text: str, weight_lbs: Optional[float] = None) -> ExerciseEntry:
        weight = weight_lbs or self.sheets.get_latest_weight() or self.settings.default_weight_lbs
        miles = self._extract_distance(text)
        duration = self._extract_duration(text)
        met = self._infer_met(text)
        calories = self._calc_calories(weight, met, duration)
        if not calories and miles and "walk" in text.lower():
            calories = 0.57 * weight * miles  # fallback approx 0.57 kcal per lb-mile
        return ExerciseEntry(
            description=text,
            calories_burned=round(calories, 1),
            distance_miles=miles,
            duration_minutes=duration,
        )

    def _calc_calories(self, weight_lbs: float, met: float, duration_minutes: Optional[float]) -> float:
        if not duration_minutes:
            duration_minutes = 60
        weight_kg = weight_lbs * 0.453592
        hours = duration_minutes / 60
        return met * weight_kg * hours

    def _extract_distance(self, text: str) -> Optional[float]:
        match = re.search(r"(\d+(?:\.\d+)?)\s*(?:mi|mile|miles)", text, re.IGNORECASE)
        if match:
            return float(match.group(1))
        return None

    def _extract_duration(self, text: str) -> Optional[float]:
        match = re.search(r"(\d+(?:\.\d+)?)\s*(?:min|minute|minutes)", text, re.IGNORECASE)
        if match:
            return float(match.group(1))
        match = re.search(r"(\d+(?:\.\d+)?)\s*(?:hr|hour|hours)", text, re.IGNORECASE)
        if match:
            return float(match.group(1)) * 60
        return None

    def _infer_met(self, text: str) -> float:
        lowered = text.lower()
        for keyword, met in self.MET_LOOKUP.items():
            if keyword in lowered:
                return met
        # default moderate activity
        return 5.0
