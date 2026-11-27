"use client";
import { useQuery } from "@tanstack/react-query";
import { useRouter } from "next/navigation";
import { dashboardApi, settingsApi } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { StatusBadge } from "@/components/ui/StatusBadge";
import {
  FolderOpen, ClipboardList, Clock, Wrench, CheckCircle2, AlertCircle,
  Upload, FlaskConical,
} from "lucide-react";

export default function DashboardPage() {
  const { user, loading } = useAuth();
  const router = useRouter();
  const { data, isLoading, error } = useQuery({
    queryKey: ["dashboard"],
    queryFn: () => dashboardApi.get().then(r => r.data),
    enabled: !!user,
  });

  if (loading) return <div className="flex items-center justify-center h-64 text-slate-400">Loading…</div>;
  if (!user) { router.push("/login"); return null; }
  if (isLoading) return <div className="flex items-center justify-center h-64 text-slate-400">Loading…</div>;
  if (error || !data) return <div className="text-red-600">Failed to load dashboard.</div>;

  const counts = data.task_counts;
  const metrics = [
    { label: "Meetings",   value: data.meetings_count,  Icon: FolderOpen,    color: "text-indigo-600" },
    { label: "Total Tasks", value: counts.Total ?? 0,    Icon: ClipboardList, color: "text-slate-600" },
    { label: "Pending",    value: counts.Pending ?? 0,   Icon: Clock,         color: "text-amber-600" },
    { label: "In Progress",value: counts["In Progress"] ?? 0, Icon: Wrench,  color: "text-blue-600" },
    { label: "Completed",  value: counts.Completed ?? 0, Icon: CheckCircle2,  color: "text-emerald-600" },
    { label: "Overdue",    value: counts.Overdue ?? 0,   Icon: AlertCircle,   color: "text-red-600" },
  ];

  return (
    <div>
      <h1 className="mb-1">Dashboard</h1>
      <p className="text-slate-500 text-sm mb-6">
        Welcome back, <strong>{user.username}</strong> — here&rsquo;s your team&rsquo;s meeting activity.
      </p>

      {/* Metric cards */}
      <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-4 mb-8">
        {metrics.map(({ label, value, Icon, color }) => (
          <div key={label} className="card flex flex-col gap-1 hover:shadow-md transition-shadow">
            <Icon size={16} className={color} />
            <p className="text-xs font-semibold uppercase tracking-wider text-slate-400 mt-1">{label}</p>
            <p className="text-2xl font-bold text-slate-900">{value}</p>
          </div>
        ))}
      </div>

      {data.meetings_count === 0 ? (
        <div className="card text-center py-12">
          <p className="text-slate-500 mb-4">No meetings yet. Upload a recording or load demo data.</p>
          <div className="flex justify-center gap-3">
            <button className="btn-primary" onClick={() => router.push("/upload")}>
              <Upload size={15} /> Process a meeting
            </button>
            <button className="btn-secondary" onClick={() => settingsApi.seedDemo()}>
              <FlaskConical size={15} /> Load demo data
            </button>
          </div>
        </div>
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-5 gap-6">
          {/* Left — tables */}
          <div className="lg:col-span-3 space-y-6">
            <UpcomingTable tasks={data.upcoming_deadlines} />
            <OverdueTable tasks={data.overdue_tasks} />
          </div>
          {/* Right — bar chart + recent meetings */}
          <div className="lg:col-span-2 space-y-6">
            <StatusChart counts={counts} />
            <RecentMeetings meetings={data.recent_meetings} />
          </div>
        </div>
      )}
    </div>
  );
}

// ---- Sub-components ----
function UpcomingTable({ tasks }: { tasks: any[] }) {
  return (
    <div className="card">
      <h2 className="mb-3">Upcoming deadlines (7 days)</h2>
      {tasks.length === 0
        ? <p className="text-slate-400 text-sm">Nothing due in the next 7 days. 🎉</p>
        : (
          <table className="w-full text-sm">
            <thead>
              <tr className="text-left text-xs text-slate-400 border-b border-slate-100">
                <th className="pb-2">Due</th><th className="pb-2">Task</th>
                <th className="pb-2">Owner</th><th className="pb-2">Priority</th>
              </tr>
            </thead>
            <tbody>
              {tasks.map(t => (
                <tr key={t.id} className="border-b border-slate-50 hover:bg-slate-50">
                  <td className="py-2 pr-3 font-mono text-xs text-slate-500">{t.due_date}</td>
                  <td className="py-2 pr-3">{t.description}</td>
                  <td className="py-2 pr-3 text-slate-500">{t.owner || "—"}</td>
                  <td className="py-2"><PriorityBadge p={t.priority} /></td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
    </div>
  );
}

function OverdueTable({ tasks }: { tasks: any[] }) {
  return (
    <div className="card">
      <h2 className="mb-3">Overdue tasks</h2>
      {tasks.length === 0
        ? <p className="text-slate-400 text-sm">No overdue tasks. Everything is on track. ✓</p>
        : (
          <table className="w-full text-sm">
            <thead>
              <tr className="text-left text-xs text-slate-400 border-b border-slate-100">
                <th className="pb-2">Was due</th><th className="pb-2">Task</th>
                <th className="pb-2">Owner</th><th className="pb-2">Status</th>
              </tr>
            </thead>
            <tbody>
              {tasks.map(t => (
                <tr key={t.id} className="border-b border-slate-50 hover:bg-slate-50">
                  <td className="py-2 pr-3 font-mono text-xs text-red-500">{t.due_date}</td>
                  <td className="py-2 pr-3">{t.description}</td>
                  <td className="py-2 pr-3 text-slate-500">{t.owner || "—"}</td>
                  <td className="py-2"><StatusBadge status={t.effective_status} /></td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
    </div>
  );
}

function StatusChart({ counts }: { counts: Record<string, number> }) {
  const statuses = ["Pending", "In Progress", "Completed", "Overdue"];
  const max = Math.max(...statuses.map(s => counts[s] ?? 0), 1);
  const colors: Record<string, string> = {
    Pending: "bg-amber-400", "In Progress": "bg-blue-500", Completed: "bg-emerald-500", Overdue: "bg-red-500",
  };
  return (
    <div className="card">
      <h2 className="mb-4">Task status</h2>
      <div className="space-y-3">
        {statuses.map(s => (
          <div key={s}>
            <div className="flex justify-between text-xs text-slate-500 mb-1">
              <span>{s}</span><span>{counts[s] ?? 0}</span>
            </div>
            <div className="h-2 bg-slate-100 rounded-full overflow-hidden">
              <div className={`h-full rounded-full ${colors[s]}`}
                style={{ width: `${((counts[s] ?? 0) / max) * 100}%` }} />
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}

function RecentMeetings({ meetings }: { meetings: any[] }) {
  const router = useRouter();
  return (
    <div className="card">
      <h2 className="mb-4">Recent meetings</h2>
      <div className="space-y-3">
        {meetings.map(m => (
          <div key={m.id} className="border border-slate-100 rounded-xl p-3 hover:border-indigo-200 transition-colors">
            <p className="font-semibold text-sm text-slate-900 truncate">{m.title}</p>
            <p className="text-xs text-slate-400 mt-0.5">
              {m.created_at.slice(0, 16).replace("T", " ")} · {m.task_count} task(s) · {m.source_type}
            </p>
            {m.summary_excerpt && <p className="text-xs text-slate-500 mt-1 line-clamp-2">{m.summary_excerpt}</p>}
            <button className="btn-secondary text-xs mt-2 py-1" onClick={() => router.push(`/meetings?id=${m.id}`)}>
              Open
            </button>
          </div>
        ))}
      </div>
    </div>
  );
}

function PriorityBadge({ p }: { p: string | null }) {
  if (!p) return <span className="text-slate-300 text-xs">—</span>;
  const cls = p === "high" ? "text-red-600 bg-red-50" : p === "low" ? "text-slate-500 bg-slate-100" : "text-amber-600 bg-amber-50";
  return <span className={`badge ${cls}`}>{p}</span>;
}
