"""FastAPI dashboard server for Jarvis.

Serves a self-contained single-page control panel and a small JSON/WebSocket
API. Start it with:  python -m jarvis.web  ->  http://127.0.0.1:8765

Endpoints
---------
GET  /                serves the dashboard (static SPA)
GET  /api/status      current state + name + activation mode + model + uptime
GET  /api/config      the parsed config.yaml (secrets stripped)
POST /api/config      validate + write selected fields back to config.yaml
GET  /api/skills      capabilities grouped by category (for the UI grid)
GET  /api/history?q=  command history, newest-first, filtered by q
POST /api/simulate    demo affordance: run a fake idle->...->speaking turn
WS   /ws              live push of state changes + new history entries
"""
from __future__ import annotations

import asyncio
import time
from pathlib import Path

import yaml
from fastapi import FastAPI, Query, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from jarvis.web import events
from jarvis.web.events import BUS

ROOT = Path(__file__).resolve().parent.parent.parent
CONFIG_PATH = ROOT / "config.yaml"
STATIC_DIR = Path(__file__).resolve().parent / "static"

app = FastAPI(title="Jarvis Dashboard", version="1.0.0")


# ── config read/write ────────────────────────────────────────────────────
def _load_config_raw() -> dict:
    with open(CONFIG_PATH, "r", encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


def _dump_config(cfg: dict) -> None:
    """Write config.yaml, preserving comments when ruamel.yaml is available,
    otherwise a clean PyYAML round-trip (per spec, that's acceptable)."""
    try:
        from ruamel.yaml import YAML  # optional, preserves comments
        yml = YAML()
        yml.preserve_quotes = True
        with open(CONFIG_PATH, "r", encoding="utf-8") as f:
            doc = yml.load(f)
        _deep_merge_into(doc, cfg)
        with open(CONFIG_PATH, "w", encoding="utf-8") as f:
            yml.dump(doc, f)
    except Exception:
        with open(CONFIG_PATH, "w", encoding="utf-8") as f:
            yaml.safe_dump(cfg, f, sort_keys=False, allow_unicode=True)


def _deep_merge_into(dst, src) -> None:
    for k, v in src.items():
        if isinstance(v, dict) and isinstance(dst.get(k), dict):
            _deep_merge_into(dst[k], v)
        else:
            dst[k] = v


# Editable fields: (section, key, validator)  -> exposed to the settings form.
def _num(lo, hi, cast):
    def _v(x):
        x = cast(x)
        if not (lo <= x <= hi):
            raise ValueError(f"must be between {lo} and {hi}")
        return x
    return _v


def _choice(*allowed):
    def _v(x):
        x = str(x)
        if x not in allowed:
            raise ValueError(f"must be one of {', '.join(allowed)}")
        return x
    return _v


def _str_or_null(x):
    if x in (None, "", "null"):
        return None
    return str(x)


EDITABLE = {
    "assistant": {
        "name": lambda x: str(x).strip() or "Jarvis",
        "language": lambda x: str(x).strip() or "en",
        "multilingual": lambda x: bool(x),
    },
    "activation": {
        "mode": _choice("wakeword", "hotkey", "text"),
        "wakeword_threshold": _num(0.0, 1.0, float),
    },
    "stt": {
        "engine": _choice("whisper", "gemini"),
        "model_size": _choice("tiny", "base", "small", "medium"),
        "device": _choice("cuda", "cpu", "auto"),
    },
    "llm": {
        "model": lambda x: str(x).strip() or "gemini-2.5-flash-lite",
        "temperature": _num(0.0, 2.0, float),
    },
    "tts": {
        "rate": _num(50, 400, int),
        "voice": _str_or_null,
    },
    "safety": {
        "allow_power_control": lambda x: bool(x),
        "allow_file_delete": lambda x: bool(x),
    },
}


# ── capabilities (grouped, derived from skills/registry.py) ──────────────
SKILL_GROUPS = [
    {
        "category": "System & Hardware", "icon": "cpu",
        "skills": [
            "Open & close applications", "Volume up / down / mute",
            "Media play / pause / next", "Set screen brightness",
            "Open folders", "Get current time",
            "Lock computer", "Shutdown / restart / sleep (guarded)",
        ],
    },
    {
        "category": "Screen Capture", "icon": "camera",
        "skills": [
            "Take a screenshot", "Start screen recording", "Stop recording",
        ],
    },
    {
        "category": "Web & Social", "icon": "globe",
        "skills": [
            "Open any website", "YouTube search", "Open subreddits",
            "Open social media profiles", "Play on Spotify",
        ],
    },
    {
        "category": "Research & Live Info", "icon": "search",
        "skills": [
            "News, weather & sports", "Summarise a YouTube video",
            "Google-Search-grounded answers", "What's trending",
        ],
    },
    {
        "category": "Files & Folders", "icon": "folder",
        "skills": [
            "Create folders & files", "Rename & move paths",
            "Search files", "Delete (guarded)", "Save written content",
        ],
    },
    {
        "category": "Productivity", "icon": "check",
        "skills": [
            "Set timers", "Set alarms", "Set reminders",
            "Add / list / remove tasks", "Read the clipboard",
        ],
    },
    {
        "category": "Communication", "icon": "message",
        "skills": ["Compose WhatsApp messages", "Compose emails"],
    },
]


# ── API endpoints ────────────────────────────────────────────────────────
@app.get("/api/status")
async def api_status():
    snap = BUS.snapshot()
    try:
        cfg = _load_config_raw()
    except Exception:
        cfg = {}
    a = cfg.get("assistant", {})
    return {
        "name": a.get("name", "Jarvis"),
        "state": snap["state"],
        "detail": snap.get("detail"),
        "state_since": snap.get("state_since"),
        "activation_mode": cfg.get("activation", {}).get("mode", "wakeword"),
        "model": cfg.get("llm", {}).get("model", "unknown"),
        "language": a.get("language", "en"),
        "multilingual": bool(a.get("multilingual", False)),
        "stt_engine": cfg.get("stt", {}).get("engine", "whisper"),
        "uptime": snap["uptime"],
        "started_at": snap["started_at"],
    }


@app.get("/api/config")
async def api_get_config():
    cfg = _load_config_raw()
    cfg.pop("_gemini_api_key", None)   # never leak secrets
    return cfg


@app.post("/api/config")
async def api_set_config(payload: dict):
    updates: dict = {}
    errors: dict = {}
    for section, fields in payload.items():
        if section not in EDITABLE or not isinstance(fields, dict):
            continue
        for key, value in fields.items():
            validator = EDITABLE[section].get(key)
            if validator is None:
                continue
            try:
                clean = validator(value)
            except Exception as e:
                errors[f"{section}.{key}"] = str(e)
                continue
            updates.setdefault(section, {})[key] = clean

    if errors:
        return JSONResponse(status_code=422, content={"ok": False, "errors": errors})
    if not updates:
        return {"ok": True, "updated": {}, "message": "Nothing to update."}

    try:
        _dump_config(updates)
    except Exception as e:
        return JSONResponse(status_code=500, content={"ok": False, "error": str(e)})

    return {"ok": True, "updated": updates, "message": "Settings saved to config.yaml."}


@app.get("/api/skills")
async def api_skills():
    total = sum(len(g["skills"]) for g in SKILL_GROUPS)
    return {"count": total, "groups": SKILL_GROUPS}


@app.get("/api/history")
async def api_history(q: str = Query("", alias="q")):
    history = events.load_history()
    history = list(reversed(history))  # newest first
    q = (q or "").strip().lower()
    if q:
        history = [
            h for h in history
            if q in (h.get("you_said", "") + " " + h.get("reply", "")).lower()
        ]
    return {"count": len(history), "history": history}


@app.post("/api/simulate")
async def api_simulate():
    """Fire a scripted turn so the dashboard is demoable without the voice loop."""
    asyncio.create_task(_simulate_turn())
    return {"ok": True, "message": "Simulating a Jarvis turn…"}


async def _simulate_turn():
    demos = [
        ("Set a ten minute timer for the pasta.",
         "Done — a ten minute timer is running."),
        ("What's trending in tech today?",
         "The big story today is a new open-source model release; want details?"),
        ("Take a screenshot.",
         "Screenshot saved to your Jarvis folder."),
    ]
    import random
    said, reply = random.choice(demos)
    BUS.publish_state("listening", "Simulated input")
    await asyncio.sleep(1.1)
    BUS.publish_state("transcribing")
    await asyncio.sleep(0.7)
    BUS.publish_state("thinking")
    await asyncio.sleep(1.3)
    BUS.publish_state("speaking", reply)
    BUS.record_turn(said, reply)
    await asyncio.sleep(1.6)
    BUS.publish_state("idle")


# ── WebSocket: live push ─────────────────────────────────────────────────
@app.websocket("/ws")
async def ws(sock: WebSocket):
    await sock.accept()
    q = BUS.subscribe()
    try:
        # Send an initial snapshot so the UI is correct on connect.
        await sock.send_json({"type": "state", **BUS.snapshot()})
        while True:
            event = await q.get()
            await sock.send_json(event)
    except WebSocketDisconnect:
        pass
    except Exception:
        pass
    finally:
        BUS.unsubscribe(q)


# ── background tasks ──────────────────────────────────────────────────────
async def _file_watcher():
    """Bridge the separate voice-loop process to browsers: poll the on-disk
    state + history files and broadcast any changes over the bus."""
    last_state_mtime = 0.0
    last_history_len = len(events.load_history())
    while True:
        try:
            sf = events.STATE_FILE
            if sf.exists():
                m = sf.stat().st_mtime
                if m != last_state_mtime:
                    last_state_mtime = m
                    disk = events._read_json(sf, default=None)
                    if isinstance(disk, dict) and disk.get("state"):
                        BUS.broadcast({"type": "state", **disk,
                                       "state_since": disk.get("since")})
            history = events.load_history()
            if len(history) > last_history_len:
                for entry in history[last_history_len:]:
                    BUS.broadcast({"type": "history", "entry": entry})
            last_history_len = len(history)
        except Exception:
            pass
        await asyncio.sleep(0.5)


async def _heartbeat():
    """Keep the UI feeling alive (uptime ticks) even when idle."""
    while True:
        try:
            BUS.broadcast({"type": "heartbeat", "uptime": BUS.snapshot()["uptime"]})
        except Exception:
            pass
        await asyncio.sleep(5)


@app.on_event("startup")
async def _on_startup():
    BUS.bind_loop(asyncio.get_running_loop())
    events.seed_history_if_empty()
    asyncio.create_task(_file_watcher())
    asyncio.create_task(_heartbeat())


# ── static SPA (mounted last so /api and /ws win) ────────────────────────
@app.get("/")
async def index():
    return FileResponse(STATIC_DIR / "index.html")


app.mount("/", StaticFiles(directory=str(STATIC_DIR), html=True), name="static")
