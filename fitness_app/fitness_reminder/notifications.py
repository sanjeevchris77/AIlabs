"""Desktop / terminal notifications."""

import subprocess
import sys


def send_notification(title: str, message: str):
    """Send a desktop notification cross-platform (best-effort)."""
    try:
        if sys.platform == "darwin":
            subprocess.run(
                ["osascript", "-e",
                 f'display notification "{message}" with title "{title}"'],
                check=False,
                capture_output=True,
            )
        elif sys.platform.startswith("linux"):
            subprocess.run(
                ["notify-send", title, message],
                check=False,
                capture_output=True,
            )
        elif sys.platform == "win32":
            try:
                from plyer import notification
                notification.notify(title=title, message=message, timeout=8)
            except Exception:
                pass
    except Exception:
        # Notifications are best-effort; never crash the app
        pass
