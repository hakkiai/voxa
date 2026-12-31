"use client";

import { useEffect, useRef } from "react";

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
        VOXA
      </div>
      <div ref={torchRef} aria-hidden="true" className="wordmark-torch">
        VOXA
      </div>
    </>
  );
}
