"""Turn a video's YouTube captions into the sentence-sized units we dub.

We use captions instead of speech-to-text because the LLM API only offers chat models.
Human-made captions are preferred; YouTube's speech recognition is the fallback.

Each unit is roughly one spoken thought (a sentence, or a phrase between pauses). Speaking
whole thoughts, instead of caption fragments cut at arbitrary points, is what makes the
voice-over sound natural rather than read out piece by piece.
"""

import re
from dataclasses import dataclass

import httpx

from errors import MediaError

_NOISE = re.compile(r"^[\[(].*[\])]$")  # [Music], (applause)
_SENTENCE_END = re.compile(r"[.?!…][\"')\]]*$")

_PAUSE_SECONDS = 0.6  # a silence this long usually separates two thoughts
_MIN_UNIT_SECONDS = 1.5  # don't split on a pause before this much speech
_SENTENCE_MIN_SECONDS = 2.5  # don't end a unit on a full stop before this much speech
_MAX_UNIT_SECONDS = 15.0
_MAX_UNIT_CHARS = 300
_FRAGMENT_WORDS = 2  # a leftover this short ("assistance.") belongs to the sentence before it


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
    language = (info.get("language") or "").split("-")[0].lower()
    manual = {k: v for k, v in (info.get("subtitles") or {}).items() if k != "live_chat"}

    # Human-made captions: the video's own language, then English or Hindi, then anything.
    for wanted in dict.fromkeys(filter(None, (language, "en", "hi"))):
        for key, tracks in manual.items():
            if key == wanted or key.startswith(f"{wanted}-"):
                if url := _json3_url(tracks):
                    return url
    for tracks in manual.values():
        if url := _json3_url(tracks):
            return url

    # Speech recognition in the video's own language. YouTube also lists "<lang>-orig" tracks
    # for every language it auto-dubs into, so only the spoken language is the real transcript.
    auto = info.get("automatic_captions") or {}
    candidates = [f"{language}-orig", language] if language else []
    candidates += ["en-orig", "en"]
    for key in dict.fromkeys(candidates):
        if url := _json3_url(auto.get(key, [])):
            return url
    for key, tracks in auto.items():
        if key.endswith("-orig") and (url := _json3_url(tracks)):
            return url
    return None


def _clean(text: str) -> str:
    return re.sub(r"\s+", " ", text.replace("\n", " ")).strip()


def _tokens(events: list[dict]) -> list[list]:
    """Return [start, end, text, new_speaker] pieces in time order.

    Speech-recognition captions carry a time for every word; human-made captions only per
    phrase. Either way we get the finest timing available.
    """
    tokens: list[list] = []
    for event in events:
        pieces = event.get("segs")
        if not pieces:
            continue
        start = event.get("tStartMs", 0) / 1000
        end = start + event.get("dDurationMs", 0) / 1000
        word_timed = any("tOffsetMs" in piece for piece in pieces[1:])
        if not word_timed:
            pieces = [{"utf8": "".join(piece.get("utf8", "") for piece in pieces)}]
        for piece in pieces:
            text = _clean(piece.get("utf8", ""))
            new_speaker = text.startswith(">>")
            text = text.lstrip(">").strip()
            if not text or _NOISE.match(text):
                continue
            at = start + piece.get("tOffsetMs", 0) / 1000
            tokens.append([at, None if word_timed else end, text, new_speaker])

    tokens.sort(key=lambda token: token[0])
    for index, token in enumerate(tokens):
        following = tokens[index + 1][0] if index + 1 < len(tokens) else None
        if token[1] is None:
            # Words have no end time: assume they last until the next word, within reason.
            token[1] = token[0] + 0.25 + 0.06 * len(token[2])
        if following is not None and following > token[0]:
            # Rolling captions overlap on screen; speech ends when the next piece starts.
            token[1] = min(token[1], following)
    return tokens


def _group(tokens: list[list]) -> list[Segment]:
    units: list[Segment] = []
    current: Segment | None = None
    for start, end, text, new_speaker in tokens:
        if current is not None:
            length = current.end - current.start
            boundary = (
                new_speaker
                or (start - current.end >= _PAUSE_SECONDS and length >= _MIN_UNIT_SECONDS)
                or (_SENTENCE_END.search(current.text) and length >= _SENTENCE_MIN_SECONDS)
                or end - current.start > _MAX_UNIT_SECONDS
                or len(current.text) + len(text) + 1 > _MAX_UNIT_CHARS
            )
            if not boundary:
                current.text = f"{current.text} {text}"
                current.end = max(current.end, end)
                continue
            units.append(current)
        current = Segment(start, end, text)
    if current is not None:
        units.append(current)

    # Fold tiny leftovers that only exist because a limit cut a sentence just before its end.
    merged: list[Segment] = []
    for unit in units:
        previous = merged[-1] if merged else None
        if (
            previous is not None
            and len(unit.text.split()) <= _FRAGMENT_WORDS
            and unit.start - previous.end < _PAUSE_SECONDS
            and not _SENTENCE_END.search(previous.text)
        ):
            previous.text = f"{previous.text} {unit.text}"
            previous.end = max(previous.end, unit.end)
        else:
            merged.append(unit)
    return merged


def load_segments(info: dict) -> list[Segment]:
    """Fetch the captions for a video (yt-dlp `info` dict) as sentence-sized units."""
    url = _find_caption_url(info)
    if not url:
        raise MediaError("This video has no captions, so it can't be dubbed yet.")

    try:
        response = httpx.get(url, timeout=30.0, follow_redirects=True)
        response.raise_for_status()
        events = response.json().get("events", [])
    except (httpx.HTTPError, ValueError) as error:
        raise MediaError("Couldn't read this video's captions.") from error

    units = _group(_tokens(events))
    if not units:
        raise MediaError("This video's captions are empty, so it can't be dubbed.")
    return units
