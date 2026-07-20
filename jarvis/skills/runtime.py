"""Shared helpers used across skill modules."""
import os
import subprocess
from pathlib import Path


def get_output_dir() -> Path:
    """Where Jarvis saves generated content, screenshots, notes, etc."""
    base = Path(os.path.expanduser("~")) / "Documents" / "Jarvis"
    base.mkdir(parents=True, exist_ok=True)
    return base


def announce(text: str):
    """Speak a message from a BACKGROUND thread (timers/alarms) safely.

    Uses Windows SAPI in a separate process so it never collides with the
    main pyttsx3 engine used by the conversation loop.
    """
    print(f"\n[Jarvis ⏰] {text}")
    safe = text.replace("'", "''")
    try:
        subprocess.Popen(
            ["powershell", "-NoProfile", "-Command",
             "Add-Type -AssemblyName System.Speech; "
             f"(New-Object System.Speech.Synthesis.SpeechSynthesizer).Speak('{safe}')"],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
    except Exception:
        pass
