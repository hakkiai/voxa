"use client";

import { useState } from "react";
import type { DubStage, Voice } from "@/lib/dub";
import DubActions from "./dub-actions";
import DubbedPlayer from "./dubbed-player";

// maxresdefault is sharp but missing for some videos; fall back to hqdefault.
function thumbnail(videoId: string, quality: "maxresdefault" | "hqdefault") {
  return `https://i.ytimg.com/vi/${videoId}/${quality}.jpg`;
}

interface VideoHeroProps {
  videoId: string;
  /** Live stream of the dubbed video; when set, the thumbnail becomes a player. */
  streamSrc?: string | null;
  /** Length of the whole video, in seconds. */
  duration: number;
  /** How much of the video, from the start, is dubbed so far. */
  readySeconds: number;
  /** Where each streamed chunk ends, in seconds. */
  chunkEnds: number[];
  /** Download link for the dubbed video; the button is disabled until this is set. */
  downloadHref?: string | null;
  stage: DubStage | null;
  error: string | null;
  voices: Voice[];
  voice: string | null;
  onVoiceChange: (id: string) => void;
  onDub: () => void;
}

export default function VideoHero({
  videoId,
  streamSrc,
  duration,
  readySeconds,
  chunkEnds,
  downloadHref,
  stage,
  error,
  voices,
  voice,
  onVoiceChange,
  onDub,
}: VideoHeroProps) {
  const [quality, setQuality] = useState<"maxresdefault" | "hqdefault">("maxresdefault");
  const src = thumbnail(videoId, quality);
  const frame = "glass aspect-video w-full rounded-3xl object-cover sm:rounded-[2rem]";
  const status =
    stage === "done" || readySeconds >= duration
      ? "complete"
      : stage === "failed"
        ? "stopped"
        : "streaming";

  return (
    <div className="flex w-full flex-col gap-5 lg:-mx-16 lg:w-[calc(100%+8rem)]">
      <div className="cascade-card relative isolate w-full" style={{ ["--i" as string]: 0 }}>
        {/* Ambient light: a blurred copy of the frame glowing out from underneath. */}
        <div aria-hidden="true" className="ambient" style={{ backgroundImage: `url(${src})` }} />
        {streamSrc ? (
          <DubbedPlayer
            src={streamSrc}
            poster={src}
            duration={duration}
            readySeconds={readySeconds}
            chunkEnds={chunkEnds}
            status={status}
          />
        ) : (
          // eslint-disable-next-line @next/next/no-img-element -- remote YouTube thumbnail with onError fallback
          <img
            src={src}
            alt="Video thumbnail"
            onError={() => setQuality("hqdefault")}
            onLoad={(event) => {
              // YouTube answers a missing maxres image with a tiny grey placeholder, not an error.
              if (event.currentTarget.naturalWidth <= 120) setQuality("hqdefault");
            }}
            className={frame}
          />
        )}
      </div>

      <DubActions
        stage={stage}
        error={error}
        downloadHref={downloadHref ?? null}
        duration={duration}
        readySeconds={readySeconds}
        voices={voices}
        voice={voice}
        onVoiceChange={onVoiceChange}
        onDub={onDub}
      />
    </div>
  );
}
