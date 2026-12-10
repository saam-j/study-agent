"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useAuth } from "@/lib/auth-context";

export const NAV = [
  { href: "/dashboard", label: "Dashboard", icon: "▦" },
  { href: "/library", label: "My Library", icon: "▤" },
  { href: "/tutor", label: "AI Tutor", icon: "✦" },
  { href: "/exam-prep", label: "Exam Preparation", icon: "✎" },
  { href: "/focus", label: "Focus Mode", icon: "◉" },
  { href: "/progress", label: "Progress", icon: "↗" },
];

export default function Sidebar({ open, onNavigate }: { open: boolean; onNavigate: () => void }) {
  const pathname = usePathname();
  const { user, logout } = useAuth();

  return (
    <aside
      className={`fixed inset-y-0 left-0 z-30 flex w-64 flex-col border-r border-slate-200 bg-white transition-transform md:static md:translate-x-0 ${
        open ? "translate-x-0" : "-translate-x-full"
      }`}
    >
      <div className="px-6 py-5 text-lg font-semibold text-indigo-600">StudyAgent</div>
      <nav className="flex-1 space-y-1 px-3" aria-label="Main">
        {NAV.map((item) => {
          const active = pathname === item.href || pathname.startsWith(item.href + "/");
          return (
            <Link
              key={item.href}
              href={item.href}
              onClick={onNavigate}
              aria-current={active ? "page" : undefined}
              className={`flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm font-medium transition ${
                active ? "bg-indigo-50 text-indigo-700" : "text-slate-600 hover:bg-slate-100"
              }`}
            >
              <span aria-hidden className="w-5 text-center">{item.icon}</span>
              {item.label}
            </Link>
          );
        })}
      </nav>
      <div className="border-t border-slate-200 p-4">
        <p className="truncate text-sm font-medium">{user?.full_name}</p>
        <p className="truncate text-xs text-slate-500">{user?.email}</p>
        <button onClick={logout} className="mt-3 text-sm font-medium text-slate-600 hover:text-indigo-600">
          Log out
        </button>
      </div>
    </aside>
  );
}
