"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { apiFetch } from "@/lib/api";
import { useAuth } from "@/lib/auth-context";

type Health = { status: string; pgvector: boolean };

const JOURNEY = [
  { step: "Create a subject", href: "/library", phase: "Phase 2" },
  { step: "Upload study material", href: "/library", phase: "Phase 2" },
  { step: "Ask the AI Tutor", href: "/tutor", phase: "Phase 3" },
  { step: "Test your understanding", href: "/exam-prep", phase: "Phase 4" },
];

export default function DashboardPage() {
  const { user } = useAuth();
  const [health, setHealth] = useState<Health | "down" | null>(null);

  useEffect(() => {
    apiFetch<Health>("/health/db").then(setHealth).catch(() => setHealth("down"));
  }, []);

  return (
    <div>
      <h1 className="text-2xl font-semibold">Hi, {user?.full_name.split(" ")[0]}</h1>
      <p className="mt-1 text-slate-600">Here is where your study journey starts.</p>

      <section className="mt-8 grid gap-4 sm:grid-cols-2">
        {JOURNEY.map((j, i) => (
          <Link key={j.step} href={j.href} className="rounded-2xl border border-slate-200 bg-white p-5 transition hover:border-indigo-300">
            <span className="text-xs font-semibold text-indigo-600">Step {i + 1}</span>
            <p className="mt-1 font-medium">{j.step}</p>
            <p className="mt-1 text-xs text-slate-500">Available in {j.phase}</p>
          </Link>
        ))}
      </section>

      <section className="mt-8 rounded-2xl border border-slate-200 bg-white p-5">
        <h2 className="text-sm font-semibold">System status</h2>
        <p className="mt-2 text-sm" data-testid="system-status">
          {health === null && <span className="text-slate-500">Checking backend…</span>}
          {health === "down" && <span className="text-red-600">Backend or database unreachable.</span>}
          {health && health !== "down" && (
            <span className="text-emerald-700">
              Backend and database connected{health.pgvector ? " · pgvector ready" : " · pgvector missing"}.
            </span>
          )}
        </p>
      </section>
    </div>
  );
}
