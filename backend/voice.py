"""Speak the Hinglish lines and lay them out on a timeline that matches the video."""

import array
import asyncio
import subprocess
import wave
from pathlib import Path

import edge_tts

from config import settings
from errors import MediaError
from media import FFMPEG
from transcript import Segment

SAMPLE_RATE = 24000
_MAX_SPEEDUP = 1.5  # never rush a line faster than this; it starts to sound unnatural


async def _speak(text: str, path: Path, semaphore: asyncio.Semaphore) -> None:
    async with semaphore:
        for attempt in range(3):
            try:
                await edge_tts.Communicate(text, settings.tts_voice).save(str(path))
                return
            except Exception as error:
                if attempt == 2:
                    raise MediaError("The speech service failed. Please try again.") from error
                await asyncio.sleep(1.5)


def _to_wav(source: Path, target: Path, tempo: float) -> None:
    filters = ["-filter:a", f"atempo={tempo:.3f}"] if tempo > 1.01 else []
    result = subprocess.run(
        [FFMPEG, "-y", "-hide_banner", "-loglevel", "error", "-i", str(source), *filters,
         "-ac", "1", "-ar", str(SAMPLE_RATE), "-sample_fmt", "s16", str(target)],
        capture_output=True,
    )
    if result.returncode != 0:
        raise MediaError("Processing the dubbed speech failed.")


def _duration(path: Path) -> float:
    with wave.open(str(path), "rb") as handle:
        return handle.getnframes() / handle.getframerate()


def _build_track(clips: list[tuple[float, Path]], total_seconds: float, output: Path) -> None:
    """Place each spoken clip at its start time (or right after the previous one if it ran long)."""
    with wave.open(str(output), "wb") as out:
        out.setnchannels(1)
        out.setsampwidth(2)
        out.setframerate(SAMPLE_RATE)
        written = 0  # samples
        for start, clip in clips:
            wanted = int(start * SAMPLE_RATE)
            if wanted > written:
                out.writeframes(array.array("h", bytes(2 * (wanted - written))).tobytes())
                written = wanted
            with wave.open(str(clip), "rb") as handle:
                frames = handle.readframes(handle.getnframes())
            out.writeframes(frames)
            written += len(frames) // 2
        tail = int(total_seconds * SAMPLE_RATE) - written
        if tail > 0:
            out.writeframes(bytes(2 * tail))


async def speak_segments(
    segments: list[Segment], lines: list[str], total_seconds: float, job_dir: Path
) -> Path:
    """Return a WAV file with the whole Hinglish voice-over, timed to the video."""
    work = job_dir / "voice"
    work.mkdir(exist_ok=True)

    semaphore = asyncio.Semaphore(5)
    spoken = [work / f"{i}.mp3" for i in range(len(lines))]
    await asyncio.gather(*(_speak(line, path, semaphore) for line, path in zip(lines, spoken) if line.strip()))

    def assemble() -> Path:
        clips: list[tuple[float, Path]] = []
        for index, (segment, line) in enumerate(zip(segments, lines)):
            if not line.strip():
                continue
            raw = work / f"{index}.wav"
            _to_wav(spoken[index], raw, 1.0)
            # Time available: until the next line begins (or this one ends, for the last line).
            next_start = segments[index + 1].start if index + 1 < len(segments) else segment.end
            slot = max(next_start - segment.start, 1.0)
            length = _duration(raw)
            if length > slot:
                fitted = work / f"{index}-fit.wav"
                _to_wav(spoken[index], fitted, min(length / slot, _MAX_SPEEDUP))
                raw = fitted
            clips.append((segment.start, raw))

        output = job_dir / "dubbed.wav"
        _build_track(clips, total_seconds, output)
        return output

    return await asyncio.to_thread(assemble)
