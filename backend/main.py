import asyncio
import logging
import re
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel

import cache
from config import settings
from jobs import create_job, get_job, run_job
from voice import VOICE_IDS, VOICES, SpeechError, preview
from youtube import extract_video_id

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logging.getLogger("httpx").setLevel(logging.WARNING)


@asynccontextmanager
async def lifespan(_: FastAPI):
    await asyncio.to_thread(cache.prune)
    yield


app = FastAPI(lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)

# Keep references so running jobs aren't garbage-collected.
_running: set[asyncio.Task] = set()


class DubRequest(BaseModel):
    url: str
    voice: str | None = None


@app.get("/")
def read_root() -> dict[str, str]:
    return {"message": "API is running"}


@app.get("/api/voices")
def list_voices() -> list[dict[str, str | bool]]:
    default = settings.tts_voice if settings.tts_voice in VOICE_IDS else VOICES[0].id
    return [
        {
            "id": voice.id,
            "name": voice.name,
            "description": voice.description,
            "gender": voice.gender,
            "default": voice.id == default,
        }
        for voice in VOICES
    ]


@app.get("/api/voices/{voice_id}/preview")
async def voice_preview(voice_id: str) -> FileResponse:
    if voice_id not in VOICE_IDS:
        raise HTTPException(status_code=404, detail="Unknown voice.")
    try:
        path = await preview(voice_id)
    except SpeechError as error:
        raise HTTPException(status_code=503, detail="The voice service is busy. Try again in a moment.") from error
    return FileResponse(path, media_type="audio/mpeg", headers={"Cache-Control": "max-age=86400"})


@app.post("/api/dub", status_code=202)
async def start_dub(request: DubRequest) -> dict[str, str]:
    video_id = extract_video_id(request.url)
    if not video_id:
        raise HTTPException(status_code=400, detail="That doesn't look like a valid YouTube video link.")
    voice = request.voice or settings.tts_voice
    if voice not in VOICE_IDS:
        raise HTTPException(status_code=400, detail="That voice isn't available.")
    if not (settings.llm_configured or settings.dubbing_mock):
        raise HTTPException(
            status_code=503,
            detail="The translation API isn't configured yet. Add your base URL and key to backend/.env.",
        )
    job = create_job(video_id, voice)
    task = asyncio.create_task(run_job(job))
    _running.add(task)
    task.add_done_callback(_running.discard)
    return {"job_id": job.id}


@app.get("/api/jobs/{job_id}")
def job_status(job_id: str) -> dict:
    job = get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found.")
    return {
        "stage": job.stage,
        "error": job.error,
        "duration": job.duration,
        "ready_seconds": job.ready_seconds,
        "chunk_ends": job.chunk_ends,
        "voice": job.voice,
    }


@app.get("/api/jobs/{job_id}/timings")
def job_timings(job_id: str) -> dict:
    """Per-chunk stage timings, for spotting what slows a dub down."""
    job = get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found.")
    return {"first_chunk_after": job.first_chunk_after, "chunks": job.timings}


@app.get("/api/jobs/{job_id}/stream.m3u8")
def job_playlist(job_id: str) -> Response:
    """Live HLS playlist: grows as chunks finish, so playback can start with the first one."""
    job = get_job(job_id)
    if not job or not job.segments:
        raise HTTPException(status_code=404, detail="Nothing is ready to play yet.")
    return Response(
        job.playlist(),
        media_type="application/vnd.apple.mpegurl",
        headers={"Cache-Control": "no-store"},
    )


_SEGMENT_NAME = re.compile(r"^c\d{4}_\d{3}\.ts$")


@app.get("/api/jobs/{job_id}/stream/{name}")
def job_segment(job_id: str, name: str) -> FileResponse:
    job = get_job(job_id)
    path = job.stream_dir / name if job and _SEGMENT_NAME.match(name) else None
    if path is None or not path.exists():
        raise HTTPException(status_code=404, detail="Segment not found.")
    return FileResponse(path, media_type="video/mp2t", headers={"Cache-Control": "max-age=86400, immutable"})


@app.get("/api/jobs/{job_id}/video")
def job_video(job_id: str, download: bool = False) -> FileResponse:
    job = get_job(job_id)
    if not job or job.stage != "done" or not job.result_path.exists():
        raise HTTPException(status_code=404, detail="The dubbed video isn't ready.")
    return FileResponse(
        job.result_path,
        media_type="video/mp4",
        filename="voxa-hinglish.mp4" if download else None,
    )
