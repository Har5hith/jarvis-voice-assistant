"""Loads config.yaml + secrets from .env into a single dict."""
import os
from pathlib import Path

import yaml
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent


def _opens_at(device_index: int, sr: int = 16000) -> bool:
    """True if this device can actually open a mono stream at `sr`."""
    import sounddevice as sd
    try:
        with sd.InputStream(samplerate=sr, channels=1, dtype="int16",
                            blocksize=1280, device=device_index):
            return True
    except Exception:
        return False


def resolve_input_device(configured, sr: int = 16000):
    """Turn the configured mic (int index, name substring, or null) into a
    device index that ACTUALLY opens at `sr` mono.

    Device indices shift whenever a Bluetooth/USB audio device connects or
    disconnects, so a hardcoded number goes stale. We validate it and, if it
    no longer works, auto-pick the first working input mic — preferring the
    built-in Intel array over unreliable Bluetooth earbud mics.
    """
    import sounddevice as sd

    devices = sd.query_devices()
    inputs = [i for i, d in enumerate(devices) if d["max_input_channels"] > 0]

    # 1) Configured as a valid, working index? Keep it.
    if isinstance(configured, int) and configured in inputs and _opens_at(configured, sr):
        return configured

    # 2) Build the preference order: explicit name substring first (if the
    #    user configured one), then the built-in array, then anything.
    prefs = []
    if isinstance(configured, str) and configured.strip():
        prefs.append(configured.strip().lower())
    prefs += ["microphone array (intel", "intel", "microphone array", "microphone"]

    stale_index = isinstance(configured, int)  # a number that no longer works
    for needle in prefs:
        for i in inputs:
            if needle in devices[i]["name"].lower() and _opens_at(i, sr):
                name = devices[i]["name"].strip()
                if stale_index:
                    print(f"[audio] input_device {configured} no longer valid; "
                          f"using device {i} ({name}).", flush=True)
                else:
                    print(f"[audio] mic: device {i} ({name}).", flush=True)
                return i

    # 3) Last resort: any input that opens, else the system default (None).
    for i in inputs:
        if _opens_at(i, sr):
            print(f"[audio] falling back to input device {i} "
                  f"({devices[i]['name'].strip()}).", flush=True)
            return i
    print("[audio] no 16 kHz-capable mic found; using system default.", flush=True)
    return None


def load_config() -> dict:
    load_dotenv(ROOT / ".env")
    with open(ROOT / "config.yaml", "r", encoding="utf-8") as f:
        cfg = yaml.safe_load(f)
    # Secrets never live in config.yaml — pull them from the environment.
    cfg["_gemini_api_key"] = os.getenv("GEMINI_API_KEY", "").strip()

    # Validate / auto-heal the microphone selection (indices go stale when
    # Bluetooth/USB audio devices come and go).
    rec = cfg.setdefault("recorder", {})
    rec["input_device"] = resolve_input_device(
        rec.get("input_device"), rec.get("sample_rate", 16000)
    )
    return cfg
