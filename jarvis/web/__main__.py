"""Launch the Jarvis dashboard:  python -m jarvis.web

Starts uvicorn on http://127.0.0.1:8765 and serves the control panel.
"""
from __future__ import annotations

HOST = "127.0.0.1"
PORT = 8765


def main() -> None:
    try:
        import uvicorn
    except ImportError:
        raise SystemExit(
            "The web dashboard needs FastAPI + uvicorn.\n"
            "  Install them:  pip install -r requirements.txt\n"
            "  (or:  pip install fastapi uvicorn)"
        )

    banner = (
        "\n" + "=" * 52 + "\n"
        "  Jarvis Dashboard\n"
        f"  ->  http://{HOST}:{PORT}\n"
        "  Press Ctrl+C to stop.\n"
        + "=" * 52 + "\n"
    )
    print(banner, flush=True)
    uvicorn.run("jarvis.web.server:app", host=HOST, port=PORT, log_level="info")


if __name__ == "__main__":
    main()
