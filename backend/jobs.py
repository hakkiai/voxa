"""Background dubbing jobs, run as a stream of one-minute chunks.

  1. Look the video up, read its captions as sentence units and read the video's fragment index.
  2. Split the timeline into ~60 s chunks that start on keyframes.
  3. Prepare chunks ahead of the viewer, several at once: each chunk's fragments download while
     its sentences are translated and voiced. Shared limiters always serve the earliest chunk
     first, so the next minute of playback is never stuck behind work for later minutes.
  4. Publish chunks strictly in order: place every voice line on one continuous timeline (a line
     that runs past a chunk edge carries into the next chunk), render the chunk with a single
     FFmpeg call and append its segments to the live playlist the browser is streaming.
  5. Once every chunk is published, join them into an MP4 for downloading.
"""

import asyncio
import itertools
import logging
import shutil
import time
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal

import httpx

from config import settings
from errors import MediaError
from media import (
    HlsSegment,
    PlacedClip,
    StreamIndex,
    build_download,
    fetch_fragments,
    fetch_info,
    fetch_window,
    load_index,
    remote_input,
    render_chunk,
    streams,
    target_duration,
)
from scheduling import PriorityLimiter
from transcript import Segment, load_segments
from translate import translate_segments
from voice import Clip, speak_lines
from youtube import canonical_url

logger = logging.getLogger(__name__)

Stage = Literal[
    "queued",
    "downloading",  # looking the video up and reading its captions
    "translating",  # first chunk only: everything before playback can start
    "speaking",
    "rendering",
    "streaming",  # playback has started; later chunks are still being dubbed
    "finishing",  # building the downloadable MP4
    "done",
    "failed",
]

# How a voice line is fitted to its slot. A line may run a little into the next one's time;
# beyond that it is sped up slightly, and only noticeably when the voice has fallen behind.
_MAX_LAG = 0.8
_MAX_TEMPO = 1.2
_CATCH_UP_LAG = 2.0
_CATCH_UP_TEMPO = 1.35
_GAP = 0.15  # breathing room between consecutive lines

_job_numbers = itertools.count()


@dataclass
class Chunk:
    index: int
    start: float
    end: float
    first_fragment: int | None = None  # video fragments it consists of, when the video is indexed
    last_fragment: int | None = None


@dataclass
class Prepared:
    lines: list[tuple[Segment, Clip | None, float]]  # (sentence, its voice clip, when the next one starts)
    video_input: list[str]
    original_input: list[str] | None
    timings: dict[str, float]


@dataclass
class Job:
    id: str
    video_id: str
    voice: str
    number: int = field(default_factory=lambda: next(_job_numbers))
    stage: Stage = "queued"
    error: str | None = None
    duration: float = 0.0
    ready_seconds: float = 0.0  # how much of the video, from the start, can be watched
    chunk_ends: list[float] = field(default_factory=list)
    segments: list[HlsSegment] = field(default_factory=list)
    ended: bool = False  # no more segments will be added
    target_duration: int = 8
    started_at: float = field(default_factory=time.monotonic)
    first_chunk_after: float | None = None  # seconds from start until playback was possible
    timings: list[dict] = field(default_factory=list)

    @property
    def dir(self) -> Path:
        return settings.storage_dir / self.id

    @property
    def stream_dir(self) -> Path:
        return self.dir / "stream"

    @property
    def result_path(self) -> Path:
        return self.dir / "dubbed.mp4"

    def playlist(self) -> str:
        """The HLS playlist for what is ready so far. EVENT playlists only ever grow."""
        lines = [
            "#EXTM3U",
            "#EXT-X-VERSION:3",
            f"#EXT-X-TARGETDURATION:{self.target_duration}",
            "#EXT-X-MEDIA-SEQUENCE:0",
            "#EXT-X-PLAYLIST-TYPE:EVENT",
        ]
        for segment in self.segments:
            lines += [f"#EXTINF:{segment.duration:.3f},", f"stream/{segment.name}"]
        if self.ended:
            lines.append("#EXT-X-ENDLIST")
        return "\n".join(lines) + "\n"


_jobs: dict[str, Job] = {}


def get_job(job_id: str) -> Job | None:
    return _jobs.get(job_id)


def create_job(video_id: str, voice: str) -> Job:
    job = Job(id=uuid.uuid4().hex, video_id=video_id, voice=voice)
    job.stream_dir.mkdir(parents=True, exist_ok=True)
    _jobs[job.id] = job
    return job


def plan_chunks(duration: float, index: StreamIndex | None) -> list[Chunk]:
    """Split the video into ~chunk_seconds pieces (a shorter first one, so playback starts sooner).

    With an index, every piece starts on a keyframe.
    """
    size = settings.chunk_seconds
    first_size = min(settings.first_chunk_seconds, size)
    if index is None:
        bounds = [0.0, min(first_size, duration)]
        while bounds[-1] < duration:
            bounds.append(min(bounds[-1] + size, duration))
        if len(bounds) > 2 and bounds[-1] - bounds[-2] < size / 3:
            bounds.pop(-2)  # fold a short tail into the chunk before it
        return [Chunk(i, a, b) for i, (a, b) in enumerate(zip(bounds, bounds[1:]))]

    fragments = index.fragments
    chunks: list[Chunk] = []
    first = 0
    while first < len(fragments):
        start, last = fragments[first].start, first
        target = start + (first_size if not chunks else size)
        while last + 1 < len(fragments) and abs(fragments[last + 1].end - target) <= abs(fragments[last].end - target):
            last += 1
        if last + 1 < len(fragments) and fragments[-1].end - fragments[last].end < size / 3:
            last = len(fragments) - 1  # fold a short tail into this chunk
        chunks.append(Chunk(len(chunks), start, fragments[last].end, first, last))
        first = last + 1
    return chunks


def _place(segment: Segment, next_start: float, clip: Clip, cursor: float) -> PlacedClip:
    """Put a voice line on the timeline: at its sentence's start, but never over the previous line."""
    at = max(segment.start, cursor + _GAP) if cursor > 0 else segment.start
    budget = max(next_start + _MAX_LAG - at, 0.5)
    ceiling = _CATCH_UP_TEMPO if at - segment.start > _CATCH_UP_LAG else _MAX_TEMPO
    tempo = min(max(clip.duration / budget, 1.0), ceiling)
    return PlacedClip(clip.path, at, tempo, clip.duration / tempo)


async def run_job(job: Job) -> None:
    url = canonical_url(job.video_id)
    tasks: dict[int, asyncio.Task] = {}
    try:
        job.stage = "downloading"
        info = await asyncio.to_thread(fetch_info, url)
        title = info.get("title") or ""
        video, audio = streams(info)
        current = {"video": video, "audio": audio}
        want_original = settings.dubbing_mock or settings.original_audio_volume > 0

        video_index, units, audio_index = await asyncio.gather(
            asyncio.to_thread(load_index, video),
            asyncio.to_thread(lambda: [] if settings.dubbing_mock else load_segments(info)),
            asyncio.to_thread(lambda: load_index(audio) if want_original and audio is not video else None),
        )
        copy_video = video_index is not None and video.vcodec.startswith("avc1")
        chunks = plan_chunks(float(info["duration"]), video_index)
        job.duration = chunks[-1].end
        job.chunk_ends = [chunk.end for chunk in chunks]
        job.target_duration = target_duration(video_index if copy_video else None)
        logger.info(
            "Job %s: %s, %.0fs, %d chunks, %d lines, video %s",
            job.id, job.video_id, job.duration, len(chunks), len(units), "copied" if copy_video else "re-encoded",
        )

        next_starts = [units[i + 1].start if i + 1 < len(units) else job.duration for i in range(len(units))]
        lines_by_chunk: list[list[int]] = [[] for _ in chunks]
        position = 0
        for number, unit in enumerate(units):
            while position + 1 < len(chunks) and unit.start >= chunks[position].end:
                position += 1
            lines_by_chunk[position].append(number)

        refresh_lock = asyncio.Lock()
        # One download at a time per job, earliest chunk first: the chunk about to play gets the
        # whole connection instead of sharing it with chunks being prepared ahead.
        download_gate = PriorityLimiter(1)

        async def refresh_links() -> None:
            # Stream links expire after a few hours and are sometimes refused; get fresh ones.
            async with refresh_lock:
                fresh_video, fresh_audio = streams(await asyncio.to_thread(fetch_info, url, True))
                if fresh_video.format_id != current["video"].format_id:
                    raise MediaError("YouTube changed this video's streams mid-dub. Please try again.")
                current["video"], current["audio"] = fresh_video, fresh_audio

        async def download(k: int, kind: str, function, *args):
            # Playback runs minutes behind the chunks being prepared, so it's worth waiting out a
            # temporary YouTube block (with fresh links) rather than failing the whole dub.
            for attempt in range(3):
                try:
                    async with download_gate.slot((k,)):
                        return await asyncio.to_thread(function, current[kind], *args)
                except (RuntimeError, httpx.HTTPError) as error:
                    logger.warning("Job %s chunk %d: %s download failed (%s), attempt %d", job.id, k, kind, error, attempt + 1)
                    if attempt == 2:
                        raise MediaError("Couldn't download part of the video. Please try again.") from None
                    await refresh_links()

        async def prepare(k: int) -> Prepared:
            chunk = chunks[k]
            priority = (k, job.number)
            length = chunk.end - chunk.start
            timings: dict[str, float] = {}
            began = time.monotonic()

            async def picture() -> list[str]:
                if video_index is None:
                    return remote_input(current["video"], chunk.start, length)
                target = job.dir / f"video{k:04d}.mp4"
                t = time.monotonic()
                await download(k, "video", fetch_fragments, video_index, chunk.first_fragment, chunk.last_fragment, target)
                timings["fetch"] = time.monotonic() - t
                return ["-i", str(target)]

            async def original() -> list[str] | None:
                if not want_original:
                    return None
                if audio_index is None:
                    return remote_input(current["audio"], chunk.start, length)
                target = job.dir / f"audio{k:04d}.mp4"
                file_start = await download(k, "audio", fetch_window, audio_index, chunk.start, chunk.end, target)
                return ["-ss", f"{max(chunk.start - file_start, 0):.3f}", "-t", f"{length:.3f}", "-i", str(target)]

            async def voice() -> list[tuple[Segment, Clip | None, float]]:
                numbers = lines_by_chunk[k]
                if settings.dubbing_mock or not numbers:
                    return []
                sentences = [units[n] for n in numbers]
                budgets = [next_starts[n] for n in numbers]
                context = [units[n].text for n in range(max(0, numbers[0] - 3), numbers[0])]
                if k == 0:
                    job.stage = "translating"
                t = time.monotonic()
                hinglish = await translate_segments(title, sentences, budgets, context, priority)
                timings["translate"] = time.monotonic() - t
                if k == 0:
                    job.stage = "speaking"
                t = time.monotonic()
                clips = await speak_lines(hinglish, job.voice, priority)
                timings["speak"] = time.monotonic() - t
                return list(zip(sentences, clips, budgets))

            downloads = [asyncio.create_task(picture()), asyncio.create_task(original())]
            try:
                lines = await voice()
                video_input, original_input = await asyncio.gather(*downloads)
            except BaseException:
                for task in downloads:
                    task.cancel()
                await asyncio.gather(*downloads, return_exceptions=True)
                raise
            timings["prepare"] = time.monotonic() - began
            return Prepared(lines, video_input, original_input, timings)

        window = max(1, settings.lookahead_chunks)
        for k in range(min(window, len(chunks))):
            tasks[k] = asyncio.create_task(prepare(k))

        cursor = 0.0
        carried: list[PlacedClip] = []
        for k, chunk in enumerate(chunks):
            waited_from = time.monotonic()
            prepared = await tasks.pop(k)
            waited = time.monotonic() - waited_from
            if k + window < len(chunks):
                tasks[k + window] = asyncio.create_task(prepare(k + window))

            placed = list(carried)
            for segment, clip, next_start in prepared.lines:
                if clip is not None:
                    item = _place(segment, next_start, clip, cursor)
                    placed.append(item)
                    cursor = item.start + item.length
            if k == 0:
                job.stage = "rendering"
            t = time.monotonic()
            cut_points = (
                [f.start - chunk.start for f in video_index.fragments[chunk.first_fragment + 1 : chunk.last_fragment + 1]]
                if copy_video
                else []
            )
            try:
                rendered = await asyncio.to_thread(
                    render_chunk,
                    index=k,
                    start=chunk.start,
                    end=chunk.end,
                    video_input=prepared.video_input,
                    copy_video=copy_video,
                    clips=[c for c in placed if c.start < chunk.end and c.start + c.length > chunk.start],
                    original_input=prepared.original_input,
                    original_volume=1.0 if settings.dubbing_mock else settings.original_audio_volume,
                    cut_points=cut_points,
                    out_dir=job.stream_dir,
                )
            except RuntimeError as error:
                logger.error("Rendering chunk %d of job %s failed: %s", k, job.id, error)
                raise MediaError("Processing this part of the video failed. Please try again.") from error
            render_time = time.monotonic() - t
            carried = [c for c in placed if c.start + c.length > chunk.end]

            job.segments.extend(rendered)
            job.ready_seconds = chunk.end
            job.stage = "streaming"
            if job.first_chunk_after is None:
                job.first_chunk_after = time.monotonic() - job.started_at
            for leftover in (job.dir / f"video{k:04d}.mp4", job.dir / f"audio{k:04d}.mp4"):
                leftover.unlink(missing_ok=True)
            job.timings.append(
                {"chunk": k, **{key: round(v, 2) for key, v in prepared.timings.items()},
                 "render": round(render_time, 2), "waited": round(waited, 2), "lines": len(prepared.lines)}
            )
            logger.info("Job %s chunk %d/%d ready: %s", job.id, k + 1, len(chunks), job.timings[-1])

        job.ended = True
        job.stage = "finishing"
        await asyncio.to_thread(
            build_download, job.stream_dir, [segment.name for segment in job.segments], job.result_path
        )
        job.stage = "done"
        logger.info("Job %s done in %.0fs", job.id, time.monotonic() - job.started_at)
    except MediaError as error:
        _fail(job, str(error))
    except Exception:
        logger.exception("Dub job %s failed", job.id)
        _fail(job, "Something went wrong while dubbing this video.")
    finally:
        for task in tasks.values():
            task.cancel()
        await asyncio.gather(*tasks.values(), return_exceptions=True)
        for leftover in [*job.dir.glob("video*.mp4"), *job.dir.glob("audio*.mp4")]:
            leftover.unlink(missing_ok=True)


def _fail(job: Job, message: str) -> None:
    job.stage, job.error, job.ended = "failed", message, True
    # Keep whatever is already watchable; otherwise free the disk space.
    if not job.segments:
        shutil.rmtree(job.dir, ignore_errors=True)
