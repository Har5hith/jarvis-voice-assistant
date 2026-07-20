"""Text-to-speech via pyttsx3 (Windows SAPI voices — offline, zero setup).

Why a fresh engine per utterance:
pyttsx3's SAPI5 driver uses a COM run-loop that only survives cleanly for the
FIRST runAndWait(). Once another audio library (sounddevice/PortAudio, used by
the wake word + recorder) touches the sound device between utterances, reusing
the same engine makes every later say() silently produce no sound. Re-creating
the engine each call sidesteps that stale-state bug — the startup greeting AND
every command reply now speak. Cost is a few ms of init, negligible for voice.

Upgrade path: swap this class for Piper (natural, offline) or ElevenLabs
(cloud, best quality / voice cloning) without touching the rest of Jarvis.
"""
import re

import pyttsx3

# Hints for naming a voice's language from its display name, when the id
# doesn't carry a locale token. Keyed by ISO 639-1 code.
_LANG_NAME_HINTS = {
    "en": ("english",),
    "es": ("spanish", "español", "espanol"),
    "fr": ("french", "français", "francais"),
    "de": ("german", "deutsch"),
    "it": ("italian", "italiano"),
    "pt": ("portuguese", "português", "portugues"),
    "hi": ("hindi",),
    "ru": ("russian",),
    "zh": ("chinese", "mandarin"),
    "ja": ("japanese",),
    "ko": ("korean",),
    "ar": ("arabic",),
    "ta": ("tamil",),
    "te": ("telugu",),
    "nl": ("dutch",),
    "pl": ("polish",),
    "tr": ("turkish",),
}


def _voice_lang(voice) -> str:
    """Best-effort 2-letter ISO code for an installed SAPI voice, or ''.

    Microsoft voice ids embed a locale token like ``..._EN-US_ZIRA_...``; we
    read the language half. If that's missing we sniff the display name.
    """
    m = re.search(r"_([a-z]{2})-[a-z]{2}_", voice.id or "", re.I)
    if m:
        return m.group(1).lower()
    name = (voice.name or "").lower()
    for code, needles in _LANG_NAME_HINTS.items():
        if any(n in name for n in needles):
            return code
    return ""


class TTS:
    def __init__(self, cfg: dict):
        t = cfg["tts"]
        self.rate = t.get("rate", 190)
        self.voice_pref = t.get("voice")
        self.default_language = cfg["assistant"].get("language", "en")
        # Preferred/default voice id, plus a language -> voice_id map so we can
        # match the reply's language to an installed voice. Built once against a
        # throwaway engine so say() stays fast.
        self._voice_id = None
        self._voices_by_lang = {}
        self._warned = set()
        try:
            e = pyttsx3.init()
            voices = e.getProperty("voices")
            for v in voices:
                code = _voice_lang(v)
                if code and code not in self._voices_by_lang:
                    self._voices_by_lang[code] = v.id
                if self.voice_pref and self.voice_pref.lower() in (v.name or "").lower():
                    if self._voice_id is None:
                        self._voice_id = v.id
            if self.voice_pref and self._voice_id is None:
                print(f"[tts] voice '{self.voice_pref}' not found; using default.")
            e.stop()
            if self._voices_by_lang:
                print(f"[tts] voices for: {', '.join(sorted(self._voices_by_lang))}")
        except Exception as ex:
            print(f"[tts] init warning: {ex}")

    def _voice_for(self, lang):
        """Choose the best installed voice id for `lang` (None -> default)."""
        if lang:
            lang = lang.lower()
            # For the default language, honor the user's explicit voice pref.
            if lang == self.default_language and self._voice_id:
                return self._voice_id
            vid = self._voices_by_lang.get(lang)
            if vid:
                return vid
            if lang != self.default_language and lang not in self._warned:
                self._warned.add(lang)
                print(f"[tts] no installed voice for '{lang}'; using default. "
                      f"Add it via Windows Settings > Time & Language > "
                      f"Speech > Manage voices.")
        return self._voice_id  # may be None -> engine's default voice

    def say(self, text: str, lang: str = None):
        if not text:
            return
        voice_id = self._voice_for(lang)
        # Fresh engine every time — see module docstring.
        try:
            engine = pyttsx3.init()
            engine.setProperty("rate", self.rate)
            if voice_id:
                engine.setProperty("voice", voice_id)
            engine.say(text)
            engine.runAndWait()
            engine.stop()
        except Exception as ex:
            print(f"[tts] could not speak: {ex}")
