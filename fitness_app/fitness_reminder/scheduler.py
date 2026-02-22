"""Scheduled reminder engine using APScheduler."""

from datetime import datetime
from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger

from .config import Config
from .storage import Storage
from .assistant import FitnessAssistant
from .notifications import send_notification


def _parse_time(time_str: str) -> tuple[int, int]:
    """Parse 'HH:MM' into (hour, minute)."""
    h, m = time_str.split(":")
    return int(h), int(m)


class ReminderScheduler:
    def __init__(self, storage: Storage, assistant: FitnessAssistant):
        self.storage = storage
        self.assistant = assistant
        self.scheduler = BackgroundScheduler(timezone="local")
        self._register_jobs()

    def _register_jobs(self):
        morning_h, morning_m = _parse_time(Config.REMINDER_MORNING_TIME)
        midday_h, midday_m = _parse_time(Config.REMINDER_MIDDAY_TIME)
        afternoon_h, afternoon_m = _parse_time(Config.REMINDER_AFTERNOON_TIME)

        # Morning greeting
        self.scheduler.add_job(
            self._morning_job,
            CronTrigger(hour=morning_h, minute=morning_m),
            id="morning_greeting",
            replace_existing=True,
        )

        # Midday check-in (reminder #1)
        self.scheduler.add_job(
            self._midday_reminder_job,
            CronTrigger(hour=midday_h, minute=midday_m),
            id="midday_reminder",
            replace_existing=True,
        )

        # Afternoon nudge (reminder #2)
        self.scheduler.add_job(
            self._afternoon_reminder_job,
            CronTrigger(hour=afternoon_h, minute=afternoon_m),
            id="afternoon_reminder",
            replace_existing=True,
        )

        # Fasting check-in at midday and afternoon
        self.scheduler.add_job(
            self._fasting_checkin_job,
            CronTrigger(hour=midday_h, minute=midday_m + 5),
            id="fasting_checkin",
            replace_existing=True,
        )

    def _morning_job(self):
        message = self.assistant.morning_greeting()
        send_notification("Good Morning! 💪", message[:200])
        self.storage.log_reminder("morning_greeting")
        print(f"\n[{datetime.now().strftime('%H:%M')}] MORNING GREETING:\n{message}\n")

    def _midday_reminder_job(self):
        if self.storage.worked_out_today():
            return
        count = self.storage.count_reminders_today("workout_reminder")
        message = self.assistant.workout_reminder(reminder_number=count + 1)
        send_notification("Workout Reminder 🏃", message[:200])
        self.storage.log_reminder("workout_reminder")
        print(f"\n[{datetime.now().strftime('%H:%M')}] REMINDER #{count + 1}:\n{message}\n")

    def _afternoon_reminder_job(self):
        if self.storage.worked_out_today():
            return
        cutoff_h, cutoff_m = _parse_time(Config.REMINDER_CUTOFF_TIME)
        now = datetime.now()
        if now.hour > cutoff_h or (now.hour == cutoff_h and now.minute >= cutoff_m):
            return
        count = self.storage.count_reminders_today("workout_reminder")
        message = self.assistant.workout_reminder(reminder_number=count + 1)
        send_notification("Last Chance! ⏰", message[:200])
        self.storage.log_reminder("workout_reminder")
        print(f"\n[{datetime.now().strftime('%H:%M')}] REMINDER #{count + 1}:\n{message}\n")

    def _fasting_checkin_job(self):
        active = self.storage.get_active_fast()
        if not active:
            return
        message = self.assistant.fasting_checkin()
        send_notification("Fasting Check-in 🕐", message[:200])
        print(f"\n[{datetime.now().strftime('%H:%M')}] FASTING CHECK-IN:\n{message}\n")

    def start(self):
        self.scheduler.start()

    def stop(self):
        self.scheduler.shutdown(wait=False)

    def trigger_now(self, job_id: str):
        """Manually trigger a job by ID (for testing)."""
        job = self.scheduler.get_job(job_id)
        if job:
            job.func()
        else:
            raise ValueError(f"No job with id '{job_id}'")

    def list_jobs(self) -> list[dict]:
        return [
            {
                "id": job.id,
                "next_run": job.next_run_time.strftime("%H:%M") if job.next_run_time else "N/A",
            }
            for job in self.scheduler.get_jobs()
        ]
