"""In-process pub/sub event bus + a tiny JSON history store.

This is the bridge between the (synchronous) voice loop in `orchestrator.py`
and the (async) FastAPI dashboard in `server.py`.

Design goals
------------
* **Fail-safe.** Every public function is wrapped so a broken/absent web layer
  can NEVER crash or slow down the voice assistant. If anything goes wrong we
  swallow it — the CLI keeps working exactly as before.
* **Works across processes.** The common setup runs the voice loop
  (`python run.py`) and the dashboard (`python -m jarvis.web`) as two separate
  processes. They can't share memory, so state + history are also written to
  small JSON files under `data/`. The server watches those files and pushes
  changes to connected browsers over the WebSocket.
* **Works in-process too.** If something embeds the server in the same process
  as the loop, subscribers registered on the singleton bus get events directly.

Public API used by the orchestrator:
    publish_state(state, detail=None)
    record_turn(you_said, reply, state="speaking")
"""
from __future__ import annotations

import json
import threading
import time
from datetime import datetime, timezone
from pathlib import Path

# D:\jarvis  (…/jarvis/web/events.py -> up three)
ROOT = Path(__file__).resolve().parent.parent.parent
DATA_DIR = ROOT / "data"
HISTORY_FILE = DATA_DIR / "history.json"
STATE_FILE = DATA_DIR / "state.json"
MAX_HISTORY = 500

# Canonical states the UI knows how to render.
STATES = ("idle", "listening", "transcribing", "thinking", "speaking", "offline")


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _ensure_data_dir() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)


class EventBus:
    """A singleton pub/sub hub. Thread-safe on the publish side; subscribers
    are asyncio.Queues drained inside the server's event loop."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._loop = None                 # bound by the server on startup
        self._subscribers: set = set()    # set[asyncio.Queue]
        self._started_at = time.time()
        self._state = "idle"
        self._state_detail = None
        self._state_since = time.time()

    # ---- loop / subscriber plumbing (called from the async server) ----
    def bind_loop(self, loop) -> None:
        self._loop = loop

    def subscribe(self):
        import asyncio
        q: "asyncio.Queue" = asyncio.Queue(maxsize=256)
        self._subscribers.add(q)
        return q

    def unsubscribe(self, q) -> None:
        self._subscribers.discard(q)

    def broadcast(self, event: dict) -> None:
        """Push an event to every subscriber. Safe to call from any thread."""
        loop = self._loop
        if loop is None:
            return
        for q in list(self._subscribers):
            try:
                loop.call_soon_threadsafe(_safe_put, q, event)
            except RuntimeError:
                # Loop is closed / not running — drop silently.
                pass

    # ---- snapshot for /api/status and fresh WS connections ----
    def snapshot(self) -> dict:
        # Prefer the on-disk state (written by whichever process owns the loop).
        disk = _read_json(STATE_FILE, default=None)
        if isinstance(disk, dict) and disk.get("state"):
            state = disk.get("state", "idle")
            detail = disk.get("detail")
            since = disk.get("since", self._state_since)
        else:
            state, detail, since = self._state, self._state_detail, self._state_since
        return {
            "state": state,
            "detail": detail,
            "state_since": since,
            "uptime": round(time.time() - self._started_at, 1),
            "started_at": self._started_at,
        }

    @property
    def state(self) -> str:
        return self._state

    # ---- publish side (called from the voice loop) ----
    def publish_state(self, state: str, detail=None) -> None:
        with self._lock:
            self._state = state
            self._state_detail = detail
            self._state_since = time.time()
        payload = {
            "state": state,
            "detail": detail,
            "since": self._state_since,
            "updated_at": _now_iso(),
        }
        _write_json(STATE_FILE, payload)
        self.broadcast({"type": "state", **payload})

    def record_turn(self, you_said: str, reply: str, state: str = "speaking") -> dict:
        entry = {
            "timestamp": _now_iso(),
            "you_said": you_said,
            "reply": reply,
            "state": state,
        }
        _append_history(entry)
        self.broadcast({"type": "history", "entry": entry})
        return entry


def _safe_put(q, event) -> None:
    try:
        q.put_nowait(event)
    except Exception:
        # Queue full or closed — a laggy/dead client shouldn't block anyone.
        pass


# ── module-level singleton ──────────────────────────────────────────────
BUS = EventBus()


# ── JSON persistence helpers ────────────────────────────────────────────
def _read_json(path: Path, default):
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return default


def _write_json(path: Path, obj) -> None:
    try:
        _ensure_data_dir()
        tmp = path.with_suffix(path.suffix + ".tmp")
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(obj, f, ensure_ascii=False, indent=2)
        tmp.replace(path)
    except Exception:
        pass


def load_history() -> list:
    data = _read_json(HISTORY_FILE, default=[])
    return data if isinstance(data, list) else []


def _append_history(entry: dict) -> None:
    try:
        _ensure_data_dir()
        history = load_history()
        history.append(entry)
        if len(history) > MAX_HISTORY:
            history = history[-MAX_HISTORY:]
        _write_json(HISTORY_FILE, history)
    except Exception:
        pass


# ── public, fail-safe API used by orchestrator.py ───────────────────────
def publish_state(state: str, detail=None) -> None:
    try:
        BUS.publish_state(state, detail)
    except Exception:
        pass


def record_turn(you_said: str, reply: str, state: str = "speaking") -> None:
    try:
        BUS.record_turn(you_said, reply, state)
    except Exception:
        pass


def seed_history_if_empty() -> None:
    """Seed 2-3 example turns so the dashboard isn't empty on first load."""
    try:
        _ensure_data_dir()
        if HISTORY_FILE.exists() and load_history():
            return
        seed = [
            {
                "timestamp": _now_iso(),
                "you_said": "What's the weather in Mumbai today?",
                "reply": "It's 31 degrees and humid in Mumbai with light rain "
                         "expected this evening.",
                "state": "speaking",
            },
            {
                "timestamp": _now_iso(),
                "you_said": "Open YouTube and search for lofi beats.",
                "reply": "Opening YouTube with a search for lofi beats.",
                "state": "speaking",
            },
            {
                "timestamp": _now_iso(),
                "you_said": "Write me a caption for a sunset reel.",
                "reply": "Done — I saved three caption options to your Jarvis "
                         "folder. My favourite: \"Chasing light, catching calm.\"",
                "state": "speaking",
            },
        ]
        _write_json(HISTORY_FILE, seed)
    except Exception:
        pass
