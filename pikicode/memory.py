"""Persistent memory for PikiCode.

Lessons taught with the `/learn` command are stored in a file under the user's
home directory, so they survive across sessions. On startup they are injected
into the system prompt, so the agent stops repeating past mistakes.
"""

import datetime
import os

MEMORY_DIR = os.path.join(os.path.expanduser("~"), ".pikicode")
MEMORY_FILE = os.path.join(MEMORY_DIR, "learned.md")


def load_lessons() -> str:
    """Return the raw contents of the lessons file (or an empty string)."""
    try:
        with open(MEMORY_FILE, "r", encoding="utf-8") as f:
            return f.read().strip()
    except FileNotFoundError:
        return ""
    except Exception:
        return ""


def append_lesson(text: str) -> bool:
    """Append a new lesson. Returns True on success."""
    text = text.strip()
    if not text:
        return False
    try:
        os.makedirs(MEMORY_DIR, exist_ok=True)
        stamp = datetime.date.today().isoformat()
        with open(MEMORY_FILE, "a", encoding="utf-8") as f:
            f.write(f"- {text}  ({stamp})\n")
        return True
    except Exception:
        return False


def lessons_for_prompt() -> str:
    """Format the saved lessons for injection into the system prompt."""
    lessons = load_lessons()
    if not lessons:
        return ""
    return ("\n\n── Lessons you have learned (do NOT repeat these mistakes) ──\n"
            + lessons)
