"""Microphone capture with auto-calibrating VAD + a live level meter.

On every turn it briefly samples the room's noise floor, sets the trigger
above it, then shows a real-time meter so you can SEE your voice registering.
Stops shortly after you finish speaking.
"""
import sys

import numpy as np
import sounddevice as sd

BLOCK_SECONDS = 0.05  # 50 ms blocks — responsive meter + VAD


class Recorder:
    def __init__(self, cfg: dict):
        r = cfg["recorder"]
        self.sr = r["sample_rate"]
        self.device = r.get("input_device")   # None = system default
        self.base_threshold = r.get("silence_threshold", 0.010)
        self.silence_blocks = int(r["silence_duration"] / BLOCK_SECONDS)
        self.max_blocks = int(r["max_duration"] / BLOCK_SECONDS)
        self.block = int(self.sr * BLOCK_SECONDS)
        self.min_speech_blocks = int(0.3 / BLOCK_SECONDS)  # need >=0.3s of speech

    @staticmethod
    def _meter(rms: float, thr: float) -> str:
        level = min(1.0, rms / max(thr * 4, 1e-6))
        bars = int(level * 22)
        state = "🔴 SPEAKING" if rms > thr else "          "
        return f"[{'█' * bars}{'·' * (22 - bars)}] {rms:6.4f} {state}"

    def record(self) -> np.ndarray:
        with sd.InputStream(samplerate=self.sr, channels=1, dtype="float32",
                            blocksize=self.block, device=self.device) as stream:
            # 1) calibrate to ambient noise (~0.4s)
            amb = []
            for _ in range(int(0.4 / BLOCK_SECONDS)):
                d, _ = stream.read(self.block)
                amb.append(float(np.sqrt(np.mean(d[:, 0] ** 2))))
            ambient = float(np.mean(amb)) if amb else 0.0
            threshold = max(self.base_threshold, ambient * 2.5)

            print(f"🎤 Listening — speak now.  (noise floor {ambient:.4f}, "
                  f"trigger {threshold:.4f})", flush=True)

            # 2) record until speech then trailing silence
            frames, started, silent, speech = [], False, 0, 0
            for _ in range(self.max_blocks):
                d, _ = stream.read(self.block)
                mono = d[:, 0]
                frames.append(mono.copy())
                rms = float(np.sqrt(np.mean(mono ** 2)))
                sys.stdout.write("\r  " + self._meter(rms, threshold) + "  ")
                sys.stdout.flush()
                if rms > threshold:
                    started, speech, silent = True, speech + 1, 0
                elif started:
                    silent += 1
                    if silent >= self.silence_blocks and speech >= self.min_speech_blocks:
                        break
            print("", flush=True)

        if not started or speech < self.min_speech_blocks:
            print("  ⚠️  No speech detected. Is the right microphone set as default "
                  "and unmuted? (See mic_test.py)", flush=True)
            return np.zeros(0, dtype="float32")

        audio = np.concatenate(frames).astype("float32")
        print(f"  ✓ Captured {len(audio) / self.sr:.1f}s of audio.", flush=True)
        return audio
