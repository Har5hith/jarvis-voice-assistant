"""The reasoning brain: Gemini with automatic tool-calling.

We hand Gemini plain Python functions as tools. The SDK reads their type
hints + docstrings to build the schema, decides which to call, executes
them, feeds the results back, and returns the final spoken reply — a full
agent loop, handled for us. Chat history is retained for context.
"""
import re
import time

from google import genai
from google.genai import types
from google.genai.errors import ClientError, ServerError


class RateLimitError(Exception):
    """Gemini returned 429 (quota/rate limit) and retries didn't clear it.

    `retry_after` is seconds to wait if the API told us; `daily` is True when
    it looks like the free-tier PER-DAY cap (waiting won't help — the quota
    resets at midnight Pacific, or switch model / enable billing)."""
    def __init__(self, message, retry_after=None, daily=False):
        super().__init__(message)
        self.retry_after = retry_after
        self.daily = daily


def _parse_429(err: ClientError):
    """Pull the retry delay + whether it's the per-day cap out of a 429."""
    text = str(err)
    retry_after = None
    m = re.search(r"retry in ([\d.]+)s", text) or re.search(r"'retryDelay': '(\d+)s'", text)
    if m:
        retry_after = float(m.group(1))
    daily = "PerDay" in text or "requests per day" in text or "_free_tier_requests" in text
    return retry_after, daily


class GeminiAgent:
    def __init__(self, api_key, model, tools, system_instruction, temperature=0.6):
        self.client = genai.Client(api_key=api_key)
        self.chat = self.client.chats.create(
            model=model,
            config=types.GenerateContentConfig(
                system_instruction=system_instruction,
                tools=tools,               # list of Python callables (our skills)
                temperature=temperature,
                # Thinking OFF: with a large tool set, gemini-2.5-flash's thinking
                # mode can spend its whole output budget on thoughts and return an
                # empty reply. Disabling it also cuts latency + token cost, which is
                # exactly what a fast voice command-router wants.
                thinking_config=types.ThinkingConfig(thinking_budget=0),
            ),
        )

    def send(self, text: str) -> str:
        # Auto-retry short (per-minute) rate limits and transient 5xx "model
        # busy" errors; surface a clean, typed error for the per-day cap so the
        # orchestrator can say something useful.
        last_server_err = None
        for attempt in range(3):
            try:
                resp = self.chat.send_message(text)
                return (resp.text or "").strip() or "Done."
            except ClientError as e:
                if getattr(e, "code", None) != 429 and "429" not in str(e):
                    raise
                retry_after, daily = _parse_429(e)
                # Only auto-wait for brief per-minute limits, never the daily cap.
                if not daily and attempt < 2 and retry_after and retry_after <= 15:
                    print(f"[gemini] rate limited; retrying in {retry_after:.0f}s...", flush=True)
                    time.sleep(retry_after + 0.5)
                    continue
                raise RateLimitError(str(e), retry_after=retry_after, daily=daily)
            except ServerError as e:
                # 500/503: transient overload. Back off briefly and retry.
                last_server_err = e
                if attempt < 2:
                    delay = 1.5 * (attempt + 1)
                    print(f"[gemini] model busy ({getattr(e, 'code', '5xx')}); "
                          f"retrying in {delay:.0f}s...", flush=True)
                    time.sleep(delay)
                    continue
                raise RateLimitError(
                    "The model is busy right now.", retry_after=None, daily=False
                ) from last_server_err
        # Exhausted retries.
        raise RateLimitError("Gemini rate limit persisted after retry.")
