"""Live-information brain: one tool backed by Gemini + Google Search grounding.

This single `research` tool covers a huge surface — news, weather, sports,
facts, trending topics, and summarizing articles/videos (pass the URL) —
without maintaining a dozen scrapers or API keys. It runs as a SEPARATE
Gemini call because Google-Search grounding can't be mixed with the main
agent's function tools in one request.
"""
from google import genai
from google.genai import types

_client = None
_model = "gemini-2.5-flash"

_GROUNDED_SYSTEM = (
    "You answer for a voice assistant. Reply concisely for text-to-speech: "
    "2-4 short sentences, or a brief spoken list for headlines. "
    "No markdown, no asterisks, and don't read out raw URLs. "
    "Reply in the same language as the user's query."
)


def configure(api_key: str, model: str):
    global _client, _model
    _client = genai.Client(api_key=api_key)
    _model = model


def research(query: str) -> str:
    """Look up live information on the internet using Google Search.

    Use this for anything current or factual: news by category, weather,
    sports scores, stock prices, 'what's trending', general questions, and
    summarizing a web article, Reddit thread, or YouTube video (pass its URL).

    Args:
        query: The question or task, e.g. 'top tech news today',
            'weather in Mumbai', 'summarize https://youtu.be/abc123',
            "what's trending on r/technology".
    """
    if _client is None:
        return "Research isn't configured yet."
    try:
        resp = _client.models.generate_content(
            model=_model,
            contents=query,
            config=types.GenerateContentConfig(
                tools=[types.Tool(google_search=types.GoogleSearch())],
                system_instruction=_GROUNDED_SYSTEM,
                thinking_config=types.ThinkingConfig(thinking_budget=0),
            ),
        )
        return (resp.text or "").strip() or "I couldn't find anything on that."
    except Exception as e:
        return f"I couldn't complete that search: {e}"
