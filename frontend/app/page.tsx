import LinkForm from "./link-form";

export default function Home() {
  return (
    <main className="mx-auto flex w-full max-w-2xl flex-1 flex-col justify-center gap-8 px-6 py-24">
      <header className="flex flex-col gap-3">
        <h1 className="text-4xl font-semibold tracking-tight">Voxa</h1>
        <p className="text-lg leading-8 text-zinc-600 dark:text-zinc-400">
          Paste a YouTube link and get the video in natural, conversational Hinglish.
        </p>
      </header>
      <LinkForm />
    </main>
  );
}
