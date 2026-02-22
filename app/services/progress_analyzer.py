from __future__ import annotations

from datetime import datetime, timedelta
from dataclasses import dataclass

from app.clients.sheets_client import GoogleSheetsClient
from app.config import get_settings


@dataclass
class WeeklyStatus:
    net_calories: float
    actual_deficit: float
    target_deficit: float
    projected_weight_change_lbs: float
    verdict: str


class ProgressAnalyzer:
    def __init__(self, sheets: GoogleSheetsClient | None = None) -> None:
        self.sheets = sheets or GoogleSheetsClient()
        self.settings = get_settings()

    def weekly_status(self) -> WeeklyStatus:
        now = datetime.utcnow()
        week_start = (now - timedelta(days=now.weekday())).replace(hour=0, minute=0, second=0, microsecond=0)
        food_entries = self.sheets.get_food_entries_since(week_start.isoformat())
        exercise_entries = self.sheets.get_exercise_entries_since(week_start.isoformat())
        total_food = sum(float(entry.get("Calories", 0) or 0) for entry in food_entries)
        total_burned = sum(float(entry.get("CaloriesBurned", 0) or 0) for entry in exercise_entries)
        net = total_food - total_burned
        actual_deficit = total_burned - total_food
        target_deficit = self.settings.weekly_weight_loss_goal_lbs * 3500
        projected_delta = actual_deficit / 3500
        verdict = "on track" if actual_deficit >= target_deficit else "behind"
        return WeeklyStatus(
            net_calories=net,
            actual_deficit=actual_deficit,
            target_deficit=target_deficit,
            projected_weight_change_lbs=projected_delta,
            verdict=verdict,
        )
