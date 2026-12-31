"use client";

import { useEffect, useRef, useState, type FormEvent } from "react";
import {
  emptyJob,
  getJob,
  listVoices,
  startDub,
  streamUrl,
  TERMINAL_STAGES,
  videoUrl,
  type DubJob,
  type Voice,
} from "@/lib/dub";
import { extractVideoId } from "@/lib/youtube";
import VideoHero from "./video-hero";

const VOICE_KEY = "voxa.voice";

function BackIcon() {
  return (
    <svg
      width="18"
      height="18"
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="2.6"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
    >
      <path d="M19 12H5" />
      <path d="m11 6-6 6 6 6" />
    </svg>
  );
}

export default function Converter() {
  const [link, setLink] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [videoId, setVideoId] = useState<string | null>(null);
  const [job, setJob] = useState<DubJob | null>(null);
  const [startError, setStartError] = useState<string | null>(null);
  const [voices, setVoices] = useState<Voice[]>([]);
  const [voice, setVoice] = useState<string | null>(null);
  const inputRef = useRef<HTMLInputElement>(null);

  // Load the voice catalog; remember the listener's last pick.
  useEffect(() => {
    let cancelled = false;
    listVoices()
      .then((list) => {
        if (cancelled) return;
        const saved = window.localStorage.getItem(VOICE_KEY);
        setVoices(list);
        setVoice(
          list.some((item) => item.id === saved)
            ? saved
            : (list.find((item) => item.default)?.id ?? list[0]?.id ?? null),
        );
      })
      .catch(() => {}); // the server picks its default voice
    return () => {
      cancelled = true;
    };
  }, []);

  function chooseVoice(id: string) {
    setVoice(id);
    window.localStorage.setItem(VOICE_KEY, id);
  }

  // Poll the backend while a dub is running, so new chunks show up quickly.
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
          setJob((current) => ({
            ...(current ?? emptyJob(jobId, "failed")),
            stage: "failed",
            error: "Lost contact with the Voxa server.",
          }));
        }
      }
    }, 2000);
    return () => clearInterval(timer);
  }, [jobId, settled]);

  async function handleDub() {
    if (!videoId) return;
    setStartError(null);
    setJob(emptyJob("", "queued"));
    try {
      const id = await startDub(`https://www.youtube.com/watch?v=${videoId}`, voice);
      setJob(emptyJob(id, "queued"));
    } catch (caught) {
      setJob(
        emptyJob(
          "",
          "failed",
          caught instanceof Error ? caught.message : "Couldn't start dubbing.",
        ),
      );
    }
  }

  // Back to the landing view, ready for a new link. Clearing the job also stops the polling.
  function handleReset() {
    setVideoId(null);
    setJob(null);
    setStartError(null);
    setError(null);
    setLink("");
    window.scrollTo({ top: 0 });
    requestAnimationFrame(() => inputRef.current?.focus());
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
          <button type="button" onClick={handleReset} className="back-button self-start">
            <BackIcon />
            New video
          </button>
          <VideoHero
            key={videoId}
            videoId={videoId}
            streamSrc={job?.id && job.readySeconds > 0 ? streamUrl(job.id) : null}
            duration={job?.duration ?? 0}
            readySeconds={job?.readySeconds ?? 0}
            chunkEnds={job?.chunkEnds ?? []}
            downloadHref={job?.stage === "done" && job.id ? videoUrl(job.id, true) : null}
            stage={job?.stage ?? null}
            error={job?.error ?? startError}
            voices={voices}
            voice={voice}
            onVoiceChange={chooseVoice}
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
            ref={inputRef}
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
