import asyncio

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel

from config import settings
from jobs import create_job, get_job, run_job
from youtube import extract_video_id

app = FastAPI()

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


@app.get("/")
def read_root() -> dict[str, str]:
    return {"message": "API is running"}


@app.post("/api/dub", status_code=202)
async def start_dub(request: DubRequest) -> dict[str, str]:
    video_id = extract_video_id(request.url)
    if not video_id:
        raise HTTPException(status_code=400, detail="That doesn't look like a valid YouTube video link.")
    if not (settings.dubbing_configured or settings.dubbing_mock):
        raise HTTPException(
            status_code=503,
            detail="The dubbing API isn't configured yet. Add your base URL and key to backend/.env.",
        )
    job = create_job(video_id)
    task = asyncio.create_task(run_job(job))
    _running.add(task)
    task.add_done_callback(_running.discard)
    return {"job_id": job.id}


@app.get("/api/jobs/{job_id}")
def job_status(job_id: str) -> dict[str, str | None]:
    job = get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found.")
    return {"stage": job.stage, "error": job.error}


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
