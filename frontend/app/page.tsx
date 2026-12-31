import LinkForm from "./link-form";

export default function Home() {
  return (
    <>
      <div aria-hidden="true" className="wordmark">
        VOXA
      </div>
      <main className="relative z-10 mx-auto flex w-full max-w-4xl flex-1 flex-col justify-center gap-12 px-6 py-24">
        <header className="flex flex-col gap-5">
          <p className="text-base font-bold tracking-[0.25em] text-accent uppercase">Voxa</p>
          <h1 className="text-6xl leading-[1.08] font-black tracking-tighter sm:text-8xl">
            <span className="box-decoration-clone bg-accent px-3 text-black">
              Any YouTube video.
            </span>
            <br />
            <span className="box-decoration-clone bg-accent px-3 text-black">Now in Hinglish.</span>
          </h1>
          <p className="max-w-2xl text-xl leading-9 font-medium text-muted">
            Paste a link. Get the whole video in natural, conversational Hinglish.
          </p>
        </header>
        <LinkForm />
      </main>
    </>
  );
}
