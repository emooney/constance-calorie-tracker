from __future__ import annotations

import enum
import re
from dataclasses import dataclass
from typing import Optional


class Intent(enum.Enum):
    LOG_MEAL = "log_meal"
    LOG_EXERCISE = "log_exercise"
    LOG_WEIGHT = "log_weight"
    STATUS = "status"
    HELP = "help"
    UNKNOWN = "unknown"


@dataclass
class ParsedIntent:
    intent: Intent
    payload: Optional[str] = None
    numeric_value: Optional[float] = None


class IntentRouter:
    def parse(self, text: str) -> ParsedIntent:
        lowered = text.lower().strip()
        if lowered.startswith("/logmeal"):
            return ParsedIntent(Intent.LOG_MEAL, payload=text.split(" ", 1)[1] if " " in text else "")
        if lowered.startswith("/logexercise"):
            return ParsedIntent(Intent.LOG_EXERCISE, payload=text.split(" ", 1)[1] if " " in text else "")
        if lowered.startswith("/logweight"):
            value = self._extract_number(text)
            return ParsedIntent(Intent.LOG_WEIGHT, numeric_value=value)
        if lowered.startswith("/status") or "on track" in lowered:
            return ParsedIntent(Intent.STATUS)
        if lowered.startswith("/help"):
            return ParsedIntent(Intent.HELP)
        # heuristics
        if any(word in lowered for word in ["ate", "breakfast", "lunch", "dinner", "snack"]):
            return ParsedIntent(Intent.LOG_MEAL, payload=text)
        if any(word in lowered for word in ["walk", "run", "bike", "swim", "lift", "yoga"]):
            return ParsedIntent(Intent.LOG_EXERCISE, payload=text)
        if "weigh" in lowered or re.search(r"\b(\d{2,3}(?:\.\d+)?)\s*(?:lbs|pounds|lb)\b", lowered):
            return ParsedIntent(Intent.LOG_WEIGHT, numeric_value=self._extract_number(text))
        return ParsedIntent(Intent.UNKNOWN)

    def _extract_number(self, text: str) -> Optional[float]:
        match = re.search(r"(\d+(?:\.\d+)?)", text)
        if match:
            return float(match.group(1))
        return None
