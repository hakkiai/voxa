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
      <label htmlFor="youtube-link" className="text-sm font-medium">
        YouTube link
      </label>
      <div className="flex flex-col gap-3 sm:flex-row">
        <input
          id="youtube-link"
          type="url"
          inputMode="url"
          autoComplete="off"
          placeholder="https://www.youtube.com/watch?v=..."
          value={link}
          onChange={(event) => setLink(event.target.value)}
          aria-invalid={error !== null}
          aria-describedby={error ? "youtube-link-error" : undefined}
          className="h-12 flex-1 rounded-lg border border-black/15 bg-transparent px-4 outline-none focus:border-foreground dark:border-white/20"
        />
        <button
          type="submit"
          className="h-12 rounded-lg bg-foreground px-6 font-medium text-background transition-opacity hover:opacity-85"
        >
          Convert to Hinglish
        </button>
      </div>
      {error && (
        <p id="youtube-link-error" role="alert" className="text-sm text-red-600 dark:text-red-400">
          {error}
        </p>
      )}
      {videoId && (
        <p className="text-sm text-zinc-600 dark:text-zinc-400">
          Got it. Video ID: <code className="font-mono">{videoId}</code>
        </p>
      )}
    </form>
  );
}
