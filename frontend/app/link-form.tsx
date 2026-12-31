"use client";

import { useState, type FormEvent } from "react";
import { extractVideoId } from "@/lib/youtube";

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
    <form onSubmit={handleSubmit} className="flex w-full flex-col gap-3" noValidate>
      <label htmlFor="youtube-link" className="sr-only">
        YouTube link
      </label>
      <div className="glass flex flex-col gap-2 rounded-3xl p-2 sm:flex-row">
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
          className="h-14 flex-1 rounded-2xl bg-transparent px-5 text-lg font-medium outline-none placeholder:text-muted/70"
        />
        <button
          type="submit"
          className="glass-button h-14 rounded-2xl px-7 text-base font-bold tracking-tight"
        >
          Convert to Hinglish
        </button>
      </div>
      {error && (
        <p id="youtube-link-error" role="alert" className="px-2 text-sm font-medium text-red-400">
          {error}
        </p>
      )}
      {videoId && (
        <p className="px-2 text-sm font-medium text-muted">
          Got it. Video ID: <code className="font-mono text-accent">{videoId}</code>
        </p>
      )}
    </form>
  );
}
