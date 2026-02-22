from __future__ import annotations

import base64
import json
from dataclasses import dataclass
from typing import Any, List, Optional

import requests
from openai import OpenAI

from app.config import get_settings


@dataclass
class FoodEstimate:
    item: str
    calories: float
    confidence: float


class CalorieEstimator:
    """Estimates calories from text descriptions or images using OpenAI."""

    def __init__(self) -> None:
        settings = get_settings()
        self.client = OpenAI(api_key=settings.openai_api_key)

    def estimate_from_text(self, description: str) -> List[FoodEstimate]:
        prompt = (
            "You are a nutrition expert. Given the user's meal description, "
            "estimate calories for each distinct item. Respond as JSON list of"
            " objects with keys item, calories, confidence (0-1)."
        )
        response = self.client.responses.create(
            model="gpt-4.1-mini",
            input=[
                {"role": "system", "content": prompt},
                {"role": "user", "content": description},
            ],
            response_format=self._schema_format(),
        )
        items = self._extract_items(response)
        if not items:
            return [FoodEstimate(item=description, calories=0, confidence=0.0)]
        return [FoodEstimate(**item) for item in items]

    def estimate_from_image(self, file_url: str, description: Optional[str] = None) -> List[FoodEstimate]:
        image_b64 = self._download_to_base64(file_url)
        instructions = (
            "You are a nutrition expert analyzing a meal photo. Identify up to 4 foods, "
            "estimate portion sizes, and provide calorie estimates with confidence." \
            "Respond as JSON list similar to estimate_from_text."
        )
        user_content = [
            {"type": "input_text", "text": description or ""},
            {"type": "input_image", "image_base64": image_b64},
        ]
        response = self.client.responses.create(
            model="gpt-4.1-mini",
            input=[
                {"role": "system", "content": instructions},
                {"role": "user", "content": user_content},
            ],
            response_format=self._schema_format(),
        )
        items = self._extract_items(response)
        if not items:
            return [FoodEstimate(item="meal", calories=0, confidence=0.0)]
        return [FoodEstimate(**item) for item in items]

    def _schema_format(self) -> dict:
        return {
            "type": "json_schema",
            "json_schema": {
                "name": "food_estimate",
                "schema": {
                    "type": "object",
                    "properties": {
                        "items": {
                            "type": "array",
                            "items": {
                                "type": "object",
                                "properties": {
                                    "item": {"type": "string"},
                                    "calories": {"type": "number"},
                                    "confidence": {"type": "number"},
                                },
                                "required": ["item", "calories", "confidence"],
                            },
                        }
                    },
                    "required": ["items"],
                },
            },
        }

    def _extract_items(self, response: Any) -> List[dict]:  # type: ignore[name-defined]
        try:
            content = response.output[0].content[0].text
        except (AttributeError, IndexError, KeyError):
            content = response.output_text if hasattr(response, "output_text") else "{}"
        data = json.loads(content)
        return data.get("items", [])

    def _download_to_base64(self, url: str) -> str:
        resp = requests.get(url, timeout=30)
        resp.raise_for_status()
        return base64.b64encode(resp.content).decode("utf-8")
