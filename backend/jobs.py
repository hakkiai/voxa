"""Background dubbing jobs. The LLM step is slow, so the API returns a job id
immediately and the frontend polls for status."""

import asyncio
import shutil
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from config import settings
from errors import MediaError
from media import download_video, extract_audio, merge_audio
from transcript import load_segments
from translate import translate_segments
from voice import speak_segments
from youtube import canonical_url

Stage = Literal["queued", "downloading", "translating", "speaking", "finishing", "done", "failed"]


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
        video, info = await asyncio.to_thread(download_video, canonical_url(job.video_id), job.dir)

        if settings.dubbing_mock:
            # Test mode: keep the original sound so the rest of the flow can be checked offline.
            dubbed_audio = await asyncio.to_thread(extract_audio, video, job.dir)
        else:
            segments = await asyncio.to_thread(load_segments, info)

            job.stage = "translating"
            lines = await translate_segments(info.get("title") or "", segments)

            job.stage = "speaking"
            dubbed_audio = await speak_segments(
                segments, lines, float(info.get("duration") or 0), job.dir
            )

        job.stage = "finishing"
        await asyncio.to_thread(merge_audio, video, dubbed_audio, job.dir)

        # Keep only the final file; the intermediates are large.
        for leftover in job.dir.iterdir():
            if leftover != job.result_path:
                if leftover.is_dir():
                    shutil.rmtree(leftover, ignore_errors=True)
                else:
                    leftover.unlink(missing_ok=True)
        job.stage = "done"
    except MediaError as error:
        job.stage, job.error = "failed", str(error)
    except Exception:
        job.stage, job.error = "failed", "Something went wrong while dubbing this video."
        shutil.rmtree(job.dir, ignore_errors=True)
