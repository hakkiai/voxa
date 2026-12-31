import LinkForm from "./link-form";
import Wordmark from "./wordmark";

export default function Home() {
  return (
    <>
      <Wordmark />
      <main className="relative z-10 mx-auto flex w-full max-w-4xl flex-1 flex-col justify-center gap-8 px-5 py-12 sm:gap-12 sm:px-6 sm:py-24">
        <header className="flex flex-col gap-5">
          <p className="text-sm font-bold tracking-[0.25em] sm:text-base text-accent uppercase">
            Voxa
          </p>
          <h1 className="text-[2.6rem] leading-[1.1] font-black tracking-tighter sm:text-8xl">
            <span className="box-decoration-clone bg-accent px-2 text-black sm:px-3">
              Any YouTube video.
            </span>
            <br />
            <span className="box-decoration-clone bg-accent px-2 text-black sm:px-3">
              Now in Hinglish.
            </span>
          </h1>
          <p className="max-w-2xl text-lg leading-8 font-medium text-muted sm:text-xl sm:leading-9">
            Paste a link. Get the whole video in natural, conversational Hinglish.
          </p>
        </header>
        <LinkForm />
      </main>
    </>
  );
}
