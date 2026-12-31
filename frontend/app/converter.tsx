"use client";

import { useEffect, useState, type FormEvent } from "react";
import { getJob, startDub, TERMINAL_STAGES, videoUrl, type DubJob } from "@/lib/dub";
import { extractVideoId } from "@/lib/youtube";
import Cascade from "./cascade";
import VideoHero from "./video-hero";

export default function Converter() {
  const [link, setLink] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [videoId, setVideoId] = useState<string | null>(null);
  const [job, setJob] = useState<DubJob | null>(null);
  const [startError, setStartError] = useState<string | null>(null);

  // Poll the backend while a dub is running. The LLM step can take a while.
  const jobId = job?.id ?? null;
  const settled = job !== null && TERMINAL_STAGES.includes(job.stage);
  useEffect(() => {
    if (!jobId || settled) return;
    let failures = 0;
    const timer = setInterval(async () => {
      try {
        const next = await getJob(jobId);
        failures = 0;
        setJob(next);
      } catch {
        failures += 1;
        if (failures >= 5) {
          setJob({ id: jobId, stage: "failed", error: "Lost contact with the Voxa server." });
        }
      }
    }, 3000);
    return () => clearInterval(timer);
  }, [jobId, settled]);

  async function handleDub() {
    if (!videoId) return;
    setStartError(null);
    setJob({ id: "", stage: "queued", error: null });
    try {
      const id = await startDub(`https://www.youtube.com/watch?v=${videoId}`);
      setJob({ id, stage: "queued", error: null });
    } catch (caught) {
      setJob({
        id: "",
        stage: "failed",
        error: caught instanceof Error ? caught.message : "Couldn't start dubbing.",
      });
    }
  }

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const id = extractVideoId(link);
    if (!id) {
      setVideoId(null);
      setError("That doesn't look like a valid YouTube video link.");
      return;
    }
    setError(null);
    if (id !== videoId) setJob(null);
    setStartError(null);
    setVideoId(id);
  }

  return (
    <>
      {videoId ? (
        <>
          <VideoHero
            key={videoId}
            videoId={videoId}
            dubbedSrc={job?.stage === "done" && job.id ? videoUrl(job.id) : null}
            downloadHref={job?.stage === "done" && job.id ? videoUrl(job.id, true) : null}
          />
          <Cascade
            key={`stages-${videoId}`}
            stage={job?.stage ?? null}
            error={job?.error ?? startError}
            jobId={job?.id || null}
            onDub={handleDub}
          />
        </>
      ) : (
        <header className="flex flex-col gap-5">
          <p className="text-sm font-bold tracking-[0.25em] text-accent uppercase sm:text-base">
            Voxa
          </p>
          <h1 className="text-[2.6rem] leading-[1.1] font-black tracking-tighter sm:text-8xl">
            <span className="box-decoration-clone bg-accent px-2 text-black sm:px-3">
              Any YouTube video.
            </span>
            <br />
            <span className="box-decoration-clone bg-accent px-2 text-black sm:px-3">
              Now in Hinglish.
            </span>
          </h1>
          <p className="max-w-2xl text-lg leading-8 font-medium text-muted sm:text-xl sm:leading-9">
            Paste a link. Get the whole video in natural, conversational Hinglish.
          </p>
        </header>
      )}

      <form onSubmit={handleSubmit} className="flex w-full flex-col gap-3" noValidate>
        <label htmlFor="youtube-link" className="sr-only">
          YouTube link
        </label>
        <div className="glow-bar flex flex-col gap-2 rounded-[1.75rem] p-2 sm:rounded-[2rem] sm:flex-row sm:p-2.5">
          <input
            id="youtube-link"
            type="url"
            inputMode="url"
            autoComplete="off"
            placeholder="Paste a YouTube link"
            value={link}
            onChange={(event) => setLink(event.target.value)}
            aria-invalid={error !== null}
            aria-describedby={error ? "youtube-link-error" : undefined}
            className="h-14 rounded-2xl bg-transparent px-4 text-lg font-semibold text-black outline-none placeholder:text-zinc-500 sm:h-16 sm:flex-1 sm:px-6 sm:text-xl"
          />
          <button
            type="submit"
            className="glass-button-dark h-14 rounded-2xl px-9 text-lg font-bold tracking-tight sm:h-16"
          >
            Convert to Hinglish
          </button>
        </div>
        {error && (
          <p id="youtube-link-error" role="alert" className="px-2 text-sm font-medium text-red-400">
            {error}
          </p>
        )}
      </form>
    </>
  );
}
