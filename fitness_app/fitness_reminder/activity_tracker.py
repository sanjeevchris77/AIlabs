"""Activity tracker integration — Fitbit + manual logging."""

import requests
from datetime import date
from typing import Optional

from .config import Config
from .storage import Storage


class ActivityTracker:
    def __init__(self, storage: Storage):
        self.storage = storage
        self._fitbit_available = bool(Config.FITBIT_ACCESS_TOKEN)

    # ── Fitbit ───────────────────────────────────────────────────────────────

    def sync_fitbit(self) -> Optional[dict]:
        """Pull today's activity from Fitbit API."""
        if not self._fitbit_available:
            return None

        today = date.today().isoformat()
        headers = {"Authorization": f"Bearer {Config.FITBIT_ACCESS_TOKEN}"}

        try:
            # Activity summary
            url = f"https://api.fitbit.com/1/user/-/activities/date/{today}.json"
            resp = requests.get(url, headers=headers, timeout=10)
            resp.raise_for_status()
            data = resp.json()

            summary = data.get("summary", {})
            steps = summary.get("steps", 0)
            calories = summary.get("caloriesOut", 0)
            active_minutes = (
                summary.get("fairlyActiveMinutes", 0)
                + summary.get("veryActiveMinutes", 0)
            )

            self.storage.log_activity(
                steps=steps,
                calories=calories,
                active_minutes=active_minutes,
                source="fitbit",
                raw_data=summary,
            )

            # Check for workout activities
            activities = data.get("activities", [])
            for act in activities:
                duration_ms = act.get("duration", 0)
                duration_min = duration_ms // 60000
                if duration_min >= 10:
                    self.storage.log_workout(
                        duration_minutes=duration_min,
                        activity_type=act.get("activityName", "Fitbit Activity"),
                        notes=f"Auto-synced from Fitbit",
                        source="fitbit",
                    )

            return {
                "steps": steps,
                "calories": calories,
                "active_minutes": active_minutes,
                "activities_count": len(activities),
            }

        except requests.RequestException as e:
            return {"error": str(e)}

    # ── Manual logging ───────────────────────────────────────────────────────

    def log_manual_activity(
        self, steps: int = 0, calories: int = 0, active_minutes: int = 0
    ) -> dict:
        self.storage.log_activity(
            steps=steps,
            calories=calories,
            active_minutes=active_minutes,
            source="manual",
        )
        return {
            "steps": steps,
            "calories": calories,
            "active_minutes": active_minutes,
        }

    def get_today_summary(self) -> dict:
        row = self.storage.get_today_activity()
        if row:
            return {
                "steps": row["steps"],
                "calories": row["calories_burned"],
                "active_minutes": row["active_minutes"],
                "source": row["source"],
            }
        return {"steps": 0, "calories": 0, "active_minutes": 0, "source": "none"}

    def is_fitbit_configured(self) -> bool:
        return self._fitbit_available
