"""Speak the Hinglish lines with natural neural voices.

Uses Microsoft Edge's free neural voices (the same engine as Azure Speech). The default
catalog leads with Microsoft's "Multilingual" conversational voices, the ones behind
Copilot's voice mode: they switch between English and Hindi mid-sentence in one consistent,
human-sounding voice, which is exactly what Hinglish needs.

Each line is a whole sentence and is spoken in one request, so the intonation flows like a
person talking. Clips are cached by voice and text, so retries and repeat dubs are instant.
"""

import asyncio
import logging
import random
import re
from dataclasses import dataclass
from pathlib import Path

import edge_tts

import cache
from config import settings
from errors import MediaError
from scheduling import PriorityLimiter

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class Voice:
    id: str
    name: str
    description: str
    gender: str


VOICES = [
    Voice("en-US-BrianMultilingualNeural", "Brian", "Relaxed, conversational", "male"),
    Voice("en-US-AndrewMultilingualNeural", "Andrew", "Warm, confident", "male"),
    Voice("en-US-AvaMultilingualNeural", "Ava", "Expressive, friendly", "female"),
    Voice("en-US-EmmaMultilingualNeural", "Emma", "Bright, cheerful", "female"),
    Voice("en-IN-NeerjaExpressiveNeural", "Neerja", "Indian accent, expressive", "female"),
    Voice("en-IN-PrabhatNeural", "Prabhat", "Indian accent", "male"),
    Voice("hi-IN-MadhurNeural", "Madhur", "Hindi-first, formal", "male"),
    Voice("hi-IN-SwaraNeural", "Swara", "Hindi-first, formal", "female"),
]
VOICE_IDS = {voice.id for voice in VOICES}

PREVIEW_TEXT = "तो basically, this is how your video is going to sound. Pretty natural, है ना?"

# Edge returns 24 kHz, 48 kbit/s constant-bitrate MP3: 6000 bytes per second of audio.
_MP3_BYTES_PER_SECOND = 6000
_ATTEMPTS = 5
# A long video shouldn't be lost over one stubborn line, but if this share of a chunk can't
# be spoken the service is clearly refusing us, so stop with a clear message.
_MAX_FAILED_SHARE = 0.25

_limiter = PriorityLimiter(settings.tts_concurrency)


@dataclass
class Clip:
    path: Path
    duration: float  # seconds, at natural speed


class SpeechError(Exception):
    pass


def _prepare_text(text: str) -> str:
    text = re.sub(r"\s+", " ", text).strip()
    # A full stop gives the sentence its natural falling ending instead of trailing off.
    if text and not re.search(r"[.?!।…,:;]$", text):
        text += "."
    return text


async def speak(text: str, voice: str, priority: tuple) -> Clip:
    """Speak one line. Raises SpeechError if the service keeps refusing it."""
    text = _prepare_text(text)
    target = cache.path("tts", cache.key("tts", voice, text), ".mp3")
    if target.exists() and target.stat().st_size > 0:
        return Clip(target, target.stat().st_size / _MP3_BYTES_PER_SECOND)

    last_error: Exception | None = None
    for attempt in range(_ATTEMPTS):
        if attempt:
            # Back off outside the slot so other lines keep flowing meanwhile.
            await asyncio.sleep(min(2**attempt, 10) + random.random())
        try:
            async with _limiter.slot(priority):
                audio = bytearray()
                async for message in edge_tts.Communicate(text, voice).stream():
                    if message["type"] == "audio":
                        audio += message["data"]
        except Exception as error:
            last_error = error
            _limiter.throttled()
            continue
        if audio:
            _limiter.succeeded()
            cache.write_atomic(target, bytes(audio))
            return Clip(target, len(audio) / _MP3_BYTES_PER_SECOND)
    raise SpeechError(str(last_error or "no audio"))


async def speak_lines(lines: list[str], voice: str, priority: tuple) -> list[Clip | None]:
    """Speak every line of a chunk. A line that fails is left silent (None)."""

    async def one(line: str) -> Clip | None:
        if not line.strip():
            return None
        try:
            return await speak(line, voice, priority)
        except SpeechError as error:
            logger.warning("Speech failed for a line, leaving it silent: %s", error)
            return None

    clips = await asyncio.gather(*(one(line) for line in lines))
    wanted = sum(1 for line in lines if line.strip())
    failed = sum(1 for line, clip in zip(lines, clips) if line.strip() and clip is None)
    if wanted and failed > wanted * _MAX_FAILED_SHARE:
        raise MediaError("The voice service is limiting requests right now. Please try again in a few minutes.")
    return clips


async def preview(voice: str) -> Path:
    clip = await speak(PREVIEW_TEXT, voice, priority=(-1,))
    return clip.path
