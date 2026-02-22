#!/usr/bin/env python3
"""
Fitness Reminder — AI-powered personal fitness assistant.

Usage:
    python main.py              # Start interactive mode (with scheduler)
    python main.py chat         # Chat with your assistant
    python main.py workout log  # Log a workout
    python main.py fast start   # Start a fast
    python main.py fast stop    # End a fast
    python main.py status       # Today's summary
    python main.py music        # Open a workout playlist
    python main.py remind       # Trigger a reminder right now
    python main.py weekly       # Weekly summary
"""

import sys
import os
import time
import signal
import threading
from datetime import datetime

import click
from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.prompt import Prompt, IntPrompt
from rich import box
from rich.text import Text

# Ensure the package is found when running from this directory
sys.path.insert(0, os.path.dirname(__file__))

from fitness_reminder.config import Config
from fitness_reminder.storage import Storage
from fitness_reminder.assistant import FitnessAssistant
from fitness_reminder.scheduler import ReminderScheduler
from fitness_reminder.activity_tracker import ActivityTracker
from fitness_reminder.music_motivator import MusicMotivator

console = Console()

# ── Helpers ───────────────────────────────────────────────────────────────────


def check_config():
    missing = Config.validate()
    if missing:
        console.print(
            f"[bold red]Missing required config: {', '.join(missing)}[/bold red]\n"
            "Copy .env.example → .env and fill in your ANTHROPIC_API_KEY.\n"
        )
        sys.exit(1)


def make_deps():
    storage = Storage(Config.DB_PATH)
    assistant = FitnessAssistant(storage)
    tracker = ActivityTracker(storage)
    music = MusicMotivator()
    return storage, assistant, tracker, music


def print_ai(text: str, label: str = "Assistant"):
    console.print(Panel(text, title=f"[bold cyan]{label}[/bold cyan]", border_style="cyan"))


def print_success(msg: str):
    console.print(f"[bold green]✓[/bold green] {msg}")


def print_info(msg: str):
    console.print(f"[bold blue]ℹ[/bold blue] {msg}")


# ── CLI ───────────────────────────────────────────────────────────────────────


@click.group(invoke_without_command=True)
@click.pass_context
def cli(ctx):
    """Fitness Reminder — your AI-powered personal fitness assistant."""
    if ctx.invoked_subcommand is None:
        ctx.invoke(interactive)


# ── Interactive mode ──────────────────────────────────────────────────────────


@cli.command()
def interactive():
    """Start the interactive fitness assistant (with background reminders)."""
    check_config()
    storage, assistant, tracker, music = make_deps()
    scheduler = ReminderScheduler(storage, assistant)
    scheduler.start()

    console.print(Panel(
        "[bold cyan]Fitness Reminder[/bold cyan] — AI Personal Assistant\n"
        f"[dim]Reminders: {Config.REMINDER_MORNING_TIME} · "
        f"{Config.REMINDER_MIDDAY_TIME} · {Config.REMINDER_AFTERNOON_TIME}[/dim]\n"
        "[dim]Type 'help' for commands, 'quit' to exit[/dim]",
        border_style="cyan",
        box=box.ROUNDED,
    ))

    # Morning greeting if it's early
    now = datetime.now()
    if 5 <= now.hour <= 10:
        console.print("[dim]Fetching your morning greeting…[/dim]")
        msg = assistant.morning_greeting()
        print_ai(msg, "Good Morning!")

    COMMANDS = {
        "help": "Show available commands",
        "status": "Today's fitness summary",
        "log workout": "Log a completed workout",
        "log steps": "Log today's steps manually",
        "fast start": "Start intermittent fasting",
        "fast stop": "End your fast",
        "fast status": "Check your current fast",
        "remind": "Get a workout reminder right now",
        "motivate": "Get a quick pep talk",
        "music": "Open a workout playlist",
        "video": "Open a workout video on YouTube",
        "weekly": "Weekly fitness summary",
        "sync": "Sync from Fitbit (if configured)",
        "chat <message>": "Free-form chat with your assistant",
        "quit": "Exit",
    }

    def show_help():
        t = Table(box=box.SIMPLE, show_header=False)
        t.add_column(style="bold cyan", width=20)
        t.add_column(style="dim")
        for cmd, desc in COMMANDS.items():
            t.add_row(cmd, desc)
        console.print(t)

    show_help()

    def handle_sigint(sig, frame):
        console.print("\n[dim]Shutting down scheduler…[/dim]")
        scheduler.stop()
        sys.exit(0)

    signal.signal(signal.SIGINT, handle_sigint)

    while True:
        try:
            user_input = Prompt.ask("\n[bold]You[/bold]").strip()
        except (EOFError, KeyboardInterrupt):
            break

        if not user_input:
            continue

        cmd = user_input.lower()

        if cmd in ("quit", "exit", "q"):
            break

        elif cmd == "help":
            show_help()

        elif cmd == "status":
            ctx_invoke(ctx_status, storage, tracker)

        elif cmd == "log workout":
            ctx_invoke_workout(storage, assistant)

        elif cmd == "log steps":
            ctx_invoke_steps(storage, tracker)

        elif cmd == "fast start":
            ctx_invoke_fast_start(storage, assistant)

        elif cmd == "fast stop":
            ctx_invoke_fast_stop(storage, assistant)

        elif cmd == "fast status":
            ctx_invoke_fast_status(storage)

        elif cmd == "remind":
            console.print("[dim]Generating reminder…[/dim]")
            msg = assistant.workout_reminder(
                reminder_number=storage.count_reminders_today("workout_reminder") + 1
            )
            print_ai(msg, "Reminder")

        elif cmd == "motivate":
            console.print("[dim]Getting you pumped…[/dim]")
            msg = assistant.motivate()
            print_ai(msg, "Pep Talk")

        elif cmd == "music":
            ctx_invoke_music(music, assistant)

        elif cmd == "video":
            ctx_invoke_video(music)

        elif cmd == "weekly":
            console.print("[dim]Generating weekly summary…[/dim]")
            msg = assistant.weekly_summary()
            print_ai(msg, "Weekly Summary")

        elif cmd == "sync":
            if not tracker.is_fitbit_configured():
                print_info("Fitbit not configured. Add FITBIT_ACCESS_TOKEN to .env")
            else:
                console.print("[dim]Syncing from Fitbit…[/dim]")
                result = tracker.sync_fitbit()
                if result and "error" not in result:
                    print_success(
                        f"Synced: {result['steps']} steps · "
                        f"{result['calories']} cal · "
                        f"{result['active_minutes']} active min"
                    )
                else:
                    console.print(f"[red]Sync error: {result}[/red]")

        elif cmd.startswith("chat "):
            message = user_input[5:].strip()
            if message:
                console.print("[dim]Thinking…[/dim]")
                msg = assistant.chat(message)
                print_ai(msg)

        else:
            # Treat as free-form chat
            console.print("[dim]Thinking…[/dim]")
            msg = assistant.chat(user_input)
            print_ai(msg)

    scheduler.stop()
    console.print("[dim]Goodbye! Keep moving! 💪[/dim]")


# ── Inline helpers for interactive mode ──────────────────────────────────────

def ctx_invoke(fn, storage, tracker):
    fn(storage, tracker)


def ctx_status(storage, tracker):
    today_w = storage.get_today_workouts()
    today_a = tracker.get_today_summary()
    active_fast = storage.get_active_fast()
    weekly = storage.get_workouts_this_week()

    t = Table(title="Today's Summary", box=box.ROUNDED, border_style="cyan")
    t.add_column("Metric", style="bold")
    t.add_column("Value")

    worked_out = len(today_w) > 0
    t.add_row("Worked out today?", "✅ Yes" if worked_out else "❌ Not yet")
    if today_w:
        total = sum(w["duration_minutes"] or 0 for w in today_w)
        types = ", ".join(w["activity_type"] for w in today_w)
        t.add_row("Workout(s)", f"{total} min — {types}")

    t.add_row("Steps", str(today_a.get("steps", 0)))
    t.add_row("Calories burned", str(today_a.get("calories", 0)))
    t.add_row("Active minutes", str(today_a.get("active_minutes", 0)))

    if active_fast:
        start = datetime.fromisoformat(active_fast["start_time"])
        elapsed = (datetime.now() - start).total_seconds() / 3600
        t.add_row(
            "Current fast",
            f"{elapsed:.1f}h / {active_fast['target_hours']}h "
            f"({active_fast['target_hours'] - elapsed:.1f}h remaining)",
        )
    else:
        t.add_row("Fasting", "No active fast")

    t.add_row("Workouts this week", str(len(weekly)))
    console.print(t)


def ctx_invoke_workout(storage, assistant):
    duration = IntPrompt.ask("Duration (minutes)", default=45)
    activity = Prompt.ask("Activity type", default="general fitness")
    notes = Prompt.ask("Notes (optional)", default="")
    workout_id = storage.log_workout(
        duration_minutes=duration,
        activity_type=activity,
        notes=notes,
    )
    print_success(f"Workout logged (id={workout_id})")
    console.print("[dim]Getting response…[/dim]")
    msg = assistant.workout_logged_response(duration, activity)
    print_ai(msg, "Great job!")


def ctx_invoke_steps(storage, tracker):
    steps = IntPrompt.ask("Steps today", default=0)
    calories = IntPrompt.ask("Calories burned", default=0)
    active_min = IntPrompt.ask("Active minutes", default=0)
    tracker.log_manual_activity(steps=steps, calories=calories, active_minutes=active_min)
    print_success("Activity logged!")


def ctx_invoke_fast_start(storage, assistant):
    hours = IntPrompt.ask("Target fasting hours", default=Config.DEFAULT_FASTING_HOURS)
    fast_id = storage.start_fast(target_hours=hours)
    print_success(f"Fast started! (id={fast_id}) Target: {hours}h")
    console.print("[dim]Getting tips…[/dim]")
    msg = assistant.fasting_started_response(hours)
    print_ai(msg, "Fasting Started")


def ctx_invoke_fast_stop(storage, assistant):
    result = storage.end_fast()
    if not result:
        print_info("No active fast found.")
        return
    print_success(
        f"Fast ended! You fasted for {result['hours_fasted']}h "
        f"(target {result['target_hours']}h)"
    )
    console.print("[dim]Getting response…[/dim]")
    msg = assistant.fasting_completed_response(result["hours_fasted"], result["target_hours"])
    print_ai(msg, "Fast Complete")


def ctx_invoke_fast_status(storage):
    active = storage.get_active_fast()
    if not active:
        print_info("No active fast.")
        return
    start = datetime.fromisoformat(active["start_time"])
    elapsed = (datetime.now() - start).total_seconds() / 3600
    remaining = max(0, active["target_hours"] - elapsed)
    pct = min(100, int(elapsed / active["target_hours"] * 100))
    bar = "█" * (pct // 5) + "░" * (20 - pct // 5)
    console.print(
        Panel(
            f"[bold]Elapsed:[/bold]   {elapsed:.1f}h\n"
            f"[bold]Target:[/bold]    {active['target_hours']}h\n"
            f"[bold]Remaining:[/bold] {remaining:.1f}h\n"
            f"[bold]Progress:[/bold]  [{bar}] {pct}%",
            title="[cyan]Active Fast[/cyan]",
            border_style="cyan",
        )
    )


def ctx_invoke_music(music, assistant):
    playlists = music.list_playlists()
    t = Table(box=box.SIMPLE, show_header=False)
    t.add_column("Key", style="cyan", width=20)
    t.add_column("Label")
    for k, label in playlists.items():
        t.add_row(k, label)
    console.print(t)
    key = Prompt.ask("Choose playlist", default="beast_mode")
    url = music.open_playlist(key)
    print_success(f"Opening: {url}")
    console.print("[dim]Getting music recommendation from assistant…[/dim]")
    msg = assistant.get_music_recommendation()
    print_ai(msg, "Music Pick")


def ctx_invoke_video(music):
    videos = music.list_youtube_workouts()
    t = Table(box=box.SIMPLE, show_header=False)
    t.add_column("Key", style="cyan", width=25)
    t.add_column("URL", style="dim")
    for k, url in videos.items():
        t.add_row(k, url)
    console.print(t)
    key = Prompt.ask("Choose workout", default="quick_hiit_10min")
    url = music.open_youtube_workout(key)
    print_success(f"Opening: {url}")


# ── Subcommands ───────────────────────────────────────────────────────────────


@cli.command()
def status():
    """Show today's fitness summary."""
    check_config()
    storage, _, tracker, _ = make_deps()
    ctx_status(storage, tracker)


@cli.group()
def workout():
    """Workout commands."""
    pass


@workout.command("log")
@click.option("--duration", "-d", default=45, help="Duration in minutes")
@click.option("--activity", "-a", default="general fitness", help="Activity type")
@click.option("--notes", "-n", default="", help="Optional notes")
def workout_log(duration, activity, notes):
    """Log a completed workout."""
    check_config()
    storage, assistant, _, _ = make_deps()
    workout_id = storage.log_workout(
        duration_minutes=duration, activity_type=activity, notes=notes
    )
    print_success(f"Workout logged (id={workout_id})")
    msg = assistant.workout_logged_response(duration, activity)
    print_ai(msg, "Great job!")


@cli.group()
def fast():
    """Intermittent fasting commands."""
    pass


@fast.command("start")
@click.option("--hours", "-h", default=None, type=int, help="Target fasting hours")
def fast_start(hours):
    """Start an intermittent fasting session."""
    check_config()
    storage, assistant, _, _ = make_deps()
    target = hours or Config.DEFAULT_FASTING_HOURS
    fast_id = storage.start_fast(target_hours=target)
    print_success(f"Fast started! (id={fast_id}) Target: {target}h")
    msg = assistant.fasting_started_response(target)
    print_ai(msg, "Fasting Started")


@fast.command("stop")
def fast_stop():
    """End your current fast."""
    check_config()
    storage, assistant, _, _ = make_deps()
    result = storage.end_fast()
    if not result:
        print_info("No active fast found.")
        return
    print_success(
        f"Fast ended! You fasted for {result['hours_fasted']}h "
        f"(target {result['target_hours']}h)"
    )
    msg = assistant.fasting_completed_response(result["hours_fasted"], result["target_hours"])
    print_ai(msg, "Fast Complete")


@fast.command("status")
def fast_status():
    """Check your current fasting status."""
    check_config()
    storage = Storage(Config.DB_PATH)
    ctx_invoke_fast_status(storage)


@cli.command()
def remind():
    """Get a workout reminder right now."""
    check_config()
    storage, assistant, _, _ = make_deps()
    if storage.worked_out_today():
        print_success("You've already worked out today!")
        return
    count = storage.count_reminders_today("workout_reminder")
    msg = assistant.workout_reminder(reminder_number=count + 1)
    storage.log_reminder("workout_reminder")
    print_ai(msg, "Reminder")


@cli.command()
def weekly():
    """Get your weekly fitness summary."""
    check_config()
    storage, assistant, _, _ = make_deps()
    msg = assistant.weekly_summary()
    print_ai(msg, "Weekly Summary")


@cli.command()
def motivate():
    """Get an instant pep talk from your assistant."""
    check_config()
    storage, assistant, _, _ = make_deps()
    msg = assistant.motivate()
    print_ai(msg, "Pep Talk")


@cli.command()
@click.argument("message", nargs=-1, required=True)
def chat(message):
    """Chat with your fitness assistant."""
    check_config()
    storage, assistant, _, _ = make_deps()
    text = " ".join(message)
    msg = assistant.chat(text)
    print_ai(msg)


@cli.command()
def music():
    """Open a motivational workout playlist."""
    check_config()
    storage, assistant, _, music_m = make_deps()
    ctx_invoke_music(music_m, assistant)


@cli.command()
def sync():
    """Sync activity data from Fitbit."""
    check_config()
    storage, _, tracker, _ = make_deps()
    if not tracker.is_fitbit_configured():
        print_info("Fitbit not configured. Add FITBIT_ACCESS_TOKEN to .env")
        return
    console.print("[dim]Syncing from Fitbit…[/dim]")
    result = tracker.sync_fitbit()
    if result and "error" not in result:
        print_success(
            f"Synced: {result['steps']} steps · "
            f"{result['calories']} cal · "
            f"{result['active_minutes']} active min"
        )
    else:
        console.print(f"[red]Sync error: {result}[/red]")


if __name__ == "__main__":
    cli()
