"""Music and media motivation — open workout playlists."""

import webbrowser
import subprocess
import sys
from typing import Optional

from .config import Config


WORKOUT_PLAYLISTS = {
    "beast_mode": "https://open.spotify.com/playlist/37i9dQZF1DX76Wlfdnj7AP",
    "cardio": "https://open.spotify.com/playlist/37i9dQZF1DXdxcBWuJkbcy",
    "power_lifting": "https://open.spotify.com/playlist/37i9dQZF1DX70RN3TfWWJh",
    "yoga_flow": "https://open.spotify.com/playlist/37i9dQZF1DX9uKNf5jGX6m",
    "morning_run": "https://open.spotify.com/playlist/37i9dQZF1DX2Nc3B70tvx0",
    "hiit": "https://open.spotify.com/playlist/37i9dQZF1DXaXB8fQg7xrl",
}

YOUTUBE_WORKOUTS = {
    "quick_hiit_10min": "https://www.youtube.com/watch?v=ml6cT4AZdqI",
    "full_body_20min": "https://www.youtube.com/watch?v=UItWltVZZmE",
    "cardio_15min": "https://www.youtube.com/watch?v=gC_L9qAHVJ8",
    "no_equipment_30min": "https://www.youtube.com/watch?v=oAPCPjnU1wA",
}

WORKOUT_PLAYLIST_LABELS = {
    "beast_mode": "Beast Mode (high intensity)",
    "cardio": "Pure Cardio",
    "power_lifting": "Power Lifting",
    "yoga_flow": "Yoga Flow",
    "morning_run": "Morning Run",
    "hiit": "HIIT Training",
}


class MusicMotivator:
    def open_playlist(self, playlist_key: str = "beast_mode") -> str:
        """Open a Spotify playlist in the browser."""
        url = WORKOUT_PLAYLISTS.get(playlist_key, Config.SPOTIFY_PLAYLIST_URL)
        webbrowser.open(url)
        return url

    def open_custom_playlist(self) -> str:
        """Open the user's configured Spotify playlist."""
        webbrowser.open(Config.SPOTIFY_PLAYLIST_URL)
        return Config.SPOTIFY_PLAYLIST_URL

    def open_youtube_workout(self, workout_key: str = "quick_hiit_10min") -> str:
        """Open a YouTube workout video."""
        url = YOUTUBE_WORKOUTS.get(workout_key, YOUTUBE_WORKOUTS["quick_hiit_10min"])
        webbrowser.open(url)
        return url

    def list_playlists(self) -> dict:
        return WORKOUT_PLAYLIST_LABELS

    def list_youtube_workouts(self) -> dict:
        return {k: v for k, v in YOUTUBE_WORKOUTS.items()}

    def get_playlist_url(self, playlist_key: str) -> Optional[str]:
        return WORKOUT_PLAYLISTS.get(playlist_key)
