import { videoUrl, type DubStage } from "@/lib/dub";

const STATUS: Record<DubStage, string> = {
  queued: "Starting up...",
  downloading: "Downloading the video...",
  dubbing: "Dubbing in Hinglish. This can take a few minutes.",
  finishing: "Putting it all together...",
  done: "Your Hinglish video is ready.",
  failed: "Something went wrong.",
};

interface CascadeProps {
  stage: DubStage | null;
  error: string | null;
  jobId: string | null;
  onDub: () => void;
}

function DownloadIcon() {
  return (
    <svg
      width="22"
      height="22"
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

export default function Cascade({ stage, error, jobId, onDub }: CascadeProps) {
  const running = stage !== null && stage !== "done" && stage !== "failed";
  const done = stage === "done" && jobId !== null;

  let detail = "Convert the audio to natural Hinglish";
  if (stage) detail = stage === "failed" && error ? error : STATUS[stage];

  return (
    <section aria-label="Dubbing" className="-mx-5 flex flex-col items-center sm:-mx-6 lg:-mx-16">
      <div className="carousel -my-8 flex w-full justify-center overflow-x-auto px-12 py-16 sm:px-16">
        <div
          className="cascade-card card-3d-scene w-80 max-w-full shrink-0"
          style={{ ["--i" as string]: 2 }}
        >
          <button
            type="button"
            onClick={onDub}
            disabled={running || done}
            aria-live="polite"
            className={`card-3d glass flex min-h-44 w-full flex-col justify-end rounded-3xl p-6 text-left disabled:cursor-default ${
              running || done ? "" : "card-interactive cursor-pointer"
            }`}
          >
            <h3 className="text-3xl leading-tight font-black tracking-tight">
              {stage === "failed" ? "Try again" : done ? "Dubbed" : "Dub in Hinglish"}
            </h3>
            <p className="mt-1 text-sm font-semibold text-muted">{detail}</p>
            {running && (
              <p className="mt-3 text-xs font-extrabold tracking-widest text-accent uppercase">
                Working
              </p>
            )}
          </button>
        </div>
      </div>

      {done ? (
        <a
          href={videoUrl(jobId, true)}
          download
          className="download-button cascade-card"
          style={{ ["--i" as string]: 0 }}
        >
          <DownloadIcon />
          Download video
        </a>
      ) : (
        <span aria-disabled="true" className="download-button">
          <DownloadIcon />
          Download video
        </span>
      )}
    </section>
  );
}
