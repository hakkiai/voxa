"use client";

import { useEffect, useRef } from "react";

// Two identical halves; the track slides left by exactly one half, so the loop is seamless.
function Row({ className }: { className: string }) {
  const half = [0, 1, 2];
  return (
    <div className="marquee-fade">
      <div className={`marquee-track ${className}`}>
        {[0, 1].flatMap((copy) => half.map((i) => <span key={`${copy}-${i}`}>VOXA</span>))}
      </div>
    </div>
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
    <>
      <div aria-hidden="true" className="wordmark">
        <Row className="marquee-base" />
      </div>
      <div ref={torchRef} aria-hidden="true" className="wordmark-torch">
        <Row className="marquee-lit" />
      </div>
    </>
  );
}
