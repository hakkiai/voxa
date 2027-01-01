"""Fetch the video piece by piece, lay the dubbed voice over each piece, and package it for streaming.

Nothing is downloaded up front. YouTube serves video as small MP4 fragments, each starting on a
keyframe, listed in an index (`sidx`) at the top of the file. Every chunk downloads just its own
fragments with fast bounded range requests, and because the fragments already start on keyframes
the H.264 picture is copied as-is instead of re-encoded: rendering a chunk costs a fraction of a
second of CPU instead of most of a minute. One FFmpeg call per chunk places, time-fits and mixes
every voice line, encodes the audio and writes the HLS segments the browser streams.
"""

import csv
import functools
import math
import shutil
import struct
import subprocess
import time
from dataclasses import dataclass
from pathlib import Path

import httpx
import imageio_ffmpeg
import yt_dlp

from config import settings
from errors import MediaError

FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()

# Segment length used when the picture has to be re-encoded (copied video keeps YouTube's fragments).
SEGMENT_SECONDS = 6

# YouTube sometimes answers a perfectly good request with a 403 or a "confirm you're not a bot"
# page, then accepts the identical request a moment later. Each attempt starts fresh (new links).
_ATTEMPTS = 4


def _explain(error: Exception, fallback: str) -> str:
    text = str(error).lower()
    if "not a bot" in text or "sign in to confirm" in text:
        return "YouTube is blocking downloads from this server right now. Please try again later."
    if "private" in text or "unavailable" in text:
        return "That video is private or unavailable."
    return fallback


def _is_transient(error: Exception) -> bool:
    text = str(error).lower()
    return any(
        marker in text
        for marker in ("403", "forbidden", "not a bot", "sign in to confirm", "timed out", "connection", "429")
    )


_INFO_TTL_SECONDS = 30 * 60  # stream links stay valid for hours; reuse a lookup for half an hour
_info_cache: dict[str, tuple[float, dict]] = {}


def fetch_info(url: str, fresh: bool = False) -> dict:
    """Look the video up (title, duration, captions, stream links) without downloading it.

    The lookup is the slowest step before the first chunk (several seconds of yt-dlp work), so a
    recent one is reused unless `fresh` asks for new links.
    """
    cached = _info_cache.get(url)
    if cached and not fresh and time.monotonic() - cached[0] < _INFO_TTL_SECONDS:
        return cached[1]

    height = settings.max_video_height
    options = {
        "format": f"bv*[height<={height}]+ba/b[height<={height}]/b",
        # Prefer H.264 + AAC: H.264 can be streamed without re-encoding.
        "format_sort": ["vcodec:h264", "acodec:aac"],
        "noplaylist": True,
        "quiet": True,
        "no_warnings": True,
    }

    last_error: Exception | None = None
    for attempt in range(_ATTEMPTS):
        if attempt:
            time.sleep(2 * attempt)
        try:
            with yt_dlp.YoutubeDL(options) as ydl:
                info = ydl.extract_info(url, download=False)
        except yt_dlp.utils.DownloadError as error:
            last_error = error
            if _is_transient(error):
                continue
            raise MediaError(_explain(error, "Couldn't open that video.")) from error

        if info.get("is_live"):
            raise MediaError("Live streams can't be dubbed.")
        duration = info.get("duration") or 0
        if not duration:
            raise MediaError("Couldn't tell how long this video is, so it can't be dubbed.")
        if duration > settings.max_video_minutes * 60:
            raise MediaError(f"Videos longer than {settings.max_video_minutes} minutes aren't supported yet.")
        _info_cache[url] = (time.monotonic(), info)
        return info

    raise MediaError(_explain(last_error or Exception(), "Couldn't open that video.")) from last_error


@dataclass
class Stream:
    format_id: str
    url: str
    headers: dict[str, str]
    vcodec: str
    acodec: str

    @property
    def has_video(self) -> bool:
        return self.vcodec != "none"

    @property
    def has_audio(self) -> bool:
        return self.acodec != "none"


def streams(info: dict) -> tuple[Stream, Stream]:
    """Return the (video, audio) streams. They may be the same combined stream."""
    formats = info.get("requested_formats") or [info]
    found = [
        Stream(
            format_id=str(item.get("format_id")),
            url=item["url"],
            headers=item.get("http_headers") or {},
            vcodec=item.get("vcodec") or "none",
            acodec=item.get("acodec") or "none",
        )
        for item in formats
    ]
    video = next((s for s in found if s.has_video), None)
    audio = next((s for s in found if s.has_audio), None)
    if video is None or audio is None:
        raise MediaError("This video has no usable picture or sound.")
    return video, audio


# --- Fragment index and ranged downloads ---------------------------------------------------

# YouTube serves each range request at full speed for its first few MB, then throttles it hard
# (measured: one 12 MB request ran at 0.14 MB/s, the same bytes as 2 MB requests at ~5 MB/s).
# Small requests over one kept-alive connection stay in the fast burst the whole way.
_RANGE_BYTES = 2 * 1024 * 1024
_HEAD_BYTES = 256 * 1024


@dataclass
class Fragment:
    start: float  # seconds
    end: float
    offset: int  # byte offset in the file
    size: int


@dataclass
class StreamIndex:
    init: bytes  # ftyp + moov: what a player needs before any fragment
    fragments: list[Fragment]


def _client(stream: Stream) -> httpx.Client:
    return httpx.Client(headers=stream.headers, follow_redirects=True, timeout=60.0)


def _get_range(client: httpx.Client, stream: Stream, first: int, last: int) -> bytes:
    # YouTube sometimes refuses range requests with 403/429 for tens of seconds at a time, then
    # serves the same request normally. Back off exponentially (about 45 s in total) before giving up.
    for attempt in range(9):
        if attempt:
            time.sleep(min(0.5 * 2 ** (attempt - 1), 10.0))
        try:
            response = client.get(stream.url, headers={"Range": f"bytes={first}-{last}"})
        except httpx.TransportError:
            continue
        if response.status_code == 206:
            return response.content
    raise RuntimeError("YouTube kept refusing a range request")


def _boxes(data: bytes):
    """Yield (type, offset, size) for the top-level MP4 boxes found in `data`."""
    position = 0
    while position + 8 <= len(data):
        size = struct.unpack_from(">I", data, position)[0]
        kind = data[position + 4 : position + 8]
        if size == 1 and position + 16 <= len(data):
            size = struct.unpack_from(">Q", data, position + 8)[0]
        if size < 8:
            return
        yield kind, position, size
        position += size


def _parse_sidx(data: bytes, position: int, size: int) -> list[Fragment] | None:
    version = data[position + 8]
    cursor = position + 16  # skip header, version/flags and reference_ID
    timescale = struct.unpack_from(">I", data, cursor)[0]
    cursor += 4
    if version == 0:
        earliest, first_offset = struct.unpack_from(">II", data, cursor)
        cursor += 8
    else:
        earliest, first_offset = struct.unpack_from(">QQ", data, cursor)
        cursor += 16
    count = struct.unpack_from(">H", data, cursor + 2)[0]
    cursor += 4

    fragments: list[Fragment] = []
    offset, clock = position + size + first_offset, earliest
    for _ in range(count):
        word, duration, sap = struct.unpack_from(">III", data, cursor)
        cursor += 12
        # Each reference must be media (not a nested index) and start on a keyframe.
        if word >> 31 or not sap >> 31:
            return None
        byte_size = word & 0x7FFFFFFF
        fragments.append(Fragment(clock / timescale, (clock + duration) / timescale, offset, byte_size))
        clock += duration
        offset += byte_size
    return fragments


def load_index(stream: Stream) -> StreamIndex | None:
    """Read a stream's fragment index, or None if it isn't a fragmented MP4 we can slice."""
    with _client(stream) as client:
        head = _get_range(client, stream, 0, _HEAD_BYTES - 1)
        found = {kind: (position, size) for kind, position, size in _boxes(head)}
        if b"moov" not in found or b"sidx" not in found:
            return None
        sidx_at, sidx_size = found[b"sidx"]
        if sidx_at + sidx_size > len(head):  # very long videos have a big index
            head = _get_range(client, stream, 0, sidx_at + sidx_size - 1)
    fragments = _parse_sidx(head, sidx_at, sidx_size)
    if not fragments:
        return None
    moov_at, moov_size = found[b"moov"]
    return StreamIndex(head[: min(moov_at + moov_size, sidx_at)], fragments)


def fetch_fragments(stream: Stream, index: StreamIndex, first: int, last: int, target: Path) -> float:
    """Download fragments first..last (inclusive) into a small playable MP4. Returns its start time."""
    begin = index.fragments[first].offset
    finish = index.fragments[last].offset + index.fragments[last].size - 1
    with _client(stream) as client, target.open("wb") as out:
        out.write(index.init)
        for piece in range(begin, finish + 1, _RANGE_BYTES):
            out.write(_get_range(client, stream, piece, min(piece + _RANGE_BYTES - 1, finish)))
    return index.fragments[first].start


def fetch_window(stream: Stream, index: StreamIndex, start: float, end: float, target: Path) -> float:
    """Download the fragments covering [start, end). Returns where the local file begins."""
    covering = [i for i, f in enumerate(index.fragments) if f.end > start and f.start < end]
    if not covering:
        raise RuntimeError("no fragments in that window")
    return fetch_fragments(stream, index, covering[0], covering[-1], target)


# --- Rendering ------------------------------------------------------------------------------


@dataclass
class PlacedClip:
    path: Path
    start: float  # where the line begins on the video's timeline
    tempo: float  # playback speed-up applied to fit its slot (1 = natural)
    length: float  # seconds it occupies on the timeline after the speed-up


@dataclass
class HlsSegment:
    name: str
    duration: float


@functools.cache
def _video_encoder() -> tuple[str, ...]:
    """Fastest working H.264 encoder: a GPU one if this machine has it, else x264."""
    candidates = [
        ("-c:v", "h264_nvenc", "-preset", "p4", "-cq", "24"),
        ("-c:v", "h264_qsv", "-preset", "veryfast", "-global_quality", "24"),
        ("-c:v", "h264_amf", "-quality", "speed", "-rc", "cqp", "-qp_i", "23", "-qp_p", "25"),
    ]
    for encoder in candidates:
        probe = subprocess.run(
            [FFMPEG, "-hide_banner", "-loglevel", "error", "-f", "lavfi", "-i", "color=s=320x240:d=0.2",
             "-pix_fmt", "yuv420p", *encoder, "-f", "null", "-"],
            capture_output=True,
        )
        if probe.returncode == 0:
            return encoder
    return ("-c:v", "libx264", "-preset", "veryfast", "-crf", "23")


def _voice_graph(start: float, end: float, clips: list[PlacedClip], first_clip_input: int) -> list[str]:
    """Filter chains that lay every clip at its spot in [start, end) and mix them into [voice]."""
    length = end - start
    chains = [f"anullsrc=r=48000:cl=mono,atrim=0:{length:.3f}[base]"]
    labels = ["[base]"]
    for number, clip in enumerate(clips):
        steps = [f"[{first_clip_input + number}:a]aresample=48000", "aformat=channel_layouts=mono"]
        if clip.tempo > 1.001:
            steps.append(f"atempo={clip.tempo:.4f}")
        offset = clip.start - start
        if offset < 0:  # the line started in the previous chunk: play only its remainder
            steps += [f"atrim=start={-offset:.3f}", "asetpts=PTS-STARTPTS"]
            offset = 0.0
        steps.append(f"adelay={round(offset * 1000)}:all=1")
        chains.append(",".join(steps) + f"[c{number}]")
        labels.append(f"[c{number}]")
    if len(labels) == 1:
        chains.append("[base]anull[voice]")
    else:
        # The lines never overlap, so summing them (normalize=0) keeps every line at full volume.
        chains.append("".join(labels) + f"amix=inputs={len(labels)}:duration=first:normalize=0[voice]")
    return chains


def render_chunk(
    *,
    index: int,
    start: float,
    end: float,
    video_input: list[str],
    copy_video: bool,
    clips: list[PlacedClip],
    original_input: list[str] | None,
    original_volume: float,
    cut_points: list[float],
    out_dir: Path,
) -> list[HlsSegment]:
    """Encode [start, end) of the video with its voice-over into HLS segments, in one FFmpeg call.

    `video_input` / `original_input` are FFmpeg input arguments for the picture and (optionally)
    the original soundtrack. `cut_points` are segment boundaries relative to `start`.
    """
    length = end - start
    prefix = f"c{index:04d}_"
    listing = out_dir / f"{prefix}list.csv"
    for leftover in out_dir.glob(f"{prefix}*"):
        leftover.unlink(missing_ok=True)

    args = list(video_input)
    next_input = 1
    original_at = None
    if original_input is not None:
        args += original_input
        original_at, next_input = next_input, next_input + 1
    for clip in clips:
        args += ["-i", str(clip.path)]

    graph = _voice_graph(start, end, clips, next_input)
    output = "[voice]"
    if original_at is not None:
        graph.append(
            f"[{original_at}:a]aresample=48000,aformat=channel_layouts=mono,volume={original_volume:.3f}[orig]"
        )
        if clips:
            # Duck the original further whenever the dub voice speaks, so the words stay clear.
            graph += [
                "[voice]asplit=2[voice_out][voice_key]",
                "[orig][voice_key]sidechaincompress=threshold=0.02:ratio=10:attack=15:release=400[ducked]",
                "[voice_out][ducked]amix=inputs=2:duration=first:normalize=0[mixed]",
            ]
        else:
            graph.append("[voice][orig]amix=inputs=2:duration=first:normalize=0[mixed]")
        output = "[mixed]"
    graph.append(f"{output}atrim=0:{length:.3f},aformat=channel_layouts=stereo[aout]")

    args += ["-filter_complex", ";".join(graph), "-map", "0:v:0", "-map", "[aout]"]
    if copy_video:
        args += ["-c:v", "copy"]
    else:
        args += [
            "-t", f"{length:.3f}",
            # 60 fps sources are encoded at 30 fps: half the work for the same viewing experience.
            "-fpsmax", "30",
            *_video_encoder(),
            "-pix_fmt", "yuv420p",
            "-force_key_frames", f"expr:gte(t,n_forced*{SEGMENT_SECONDS})",
        ]
    args += [
        "-c:a", "aac",
        "-b:a", "160k",
        # Keep the chunk's real position on the timeline so chunks play back to back.
        "-output_ts_offset", f"{start:.3f}",
        "-f", "segment",
        "-segment_format", "mpegts",
        "-segment_list", str(listing),
        "-segment_list_type", "csv",
    ]
    if cut_points:
        # Cut a hair early: the keyframe sits on the boundary, give or take a frame.
        args += ["-segment_times", ",".join(f"{max(point - 0.05, 0.01):.3f}" for point in cut_points)]
    else:
        args += ["-segment_time", str(SEGMENT_SECONDS)]
    args.append(str(out_dir / f"{prefix}%03d.ts"))

    result = subprocess.run(
        [FFMPEG, "-y", "-hide_banner", "-loglevel", "error", *args],
        capture_output=True,
        text=True,
    )
    if result.returncode != 0 or not listing.exists():
        raise RuntimeError(result.stderr[-2000:] or "ffmpeg failed")

    # The list gives each segment's end time on the video's timeline.
    segments: list[HlsSegment] = []
    previous_end = start
    with listing.open(newline="") as handle:
        for name, _, seg_end in csv.reader(handle):
            segments.append(HlsSegment(name, float(seg_end) - previous_end))
            previous_end = float(seg_end)
    listing.unlink(missing_ok=True)
    if not segments:
        raise RuntimeError("ffmpeg produced no segments")
    return segments


def remote_input(stream: Stream, start: float, length: float) -> list[str]:
    """FFmpeg input that reads [start, start + length) straight from YouTube (slow fallback)."""
    headers = "".join(f"{key}: {value}\r\n" for key, value in stream.headers.items())
    return [
        "-reconnect", "1",
        "-reconnect_delay_max", "5",
        *(["-headers", headers] if headers else []),
        "-ss", f"{start:.3f}",
        "-t", f"{length:.3f}",
        "-i", stream.url,
    ]


def build_download(out_dir: Path, segments: list[str], output: Path) -> None:
    """Join the streamed segments into one MP4 for downloading (no re-encoding).

    The segments already share one continuous timeline, so they are joined byte for byte
    into a single transport stream and then repackaged as MP4.
    """
    joined = out_dir / "joined.ts"
    try:
        with joined.open("wb") as out:
            for name in segments:
                with (out_dir / name).open("rb") as piece:
                    shutil.copyfileobj(piece, out)
        result = subprocess.run(
            [
                FFMPEG, "-y", "-hide_banner", "-loglevel", "error",
                "-i", str(joined),
                "-c", "copy",
                "-bsf:a", "aac_adtstoasc",
                "-movflags", "+faststart",
                str(output),
            ],
            capture_output=True,
            text=True,
        )
    finally:
        joined.unlink(missing_ok=True)
    if result.returncode != 0:
        raise MediaError("Couldn't prepare the video for downloading.")


def target_duration(index: StreamIndex | None) -> int:
    """HLS #EXT-X-TARGETDURATION: the longest segment the playlist will ever list, rounded up."""
    if index is None:
        return SEGMENT_SECONDS + 2
    return max(math.ceil(max(f.end - f.start for f in index.fragments)), SEGMENT_SECONDS) + 1
