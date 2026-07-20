"""Jarvis Web — a real-time dashboard + control panel for the voice assistant.

This package is fully optional. The voice assistant (run.py) works with or
without it installed. The orchestrator only *tries* to import
`jarvis.web.events` and silently continues if FastAPI/uvicorn aren't present.

Run the dashboard with:  python -m jarvis.web   ->  http://127.0.0.1:8765
"""
__all__ = ["events"]
