"""Background dubbing jobs. The LLM step is slow, so the API returns a job id
immediately and the frontend polls for status."""

import asyncio
import shutil
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from config import settings
from dubbing import dub_audio
from media import MediaError, download_video, extract_audio, merge_audio
from youtube import canonical_url

Stage = Literal["queued", "downloading", "dubbing", "finishing", "done", "failed"]


@dataclass
class Job:
    id: str
    video_id: str
    stage: Stage = "queued"
    error: str | None = None

    @property
    def dir(self) -> Path:
        return settings.storage_dir / self.id

    @property
    def result_path(self) -> Path:
        return self.dir / "dubbed.mp4"


_jobs: dict[str, Job] = {}


def get_job(job_id: str) -> Job | None:
    return _jobs.get(job_id)


def create_job(video_id: str) -> Job:
    job = Job(id=uuid.uuid4().hex, video_id=video_id)
    job.dir.mkdir(parents=True, exist_ok=True)
    _jobs[job.id] = job
    return job


async def run_job(job: Job) -> None:
    try:
        job.stage = "downloading"
        video = await asyncio.to_thread(download_video, canonical_url(job.video_id), job.dir)
        original_audio = await asyncio.to_thread(extract_audio, video, job.dir)

        job.stage = "dubbing"
        dubbed_audio = await dub_audio(original_audio, job.dir)

        job.stage = "finishing"
        await asyncio.to_thread(merge_audio, video, dubbed_audio, job.dir)

        # Keep only the final file; the intermediates are large.
        for leftover in (video, original_audio, dubbed_audio):
            leftover.unlink(missing_ok=True)
        job.stage = "done"
    except MediaError as error:
        job.stage, job.error = "failed", str(error)
    except Exception:
        job.stage, job.error = "failed", "Something went wrong while dubbing this video."
        shutil.rmtree(job.dir, ignore_errors=True)
