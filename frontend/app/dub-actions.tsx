import { type DubStage } from "@/lib/dub";

const PROGRESS: Record<Exclude<DubStage, "done" | "failed">, string> = {
  queued: "Starting up...",
  downloading: "Downloading the video...",
  translating: "Rewriting in Hinglish...",
  speaking: "Recording the Hinglish voice...",
  finishing: "Putting it all together...",
};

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
  onDub: () => void;
}

/** The main call to action, plus Download, sitting at the bottom right of the video. */
export default function DubActions({ stage, error, downloadHref, onDub }: DubActionsProps) {
  const running = stage !== null && stage !== "done" && stage !== "failed";
  const done = stage === "done";
  const failed = stage === "failed";

  return (
    <div className="flex flex-col items-end gap-3">
      <div className="flex flex-wrap items-center justify-end gap-3">
        {downloadHref ? (
          <a href={downloadHref} download className="download-button">
            <DownloadIcon />
            Download video
          </a>
        ) : (
          <span aria-disabled="true" className="download-button">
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
            {running ? PROGRESS[stage] : failed ? "Try again" : "Dub in Hinglish"}
          </button>
        )}
      </div>

      {running && (
        <p role="status" className="text-sm font-semibold text-muted">
          This can take a few minutes. You can keep this tab open.
        </p>
      )}
      {failed && error && (
        <p role="alert" className="max-w-md text-right text-sm font-semibold text-red-400">
          {error}
        </p>
      )}
    </div>
  );
}
