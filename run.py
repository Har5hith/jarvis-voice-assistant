"""Jarvis entry point.  Run with:  python run.py"""
import sys

# Windows consoles often default to cp1252, which can't print the emoji UI.
# Force UTF-8 so status output never crashes the assistant.
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

from jarvis.config import load_config
from jarvis.orchestrator import Jarvis


def main():
    cfg = load_config()
    Jarvis(cfg).run()


if __name__ == "__main__":
    main()
