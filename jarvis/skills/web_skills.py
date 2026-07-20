"""Browser / web / social-media 'open' skills.

These reliably OPEN things (sites, searches, profiles, videos). Automated
in-page actions (like/comment/follow/post/read-DMs) are Phase 3 and need a
logged-in Playwright browser — see the roadmap in README.
"""
import urllib.parse
import webbrowser


def _q(text: str) -> str:
    return urllib.parse.quote(text.strip())


def open_youtube(query: str) -> str:
    """Open YouTube — search for a video/channel, or open a channel/video.

    Args:
        query: What to find, e.g. 'lofi hip hop', 'MKBHD channel',
            or a full youtube.com/youtu.be URL.
    """
    q = query.strip()
    if "youtube.com" in q or "youtu.be" in q:
        url = q if q.startswith("http") else "https://" + q
    else:
        url = "https://www.youtube.com/results?search_query=" + _q(q)
    webbrowser.open(url)
    return f"Opening YouTube for {query}."


def open_reddit(subreddit_or_query: str) -> str:
    """Open Reddit — a subreddit, a search, or a thread URL.

    Args:
        subreddit_or_query: e.g. 'technology' (opens r/technology),
            'best gaming laptop' (search), or a full reddit.com URL.
    """
    q = subreddit_or_query.strip().lstrip("/")
    if "reddit.com" in q:
        url = q if q.startswith("http") else "https://" + q
    elif q.lower().startswith("r/"):
        url = "https://www.reddit.com/" + q
    elif " " not in q:
        url = "https://www.reddit.com/r/" + q
    else:
        url = "https://www.reddit.com/search/?q=" + _q(q)
    webbrowser.open(url)
    return f"Opening Reddit for {subreddit_or_query}."


_SOCIAL = {
    "instagram": "https://www.instagram.com/",
    "twitter": "https://twitter.com/", "x": "https://twitter.com/",
    "youtube": "https://www.youtube.com/",
    "facebook": "https://www.facebook.com/",
    "linkedin": "https://www.linkedin.com/",
    "reddit": "https://www.reddit.com/",
    "tiktok": "https://www.tiktok.com/",
}


def open_social_media(platform: str, profile: str = "") -> str:
    """Open a social media site, optionally to a specific profile/handle.

    Args:
        platform: 'instagram', 'twitter', 'youtube', 'facebook',
            'linkedin', 'reddit', or 'tiktok'.
        profile: Optional username/handle to open directly (no '@').
    """
    base = _SOCIAL.get(platform.strip().lower())
    if not base:
        return f"I don't have a link for {platform}."
    handle = profile.strip().lstrip("@")
    url = base + handle if handle else base
    webbrowser.open(url)
    who = f" ({handle})" if handle else ""
    return f"Opening {platform}{who}."


def play_spotify(query: str) -> str:
    """Open Spotify to a song, artist, or playlist search.

    Note: full one-word 'play this exact song' autoplay arrives in Phase 3
    with the Spotify API. For now this opens the search so you can hit play,
    and you can then say 'play' to start it.

    Args:
        query: Song, artist, or playlist, e.g. 'Blinding Lights' or 'lofi beats'.
    """
    q = query.strip()
    try:
        webbrowser.open("spotify:search:" + _q(q))  # desktop app
    except Exception:
        pass
    webbrowser.open("https://open.spotify.com/search/" + _q(q))
    return f"Searching Spotify for {query}."
