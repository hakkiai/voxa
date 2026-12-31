"""Download the video, pull out its audio, and put new audio back in."""

import subprocess
from pathlib import Path

import imageio_ffmpeg
import yt_dlp

from config import settings
from errors import MediaError

FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()



def _explain(error: Exception, fallback: str) -> str:
    text = str(error).lower()
    if "not a bot" in text or "sign in to confirm" in text:
        return "YouTube is blocking downloads from this server right now. Please try again later."
    if "private" in text or "unavailable" in text:
        return "That video is private or unavailable."
    return fallback


def download_video(url: str, job_dir: Path) -> tuple[Path, dict]:
    """Download the video (capped in length and height) as an mp4.

    Also returns yt-dlp's info dict (title, duration, caption links).
    """
    height = settings.max_video_height
    options = {
        "format": f"bv*[height<={height}]+ba/b[height<={height}]/b",
        # Prefer H.264 + AAC so the result plays in every browser, not just Chrome.
        "format_sort": ["vcodec:h264", "acodec:aac"],
        "merge_output_format": "mp4",
        "outtmpl": str(job_dir / "source.%(ext)s"),
        "ffmpeg_location": FFMPEG,
        "noplaylist": True,
        "quiet": True,
        "no_warnings": True,
    }
    with yt_dlp.YoutubeDL(options) as ydl:
        try:
            info = ydl.extract_info(url, download=False)
        except yt_dlp.utils.DownloadError as error:
            raise MediaError(_explain(error, "Couldn't open that video.")) from error
        if info.get("is_live"):
            raise MediaError("Live streams can't be dubbed.")
        duration = info.get("duration") or 0
        if duration > settings.max_video_minutes * 60:
            raise MediaError(f"Videos longer than {settings.max_video_minutes} minutes aren't supported yet.")
        try:
            ydl.download([url])
        except yt_dlp.utils.DownloadError as error:
            raise MediaError(_explain(error, "The video couldn't be downloaded.")) from error

    source = job_dir / "source.mp4"
    if not source.exists():
        raise MediaError("The video couldn't be downloaded.")
    return source, info


def _run_ffmpeg(args: list[str]) -> None:
    result = subprocess.run(
        [FFMPEG, "-y", "-hide_banner", "-loglevel", "error", *args],
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        raise MediaError("Processing the audio or video failed.")


def extract_audio(video: Path, job_dir: Path) -> Path:
    audio = job_dir / "original.mp3"
    _run_ffmpeg(["-i", str(video), "-vn", "-ac", "1", "-b:a", "128k", str(audio)])
    return audio


def merge_audio(video: Path, dubbed_audio: Path, job_dir: Path) -> Path:
    """Keep the original picture, swap in the dubbed sound."""
    output = job_dir / "dubbed.mp4"
    _run_ffmpeg(
        [
            "-i", str(video),
            "-i", str(dubbed_audio),
            "-map", "0:v:0",
            "-map", "1:a:0",
            "-c:v", "copy",
            "-c:a", "aac",
            "-b:a", "160k",
            "-shortest",
            "-movflags", "+faststart",
            str(output),
        ]
    )
    return output
