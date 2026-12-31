"use client";

import { useState } from "react";
import type { DubStage } from "@/lib/dub";
import DubActions from "./dub-actions";

// maxresdefault is sharp but missing for some videos; fall back to hqdefault.
function thumbnail(videoId: string, quality: "maxresdefault" | "hqdefault") {
  return `https://i.ytimg.com/vi/${videoId}/${quality}.jpg`;
}

interface VideoHeroProps {
  videoId: string;
  /** URL of the dubbed video; when set, the thumbnail becomes a player. */
  dubbedSrc?: string | null;
  /** Download link for the dubbed video; the button is disabled until this is set. */
  downloadHref?: string | null;
  stage: DubStage | null;
  error: string | null;
  onDub: () => void;
}

export default function VideoHero({
  videoId,
  dubbedSrc,
  downloadHref,
  stage,
  error,
  onDub,
}: VideoHeroProps) {
  const [quality, setQuality] = useState<"maxresdefault" | "hqdefault">("maxresdefault");
  const src = thumbnail(videoId, quality);
  const frame = "glass aspect-video w-full rounded-3xl object-cover sm:rounded-[2rem]";

  return (
    <div className="flex w-full flex-col gap-5 lg:-mx-16 lg:w-[calc(100%+8rem)]">
      <div className="cascade-card relative isolate w-full" style={{ ["--i" as string]: 0 }}>
        {/* Ambient light: a blurred copy of the frame glowing out from underneath. */}
        <div aria-hidden="true" className="ambient" style={{ backgroundImage: `url(${src})` }} />
        {dubbedSrc ? (
          <video
            src={dubbedSrc}
            poster={src}
            controls
            playsInline
            autoPlay
            className={`${frame} bg-black`}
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

      <DubActions stage={stage} error={error} downloadHref={downloadHref ?? null} onDub={onDub} />
    </div>
  );
}
