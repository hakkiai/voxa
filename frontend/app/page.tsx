import Converter from "./converter";
import Wordmark from "./wordmark";

export default function Home() {
  return (
    <>
      <Wordmark />
      <main className="relative z-10 mx-auto flex w-full max-w-4xl flex-1 flex-col justify-center gap-8 px-5 py-12 sm:gap-12 sm:px-6 sm:py-24">
        <Converter />
      </main>
    </>
  );
}
