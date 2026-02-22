from __future__ import annotations

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

import gspread
from gspread import Worksheet

from app.config import get_settings


class GoogleSheetsClient:
    """Light wrapper for Google Sheets access via gspread."""

    FOOD_TAB = "FoodLog"
    EXERCISE_TAB = "ExerciseLog"
    WEIGHT_TAB = "Weights"
    SETTINGS_TAB = "Settings"

    def __init__(self) -> None:
        settings = get_settings()
        credentials_path = Path(settings.google_service_account_json)
        if not credentials_path.exists():
            raise FileNotFoundError(
                f"Google service account file not found at {credentials_path}."
            )
        self.client = gspread.service_account(filename=str(credentials_path))
        self.sheet = self.client.open_by_key(settings.spreadsheet_id)

    def _worksheet(self, tab_name: str) -> Worksheet:
        try:
            worksheet = self.sheet.worksheet(tab_name)
        except gspread.WorksheetNotFound:
            worksheet = self.sheet.add_worksheet(title=tab_name, rows=2000, cols=10)
        self._ensure_headers(worksheet)
        return worksheet

    def _ensure_headers(self, worksheet: Worksheet) -> None:
        headers_map = {
            self.FOOD_TAB: [
                "Timestamp",
                "EntryType",
                "Description",
                "Calories",
                "Confidence",
                "Notes",
                "ImageFileId",
            ],
            self.EXERCISE_TAB: [
                "Timestamp",
                "Description",
                "CaloriesBurned",
                "DistanceMiles",
                "DurationMinutes",
                "SourceText",
            ],
            self.WEIGHT_TAB: ["Timestamp", "WeightLbs"],
            self.SETTINGS_TAB: ["Key", "Value"],
        }
        desired_headers = headers_map.get(worksheet.title)
        if not desired_headers:
            return
        current = worksheet.row_values(1)
        if current == desired_headers:
            return
        if not current:
            worksheet.append_row(desired_headers, value_input_option="USER_ENTERED")
        else:
            worksheet.delete_row(1)
            worksheet.insert_row(desired_headers, index=1)

    def append_food_log(self, payload: Dict[str, Any]) -> None:
        worksheet = self._worksheet(self.FOOD_TAB)
        worksheet.append_row(
            [
                payload.get("timestamp", datetime.utcnow().isoformat()),
                payload.get("entry_type", "text"),
                payload.get("description", ""),
                payload.get("calories", 0),
                payload.get("confidence", 0.0),
                payload.get("notes", ""),
                payload.get("image_file_id", ""),
            ],
            value_input_option="USER_ENTERED",
        )

    def append_exercise_log(self, payload: Dict[str, Any]) -> None:
        worksheet = self._worksheet(self.EXERCISE_TAB)
        worksheet.append_row(
            [
                payload.get("timestamp", datetime.utcnow().isoformat()),
                payload.get("description", ""),
                payload.get("calories_burned", 0),
                payload.get("distance_miles"),
                payload.get("duration_minutes"),
                payload.get("source_text", ""),
            ],
            value_input_option="USER_ENTERED",
        )

    def append_weight(self, weight_lbs: float, timestamp: Optional[str] = None) -> None:
        worksheet = self._worksheet(self.WEIGHT_TAB)
        worksheet.append_row(
            [timestamp or datetime.utcnow().isoformat(), weight_lbs],
            value_input_option="USER_ENTERED",
        )

    def get_latest_weight(self) -> Optional[float]:
        worksheet = self._worksheet(self.WEIGHT_TAB)
        records = worksheet.get_all_records()
        if not records:
            return None
        return float(records[-1]["WeightLbs"]) if records[-1].get("WeightLbs") else None

    def get_food_entries_since(self, iso_timestamp: str) -> List[Dict[str, Any]]:
        cutoff = datetime.fromisoformat(iso_timestamp)
        worksheet = self._worksheet(self.FOOD_TAB)
        rows = worksheet.get_all_records()
        results: List[Dict[str, Any]] = []
        for row in rows:
            ts = row.get("Timestamp")
            if not ts:
                continue
            try:
                row_time = datetime.fromisoformat(ts)
            except ValueError:
                continue
            if row_time >= cutoff:
                results.append(row)
        return results

    def get_exercise_entries_since(self, iso_timestamp: str) -> List[Dict[str, Any]]:
        cutoff = datetime.fromisoformat(iso_timestamp)
        worksheet = self._worksheet(self.EXERCISE_TAB)
        rows = worksheet.get_all_records()
        results: List[Dict[str, Any]] = []
        for row in rows:
            ts = row.get("Timestamp")
            if not ts:
                continue
            try:
                row_time = datetime.fromisoformat(ts)
            except ValueError:
                continue
            if row_time >= cutoff:
                results.append(row)
        return results

    def get_setting(self, key: str) -> Optional[str]:
        worksheet = self._worksheet(self.SETTINGS_TAB)
        rows = worksheet.get_all_records()
        for row in rows:
            if row.get("Key") == key:
                return row.get("Value")
        return None

    def upsert_setting(self, key: str, value: str) -> None:
        worksheet = self._worksheet(self.SETTINGS_TAB)
        rows = worksheet.get_all_records()
        for idx, row in enumerate(rows, start=2):
            if row.get("Key") == key:
                worksheet.update_cell(idx, 2, value)
                return
        worksheet.append_row([key, value], value_input_option="USER_ENTERED")
