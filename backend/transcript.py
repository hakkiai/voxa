"""Turn a video's YouTube captions into the script we dub.

We use captions instead of speech-to-text because the LLM API only offers chat
models. Human-made captions are preferred; auto-generated ones are the fallback.
"""

import re
from dataclasses import dataclass

import httpx

from errors import MediaError

# Lines are merged into chunks of roughly this size so each one reads and sounds like a sentence or two.
_MAX_CHUNK_SECONDS = 8.0
_MAX_CHUNK_CHARS = 220
_NOISE = re.compile(r"^\[.*\]$|^\(.*\)$")  # [Music], (applause)


@dataclass
class Segment:
    start: float  # seconds
    end: float
    text: str


def _json3_url(tracks: list[dict]) -> str | None:
    for track in tracks:
        if track.get("ext") == "json3" and track.get("url"):
            return track["url"]
    return None


def _find_caption_url(info: dict) -> str | None:
    manual = {k: v for k, v in (info.get("subtitles") or {}).items() if k != "live_chat"}

    # Human-made captions first: English or Hindi, then anything.
    for wanted in ("en", "hi"):
        for key, tracks in manual.items():
            if key == wanted or key.startswith(f"{wanted}-"):
                if url := _json3_url(tracks):
                    return url
    for tracks in manual.values():
        if url := _json3_url(tracks):
            return url

    # Auto-generated captions in the video's own language ("-orig"), never a machine translation if avoidable.
    auto = info.get("automatic_captions") or {}
    candidates = [key for key in auto if key.endswith("-orig")]
    if info.get("language"):
        candidates.append(info["language"])
    candidates.append("en")
    for key in candidates:
        if url := _json3_url(auto.get(key, [])):
            return url
    return None


def _group(raw: list[Segment]) -> list[Segment]:
    groups: list[Segment] = []
    current: Segment | None = None
    for segment in raw:
        fits = (
            current is not None
            and segment.end - current.start <= _MAX_CHUNK_SECONDS
            and len(current.text) + len(segment.text) + 1 <= _MAX_CHUNK_CHARS
        )
        if current is not None and fits:
            current.text = f"{current.text} {segment.text}"
            current.end = max(current.end, segment.end)
        else:
            if current is not None:
                groups.append(current)
            current = Segment(segment.start, segment.end, segment.text)
    if current is not None:
        groups.append(current)
    return groups


def load_segments(info: dict) -> list[Segment]:
    """Fetch and tidy the captions for a video (yt-dlp `info` dict)."""
    url = _find_caption_url(info)
    if not url:
        raise MediaError("This video has no captions, so it can't be dubbed yet.")

    try:
        response = httpx.get(url, timeout=30.0, follow_redirects=True)
        response.raise_for_status()
        events = response.json().get("events", [])
    except (httpx.HTTPError, ValueError) as error:
        raise MediaError("Couldn't read this video's captions.") from error

    raw: list[Segment] = []
    for event in events:
        pieces = event.get("segs")
        if not pieces:
            continue
        text = "".join(piece.get("utf8", "") for piece in pieces).replace("\n", " ")
        text = re.sub(r"^\s*>>\s*", "", text).strip()
        if not text or _NOISE.match(text):
            continue
        start = event.get("tStartMs", 0) / 1000
        raw.append(Segment(start, start + event.get("dDurationMs", 0) / 1000, text))

    segments = _group(raw)
    if not segments:
        raise MediaError("This video's captions are empty, so it can't be dubbed.")
    return segments
