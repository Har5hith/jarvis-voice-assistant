# Jarvis 🤖 — Voice-Controlled AI Assistant for Windows

A Jarvis-style assistant that listens, understands, and controls your PC by voice.
**Phase 1** is a complete end-to-end vertical slice:

```
🎙️ mic → activation → record (VAD) → Whisper STT → Gemini (tool-calling) → OS action → TTS 🔊
```

## Architecture (the big picture)

| Stage | What it does | Tech |
|-------|--------------|------|
| **Activation** | Knows when you want to talk | ENTER hotkey (default) / openWakeWord |
| **Recorder** | Captures speech, stops on silence | sounddevice + energy VAD |
| **STT** | Speech → text | faster-whisper (offline) |
| **Brain** | Text → decides + calls tools | **Gemini** (`gemini-2.5-flash`) |
| **Skills** | Actually controls Windows | pywin/ctypes/subprocess |
| **TTS** | Text → speech | pyttsx3 (Windows SAPI) |

The brain uses **automatic tool-calling**: each skill is a plain Python function;
Gemini reads its docstring, decides when to call it, runs it, and speaks the result.

## Setup

```powershell
# 1. (Recommended) create a virtual environment
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# 2. Install dependencies
pip install -r requirements.txt

# 3. Add your Gemini API key  (free: https://aistudio.google.com/app/apikey)
copy .env.example .env
#    then edit .env and paste your key

# 4. Run it
python run.py
```

First run downloads the Whisper model (~150 MB for `base`).

## Using it

Say **"Jarvis"** (wake word), then give your command. Say **"goodbye"** or press
**Ctrl+C** to quit. (Set `activation.mode: hotkey` in config to use ENTER instead.)

### What Jarvis can do (35 skills)

| Category | Say things like |
|----------|-----------------|
| **System** | "open After Effects", "close Chrome", "volume up", "mute", "set brightness to 40", "lock the computer", "shut down the PC" |
| **Screen** | "take a screenshot", "start screen recording", "stop recording" |
| **Files** | "create a folder called renders", "open my downloads", "search for invoice", "rename … to …", "move … into …", "delete …" |
| **Web/Social** | "open YouTube and search lofi", "open r/technology", "open my Instagram", "search Google for …", "play Blinding Lights on Spotify" |
| **Research** | "top tech news today", "weather in Mumbai", "summarize this YouTube video …", "what's trending on Reddit" |
| **Content** | "write me a reel script about morning routines", "give me a caption and hashtags", "write a YouTube description for …" (long output is saved to Documents/Jarvis) |
| **Productivity** | "set a 10 minute timer", "wake me at 7:30 am", "remind me to call mom in 20 minutes", "add buy milk to my to-do list", "read my clipboard" |
| **Communication** | "send a WhatsApp to +91… saying I'm on my way", "compose an email to …" |

> **Research/news/weather/summaries** are powered by Gemini with **Google Search
> grounding** — a second Gemini call that browses live, so there are no scrapers
> or extra API keys to maintain.

## Web Dashboard 🖥️

A sleek, real-time control panel for Jarvis — live status, command history,
settings, and capabilities, all in the browser.

```powershell
pip install -r requirements.txt      # adds fastapi, uvicorn, ruamel.yaml
python -m jarvis.web                 # -> http://127.0.0.1:8765
```

Open **http://127.0.0.1:8765** in your browser. It works **standalone** — the page
is demoable even with the voice loop stopped: it ships with a few seeded history
entries and a **Simulate** button that runs a scripted turn so the status orb
animates through *listening → thinking → speaking*.

Run the voice assistant (`python run.py`) at the same time and the dashboard
updates **live** over a WebSocket: the orb changes color/animation per state and
new turns appear at the top of the history as they happen. The web layer is fully
optional and fail-safe — if it (or FastAPI) isn't installed, `run.py` behaves
exactly as before.

**What's on it**
- **Hero status orb** — calm pulse (idle), reactive rings (listening), spinner
  (thinking), waveform (speaking); accent color shifts with state.
- **Live status** — current state, model, language, uptime, speech engine.
- **Command history** — searchable, newest-first, animates in live.
- **Settings** — activation mode, wake-word threshold, STT engine/model, LLM
  model, temperature, TTS rate, and safety toggles. **Save writes back to
  `config.yaml`** (comments preserved via `ruamel.yaml`) with a success toast.
- **Capabilities grid** — all 32 skills grouped by category.

Endpoints: `GET /api/status`, `GET/POST /api/config`, `GET /api/skills`,
`GET /api/history?q=`, `POST /api/simulate`, and `WS /ws`. Everything is served
locally with no external CDNs.

## Configuration

Everything lives in `config.yaml` — no code changes needed:
- `activation.mode`: `hotkey` or `wakeword` (say "Hey Jarvis")
- `stt.model_size`: `tiny`→`medium` (accuracy vs speed)
- `stt.device`: `auto`/`cpu`/`cuda` (GPU makes STT much faster)
- `tts.voice`: pick a system voice (e.g. `Zira`, `David`)
- `safety.allow_power_control`: enable shutdown/restart/sleep

## Enable "Hey Jarvis" wake word

```powershell
pip install openwakeword onnxruntime
```
Then set `activation.mode: wakeword` in `config.yaml`.

## Add a new skill

1. Write a documented, type-hinted function in `jarvis/skills/system_skills.py`
   (or a new module). Return a short status string.
2. Add it to the list in `jarvis/skills/registry.py`.

That's it — Gemini discovers and uses it automatically.

## Roadmap

- **Phase 1 ✅** — end-to-end voice loop (wake word → STT → Gemini → action → TTS)
- **Phase 2 ✅** — 35 skills: full system/screen/file/web/research/content/productivity/comms
- **Phase 3** — logged-in **Playwright** browser automation for the actions that need a
  real session: auto-like/comment/follow, post a reel/photo, read DMs aloud, fill forms.
  Plus Spotify Web API (true autoplay of a specific song/playlist) and calendar sync.
- **Phase 4** — long-term memory (vector DB + RAG), multi-step ReAct planning, barge-in
- **Phase 5** — background service + tray UI, offline fallback (Ollama), custom cloned voice

### Not yet built (honest status)
These were requested but need Phase 3's authenticated browser automation, so they are
**not** faked as tools today: automated like/comment/follow, posting reels/photos,
and reading incoming DMs/messages. Jarvis currently *opens* those apps/profiles and
*composes* WhatsApp/email for one-tap send.

## Project layout

```
jarvis/
  config.py            # loads config.yaml + .env
  orchestrator.py      # the main loop
  audio/
    recorder.py        # mic capture + VAD
    stt.py             # faster-whisper
    tts.py             # pyttsx3
    wake_word.py       # activation (hotkey / wake word)
  llm/
    gemini_agent.py       # Gemini tool-calling agent
  skills/
    registry.py           # master list of all 35 tools
    runtime.py            # shared: background TTS announcer, output folder
    system_skills.py      # apps, volume, brightness, screenshot/record, power
    web_skills.py         # YouTube, Reddit, social media, Spotify
    research_skills.py    # Google-Search-grounded live info + summaries
    file_skills.py        # create/rename/move/search/delete + save content
    productivity_skills.py# timers, alarms, reminders, to-do, clipboard
    comms_skills.py       # WhatsApp + email composition
  web/                    # optional real-time dashboard (FastAPI)
    server.py             # API + WebSocket + static SPA
    events.py             # in-process pub/sub + JSON history store
    __main__.py           # python -m jarvis.web  (uvicorn on :8765)
    static/               # self-contained dashboard (index.html/css/js)
data/
  history.json            # rolling command history (seeded on first run)
```

## License

Released under the [MIT License](LICENSE) © 2026 Harshith.

## Contributing

Issues and pull requests are welcome. To add a skill, see **[Add a new skill](#add-a-new-skill)** above.
