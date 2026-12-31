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

export default function Cascade({ stage, error, jobId, onDub }: CascadeProps) {
  const running = stage !== null && stage !== "done" && stage !== "failed";
  const done = stage === "done" && jobId !== null;

  let detail = "Convert the audio to natural Hinglish";
  if (stage) detail = stage === "failed" && error ? error : STATUS[stage];

  return (
    <section aria-label="Dubbing" className="-mx-5 sm:-mx-6 lg:-mx-16">
      <ol className="carousel flex gap-5 overflow-x-auto px-12 py-6 sm:px-16 [&>li:first-child]:ml-auto [&>li:last-child]:mr-auto">
        <li className="cascade-card card-3d-scene w-72 shrink-0" style={{ ["--i" as string]: 2 }}>
          <button
            type="button"
            onClick={onDub}
            disabled={running || done}
            aria-live="polite"
            className="card-3d glass flex min-h-44 w-full cursor-pointer flex-col justify-end rounded-3xl p-5 text-left disabled:cursor-default"
          >
            <h3 className="text-2xl leading-tight font-black tracking-tight">
              {stage === "failed" ? "Try again" : done ? "Dubbed" : "Dub in Hinglish"}
            </h3>
            <p className="mt-1 text-sm font-semibold text-muted">{detail}</p>
            {running && (
              <p className="mt-3 text-xs font-extrabold tracking-widest text-accent uppercase">
                Working
              </p>
            )}
          </button>
        </li>
        <li className="cascade-card card-3d-scene w-72 shrink-0" style={{ ["--i" as string]: 3 }}>
          {done ? (
            <a
              href={videoUrl(jobId, true)}
              className="card-3d glass flex min-h-44 flex-col justify-end rounded-3xl p-5"
            >
              <h3 className="text-2xl leading-tight font-black tracking-tight">Download</h3>
              <p className="mt-1 text-sm font-semibold text-muted">Save the Hinglish video (MP4)</p>
            </a>
          ) : (
            <div
              aria-disabled="true"
              className="card-3d glass flex min-h-44 flex-col justify-end rounded-3xl p-5 opacity-50"
            >
              <h3 className="text-2xl leading-tight font-black tracking-tight">Download</h3>
              <p className="mt-1 text-sm font-semibold text-muted">Available once dubbed</p>
            </div>
          )}
        </li>
      </ol>
    </section>
  );
}
