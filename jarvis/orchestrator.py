"""The main loop: activate -> listen -> transcribe -> reason -> act -> speak."""
from jarvis.audio.recorder import Recorder
from jarvis.audio.stt import detect_language, make_stt
from jarvis.audio.tts import TTS
from jarvis.audio.wake_word import Activator
from jarvis.llm.gemini_agent import GeminiAgent, RateLimitError
from jarvis.skills import file_skills, research_skills, system_skills
from jarvis.skills.registry import get_tools

# Optional web dashboard bridge. Completely fail-safe: if the web layer (or
# FastAPI) isn't installed, these become no-ops and the voice loop is unchanged.
try:
    from jarvis.web import events as _web
except Exception:  # pragma: no cover - web layer is optional
    class _web:  # type: ignore
        @staticmethod
        def publish_state(*a, **k):
            pass

        @staticmethod
        def record_turn(*a, **k):
            pass

SYSTEM_PROMPT = (
    "You are Jarvis, a capable voice assistant that controls a Windows 11 PC and helps "
    "with content creation and research. Your replies are spoken aloud, so keep them short "
    "and natural — usually one or two sentences.\n"
    "Use the provided tools to actually DO things: open/close apps, control volume, brightness, "
    "and media, take screenshots or screen-record, manage files/folders, set timers/alarms/"
    "reminders, manage a to-do list, open websites/YouTube/Reddit/social media, send WhatsApp "
    "messages, compose emails, and look up live info (news, weather, sports, summaries) with the "
    "'research' tool.\n"
    "You are also a content-creation assistant: when asked for reel scripts, captions, hashtags, "
    "YouTube descriptions, or ideas, WRITE them. For anything longer than a couple of sentences, "
    "call save_text_to_file to save it and just speak a short summary or the hook aloud.\n"
    "After acting, confirm briefly. If a request is truly ambiguous, ask one short clarifying "
    "question instead of guessing."
)

# Appended to the system prompt when assistant.multilingual is on.
MULTILINGUAL_RULE = (
    "\nLANGUAGE: The user may speak to you in any language. ALWAYS reply in the "
    "SAME language the user just used, phrased naturally and idiomatically for "
    "that language. Do not switch languages unless the user does."
)

EXIT_WORDS = {"exit", "quit", "goodbye", "bye", "shut down jarvis", "stop jarvis", "power off"}


class Jarvis:
    def __init__(self, cfg: dict):
        self.cfg = cfg
        self.name = cfg["assistant"]["name"]
        self.default_language = cfg["assistant"].get("language", "en")
        self.multilingual = bool(cfg["assistant"].get("multilingual", False))

        api_key = cfg["_gemini_api_key"]
        if not api_key:
            raise SystemExit(
                "Missing GEMINI_API_KEY.\n"
                "  1) Copy .env.example to .env\n"
                "  2) Add your key from https://aistudio.google.com/app/apikey"
            )

        # Wire safety flags + the research brain into the skills layer.
        safety = cfg.get("safety", {})
        system_skills.configure(allow_power=safety.get("allow_power_control", False))
        file_skills.configure(allow_delete=safety.get("allow_file_delete", False))
        research_skills.configure(api_key=api_key, model=cfg["llm"]["model"])

        print("Loading voice engine...")
        self.tts = TTS(cfg)
        self.stt = make_stt(cfg, api_key)
        self.recorder = Recorder(cfg)
        self.activator = Activator(cfg)
        system_prompt = SYSTEM_PROMPT + (MULTILINGUAL_RULE if self.multilingual else "")
        self.agent = GeminiAgent(
            api_key=api_key,
            model=cfg["llm"]["model"],
            tools=get_tools(),
            system_instruction=system_prompt,
            temperature=cfg["llm"].get("temperature", 0.6),
        )

    def run(self):
        print("=" * 56)
        print(f"  🤖 {self.name} is online")
        print(f"  Activation mode: {self.activator.mode}")
        print("  Say 'goodbye' or press Ctrl+C to quit.")
        print("=" * 56, flush=True)
        self.tts.say(f"{self.name} online. How can I help?")
        _web.publish_state("idle")

        while True:
            try:
                _web.publish_state("idle")
                typed = self.activator.wait()   # wake word / ENTER, or typed text

                if typed is not None:           # 'text' mode
                    text = typed
                    # No STT to report a language; sniff the script of the text.
                    lang = (detect_language(text) if self.multilingual else None) \
                        or self.default_language
                else:
                    _web.publish_state("listening")
                    audio = self.recorder.record()
                    if len(audio) == 0:
                        continue
                    print("🧠 Transcribing...", flush=True)
                    _web.publish_state("transcribing")
                    text = self.stt.transcribe(audio)
                    lang = getattr(self.stt, "last_language", None) or self.default_language

                if not text:
                    print("  (Sorry, I couldn't make out any words.)", flush=True)
                    self.tts.say("I didn't catch that.")
                    continue

                # >>> what you said, front and center <<<
                print(f'\n🗣️  YOU SAID: "{text}"', flush=True)

                if text.strip().lower().rstrip(".!?") in EXIT_WORDS:
                    self.tts.say("Goodbye.")
                    break

                print("💬 Thinking...", flush=True)
                _web.publish_state("thinking")
                reply = self.agent.send(text)
                print(f"🤖 {self.name.upper()}: {reply}\n", flush=True)
                # Speak in the reply's own language (the model matches the user);
                # fall back to the detected input language if script sniffing helps.
                _web.publish_state("speaking", reply)
                _web.record_turn(text, reply)
                self.tts.say(reply, lang=detect_language(reply) or lang)
                _web.publish_state("idle")

            except KeyboardInterrupt:
                print("\nShutting down.", flush=True)
                self.tts.say("Goodbye.")
                break
            except RateLimitError as e:  # Gemini quota — say something useful
                if e.daily:
                    print(f"\n⛔ Gemini free-tier DAILY quota exhausted for "
                          f"'{self.cfg['llm']['model']}'. Resets at midnight Pacific. "
                          f"Switch model in config.yaml or enable billing.\n   {e}",
                          flush=True)
                    self.tts.say("I've used up my Gemini requests for today. "
                                 "Try again tomorrow, or switch to a model with more free usage.")
                else:
                    wait = f" in about {int(e.retry_after)} seconds" if e.retry_after else " shortly"
                    print(f"\n⏳ Gemini rate limited.{('  retry' + wait) if e.retry_after else ''}\n   {e}",
                          flush=True)
                    self.tts.say(f"I'm being rate limited. Please try again{wait}.")
            except Exception as e:  # never let one bad turn kill the assistant
                import traceback
                traceback.print_exc()
                self.tts.say("Sorry, I ran into a problem.")
