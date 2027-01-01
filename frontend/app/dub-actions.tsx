import { type DubStage, type Voice } from "@/lib/dub";
import VoicePicker from "./voice-picker";

const PROGRESS: Record<Exclude<DubStage, "done" | "failed" | "streaming">, string> = {
  queued: "Starting up...",
  downloading: "Getting the video...",
  translating: "Writing the Hinglish...",
  speaking: "Recording the voice...",
  rendering: "Almost ready to play...",
  finishing: "Preparing the download...",
};

function formatTime(seconds: number): string {
  const whole = Math.floor(seconds);
  const h = Math.floor(whole / 3600);
  const m = Math.floor((whole % 3600) / 60);
  const s = String(whole % 60).padStart(2, "0");
  return h > 0 ? `${h}:${String(m).padStart(2, "0")}:${s}` : `${m}:${s}`;
}

function DownloadIcon() {
  return (
    <svg
      width="20"
      height="20"
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="2.6"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
    >
      <path d="M12 3v12" />
      <path d="m7 10 5 5 5-5" />
      <path d="M5 20h14" />
    </svg>
  );
}

function SparkleIcon() {
  return (
    <svg width="22" height="22" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true">
      <path d="M12 2l1.9 5.6L19.5 9.5l-5.6 1.9L12 17l-1.9-5.6L4.5 9.5l5.6-1.9L12 2z" />
      <path d="M19 15l.9 2.6L22.5 18.5l-2.6.9L19 22l-.9-2.6-2.6-.9 2.6-.9L19 15z" />
    </svg>
  );
}

interface DubActionsProps {
  stage: DubStage | null;
  error: string | null;
  downloadHref: string | null;
  duration: number;
  readySeconds: number;
  voices: Voice[];
  voice: string | null;
  onVoiceChange: (id: string) => void;
  onDub: () => void;
}

/** The main call to action, plus Download, sitting at the bottom right of the video. */
export default function DubActions({
  stage,
  error,
  downloadHref,
  duration,
  readySeconds,
  voices,
  voice,
  onVoiceChange,
  onDub,
}: DubActionsProps) {
  const running = stage !== null && stage !== "done" && stage !== "failed";
  const done = stage === "done";
  const failed = stage === "failed";
  const watchable = readySeconds > 0;
  const percent = duration > 0 ? Math.min(Math.round((readySeconds / duration) * 100), 100) : 0;
  const label = !running
    ? failed
      ? "Try again"
      : "Dub in Hinglish"
    : stage === "streaming"
      ? `Dubbing live... ${percent}%`
      : PROGRESS[stage];

  return (
    <div className="flex flex-col items-end gap-3">
      <div className="flex flex-wrap items-center justify-end gap-3">
        {!done && voices.length > 0 && (
          <VoicePicker voices={voices} value={voice} onChange={onVoiceChange} disabled={running} />
        )}

        {downloadHref ? (
          <a href={downloadHref} download className="download-button">
            <DownloadIcon />
            Download video
          </a>
        ) : (
          <span
            aria-disabled="true"
            title={running ? "Available once the whole video is dubbed" : undefined}
            className="download-button"
          >
            <DownloadIcon />
            Download video
          </span>
        )}

        {!done && (
          <button
            type="button"
            onClick={onDub}
            disabled={running}
            aria-busy={running}
            className={`dub-button ${running ? "dub-button-busy" : ""}`}
          >
            {running ? <span aria-hidden="true" className="dub-spinner" /> : <SparkleIcon />}
            {label}
          </button>
        )}
      </div>

      {running && !watchable && (
        <p role="status" className="text-sm font-semibold text-muted">
          Playback starts in a few seconds, as soon as the first minute is dubbed.
        </p>
      )}
      {running && watchable && (
        <p role="status" className="max-w-md text-right text-sm font-semibold text-muted">
          Watch now. {formatTime(readySeconds)} of {formatTime(duration)} is dubbed; the rest
          streams in a minute at a time.
        </p>
      )}
      {failed && error && (
        <p role="alert" className="max-w-md text-right text-sm font-semibold text-red-400">
          {error}
          {watchable && " You can still watch the part that was dubbed."}
        </p>
      )}
    </div>
  );
}
