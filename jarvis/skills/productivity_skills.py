"""Timers, alarms, to-do list, reminders, and clipboard."""
import json
import subprocess
import threading
from datetime import datetime, timedelta

from jarvis.skills.runtime import announce, get_output_dir


def _tasks_file():
    return get_output_dir() / "tasks.json"


def _load_tasks() -> list:
    f = _tasks_file()
    if f.exists():
        try:
            return json.loads(f.read_text(encoding="utf-8"))
        except Exception:
            return []
    return []


def _save_tasks(tasks: list):
    _tasks_file().write_text(json.dumps(tasks, indent=2), encoding="utf-8")


def set_timer(minutes: float, label: str = "timer") -> str:
    """Set a countdown timer that announces when it finishes.

    Args:
        minutes: Duration in minutes (0.5 = 30 seconds).
        label: What the timer is for, e.g. 'tea', 'workout'.
    """
    seconds = max(1, int(minutes * 60))
    threading.Timer(
        seconds, lambda: announce(f"Time's up! Your {label} is done.")
    ).start()
    return f"{label.capitalize()} timer set for {minutes} minutes."


def set_alarm(time_str: str, label: str = "alarm") -> str:
    """Set an alarm for a specific clock time today (or tomorrow if passed).

    Args:
        time_str: A time like '7:30 am', '18:45', or '9 pm'.
        label: Optional label spoken when it fires.
    """
    now = datetime.now()
    target = None
    for fmt in ("%I:%M %p", "%I %p", "%H:%M", "%H"):
        try:
            t = datetime.strptime(time_str.strip().lower(), fmt.lower())
            target = now.replace(hour=t.hour, minute=t.minute,
                                 second=0, microsecond=0)
            break
        except ValueError:
            continue
    if target is None:
        return "I couldn't understand that time. Try '7:30 am'."
    if target <= now:
        target += timedelta(days=1)
    delay = (target - now).total_seconds()
    threading.Timer(
        delay, lambda: announce(f"It's {target.strftime('%I:%M %p')}. Your {label}.")
    ).start()
    return f"Alarm set for {target.strftime('%I:%M %p')}."


def set_reminder(text: str, minutes: float) -> str:
    """Remind the user about something after a delay.

    Args:
        text: What to be reminded about.
        minutes: How many minutes from now.
    """
    seconds = max(1, int(minutes * 60))
    threading.Timer(seconds, lambda: announce(f"Reminder: {text}")).start()
    return f"Okay, I'll remind you to {text} in {minutes} minutes."


def add_task(task: str) -> str:
    """Add an item to the to-do list.

    Args:
        task: The task text.
    """
    tasks = _load_tasks()
    tasks.append({"task": task.strip(), "added": datetime.now().isoformat()})
    _save_tasks(tasks)
    return f"Added '{task}' to your to-do list. You now have {len(tasks)} tasks."


def list_tasks() -> str:
    """Read out the current to-do list."""
    tasks = _load_tasks()
    if not tasks:
        return "Your to-do list is empty."
    items = "; ".join(f"{i+1}. {t['task']}" for i, t in enumerate(tasks))
    return f"You have {len(tasks)} tasks: {items}"


def remove_task(number: int) -> str:
    """Remove a task from the to-do list by its number.

    Args:
        number: 1-based position from the list.
    """
    tasks = _load_tasks()
    if number < 1 or number > len(tasks):
        return f"There's no task number {number}."
    done = tasks.pop(number - 1)
    _save_tasks(tasks)
    return f"Removed '{done['task']}'."


def read_clipboard() -> str:
    """Read whatever text is currently on the clipboard."""
    try:
        r = subprocess.run(["powershell", "-NoProfile", "-Command", "Get-Clipboard"],
                           capture_output=True, text=True)
        text = (r.stdout or "").strip()
        return f"Clipboard says: {text}" if text else "The clipboard is empty."
    except Exception as e:
        return f"Couldn't read the clipboard: {e}"
