"use client";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import {
  LayoutDashboard, Upload, FolderOpen, CheckCircle, Settings, Mic, LogOut,
} from "lucide-react";
import { useAuth } from "@/lib/auth";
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
  const router = useRouter();
  const { user, loading, logout } = useAuth();

  const handleLogout = () => { logout(); router.push("/login"); };

  // Don't render sidebar on auth pages or while initial auth checking
  if (!user || loading) return null;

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

      {/* User */}
      <div className="px-5 py-3 border-b border-slate-800">
        <p className="text-slate-300 text-sm font-medium truncate">{user.username}</p>
        <p className="text-slate-500 text-xs truncate">{user.email || "logged in"}</p>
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

      {/* Logout */}
      <div className="px-3 pb-5">
        <button onClick={handleLogout}
          className="flex w-full items-center gap-3 px-3 py-2 rounded-xl text-sm font-medium text-slate-400 hover:bg-slate-800 hover:text-white transition-all">
          <LogOut size={16} />
          Logout
        </button>
      </div>
    </aside>
  );
}
