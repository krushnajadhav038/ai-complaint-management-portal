"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useState } from "react";
import { AudioWaveform, LayoutDashboard, UploadCloud } from "lucide-react";
import { fetchHealth } from "@/lib/api";
import type { HealthResponse } from "@/lib/types";

export function Navbar() {
  const pathname = usePathname();
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [offline, setOffline] = useState(false);

  useEffect(() => {
    let active = true;
    fetchHealth()
      .then((res) => {
        if (active) {
          setHealth(res);
          setOffline(false);
        }
      })
      .catch(() => {
        if (active) setOffline(true);
      });
    return () => {
      active = false;
    };
  }, [pathname]);

  const isSubmit = pathname === "/";
  const isAdmin = pathname.startsWith("/admin") || pathname.startsWith("/complaints");

  const statusPill = offline
    ? {
        dot: "bg-red-500",
        bg: "bg-red-50 text-red-700 ring-red-200",
        label: "API Offline",
        title: "FastAPI backend is unreachable. Check NEXT_PUBLIC_API_URL.",
      }
    : !health
      ? {
          dot: "bg-slate-400 animate-pulse",
          bg: "bg-slate-50 text-slate-600 ring-slate-200",
          label: "Checking AI",
          title: "Checking backend and AI provider status...",
        }
      : health.status === "ok"
        ? {
            dot: "bg-emerald-500",
            bg: "bg-emerald-50 text-emerald-700 ring-emerald-200",
            label:
              health.stt.provider === "local_whisper" &&
              (health.llm.provider === "local_nlp" ||
                health.llm.provider === "ollama")
                ? "Offline AI Ready"
                : "AI Ready",
            title: `DB: connected | STT: ${health.stt.detail} | LLM: ${health.llm.detail}`,
          }
        : {
            dot: "bg-amber-500",
            bg: "bg-amber-50 text-amber-800 ring-amber-200",
            label: "Setup Needed",
            title: `DB: ${health.database} | STT: ${health.stt.detail} | LLM: ${health.llm.detail}`,
          };

  return (
    <header className="sticky top-0 z-30 border-b border-slate-200/80 bg-white/90 backdrop-blur-md">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 h-16 flex items-center justify-between gap-4">
        <div className="flex items-center gap-6">
          <Link href="/" className="flex items-center gap-2.5 group">
            <div className="w-9 h-9 rounded-xl bg-indigo-600 text-white flex items-center justify-center shadow-sm group-hover:bg-indigo-700 transition-colors">
              <AudioWaveform className="w-5 h-5" />
            </div>
            <div className="leading-tight">
              <span className="block text-sm font-bold tracking-tight text-slate-900">
                VoiceResolve AI
              </span>
              <span className="block text-[11px] font-medium text-slate-500">
                Complaint Portal
              </span>
            </div>
          </Link>

          <nav className="flex items-center gap-1">
            <Link
              href="/"
              className={`inline-flex items-center gap-2 px-3 py-2 rounded-lg text-sm font-medium transition-colors ${
                isSubmit
                  ? "bg-indigo-50 text-indigo-700"
                  : "text-slate-600 hover:bg-slate-100 hover:text-slate-900"
              }`}
            >
              <UploadCloud className="w-4 h-4" />
              <span>Submit Audio</span>
            </Link>
            <Link
              href="/admin"
              className={`inline-flex items-center gap-2 px-3 py-2 rounded-lg text-sm font-medium transition-colors ${
                isAdmin
                  ? "bg-indigo-50 text-indigo-700"
                  : "text-slate-600 hover:bg-slate-100 hover:text-slate-900"
              }`}
            >
              <LayoutDashboard className="w-4 h-4" />
              <span>Admin Dashboard</span>
            </Link>
          </nav>
        </div>

        <div
          title={statusPill.title}
          className={`hidden sm:inline-flex items-center gap-2 px-3 py-1 rounded-full text-xs font-medium ring-1 ring-inset ${statusPill.bg}`}
        >
          <span className={`w-2 h-2 rounded-full ${statusPill.dot}`} />
          <span>{statusPill.label}</span>
        </div>
      </div>
    </header>
  );
}
