"""Configuration management using environment variables."""

import os
from dotenv import load_dotenv

load_dotenv()


class Config:
    # Claude API
    ANTHROPIC_API_KEY: str = os.getenv("ANTHROPIC_API_KEY", "")

    # Fitbit
    FITBIT_CLIENT_ID: str = os.getenv("FITBIT_CLIENT_ID", "")
    FITBIT_CLIENT_SECRET: str = os.getenv("FITBIT_CLIENT_SECRET", "")
    FITBIT_ACCESS_TOKEN: str = os.getenv("FITBIT_ACCESS_TOKEN", "")

    # Spotify
    SPOTIFY_CLIENT_ID: str = os.getenv("SPOTIFY_CLIENT_ID", "")
    SPOTIFY_CLIENT_SECRET: str = os.getenv("SPOTIFY_CLIENT_SECRET", "")
    SPOTIFY_PLAYLIST_URL: str = os.getenv(
        "SPOTIFY_PLAYLIST_URL",
        "https://open.spotify.com/playlist/37i9dQZF1DX76Wlfdnj7AP",
    )

    # Reminder times
    REMINDER_MORNING_TIME: str = os.getenv("REMINDER_MORNING_TIME", "07:00")
    REMINDER_MIDDAY_TIME: str = os.getenv("REMINDER_MIDDAY_TIME", "12:00")
    REMINDER_AFTERNOON_TIME: str = os.getenv("REMINDER_AFTERNOON_TIME", "16:30")
    REMINDER_CUTOFF_TIME: str = os.getenv("REMINDER_CUTOFF_TIME", "17:30")

    # Fasting
    DEFAULT_FASTING_HOURS: int = int(os.getenv("DEFAULT_FASTING_HOURS", "16"))
    DEFAULT_EATING_WINDOW: int = int(os.getenv("DEFAULT_EATING_WINDOW", "8"))

    # User
    USER_NAME: str = os.getenv("USER_NAME", "Friend")
    WORKOUT_GOAL_MINUTES: int = int(os.getenv("WORKOUT_GOAL_MINUTES", "45"))

    # DB path
    DB_PATH: str = os.getenv("DB_PATH", "fitness_data.db")

    @classmethod
    def validate(cls) -> list[str]:
        """Return list of missing required config keys."""
        missing = []
        if not cls.ANTHROPIC_API_KEY:
            missing.append("ANTHROPIC_API_KEY")
        return missing
