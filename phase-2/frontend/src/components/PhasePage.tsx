export default function PhasePage({
  title, description, phase, items,
}: { title: string; description: string; phase: string; items: string[] }) {
  return (
    <div>
      <h1 className="text-2xl font-semibold">{title}</h1>
      <p className="mt-1 text-slate-600">{description}</p>
      <div className="mt-8 rounded-2xl border border-dashed border-slate-300 bg-white p-8">
        <span className="rounded-full bg-amber-50 px-3 py-1 text-xs font-semibold text-amber-700">Not built yet — {phase}</span>
        <p className="mt-4 text-sm font-medium">Planned for this page</p>
        <ul className="mt-2 list-disc space-y-1 pl-5 text-sm text-slate-600">
          {items.map((i) => <li key={i}>{i}</li>)}
        </ul>
      </div>
    </div>
  );
}
