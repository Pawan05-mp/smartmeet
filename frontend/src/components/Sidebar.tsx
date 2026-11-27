"use client";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import {
  LayoutDashboard, Upload, FolderOpen, CheckCircle, Settings, Mic,
} from "lucide-react";
import { useAuth } from "@/lib/auth";
import { settingsApi } from "@/lib/api";
import { clsx } from "clsx";

const NAV = [
  { href: "/dashboard", label: "Dashboard",   Icon: LayoutDashboard },
  { href: "/upload",    label: "New Meeting",  Icon: Upload },
  { href: "/meetings",  label: "Meetings",     Icon: FolderOpen },
  { href: "/tasks",     label: "Tasks",        Icon: CheckCircle },
  { href: "/settings",  label: "Settings",     Icon: Settings },
];

export function Sidebar() {
  const pathname = usePathname();
  const { user } = useAuth();

  const { data: status } = useQuery({
    queryKey: ["sidebar-status"],
    queryFn: () => settingsApi.get().then(r => r.data),
    staleTime: 60000,
  });

  return (
    <aside className="flex flex-col w-56 min-h-screen bg-gradient-to-b from-slate-950 to-slate-900 border-r border-slate-800 shrink-0">
      {/* Brand */}
      <div className="px-5 pt-6 pb-4 border-b border-slate-800">
        <div className="flex items-center gap-2">
          <Mic className="text-indigo-400" size={22} />
          <span className="text-white font-extrabold text-lg tracking-tight">SMARTMEET</span>
        </div>
        <p className="text-slate-500 text-xs mt-1">Meeting-to-Action Agent</p>
      </div>

      {/* Workspace Indicator */}
      <div className="px-5 py-3 border-b border-slate-800">
        <p className="text-slate-300 text-sm font-medium truncate">{user?.username || "Workspace"}</p>
        <p className="text-emerald-400 text-xs truncate flex items-center gap-1.5 mt-0.5">
          <span className="w-1.5 h-1.5 rounded-full bg-emerald-400 animate-pulse"></span>
          Active
        </p>
      </div>

      {/* Nav */}
      <nav className="flex-1 px-3 py-4 space-y-1">
        {NAV.map(({ href, label, Icon }) => {
          const active = pathname.startsWith(href);
          return (
            <Link key={href} href={href}
              className={clsx(
                "flex items-center gap-3 px-3 py-2 rounded-xl text-sm font-medium transition-all",
                active
                  ? "bg-indigo-600 text-white"
                  : "text-slate-400 hover:bg-slate-800 hover:text-slate-200"
              )}>
              <Icon size={16} />
              {label}
            </Link>
          );
        })}
      </nav>

      {/* System Status (matching original Streamlit sidebar) */}
      <div className="px-5 py-4 border-t border-slate-800 text-xs text-slate-400 space-y-1.5">
        <p className="text-[10px] font-bold uppercase tracking-wider text-slate-500">System status</p>
        <p className="flex items-center gap-1.5">
          <span className="text-indigo-400">⚡</span>
          <span>AI: {status?.ai?.groq_key_configured ? "GroqCloud" : "demo mode"}</span>
        </p>
        <p className="flex items-center gap-1.5 truncate">
          <span className="text-indigo-400">🎙</span>
          <span className="truncate">Whisper: {status?.transcription?.engine || "auto"} ({status?.transcription?.model || "base"})</span>
        </p>
        <p className="flex items-center gap-1.5">
          <span className="text-indigo-400">🎬</span>
          <span>FFmpeg: {status?.transcription?.ffmpeg ? "✓ available" : "✕ missing"}</span>
        </p>
      </div>
    </aside>
  );
}
