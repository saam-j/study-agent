import Link from "next/link";

const FEATURES = [
  { title: "Learn from your own notes", body: "Upload PDFs and Word files. Answers come from your materials, with the document and page cited." },
  { title: "Three ways to be taught", body: "Structured lectures, Socratic questioning, or an adaptive mode that follows how well you understand." },
  { title: "See it, then test it", body: "Turn explanations into diagrams and flowcharts, then check what stuck with generated quizzes." },
];

export default function Home() {
  return (
    <div>
      <header className="mx-auto flex max-w-5xl items-center justify-between px-6 py-5">
        <span className="text-lg font-semibold text-indigo-600">StudyAgent</span>
        <nav className="flex items-center gap-4 text-sm font-medium">
          <Link href="/login" className="text-slate-600 hover:text-indigo-600">Log in</Link>
          <Link href="/register" className="rounded-lg bg-indigo-600 px-4 py-2 text-white hover:bg-indigo-700">Get started</Link>
        </nav>
      </header>
      <main className="mx-auto max-w-5xl px-6">
        <section className="py-20 text-center md:py-28">
          <h1 className="mx-auto max-w-3xl text-4xl font-bold tracking-tight md:text-5xl">
            A tutor that has actually read <span className="text-indigo-600">your</span> notes
          </h1>
          <p className="mx-auto mt-5 max-w-xl text-lg text-slate-600">
            Upload your study materials and learn with an AI tutor that explains, questions and cites its sources.
          </p>
          <Link href="/register" className="mt-8 inline-block rounded-lg bg-indigo-600 px-6 py-3 font-semibold text-white hover:bg-indigo-700">
            Create a free account
          </Link>
        </section>
        <section className="grid gap-5 pb-24 md:grid-cols-3">
          {FEATURES.map((f) => (
            <div key={f.title} className="rounded-2xl border border-slate-200 bg-white p-6">
              <h2 className="font-semibold">{f.title}</h2>
              <p className="mt-2 text-sm text-slate-600">{f.body}</p>
            </div>
          ))}
        </section>
      </main>
    </div>
  );
}
