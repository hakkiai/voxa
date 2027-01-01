"use client";

import {
  useCallback,
  useEffect,
  useRef,
  useState,
  useSyncExternalStore,
  type KeyboardEvent,
  type PointerEvent,
  type ReactNode,
} from "react";

const SPEEDS = [0.5, 0.75, 1, 1.25, 1.5, 1.75, 2];
const SKIP_SECONDS = 10;
const IDLE_MS = 2600;

type Status = "streaming" | "complete" | "stopped";

const noSubscription = () => () => {};

function clamp(value: number, low: number, high: number) {
  return Math.min(Math.max(value, low), high);
}

function formatTime(seconds: number): string {
  if (!Number.isFinite(seconds) || seconds < 0) seconds = 0;
  const whole = Math.floor(seconds);
  const h = Math.floor(whole / 3600);
  const m = Math.floor((whole % 3600) / 60);
  const s = String(whole % 60).padStart(2, "0");
  return h > 0 ? `${h}:${String(m).padStart(2, "0")}:${s}` : `${m}:${s}`;
}

/* ---------- Icons: one 24px family, rounded strokes ---------- */

function Svg({ children, size = 22 }: { children: ReactNode; size?: number }) {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="2"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
    >
      {children}
    </svg>
  );
}

const PlayIcon = ({ size = 22 }: { size?: number }) => (
  <Svg size={size}>
    <path
      d="M7.5 5.2v13.6c0 .9 1 1.4 1.7.9l10.2-6.8a1.1 1.1 0 0 0 0-1.8L9.2 4.3c-.7-.5-1.7 0-1.7.9z"
      fill="currentColor"
      stroke="none"
    />
  </Svg>
);

const PauseIcon = ({ size = 22 }: { size?: number }) => (
  <Svg size={size}>
    <rect x="6" y="4.5" width="4.2" height="15" rx="1.4" fill="currentColor" stroke="none" />
    <rect x="13.8" y="4.5" width="4.2" height="15" rx="1.4" fill="currentColor" stroke="none" />
  </Svg>
);

function SkipIcon({ forward }: { forward?: boolean }) {
  return (
    <Svg size={24}>
      <g transform={forward ? "matrix(-1 0 0 1 24 0)" : undefined}>
        <path d="M4.2 12.5A7.8 7.8 0 1 0 6.6 6.4" />
        <path d="M6.9 2.9 6.6 6.4 10.1 6.8" />
      </g>
      <text
        x="12.2"
        y="15.4"
        fill="currentColor"
        stroke="none"
        fontSize="7"
        fontWeight="800"
        textAnchor="middle"
        fontFamily="inherit"
      >
        10
      </text>
    </Svg>
  );
}

function VolumeIcon({ level }: { level: number }) {
  return (
    <Svg>
      <path d="M11 5.5 6.8 9H4v6h2.8l4.2 3.5z" fill="currentColor" />
      {level === 0 ? (
        <path d="m16 9.5 5 5m0-5-5 5" />
      ) : (
        <>
          <path d="M15.2 9.2a4 4 0 0 1 0 5.6" />
          {level > 0.5 && <path d="M18 6.5a8 8 0 0 1 0 11" />}
        </>
      )}
    </Svg>
  );
}

const PipIcon = () => (
  <Svg size={20}>
    <rect x="2.5" y="4.5" width="19" height="15" rx="2.6" />
    <rect x="12" y="11.6" width="6.6" height="5" rx="1.2" fill="currentColor" stroke="none" />
  </Svg>
);

const FullscreenIcon = ({ exit }: { exit: boolean }) => (
  <Svg size={20}>
    {exit ? (
      <path d="M9 4v3.5A1.5 1.5 0 0 1 7.5 9H4m16 0h-3.5A1.5 1.5 0 0 1 15 7.5V4m0 16v-3.5a1.5 1.5 0 0 1 1.5-1.5H20M4 15h3.5A1.5 1.5 0 0 1 9 16.5V20" />
    ) : (
      <path d="M4 9V5.5A1.5 1.5 0 0 1 5.5 4H9m6 0h3.5A1.5 1.5 0 0 1 20 5.5V9m0 6v3.5a1.5 1.5 0 0 1-1.5 1.5H15m-6 0H5.5A1.5 1.5 0 0 1 4 18.5V15" />
    )}
  </Svg>
);

const CheckIcon = () => (
  <Svg size={14}>
    <path d="m5 12.5 4.5 4.5L19 7.5" strokeWidth="3" />
  </Svg>
);

/* ---------- Timeline ---------- */

interface TimelineProps {
  total: number;
  current: number;
  buffered: number;
  ready: number;
  chunkEnds: number[];
  streaming: boolean;
  onSeek: (seconds: number) => void;
}

/** The scrubber: played, buffered and dubbed ranges, the minute being dubbed right now, and a hover preview. */
function Timeline({
  total,
  current,
  buffered,
  ready,
  chunkEnds,
  streaming,
  onSeek,
}: TimelineProps) {
  const trackRef = useRef<HTMLDivElement>(null);
  const [hover, setHover] = useState<number | null>(null);
  const [drag, setDrag] = useState<number | null>(null);

  const percent = (value: number) => (total > 0 ? clamp((value / total) * 100, 0, 100) : 0);
  const timeAt = (clientX: number) => {
    const rect = trackRef.current?.getBoundingClientRect();
    if (!rect || rect.width === 0) return 0;
    return clamp((clientX - rect.left) / rect.width, 0, 1) * total;
  };

  const shown = drag ?? current;
  const dubbingUntil = chunkEnds.find((end) => end > ready + 0.5) ?? Math.min(ready + 60, total);
  const pendingLeft = percent(ready);
  const pendingWidth = Math.max(percent(dubbingUntil) - pendingLeft, 0);

  function handleKey(event: KeyboardEvent<HTMLDivElement>) {
    const steps: Record<string, number> = {
      ArrowLeft: -5,
      ArrowRight: 5,
      PageDown: -60,
      PageUp: 60,
    };
    if (event.key in steps) onSeek(current + steps[event.key]);
    else if (event.key === "Home") onSeek(0);
    else if (event.key === "End") onSeek(total);
    else return;
    event.preventDefault();
    event.stopPropagation();
  }

  return (
    <div
      role="slider"
      tabIndex={0}
      aria-label="Seek"
      aria-valuemin={0}
      aria-valuemax={Math.round(total)}
      aria-valuenow={Math.round(shown)}
      aria-valuetext={`${formatTime(shown)} of ${formatTime(total)}`}
      data-dragging={drag !== null || undefined}
      className="timeline"
      onKeyDown={handleKey}
      onPointerDown={(event: PointerEvent<HTMLDivElement>) => {
        event.currentTarget.setPointerCapture(event.pointerId);
        setDrag(timeAt(event.clientX));
      }}
      onPointerMove={(event) => {
        const at = timeAt(event.clientX);
        setHover(at);
        if (drag !== null) setDrag(at);
      }}
      onPointerUp={() => {
        if (drag !== null) onSeek(drag);
        setDrag(null);
      }}
      onPointerCancel={() => setDrag(null)}
      onPointerLeave={() => setHover(null)}
    >
      <div ref={trackRef} className="timeline-track">
        <div className="timeline-ready" style={{ width: `${percent(ready)}%` }} />
        {streaming && pendingWidth > 0 && (
          <div
            className="timeline-pending"
            style={{ left: `${pendingLeft}%`, width: `${pendingWidth}%` }}
          />
        )}
        <div
          className="timeline-buffered"
          style={{ width: `${Math.min(percent(Math.max(buffered, shown)), percent(ready))}%` }}
        />
        <div className="timeline-played" style={{ width: `${percent(shown)}%` }} />
        {chunkEnds
          .filter((end) => end < ready - 0.5)
          .map((end) => (
            <span key={end} className="timeline-tick" style={{ left: `${percent(end)}%` }} />
          ))}
      </div>
      <div className="timeline-thumb" style={{ left: `${percent(shown)}%` }} />
      {hover !== null && (
        <div className="timeline-tip" style={{ left: `${clamp(percent(hover), 4, 96)}%` }}>
          <span>{formatTime(hover)}</span>
          {hover > ready + 0.5 && <small>{streaming ? "Dubbing soon" : "Not dubbed"}</small>}
        </div>
      )}
    </div>
  );
}

/* ---------- Player ---------- */

interface DubbedPlayerProps {
  /** HLS playlist URL. It keeps growing while the rest of the video is dubbed. */
  src: string;
  poster: string;
  /** Length of the whole video, in seconds. */
  duration: number;
  /** How far from the start the video is dubbed and can be watched. */
  readySeconds: number;
  /** Where each streamed chunk ends, in seconds. */
  chunkEnds: number[];
  status: Status;
}

export default function DubbedPlayer({
  src,
  poster,
  duration,
  readySeconds,
  chunkEnds,
  status,
}: DubbedPlayerProps) {
  const shellRef = useRef<HTMLDivElement>(null);
  const videoRef = useRef<HTMLVideoElement>(null);
  const speedMenuRef = useRef<HTMLDivElement>(null);
  const hintTimer = useRef<ReturnType<typeof setTimeout> | null>(null);
  const idleTimer = useRef<ReturnType<typeof setTimeout> | null>(null);

  const [playing, setPlaying] = useState(false);
  const [current, setCurrent] = useState(0);
  const [buffered, setBuffered] = useState(0);
  const [waiting, setWaiting] = useState(false);
  const [volume, setVolume] = useState(1);
  const [muted, setMuted] = useState(false);
  const [rate, setRate] = useState(1);
  const [speedOpen, setSpeedOpen] = useState(false);
  const [fullscreen, setFullscreen] = useState(false);
  const [idle, setIdle] = useState(false);
  const [hint, setHint] = useState<string | null>(null);
  const [flash, setFlash] = useState<number | null>(null);
  const pipSupported = useSyncExternalStore(
    noSubscription,
    () => document.pictureInPictureEnabled === true,
    () => false,
  );

  const streaming = status === "streaming";
  const total = duration > 0 ? duration : readySeconds;
  // Only the dubbed part can be watched (the rest is still being dubbed, or dubbing stopped).
  const seekLimit = readySeconds < total ? Math.max(readySeconds - 0.5, 0) : total;
  const percentReady = total > 0 ? Math.min(Math.round((readySeconds / total) * 100), 100) : 0;
  // Playback caught up with the dubbing: the next minute is on its way.
  const waitingForDub = streaming && waiting && current >= readySeconds - SKIP_SECONDS;

  // Attach the stream. hls.js powers Chrome/Firefox/Edge; Safari plays HLS natively.
  useEffect(() => {
    const video = videoRef.current;
    if (!video) return;
    let destroyed = false;
    let cleanup = () => {};

    (async () => {
      const { default: Hls } = await import("hls.js");
      if (destroyed) return;
      if (Hls.isSupported()) {
        const hls = new Hls({ startPosition: 0, maxBufferLength: 60 });
        hls.on(Hls.Events.ERROR, (_event, data) => {
          if (!data.fatal) return;
          if (data.type === Hls.ErrorTypes.NETWORK_ERROR) hls.startLoad();
          else if (data.type === Hls.ErrorTypes.MEDIA_ERROR) hls.recoverMediaError();
        });
        hls.loadSource(src);
        hls.attachMedia(video);
        hls.once(Hls.Events.MANIFEST_PARSED, () => {
          video.play().catch(() => {}); // autoplay may be blocked; the play button still works
        });
        cleanup = () => hls.destroy();
      } else if (video.canPlayType("application/vnd.apple.mpegurl")) {
        video.src = src;
        video.play().catch(() => {});
        cleanup = () => {
          video.removeAttribute("src");
          video.load();
        };
      }
    })();

    return () => {
      destroyed = true;
      cleanup();
    };
  }, [src]);

  useEffect(() => {
    const onFullscreen = () => setFullscreen(document.fullscreenElement === shellRef.current);
    document.addEventListener("fullscreenchange", onFullscreen);
    return () => {
      document.removeEventListener("fullscreenchange", onFullscreen);
      if (hintTimer.current) clearTimeout(hintTimer.current);
      if (idleTimer.current) clearTimeout(idleTimer.current);
    };
  }, []);

  // Close the speed menu on outside click or Escape.
  useEffect(() => {
    if (!speedOpen) return;
    const onPointer = (event: globalThis.PointerEvent) => {
      if (!speedMenuRef.current?.contains(event.target as Node)) setSpeedOpen(false);
    };
    const onKey = (event: globalThis.KeyboardEvent) => {
      if (event.key === "Escape") setSpeedOpen(false);
    };
    document.addEventListener("pointerdown", onPointer);
    document.addEventListener("keydown", onKey);
    return () => {
      document.removeEventListener("pointerdown", onPointer);
      document.removeEventListener("keydown", onKey);
    };
  }, [speedOpen]);

  const flashHint = useCallback((message: string) => {
    setHint(message);
    if (hintTimer.current) clearTimeout(hintTimer.current);
    hintTimer.current = setTimeout(() => setHint(null), 2600);
  }, []);

  // In full screen the dock and cursor hide after a moment without movement.
  const wake = useCallback(() => {
    setIdle(false);
    if (idleTimer.current) clearTimeout(idleTimer.current);
    idleTimer.current = setTimeout(() => setIdle(true), IDLE_MS);
  }, []);

  const togglePlay = useCallback(() => {
    const video = videoRef.current;
    if (!video) return;
    if (video.paused) {
      video.play().catch(() => {});
      setFlash(Date.now()); // a brief play icon confirms the resume; pausing shows the big button
    } else {
      video.pause();
    }
  }, []);

  const seekTo = useCallback(
    (target: number) => {
      const video = videoRef.current;
      if (!video) return;
      let time = Math.max(0, target);
      if (time > seekLimit) {
        time = seekLimit;
        flashHint(
          streaming
            ? "That part is still being dubbed. It'll be ready in a moment."
            : "Only this much of the video was dubbed.",
        );
      }
      video.currentTime = time;
      setCurrent(time);
    },
    [seekLimit, streaming, flashHint],
  );

  const skip = useCallback(
    (delta: number) => seekTo((videoRef.current?.currentTime ?? 0) + delta),
    [seekTo],
  );

  const toggleMute = useCallback(() => {
    const video = videoRef.current;
    if (!video) return;
    video.muted = !video.muted;
    if (!video.muted && video.volume === 0) video.volume = 0.6;
  }, []);

  const changeVolume = useCallback((value: number) => {
    const video = videoRef.current;
    if (!video) return;
    video.volume = value;
    video.muted = value === 0;
  }, []);

  const changeRate = useCallback((value: number) => {
    const video = videoRef.current;
    if (video) video.playbackRate = value;
    setSpeedOpen(false);
  }, []);

  const toggleFullscreen = useCallback(() => {
    const shell = shellRef.current;
    if (!shell) return;
    if (document.fullscreenElement) document.exitFullscreen().catch(() => {});
    else shell.requestFullscreen().catch(() => {});
  }, []);

  const togglePip = useCallback(() => {
    const video = videoRef.current;
    if (!video) return;
    if (document.pictureInPictureElement) document.exitPictureInPicture().catch(() => {});
    else video.requestPictureInPicture().catch(() => {});
  }, []);

  function handleKeyDown(event: KeyboardEvent<HTMLDivElement>) {
    const target = event.target as HTMLElement;
    if (target.tagName === "INPUT") return;
    const onButton = target.tagName === "BUTTON";
    switch (event.key) {
      case " ":
        if (onButton) return;
        event.preventDefault();
        togglePlay();
        break;
      case "k":
        togglePlay();
        break;
      case "ArrowLeft":
        event.preventDefault();
        skip(-5);
        break;
      case "ArrowRight":
        event.preventDefault();
        skip(5);
        break;
      case "j":
        skip(-SKIP_SECONDS);
        break;
      case "l":
        skip(SKIP_SECONDS);
        break;
      case "m":
        toggleMute();
        break;
      case "f":
        toggleFullscreen();
        break;
      default:
        return;
    }
    wake();
  }

  const level = muted ? 0 : volume;

  return (
    <div
      ref={shellRef}
      tabIndex={0}
      aria-label="Dubbed video player"
      onKeyDown={handleKeyDown}
      onPointerMove={fullscreen ? wake : undefined}
      data-fullscreen={fullscreen || undefined}
      data-idle={(fullscreen && idle && playing && !speedOpen) || undefined}
      className="player-shell"
    >
      <div className="player-stage">
        <video
          ref={videoRef}
          poster={poster}
          playsInline
          preload="auto"
          onClick={() => {
            togglePlay();
            shellRef.current?.focus({ preventScroll: true });
          }}
          onDoubleClick={toggleFullscreen}
          onPlay={() => setPlaying(true)}
          onPause={() => setPlaying(false)}
          onWaiting={() => setWaiting(true)}
          onPlaying={() => setWaiting(false)}
          onCanPlay={() => setWaiting(false)}
          onTimeUpdate={(event) => setCurrent(event.currentTarget.currentTime)}
          onProgress={(event) => {
            const ranges = event.currentTarget.buffered;
            setBuffered(ranges.length ? ranges.end(ranges.length - 1) : 0);
          }}
          onVolumeChange={(event) => {
            setVolume(event.currentTarget.volume);
            setMuted(event.currentTarget.muted);
          }}
          onRateChange={(event) => setRate(event.currentTarget.playbackRate)}
          className="player-video"
        />

        {!playing && !waiting && (
          <button type="button" onClick={togglePlay} aria-label="Play" className="player-big-play">
            <PlayIcon size={38} />
          </button>
        )}

        {flash !== null && playing && (
          <div key={flash} aria-hidden="true" className="player-flash">
            <PlayIcon size={30} />
          </div>
        )}

        {waiting && (
          <div className="pointer-events-none absolute inset-0 grid place-items-center">
            <div className="flex flex-col items-center gap-3">
              <span aria-hidden="true" className="player-spinner" />
              {waitingForDub && <p className="player-toast">Dubbing the next minute...</p>}
            </div>
          </div>
        )}

        {hint && (
          <p role="status" className="player-toast absolute top-4 left-1/2 -translate-x-1/2">
            {hint}
          </p>
        )}
      </div>

      <div className="dock-wrap">
        <div className="player-dock">
          <Timeline
            total={total}
            current={current}
            buffered={buffered}
            ready={readySeconds}
            chunkEnds={chunkEnds}
            streaming={streaming}
            onSeek={seekTo}
          />

          <div className="dock-row">
            <div className="dock-side">
              <span
                className="dock-status"
                data-state={waitingForDub ? "catching-up" : status}
                title={
                  streaming
                    ? `Dubbed up to ${formatTime(readySeconds)}; the rest streams in minute by minute`
                    : undefined
                }
              >
                {status === "complete" ? <CheckIcon /> : <span className="dock-status-dot" />}
                <span className="dock-status-label">
                  {status === "complete"
                    ? "Fully dubbed"
                    : status === "stopped"
                      ? "Partly dubbed"
                      : waitingForDub
                        ? "Dubbing next"
                        : `Live dub · ${percentReady}%`}
                </span>
              </span>
              <span className="dock-time">
                <span className="text-white">{formatTime(current)}</span>
                <span className="text-white/45"> / {formatTime(total)}</span>
              </span>
            </div>

            <div className="dock-center">
              <button
                type="button"
                onClick={() => skip(-SKIP_SECONDS)}
                aria-label="Back 10 seconds"
                data-tip="Back 10s · J"
                className="dock-button"
              >
                <SkipIcon />
              </button>
              <button
                type="button"
                onClick={togglePlay}
                aria-label={playing ? "Pause" : "Play"}
                data-tip={playing ? "Pause · K" : "Play · K"}
                className="dock-play"
              >
                {playing ? <PauseIcon size={24} /> : <PlayIcon size={24} />}
              </button>
              <button
                type="button"
                onClick={() => skip(SKIP_SECONDS)}
                aria-label="Forward 10 seconds"
                data-tip="Forward 10s · L"
                className="dock-button"
              >
                <SkipIcon forward />
              </button>
            </div>

            <div className="dock-side justify-end">
              <div ref={speedMenuRef} className="relative">
                <button
                  type="button"
                  onClick={() => setSpeedOpen((open) => !open)}
                  aria-haspopup="menu"
                  aria-expanded={speedOpen}
                  aria-label={`Playback speed ${rate}x`}
                  data-tip={speedOpen ? undefined : "Speed"}
                  className="dock-button dock-speed"
                >
                  {rate}×
                </button>
                {speedOpen && (
                  <div role="menu" className="dock-menu">
                    <p className="dock-menu-title">Speed</p>
                    {SPEEDS.map((speed) => (
                      <button
                        key={speed}
                        type="button"
                        role="menuitemradio"
                        aria-checked={speed === rate}
                        onClick={() => changeRate(speed)}
                        className="dock-menu-item"
                      >
                        <span>{speed === 1 ? "Normal" : `${speed}×`}</span>
                        {speed === rate && <CheckIcon />}
                      </button>
                    ))}
                  </div>
                )}
              </div>

              <div className="dock-volume">
                <button
                  type="button"
                  onClick={toggleMute}
                  aria-label={muted ? "Unmute" : "Mute"}
                  data-tip={muted ? "Unmute · M" : "Mute · M"}
                  className="dock-button"
                >
                  <VolumeIcon level={level} />
                </button>
                <input
                  type="range"
                  aria-label="Volume"
                  min={0}
                  max={1}
                  step={0.05}
                  value={level}
                  onChange={(event) => changeVolume(Number(event.target.value))}
                  className="dock-volume-slider"
                  style={{ ["--level" as string]: `${level * 100}%` }}
                />
              </div>

              {pipSupported && (
                <button
                  type="button"
                  onClick={togglePip}
                  aria-label="Picture in picture"
                  data-tip="Mini player"
                  className="dock-button hidden sm:inline-flex"
                >
                  <PipIcon />
                </button>
              )}
              <button
                type="button"
                onClick={toggleFullscreen}
                aria-label={fullscreen ? "Exit full screen" : "Full screen"}
                data-tip={fullscreen ? "Exit full screen · F" : "Full screen · F"}
                className="dock-button"
              >
                <FullscreenIcon exit={fullscreen} />
              </button>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
