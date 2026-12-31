"use client";

import { useState, type FormEvent } from "react";
import { extractVideoId } from "@/lib/youtube";
import Cascade from "./cascade";

export default function LinkForm() {
  const [link, setLink] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [videoId, setVideoId] = useState<string | null>(null);

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const id = extractVideoId(link);
    if (!id) {
      setVideoId(null);
      setError("That doesn't look like a valid YouTube video link.");
      return;
    }
    setError(null);
    setVideoId(id);
  }

  return (
    <>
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
            className="h-14 rounded-2xl bg-transparent sm:flex-1 px-4 text-lg sm:h-16 sm:px-6 sm:text-xl font-semibold text-black outline-none placeholder:text-zinc-500"
          />
          <button
            type="submit"
            className="glass-button-dark h-14 rounded-2xl px-9 text-lg sm:h-16 font-bold tracking-tight"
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
      {videoId && <Cascade key={videoId} videoId={videoId} />}
    </>
  );
}
