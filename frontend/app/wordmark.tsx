"use client";

import { useEffect, useRef } from "react";

// Inter's cap height is ~0.727em, so the viewBox hugs the letters and the
// SVG can stretch them edge to edge.
const FONT_SIZE = 100;
const CAP_HEIGHT = 72.7;
const TEXT_LENGTH = 300;

function Letters({ fill }: { fill: string }) {
  return (
    <svg viewBox={`0 0 ${TEXT_LENGTH} ${CAP_HEIGHT}`} preserveAspectRatio="none" aria-hidden="true">
      <text
        className="wordmark-text"
        x="0"
        y={CAP_HEIGHT}
        fontSize={FONT_SIZE}
        textLength={TEXT_LENGTH}
        lengthAdjust="spacingAndGlyphs"
        fill={fill}
      >
        VOXA
      </text>
    </svg>
  );
}

export default function Wordmark() {
  const torchRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    function move(event: PointerEvent) {
      const el = torchRef.current;
      if (!el) return;
      el.style.setProperty("--mx", `${event.clientX}px`);
      el.style.setProperty("--my", `${event.clientY}px`);
    }
    function leave() {
      torchRef.current?.style.setProperty("--mx", "-999px");
    }
    window.addEventListener("pointermove", move);
    document.documentElement.addEventListener("pointerleave", leave);
    return () => {
      window.removeEventListener("pointermove", move);
      document.documentElement.removeEventListener("pointerleave", leave);
    };
  }, []);

  return (
    <div aria-hidden="true" className="wordmark">
      <div className="wordmark-base h-full w-full">
        <Letters fill="#ffffff" />
      </div>
      <div ref={torchRef} className="wordmark-torch">
        <Letters fill="#1ed760" />
      </div>
    </div>
  );
}
