"""SQLite storage for all fitness data."""

import sqlite3
import json
from datetime import datetime, date
from pathlib import Path
from typing import Optional


class Storage:
    def __init__(self, db_path: str = "fitness_data.db"):
        self.db_path = db_path
        self._init_db()

    def _conn(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self):
        with self._conn() as conn:
            conn.executescript("""
                CREATE TABLE IF NOT EXISTS workouts (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    date TEXT NOT NULL,
                    logged_at TEXT NOT NULL,
                    duration_minutes INTEGER,
                    activity_type TEXT,
                    notes TEXT,
                    source TEXT DEFAULT 'manual'
                );

                CREATE TABLE IF NOT EXISTS fasting_sessions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    start_time TEXT NOT NULL,
                    end_time TEXT,
                    target_hours INTEGER,
                    completed INTEGER DEFAULT 0,
                    notes TEXT
                );

                CREATE TABLE IF NOT EXISTS reminders (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    sent_at TEXT NOT NULL,
                    type TEXT NOT NULL,
                    acknowledged INTEGER DEFAULT 0
                );

                CREATE TABLE IF NOT EXISTS activity_log (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    date TEXT NOT NULL,
                    steps INTEGER DEFAULT 0,
                    calories_burned INTEGER DEFAULT 0,
                    active_minutes INTEGER DEFAULT 0,
                    source TEXT DEFAULT 'manual',
                    raw_data TEXT
                );

                CREATE TABLE IF NOT EXISTS conversation_history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp TEXT NOT NULL,
                    role TEXT NOT NULL,
                    content TEXT NOT NULL
                );
            """)

    # ── Workouts ─────────────────────────────────────────────────────────────

    def log_workout(
        self,
        duration_minutes: int,
        activity_type: str = "general",
        notes: str = "",
        source: str = "manual",
        workout_date: Optional[date] = None,
    ) -> int:
        today = (workout_date or date.today()).isoformat()
        now = datetime.now().isoformat()
        with self._conn() as conn:
            cursor = conn.execute(
                "INSERT INTO workouts (date, logged_at, duration_minutes, activity_type, notes, source) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (today, now, duration_minutes, activity_type, notes, source),
            )
            return cursor.lastrowid

    def get_today_workouts(self) -> list[sqlite3.Row]:
        today = date.today().isoformat()
        with self._conn() as conn:
            return conn.execute(
                "SELECT * FROM workouts WHERE date = ? ORDER BY logged_at DESC", (today,)
            ).fetchall()

    def get_workouts_this_week(self) -> list[sqlite3.Row]:
        from datetime import timedelta
        week_start = (date.today() - timedelta(days=date.today().weekday())).isoformat()
        with self._conn() as conn:
            return conn.execute(
                "SELECT * FROM workouts WHERE date >= ? ORDER BY date DESC", (week_start,)
            ).fetchall()

    def worked_out_today(self) -> bool:
        return len(self.get_today_workouts()) > 0

    # ── Fasting ──────────────────────────────────────────────────────────────

    def start_fast(self, target_hours: int = 16, notes: str = "") -> int:
        now = datetime.now().isoformat()
        with self._conn() as conn:
            # End any open fasting sessions first
            conn.execute(
                "UPDATE fasting_sessions SET end_time = ?, completed = 0 "
                "WHERE end_time IS NULL",
                (now,),
            )
            cursor = conn.execute(
                "INSERT INTO fasting_sessions (start_time, target_hours, notes) VALUES (?, ?, ?)",
                (now, target_hours, notes),
            )
            return cursor.lastrowid

    def end_fast(self, notes: str = "") -> Optional[dict]:
        now = datetime.now().isoformat()
        with self._conn() as conn:
            session = conn.execute(
                "SELECT * FROM fasting_sessions WHERE end_time IS NULL ORDER BY start_time DESC LIMIT 1"
            ).fetchone()
            if not session:
                return None
            start = datetime.fromisoformat(session["start_time"])
            end = datetime.fromisoformat(now)
            hours = (end - start).total_seconds() / 3600
            completed = 1 if hours >= session["target_hours"] else 0
            conn.execute(
                "UPDATE fasting_sessions SET end_time = ?, completed = ?, notes = ? WHERE id = ?",
                (now, completed, notes, session["id"]),
            )
            return {
                "hours_fasted": round(hours, 2),
                "target_hours": session["target_hours"],
                "completed": bool(completed),
            }

    def get_active_fast(self) -> Optional[sqlite3.Row]:
        with self._conn() as conn:
            return conn.execute(
                "SELECT * FROM fasting_sessions WHERE end_time IS NULL ORDER BY start_time DESC LIMIT 1"
            ).fetchone()

    def get_fasting_history(self, days: int = 7) -> list[sqlite3.Row]:
        from datetime import timedelta
        cutoff = (datetime.now() - timedelta(days=days)).isoformat()
        with self._conn() as conn:
            return conn.execute(
                "SELECT * FROM fasting_sessions WHERE start_time >= ? ORDER BY start_time DESC",
                (cutoff,),
            ).fetchall()

    # ── Reminders ────────────────────────────────────────────────────────────

    def log_reminder(self, reminder_type: str):
        with self._conn() as conn:
            conn.execute(
                "INSERT INTO reminders (sent_at, type) VALUES (?, ?)",
                (datetime.now().isoformat(), reminder_type),
            )

    def count_reminders_today(self, reminder_type: Optional[str] = None) -> int:
        today = date.today().isoformat()
        with self._conn() as conn:
            if reminder_type:
                row = conn.execute(
                    "SELECT COUNT(*) FROM reminders WHERE sent_at LIKE ? AND type = ?",
                    (f"{today}%", reminder_type),
                ).fetchone()
            else:
                row = conn.execute(
                    "SELECT COUNT(*) FROM reminders WHERE sent_at LIKE ?",
                    (f"{today}%",),
                ).fetchone()
            return row[0]

    # ── Activity ─────────────────────────────────────────────────────────────

    def log_activity(
        self,
        steps: int = 0,
        calories: int = 0,
        active_minutes: int = 0,
        source: str = "manual",
        raw_data: Optional[dict] = None,
    ):
        today = date.today().isoformat()
        raw = json.dumps(raw_data) if raw_data else None
        with self._conn() as conn:
            conn.execute(
                "INSERT INTO activity_log (date, steps, calories_burned, active_minutes, source, raw_data) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (today, steps, calories, active_minutes, source, raw),
            )

    def get_today_activity(self) -> Optional[sqlite3.Row]:
        today = date.today().isoformat()
        with self._conn() as conn:
            return conn.execute(
                "SELECT * FROM activity_log WHERE date = ? ORDER BY id DESC LIMIT 1", (today,)
            ).fetchone()

    # ── Conversation history ─────────────────────────────────────────────────

    def save_message(self, role: str, content: str):
        with self._conn() as conn:
            conn.execute(
                "INSERT INTO conversation_history (timestamp, role, content) VALUES (?, ?, ?)",
                (datetime.now().isoformat(), role, content),
            )

    def get_recent_messages(self, limit: int = 20) -> list[dict]:
        with self._conn() as conn:
            rows = conn.execute(
                "SELECT role, content FROM conversation_history ORDER BY id DESC LIMIT ?",
                (limit,),
            ).fetchall()
        return [{"role": r["role"], "content": r["content"]} for r in reversed(rows)]

    def clear_old_history(self, keep_days: int = 7):
        from datetime import timedelta
        cutoff = (datetime.now() - timedelta(days=keep_days)).isoformat()
        with self._conn() as conn:
            conn.execute(
                "DELETE FROM conversation_history WHERE timestamp < ?", (cutoff,)
            )
