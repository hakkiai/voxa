"use client";

import { useEffect, useRef, useState } from "react";
import { voicePreviewUrl, type Voice } from "@/lib/dub";

function groupOf(voice: Voice): string {
  if (voice.id.includes("Multilingual")) return "Most natural";
  if (voice.id.startsWith("en-IN")) return "Indian English";
  return "Hindi-first";
}

function MicIcon() {
  return (
    <svg
      width="18"
      height="18"
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="2.2"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
    >
      <rect x="9" y="3" width="6" height="11.5" rx="3" />
      <path d="M5.5 11a6.5 6.5 0 0 0 13 0M12 17.5V21" />
    </svg>
  );
}

function PreviewIcon({ state }: { state: "idle" | "loading" | "playing" }) {
  if (state === "loading") return <span aria-hidden="true" className="voice-preview-spinner" />;
  return (
    <svg width="14" height="14" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true">
      {state === "playing" ? (
        <rect x="6" y="6" width="12" height="12" rx="2.5" />
      ) : (
        <path d="M7.5 5.2v13.6c0 .9 1 1.4 1.7.9l10.2-6.8a1.1 1.1 0 0 0 0-1.8L9.2 4.3c-.7-.5-1.7 0-1.7.9z" />
      )}
    </svg>
  );
}

interface VoicePickerProps {
  voices: Voice[];
  value: string | null;
  onChange: (id: string) => void;
  disabled?: boolean;
}

/** Choose the dubbing voice, with a short Hinglish preview of each one. */
export default function VoicePicker({ voices, value, onChange, disabled }: VoicePickerProps) {
  const rootRef = useRef<HTMLDivElement>(null);
  const audioRef = useRef<HTMLAudioElement | null>(null);
  const [open, setOpen] = useState(false);
  const [previewing, setPreviewing] = useState<{ id: string; playing: boolean } | null>(null);

  const selected = voices.find((voice) => voice.id === value) ?? voices[0];

  useEffect(() => {
    if (!open) return;
    const onPointer = (event: PointerEvent) => {
      if (!rootRef.current?.contains(event.target as Node)) setOpen(false);
    };
    const onKey = (event: KeyboardEvent) => {
      if (event.key === "Escape") setOpen(false);
    };
    document.addEventListener("pointerdown", onPointer);
    document.addEventListener("keydown", onKey);
    return () => {
      document.removeEventListener("pointerdown", onPointer);
      document.removeEventListener("keydown", onKey);
    };
  }, [open]);

  useEffect(() => () => audioRef.current?.pause(), []);

  function stopPreview() {
    audioRef.current?.pause();
    audioRef.current = null;
    setPreviewing(null);
  }

  function preview(id: string) {
    if (previewing?.id === id) {
      stopPreview();
      return;
    }
    audioRef.current?.pause();
    const audio = new Audio(voicePreviewUrl(id));
    audioRef.current = audio;
    setPreviewing({ id, playing: false });
    audio.onplaying = () => setPreviewing({ id, playing: true });
    audio.onended = () => setPreviewing((current) => (current?.id === id ? null : current));
    audio.onerror = () => setPreviewing((current) => (current?.id === id ? null : current));
    audio.play().catch(() => setPreviewing((current) => (current?.id === id ? null : current)));
  }

  if (!selected) return null;

  return (
    <div ref={rootRef} className="relative">
      <button
        type="button"
        onClick={() => setOpen((isOpen) => !isOpen)}
        disabled={disabled}
        aria-haspopup="listbox"
        aria-expanded={open}
        className="voice-trigger"
      >
        <MicIcon />
        <span className="text-white/55">Voice</span>
        <span>{selected.name}</span>
        <svg
          width="14"
          height="14"
          viewBox="0 0 24 24"
          aria-hidden="true"
          className="voice-chevron"
        >
          <path
            d="m6 9 6 6 6-6"
            fill="none"
            stroke="currentColor"
            strokeWidth="2.6"
            strokeLinecap="round"
          />
        </svg>
      </button>

      {open && (
        <div role="listbox" aria-label="Dubbing voice" className="voice-menu">
          {voices.map((voice, position) => {
            const group = groupOf(voice);
            const header = position === 0 || groupOf(voices[position - 1]) !== group ? group : null;
            const state =
              previewing?.id === voice.id ? (previewing.playing ? "playing" : "loading") : "idle";
            return (
              <div key={voice.id}>
                {header && <p className="voice-group">{header}</p>}
                <div
                  role="option"
                  tabIndex={0}
                  aria-selected={voice.id === selected.id}
                  onClick={() => {
                    onChange(voice.id);
                    setOpen(false);
                  }}
                  onKeyDown={(event) => {
                    if (event.key === "Enter" || event.key === " ") {
                      event.preventDefault();
                      onChange(voice.id);
                      setOpen(false);
                    }
                  }}
                  className="voice-option"
                >
                  <span className="voice-avatar" data-group={group}>
                    {voice.name[0]}
                  </span>
                  <span className="flex min-w-0 flex-1 flex-col">
                    <span className="text-sm font-bold text-white">{voice.name}</span>
                    <span className="truncate text-xs font-medium text-white/55">
                      {voice.description}
                    </span>
                  </span>
                  <button
                    type="button"
                    onClick={(event) => {
                      event.stopPropagation();
                      preview(voice.id);
                    }}
                    aria-label={state === "idle" ? `Preview ${voice.name}` : `Stop ${voice.name}`}
                    className="voice-preview"
                    data-state={state}
                  >
                    <PreviewIcon state={state} />
                  </button>
                </div>
              </div>
            );
          })}
          <p className="voice-footnote">Press play to hear a short Hinglish sample.</p>
        </div>
      )}
    </div>
  );
}
