const STAGES = [
  { title: "Fetch audio", detail: "Pull the original track" },
  { title: "Transcribe", detail: "Speech to text" },
  { title: "Hinglish rewrite", detail: "Natural, conversational tone" },
  { title: "Voice", detail: "Speak it in Hinglish" },
  { title: "Final cut", detail: "Merge audio with the video" },
];

export default function Cascade() {
  return (
    <section aria-label="Conversion pipeline" className="-mx-5 sm:-mx-6 lg:-mx-16">
      <ol className="carousel flex gap-5 overflow-x-auto px-12 py-6 sm:px-16">
        {STAGES.map((stage, index) => (
          <li
            key={stage.title}
            className="cascade-card card-3d-scene w-56 shrink-0"
            style={{ ["--i" as string]: index + 2 }}
          >
            <div className="card-3d glass flex min-h-40 flex-col justify-end rounded-3xl p-5">
              <h3 className="text-2xl leading-tight font-black tracking-tight">{stage.title}</h3>
              <p className="mt-1 text-sm font-semibold text-muted">{stage.detail}</p>
              <p className="mt-3 text-xs font-extrabold tracking-widest text-muted/70 uppercase">
                Queued
              </p>
            </div>
          </li>
        ))}
      </ol>
    </section>
  );
}
