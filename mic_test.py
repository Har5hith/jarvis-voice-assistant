"""Standalone microphone + speech-to-text diagnostic.

Run:  python mic_test.py
It lists your audio devices, records ~5 seconds while showing a live level
meter, then transcribes what you said. Use this to confirm the mic + Whisper
work before running the full assistant.
"""
import sys
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass
import numpy as np
import sounddevice as sd

from jarvis.config import load_config
from jarvis.audio.stt import STT

DUR = 5.0
BLOCK = 0.05


def main():
    cfg = load_config()
    sr = cfg["recorder"]["sample_rate"]
    device = cfg["recorder"].get("input_device")

    print("=" * 56)
    print("  🎤 MICROPHONE TEST")
    print("=" * 56)
    print("Default (input, output) device index:", sd.default.device)
    print("\nInput devices available:")
    for i, d in enumerate(sd.query_devices()):
        if d["max_input_channels"] > 0:
            mark = " <-- DEFAULT" if i == sd.default.device[0] else ""
            print(f"  [{i}] {d['name']}{mark}")

    print(f"\nUsing input_device={device} (from config). "
          f"Recording {DUR:.0f}s — SAY SOMETHING NOW (e.g. 'hello Jarvis, testing')...")
    frames, peak = [], 0.0
    blk = int(sr * BLOCK)
    with sd.InputStream(samplerate=sr, channels=1, dtype="float32", blocksize=blk, device=device) as s:
        for _ in range(int(DUR / BLOCK)):
            d, _ = s.read(blk)
            mono = d[:, 0]
            frames.append(mono.copy())
            rms = float(np.sqrt(np.mean(mono ** 2)))
            peak = max(peak, rms)
            bars = int(min(1.0, rms / 0.05) * 30)
            sys.stdout.write(f"\r  [{'█' * bars}{'·' * (30 - bars)}] {rms:6.4f}  ")
            sys.stdout.flush()
    print("\n")

    audio = np.concatenate(frames).astype("float32")
    print(f"Peak level: {peak:.4f}")
    if peak < 0.01:
        print("❌ Almost no signal. The wrong mic is likely default, or it's muted.")
        print("   Fix in Windows: Settings > System > Sound > Input.")
        return
    print("✓ Mic is picking up audio. Loading Whisper + transcribing...\n")

    text = STT(cfg).transcribe(audio)
    print("=" * 56)
    print(f'  TRANSCRIPT: "{text}"' if text else "  TRANSCRIPT: (empty — try speaking louder/closer)")
    print("=" * 56)


if __name__ == "__main__":
    main()
