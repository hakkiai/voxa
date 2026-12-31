const STAGES = [
  { title: "Fetch audio", detail: "Pull the original track" },
  { title: "Transcribe", detail: "Speech to text" },
  { title: "Hinglish rewrite", detail: "Natural, conversational tone" },
  { title: "Voice", detail: "Speak it in Hinglish" },
  { title: "Final cut", detail: "Merge audio with the video" },
];

export default function Cascade() {
  return (
    <section aria-label="Conversion pipeline" className="-mx-5 sm:-mx-6">
      <ol className="carousel flex gap-4 overflow-x-auto px-5 pb-4 sm:px-6">
        {STAGES.map((stage, index) => (
          <li
            key={stage.title}
            className="cascade-card glass flex min-h-36 w-56 shrink-0 flex-col justify-end rounded-3xl p-5"
            style={{ ["--i" as string]: index + 2 }}
          >
            <h3 className="text-2xl leading-tight font-black tracking-tight">{stage.title}</h3>
            <p className="mt-1 text-sm font-semibold text-muted">{stage.detail}</p>
            <p className="mt-3 text-xs font-extrabold tracking-widest text-muted/70 uppercase">
              Queued
            </p>
          </li>
        ))}
      </ol>
    </section>
  );
}
