from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path

from pydantic import BaseModel, Field
from dotenv import load_dotenv


ENV_PATH = Path(__file__).resolve().parent.parent / ".env"
if ENV_PATH.exists():
    load_dotenv(ENV_PATH)


class Settings(BaseModel):
    telegram_bot_token: str = Field(alias="TELEGRAM_BOT_TOKEN")
    openai_api_key: str = Field(alias="OPENAI_API_KEY")
    google_service_account_json: str = Field(
        alias="GOOGLE_SERVICE_ACCOUNT_JSON_PATH",
        description="Path to the Google service account JSON file."
    )
    spreadsheet_id: str = Field(alias="SHEETS_SPREADSHEET_ID")
    weekly_weight_loss_goal_lbs: float = Field(default=1.0)
    default_weight_lbs: float = Field(default=200.0)
    max_daily_calories: int = Field(default=2200)

    class Config:
        populate_by_name = True


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
