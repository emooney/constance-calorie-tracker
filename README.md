# Constance Calorie Tracker

Telegram-first calorie and activity tracker that logs to Google Sheets and answers "am I on track?" in plain English.

## Features

- **Telegram bot** for natural text, slash commands, and meal photos
- **OpenAI-powered calorie estimation** for both text descriptions and images
- **Exercise parser** that estimates calories burned using MET values + your weight
- **Google Sheets backend** with tabs for food, exercise, weights, settings, and now weight goals!
- **Set weight goals directly from Telegram** (e.g. "Set my weight goal to 180 lbs")
- **Weekly progress reports** comparing actual vs. target calorie deficit, and now including your progress toward your goal weight

## Project Structure

```
constance-calorie-tracker/
├── app/
│   ├── bot.py                 # Telegram handlers & routing
│   ├── clients/sheets_client.py
│   ├── config.py
│   ├── main.py
│   └── services/
│       ├── calorie_estimator.py
│       ├── exercise_calculator.py
│       ├── intent_router.py
│       └── progress_analyzer.py
├── requirements.txt
└── README.md
```

## Environment Variables

Create a `.env` in the project root (or export vars) with:

```
TELEGRAM_BOT_TOKEN=<provided>
OPENAI_API_KEY=<your_openai_key>
GOOGLE_SERVICE_ACCOUNT_JSON_PATH=<absolute/path/to/service-account.json>
SHEETS_SPREADSHEET_ID=<google_sheet_id>
WEEKLY_WEIGHT_LOSS_GOAL_LBS=1.0
DEFAULT_WEIGHT_LBS=200
MAX_DAILY_CALORIES=2200
```

Notes:
- Generate a Google service account, share the Google Sheet with its email, and store the JSON locally (paths volume-mounted in prod).
- The Sheet should contain (or the bot will create) tabs: `FoodLog`, `ExerciseLog`, `Weights`, `Settings`.

## Google Sheets Schema

| Tab | Columns |
| --- | ------- |
| `FoodLog` | Timestamp, EntryType, Description, Calories, Confidence, Notes, ImageFileId |
| `ExerciseLog` | Timestamp, Description, CaloriesBurned, DistanceMiles, DurationMinutes, SourceText |
| `Weights` | Timestamp, WeightLbs, HeightInches, Birthdate |
| `Settings` | Key, Value |

The bot auto-creates headers if they’re missing. **Your weight goal is set from Telegram and stored as `weight_goal_lbs` in the Settings tab.**

## Running Locally

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python -m app.main
```

That starts long-polling. Deployments can run the same entrypoint via systemd, Docker, or services like Fly/Railway.

## Deploying

1. **Create a private GitHub repo** and push this project.
2. Provision a host (Fly, Railway, Render, etc.) with Python 3.11.
3. Store env vars (including secrets) in the platform’s secret manager.
4. Make sure the Google credential JSON is available (upload as secret and write to disk at runtime or mount from storage bucket).
5. Run `python -m app.main` as the start command.

## Next Steps

- Add voice input pathway (Telegram voice → Whisper → text).
- Persist images to cloud storage for later re-analysis.
- Integrate Nutritionix/USDA API for more deterministic calorie lookups.
- Smart weight goal coaching and time-to-goal in `/status`.

Contributions welcome once the GitHub repo is live!
