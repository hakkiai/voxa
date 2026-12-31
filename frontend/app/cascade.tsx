const STAGES = [
  { title: "Fetch audio", detail: "Pull the original track" },
  { title: "Transcribe", detail: "Speech to text" },
  { title: "Hinglish rewrite", detail: "Natural, conversational tone" },
  { title: "Voice", detail: "Speak it in Hinglish" },
  { title: "Final cut", detail: "Merge audio with the video" },
];

export default function Cascade({ videoId }: { videoId: string }) {
  return (
    <section aria-label="Conversion pipeline" className="-mx-5 sm:-mx-6">
      <ol className="carousel flex gap-4 overflow-x-auto px-5 pb-4 sm:px-6">
        <li
          className="cascade-card glass relative aspect-video w-64 shrink-0 overflow-hidden rounded-3xl bg-cover bg-center sm:w-96"
          style={{
            ["--i" as string]: 0,
            backgroundImage: `url(https://i.ytimg.com/vi/${videoId}/hqdefault.jpg)`,
          }}
        >
          <span className="absolute bottom-3 left-3 rounded-full bg-black/60 px-3 py-1 text-xs font-bold backdrop-blur-md">
            Your video
          </span>
        </li>
        {STAGES.map((stage, index) => (
          <li
            key={stage.title}
            className="cascade-card glass flex w-56 shrink-0 flex-col justify-between rounded-3xl p-5"
            style={{ ["--i" as string]: index + 1 }}
          >
            <span className="font-mono text-sm font-bold text-accent">
              {String(index + 1).padStart(2, "0")}
            </span>
            <div>
              <h3 className="text-xl leading-tight font-extrabold tracking-tight">{stage.title}</h3>
              <p className="mt-1 text-sm font-medium text-muted">{stage.detail}</p>
              <p className="mt-3 text-xs font-bold tracking-widest text-muted/70 uppercase">
                Queued
              </p>
            </div>
          </li>
        ))}
      </ol>
    </section>
  );
}
