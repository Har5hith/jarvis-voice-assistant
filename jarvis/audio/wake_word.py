"""Activation: how Jarvis knows you want to talk.

Modes (config: activation.mode):
  * wakeword -> say "Jarvis" (openWakeWord, ONNX). Beeps + prints on detect.
  * hotkey   -> press ENTER to talk.
  * text     -> type your command (great for testing the brain without voice).

wait() returns the typed text in 'text' mode, else None (voice comes next).
"""
import sys


class Activator:
    def __init__(self, cfg: dict):
        self.cfg = cfg
        act = cfg["activation"]
        self.mode = act["mode"]
        self.threshold = act.get("wakeword_threshold", 0.5)
        self.debug = act.get("debug_scores", False)
        self._ww = None
        if self.mode == "wakeword":
            self._init_wakeword()

    def _init_wakeword(self):
        try:
            import openwakeword.utils
            from openwakeword.model import Model
            openwakeword.utils.download_models()  # ensures ONNX models present
            self._ww = Model(
                wakeword_models=[self.cfg["activation"]["wakeword_model"]],
                inference_framework="onnx",
            )
            print("[activation] Wake word ready — say \"Hey Jarvis\".")
        except Exception as e:
            print(f"[warn] wake word unavailable ({e}); using hotkey mode.")
            self.mode = "hotkey"

    def wait(self):
        if self.mode == "text":
            return input("\n⌨️  You: ").strip()
        if self.mode == "wakeword" and self._ww is not None:
            self._wait_for_wakeword()
        else:
            input("\n[Press ENTER to talk] ")
        return None

    def _wait_for_wakeword(self):
        import sounddevice as sd
        try:
            import winsound
        except Exception:
            winsound = None

        sr, block = 16000, 1280  # 80 ms frames, as openWakeWord expects
        device = self.cfg.get("recorder", {}).get("input_device")
        print("😴 Waiting for wake word — say \"Hey Jarvis\"...", flush=True)

        with sd.InputStream(samplerate=sr, channels=1, dtype="int16",
                            blocksize=block, device=device) as stream:
            while True:
                data, _ = stream.read(block)
                scores = self._ww.predict(data[:, 0])
                top = max(scores.values()) if scores else 0.0
                if self.debug and top > 0.05:
                    sys.stdout.write(f"\r   wake score: {top:5.3f}   ")
                    sys.stdout.flush()
                if top >= self.threshold:
                    self._ww.reset()
                    if winsound:
                        try:
                            winsound.Beep(880, 150)
                        except Exception:
                            pass
                    print(f"\n🔵 Wake word detected! (score {top:.2f})", flush=True)
                    return
