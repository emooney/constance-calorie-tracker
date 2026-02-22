from __future__ import annotations

import logging
from datetime import datetime
from typing import List

from telegram import Update
from telegram.ext import (
    AIORateLimiter,
    Application,
    ApplicationBuilder,
    CallbackContext,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    filters,
)

from app.clients.sheets_client import GoogleSheetsClient
from app.config import get_settings
from app.services.calorie_estimator import CalorieEstimator, FoodEstimate
from app.services.exercise_calculator import ExerciseCalculator
from app.services.intent_router import IntentRouter, Intent
from app.services.progress_analyzer import ProgressAnalyzer

logger = logging.getLogger(__name__)


class ConstanceCalorieBot:
    def __init__(self) -> None:
        settings = get_settings()
        self.application: Application = (
            ApplicationBuilder()
            .token(settings.telegram_bot_token)
            .rate_limiter(AIORateLimiter())
            .build()
        )
        self.sheets = GoogleSheetsClient()
        self.calorie_estimator = CalorieEstimator()
        self.exercise_calc = ExerciseCalculator(self.sheets)
        self.progress = ProgressAnalyzer(self.sheets)
        self.intent_router = IntentRouter()
        self._register_handlers()

    def _register_handlers(self) -> None:
        self.application.add_handler(CommandHandler("start", self.cmd_start))
        self.application.add_handler(CommandHandler("help", self.cmd_help))
        self.application.add_handler(CommandHandler("status", self.cmd_status))
        self.application.add_handler(CommandHandler("logweight", self.cmd_logweight))
        self.application.add_handler(CommandHandler("logmeal", self.cmd_logmeal))
        self.application.add_handler(CommandHandler("logexercise", self.cmd_logexercise))
        self.application.add_handler(MessageHandler(filters.PHOTO, self.handle_photo))
        self.application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, self.handle_text))

    async def cmd_start(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        await update.message.reply_text(
            "Hey! Send me meals, photos, workouts, or weights and I'll keep tabs on your week."
        )

    async def cmd_help(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        await update.message.reply_text(
            "Commands:\n"
            "/logmeal <meal description>\n"
            "/logexercise <activity description>\n"
            "/logweight <weight in lbs>\n"
            "/status — check if you're on track"
        )

    async def cmd_status(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        status = self.progress.weekly_status()
        await update.message.reply_text(
            f"Weekly net: {status.net_calories:.0f} cal\n"
            f"Actual deficit: {status.actual_deficit:.0f} vs target {status.target_deficit:.0f}\n"
            f"Projected change: {status.projected_weight_change_lbs:+.2f} lbs\n"
            f"Verdict: {status.verdict.upper()}"
        )

    async def cmd_logweight(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        value = None
        if context.args:
            try:
                value = float(context.args[0])
            except ValueError:
                pass
        if value is None:
            await update.message.reply_text("Usage: /logweight 185.2")
            return
        self.sheets.append_weight(value)
        await update.message.reply_text(f"Logged weight: {value:.1f} lbs")

    async def cmd_logmeal(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        payload = " ".join(context.args)
        if not payload:
            await update.message.reply_text("Describe what you ate after /logmeal")
            return
        await self._handle_meal_description(update, payload)

    async def cmd_logexercise(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        payload = " ".join(context.args)
        if not payload:
            await update.message.reply_text("Describe your activity after /logexercise")
            return
        await self._handle_exercise_description(update, payload)

    async def handle_text(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        message = update.message.text
        parsed = self.intent_router.parse(message)
        if parsed.intent == Intent.LOG_MEAL and parsed.payload:
            await self._handle_meal_description(update, parsed.payload)
        elif parsed.intent == Intent.LOG_EXERCISE and parsed.payload:
            await self._handle_exercise_description(update, parsed.payload)
        elif parsed.intent == Intent.LOG_WEIGHT and parsed.numeric_value:
            self.sheets.append_weight(parsed.numeric_value)
            await update.message.reply_text(f"Logged {parsed.numeric_value:.1f} lbs")
        elif parsed.intent == Intent.STATUS:
            await self.cmd_status(update, context)
        elif parsed.intent == Intent.HELP:
            await self.cmd_help(update, context)
        else:
            await update.message.reply_text(
                "I wasn't sure what to do. Try /help for examples."
            )

    async def handle_photo(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        message = update.message
        if not message.photo:
            return
        photo = message.photo[-1]
        file = await context.bot.get_file(photo.file_id)
        description = message.caption or ""
        await update.message.reply_text("Analyzing photo...")
        estimates = self.calorie_estimator.estimate_from_image(file.file_path, description)
        await self._finalize_meal_log(update, estimates, source="photo", image_file_id=photo.file_id, notes=description)

    async def _handle_meal_description(self, update: Update, description: str) -> None:
        await update.message.reply_text("Working on it...")
        estimates = self.calorie_estimator.estimate_from_text(description)
        await self._finalize_meal_log(update, estimates, source="text", notes=description)

    async def _finalize_meal_log(
        self,
        update: Update,
        estimates: List[FoodEstimate],
        source: str,
        image_file_id: str | None = None,
        notes: str | None = None,
    ) -> None:
        total = sum(item.calories for item in estimates)
        top_lines = "\n".join(f"• {item.item}: {item.calories:.0f} cal" for item in estimates)
        self.sheets.append_food_log(
            {
                "timestamp": datetime.utcnow().isoformat(),
                "entry_type": source,
                "description": notes or "",
                "calories": total,
                "confidence": sum(item.confidence for item in estimates) / max(len(estimates), 1),
                "notes": notes or "",
                "image_file_id": image_file_id or "",
            }
        )
        await update.message.reply_text(
            f"Logged {total:.0f} cal:{'\n' + top_lines if top_lines else ''}"
        )

    async def _handle_exercise_description(self, update: Update, description: str) -> None:
        entry = self.exercise_calc.estimate(description)
        self.sheets.append_exercise_log(
            {
                "timestamp": datetime.utcnow().isoformat(),
                "description": entry.description,
                "calories_burned": entry.calories_burned,
                "distance_miles": entry.distance_miles,
                "duration_minutes": entry.duration_minutes,
                "source_text": description,
            }
        )
        await update.message.reply_text(
            f"Logged exercise: {entry.calories_burned:.0f} cal burned"
        )

    def run_polling(self) -> None:
        logger.info("Starting Constance Calorie Tracker bot")
        self.application.run_polling(drop_pending_updates=True)
