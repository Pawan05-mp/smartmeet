"use client";
import { useState, Suspense } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useSearchParams, useRouter } from "next/navigation";
import { meetingsApi } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { ChipList } from "@/components/ui/Chip";
import { StatusBadge } from "@/components/ui/StatusBadge";
import { Search, Download, Trash2, AlertTriangle } from "lucide-react";

export default function MeetingsPage() {
  return (
    <Suspense fallback={<div className="text-slate-400 text-sm">Loading meetings…</div>}>
      <MeetingsContent />
    </Suspense>
  );
}

function MeetingsContent() {
  const { user, loading } = useAuth();
  const router = useRouter();
  const sp = useSearchParams();
  const qc = useQueryClient();
  const [search, setSearch] = useState("");
  const [confirmDelete, setConfirmDelete] = useState(false);
  const preselect = sp.get("id") ? parseInt(sp.get("id")!) : undefined;
  const [selectedId, setSelectedId] = useState<number | undefined>(preselect);

  const { data: meetings, isLoading } = useQuery({
    queryKey: ["meetings"],
    queryFn: () => meetingsApi.list().then(r => r.data),
    enabled: !!user,
  });

  const { data: detail } = useQuery({
    queryKey: ["meeting", selectedId],
    queryFn: () => meetingsApi.get(selectedId!).then(r => r.data),
    enabled: !!selectedId,
  });

  if (loading) return <div className="flex items-center justify-center h-64 text-slate-400">Loading…</div>;
  if (!user) { router.push("/login"); return null; }

  const filtered = meetings?.filter(m => !search || m.title.toLowerCase().includes(search.toLowerCase())) ?? [];

  const handleDelete = async () => {
    if (!selectedId) return;
    await meetingsApi.delete(selectedId);
    qc.invalidateQueries({ queryKey: ["meetings"] });
    setSelectedId(undefined);
    setConfirmDelete(false);
  };

  return (
    <div>
      <h1 className="mb-6">Meetings</h1>
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* List panel */}
        <div className="card lg:col-span-1 space-y-3">
          <div className="relative">
            <Search className="absolute left-3 top-2.5 text-slate-400" size={15} />
            <input className="input pl-9" placeholder="Filter by title…" value={search} onChange={e => setSearch(e.target.value)} />
          </div>
          {isLoading ? <p className="text-slate-400 text-sm">Loading…</p>
            : filtered.length === 0 ? <p className="text-slate-400 text-sm">No meetings yet.</p>
            : (
              <div className="space-y-2 max-h-[70vh] overflow-y-auto">
                {filtered.map(m => (
                  <button key={m.id} onClick={() => setSelectedId(m.id)}
                    className={`w-full text-left rounded-xl px-3 py-2 transition-colors ${selectedId === m.id ? "bg-indigo-50 border border-indigo-200" : "hover:bg-slate-50 border border-transparent"}`}>
                    <p className="font-medium text-sm text-slate-900 truncate">{m.title}</p>
                    <p className="text-xs text-slate-400">{m.created_at.slice(0, 10)} · {m.task_count} task(s)</p>
                  </button>
                ))}
              </div>
            )}
        </div>

        {/* Detail panel */}
        <div className="lg:col-span-2">
          {!selectedId ? (
            <div className="card flex items-center justify-center h-64 text-slate-400 text-sm">
              Select a meeting to view details
            </div>
          ) : !detail ? (
            <div className="card flex items-center justify-center h-64 text-slate-400 text-sm">Loading…</div>
          ) : (
            <MeetingDetail m={detail} onDelete={() => handleDelete()}
              confirmDelete={confirmDelete} setConfirmDelete={setConfirmDelete} />
          )}
        </div>
      </div>
    </div>
  );
}

function MeetingDetail({ m, onDelete, confirmDelete, setConfirmDelete }: any) {
  const [tab, setTab] = useState<"summary" | "transcript" | "tasks" | "export">("summary");
  const a = m.analysis;

  return (
    <div className="card">
      <div className="mb-4">
        <h2>{m.title}</h2>
        <p className="text-xs text-slate-400 mt-1">
          {m.created_at.slice(0, 16).replace("T", " ")} · {m.source_filename || "pasted"} ({m.source_type}) · {m.engine || "—"} · {m.language}
        </p>
      </div>

      {/* Tabs */}
      <div className="flex border-b border-slate-200 mb-5 gap-1">
        {(["summary", "transcript", "tasks", "export"] as const).map(t => (
          <button key={t} onClick={() => setTab(t)}
            className={`px-3 py-2 text-sm font-medium border-b-2 capitalize transition-colors ${
              tab === t ? "border-indigo-600 text-indigo-600" : "border-transparent text-slate-500 hover:text-slate-700"}`}>
            {t}
          </button>
        ))}
      </div>

      {tab === "summary" && (
        <div>
          <p className="text-sm text-slate-700 mb-3">{a.summary || "—"}</p>
          {a.topics?.length > 0 && <div className="mb-4"><p className="text-xs font-semibold text-slate-400 mb-1">TOPICS</p><ChipList items={a.topics} /></div>}
          <div className="grid grid-cols-2 gap-5">
            <div>
              <p className="text-xs font-semibold text-slate-400 mb-1">KEY DISCUSSIONS</p>
              <ul className="text-sm space-y-1">{(a.key_discussions ?? []).map((d: string, i: number) => <li key={i} className="text-slate-600">· {d}</li>)}</ul>
              {!(a.key_discussions?.length) && <p className="text-slate-400 text-sm">None identified.</p>}
            </div>
            <div>
              <p className="text-xs font-semibold text-slate-400 mb-1">DECISIONS</p>
              <ul className="text-sm space-y-1">{(a.decisions ?? []).map((d: string, i: number) => <li key={i} className="text-slate-600">✓ {d}</li>)}</ul>
              {!(a.decisions?.length) && <p className="text-slate-400 text-sm">None identified.</p>}
            </div>
          </div>
          {m.follow_up_date && <div className="mt-4 p-3 bg-blue-50 border border-blue-200 rounded-xl text-sm text-blue-700">📅 Follow-up: <strong>{m.follow_up_date}</strong></div>}
        </div>
      )}

      {tab === "transcript" && (
        <div>
          <textarea className="input h-56 resize-none font-mono text-xs mb-3" value={m.transcript} readOnly />
          <a href={meetingsApi.downloadMinutes(m.id)} className="btn-secondary text-xs" download>
            <Download size={13} /> Download transcript
          </a>
        </div>
      )}

      {tab === "tasks" && (
        <div>
          {m.tasks?.length > 0 ? (
            <table className="w-full text-sm">
              <thead>
                <tr className="text-left text-xs text-slate-400 border-b border-slate-100">
                  <th className="pb-2">Task</th><th className="pb-2">Owner</th>
                  <th className="pb-2">Due</th><th className="pb-2">Status</th>
                </tr>
              </thead>
              <tbody>
                {m.tasks.map((t: any) => (
                  <tr key={t.id} className="border-b border-slate-50">
                    <td className="py-2 pr-3">{t.description}</td>
                    <td className="py-2 pr-3 text-slate-500">{t.owner || "—"}</td>
                    <td className="py-2 pr-3 font-mono text-xs text-slate-400">{t.due_date || "—"}</td>
                    <td className="py-2"><StatusBadge status={t.effective_status} /></td>
                  </tr>
                ))}
              </tbody>
            </table>
          ) : <p className="text-slate-400 text-sm">No action items for this meeting.</p>}
        </div>
      )}

      {tab === "export" && (
        <div className="space-y-3">
          <a href={meetingsApi.downloadMinutes(m.id)} className="btn-secondary" download>
            <Download size={15} /> Download meeting minutes (.md)
          </a>
          <a href={meetingsApi.downloadIcs(m.id)} className="btn-secondary" download>
            <Download size={15} /> Download calendar reminders (.ics)
          </a>
        </div>
      )}

      {/* Danger zone */}
      <div className="mt-6 pt-5 border-t border-slate-200">
        <p className="text-xs font-semibold text-slate-400 mb-2">DANGER ZONE</p>
        {!confirmDelete ? (
          <button className="text-sm text-red-600 hover:underline flex items-center gap-1" onClick={() => setConfirmDelete(true)}>
            <Trash2 size={13} /> Delete meeting
          </button>
        ) : (
          <div className="flex items-center gap-3">
            <p className="text-sm text-red-600 flex items-center gap-1"><AlertTriangle size={13}/> This deletes all tasks too.</p>
            <button className="btn-primary bg-red-600 hover:bg-red-700 text-xs" onClick={onDelete}>Confirm delete</button>
            <button className="btn-secondary text-xs" onClick={() => setConfirmDelete(false)}>Cancel</button>
          </div>
        )}
      </div>
    </div>
  );
}
