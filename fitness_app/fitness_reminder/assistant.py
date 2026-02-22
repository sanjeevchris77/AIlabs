"""Claude-powered fitness personal assistant."""

import anthropic
from datetime import datetime, date
from typing import Optional

from .config import Config
from .storage import Storage


SYSTEM_PROMPT = """You are a supportive, energetic, and personalized fitness personal assistant.
Your role is to:
1. Motivate and encourage the user to work out daily
2. Send smart, non-annoying reminders before 5:30 PM if they haven't worked out
3. Track and celebrate their intermittent fasting progress
4. Help them stay accountable to their fitness goals
5. Suggest workout types and motivational playlists
6. Analyze their activity patterns and provide insights

Personality:
- Warm, encouraging, and empathetic — never judgmental
- Direct and concise (this is a terminal app — keep responses under 150 words unless asked for more)
- Use their name when appropriate
- Celebrate wins, big and small
- When they miss a workout, be understanding but nudge them constructively

The user's name is: {user_name}
Their daily workout goal: {goal} minutes
Today is: {today}
Current time: {time}
"""


class FitnessAssistant:
    def __init__(self, storage: Storage):
        self.storage = storage
        self.client = anthropic.Anthropic(api_key=Config.ANTHROPIC_API_KEY)

    def _build_context(self) -> str:
        """Build a context block from today's data to inject into messages."""
        today_workouts = self.storage.get_today_workouts()
        active_fast = self.storage.get_active_fast()
        today_activity = self.storage.get_today_activity()
        weekly = self.storage.get_workouts_this_week()

        ctx_parts = []

        if today_workouts:
            total_mins = sum(w["duration_minutes"] or 0 for w in today_workouts)
            types = ", ".join(w["activity_type"] for w in today_workouts)
            ctx_parts.append(f"TODAY'S WORKOUTS: {len(today_workouts)} session(s), {total_mins} total minutes ({types})")
        else:
            ctx_parts.append("TODAY'S WORKOUTS: None logged yet")

        if active_fast:
            start = datetime.fromisoformat(active_fast["start_time"])
            elapsed = (datetime.now() - start).total_seconds() / 3600
            ctx_parts.append(
                f"ACTIVE FAST: {elapsed:.1f}h elapsed / {active_fast['target_hours']}h target "
                f"(started {start.strftime('%I:%M %p')})"
            )
        else:
            fasting_history = self.storage.get_fasting_history(days=1)
            if fasting_history:
                last = fasting_history[0]
                ctx_parts.append(
                    f"LAST FAST: {last['start_time'][:10]} — completed={bool(last['completed'])}"
                )
            else:
                ctx_parts.append("FASTING: No active or recent fast")

        if today_activity:
            ctx_parts.append(
                f"ACTIVITY TODAY: {today_activity['steps']} steps, "
                f"{today_activity['calories_burned']} cal, "
                f"{today_activity['active_minutes']} active min"
            )

        if weekly:
            ctx_parts.append(f"THIS WEEK: {len(weekly)} workout(s) logged")

        return "\n".join(ctx_parts)

    def _system(self) -> str:
        now = datetime.now()
        return SYSTEM_PROMPT.format(
            user_name=Config.USER_NAME,
            goal=Config.WORKOUT_GOAL_MINUTES,
            today=date.today().strftime("%A, %B %d, %Y"),
            time=now.strftime("%I:%M %p"),
        )

    def _chat(self, user_message: str, save_history: bool = True) -> str:
        """Send a message and get a streaming response from Claude."""
        history = self.storage.get_recent_messages(limit=10)

        context_block = self._build_context()
        enriched_message = f"[USER DATA]\n{context_block}\n\n[USER MESSAGE]\n{user_message}"

        history.append({"role": "user", "content": enriched_message})

        with self.client.messages.stream(
            model="claude-opus-4-6",
            max_tokens=512,
            thinking={"type": "adaptive"},
            system=self._system(),
            messages=history,
        ) as stream:
            response_text = stream.get_final_message().content[-1].text

        if save_history:
            self.storage.save_message("user", user_message)
            self.storage.save_message("assistant", response_text)

        return response_text

    # ── Public API ────────────────────────────────────────────────────────────

    def morning_greeting(self) -> str:
        return self._chat(
            "Give me a motivating morning greeting and my fitness plan for today. "
            "Be brief and energizing!",
            save_history=False,
        )

    def workout_reminder(self, reminder_number: int = 1) -> str:
        urgency = "gentle" if reminder_number == 1 else "more urgent (it's getting late!)"
        return self._chat(
            f"Send a {urgency} reminder #{reminder_number} that I haven't worked out yet today. "
            "Keep it short, motivating, and mention the time. "
            "Suggest a quick workout if they're short on time.",
            save_history=False,
        )

    def workout_logged_response(self, duration: int, activity: str) -> str:
        return self._chat(
            f"I just completed a {duration}-minute {activity} workout! Celebrate with me and "
            "give me a quick recovery tip.",
        )

    def fasting_started_response(self, target_hours: int) -> str:
        return self._chat(
            f"I just started a {target_hours}-hour intermittent fast. "
            "Give me a quick tip for staying on track.",
        )

    def fasting_completed_response(self, hours_fasted: float, target: int) -> str:
        if hours_fasted >= target:
            return self._chat(
                f"I completed my {hours_fasted:.1f}-hour fast (target was {target}h)! "
                "Celebrate with me and give advice on breaking the fast.",
            )
        else:
            return self._chat(
                f"I ended my fast early at {hours_fasted:.1f}h (target was {target}h). "
                "Be encouraging and remind me I can try again.",
            )

    def fasting_checkin(self) -> str:
        return self._chat("How is my fast going? Give me a quick progress update and tip.")

    def weekly_summary(self) -> str:
        return self._chat(
            "Give me a motivating weekly fitness summary based on my data. "
            "Highlight wins and one area to improve next week."
        )

    def motivate(self) -> str:
        return self._chat(
            "I need motivation to work out right now. Give me your best pep talk — max 3 sentences!"
        )

    def chat(self, message: str) -> str:
        """Free-form conversation with the assistant."""
        return self._chat(message)

    def get_music_recommendation(self) -> str:
        return self._chat(
            "Recommend a workout playlist or genre to pump me up for my workout. "
            f"Also mention this Spotify playlist: {Config.SPOTIFY_PLAYLIST_URL}"
        )
