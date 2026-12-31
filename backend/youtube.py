"""YouTube link validation. Only real YouTube video links ever reach yt-dlp."""

import re
from urllib.parse import parse_qs, urlparse

_HOSTS = {"youtube.com", "www.youtube.com", "m.youtube.com", "music.youtube.com"}
_VIDEO_ID = re.compile(r"^[A-Za-z0-9_-]{11}$")


def extract_video_id(raw: str) -> str | None:
    text = raw.strip()
    if not text:
        return None
    if not re.match(r"^https?://", text, re.IGNORECASE):
        text = f"https://{text}"
    try:
        url = urlparse(text)
    except ValueError:
        return None

    host = (url.hostname or "").lower()
    parts = [p for p in url.path.split("/") if p]
    candidate: str | None = None

    if host == "youtu.be":
        candidate = parts[0] if parts else None
    elif host in _HOSTS and parts:
        if parts[0] == "watch":
            candidate = (parse_qs(url.query).get("v") or [None])[0]
        elif parts[0] in {"shorts", "embed", "live"} and len(parts) > 1:
            candidate = parts[1]

    return candidate if candidate and _VIDEO_ID.match(candidate) else None


def canonical_url(video_id: str) -> str:
    return f"https://www.youtube.com/watch?v={video_id}"
