import LinkForm from "./link-form";

export default function Home() {
  return (
    <main className="mx-auto flex w-full max-w-3xl flex-1 flex-col justify-center gap-10 px-6 py-24">
      <header className="flex flex-col gap-4">
        <p className="text-sm font-bold tracking-[0.2em] text-accent uppercase">Voxa</p>
        <h1 className="text-5xl leading-[1.02] font-black tracking-tighter sm:text-7xl">
          Any YouTube video.
          <br />
          <span className="text-muted">Now in Hinglish.</span>
        </h1>
        <p className="max-w-xl text-lg leading-8 font-medium text-muted">
          Paste a link. Get the whole video in natural, conversational Hinglish.
        </p>
      </header>
      <LinkForm />
    </main>
  );
}
