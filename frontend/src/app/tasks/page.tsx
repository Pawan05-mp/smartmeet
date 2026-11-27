"use client";
import { useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useRouter } from "next/navigation";
import { tasksApi, TaskItem } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { StatusBadge } from "@/components/ui/StatusBadge";
import { Save, Pin, Bell, Calendar } from "lucide-react";

const STATUSES = ["Pending", "In Progress", "Completed", "Overdue"];
const PRIORITIES = ["", "high", "medium", "low"];

export default function TasksPage() {
  const { user, loading } = useAuth();
  const router = useRouter();
  const qc = useQueryClient();

  const [statusFilter, setStatusFilter] = useState("");
  const [ownerFilter, setOwnerFilter] = useState("");
  const [selected, setSelected] = useState<Set<number>>(new Set());
  const [edits, setEdits] = useState<Record<number, Partial<TaskItem>>>({});
  const [saving, setSaving] = useState(false);
  const [msg, setMsg] = useState("");

  const { data: tasks } = useQuery({
    queryKey: ["tasks", statusFilter, ownerFilter],
    queryFn: () => tasksApi.list({
      status: statusFilter || undefined,
      owner: ownerFilter || undefined,
    }).then(r => r.data),
    enabled: !!user,
  });

  if (loading) return <div className="flex items-center justify-center h-64 text-slate-400">Loading…</div>;
  if (!user) { router.push("/login"); return null; }

  const toggleSelect = (id: number) => {
    setSelected(prev => {
      const s = new Set(prev);
      s.has(id) ? s.delete(id) : s.add(id);
      return s;
    });
  };

  const updateLocal = (id: number, field: string, value: string) => {
    setEdits(prev => ({ ...prev, [id]: { ...(prev[id] ?? {}), [field]: value } }));
  };

  const saveChanges = async () => {
    setSaving(true);
    setMsg("");
    let changed = 0;
    for (const [idStr, patch] of Object.entries(edits)) {
      await tasksApi.update(parseInt(idStr), patch);
      changed++;
    }
    setEdits({});
    qc.invalidateQueries({ queryKey: ["tasks"] });
    setSaving(false);
    setMsg(changed > 0 ? `Updated ${changed} task(s).` : "No changes to save.");
  };

  const pushTrello = async () => {
    if (!selected.size) return;
    try {
      await tasksApi.pushTrello(Array.from(selected));
      setMsg("Trello cards created.");
      qc.invalidateQueries({ queryKey: ["tasks"] });
    } catch (e: any) { setMsg(e?.response?.data?.detail ?? "Trello push failed."); }
  };

  const downloadIcs = async () => {
    if (!selected.size) return;
    const r = await tasksApi.downloadIcs(Array.from(selected));
    const url = URL.createObjectURL(new Blob([r.data], { type: "text/calendar" }));
    const a = document.createElement("a"); a.href = url; a.download = "tasks.ics"; a.click();
  };

  const overdue = tasks?.filter(t => t.is_overdue) ?? [];
  const selTasks = tasks?.filter(t => selected.has(t.id)) ?? [];

  return (
    <div>
      <h1 className="mb-6">Task Management</h1>

      {/* Filters */}
      <div className="flex flex-wrap gap-3 mb-5">
        <select className="input w-40" value={statusFilter} onChange={e => setStatusFilter(e.target.value)}>
          <option value="">All statuses</option>
          {STATUSES.map(s => <option key={s} value={s}>{s}</option>)}
        </select>
        <input className="input w-48" placeholder="Owner contains…" value={ownerFilter} onChange={e => setOwnerFilter(e.target.value)} />
        {msg && <p className={`text-sm self-center ${msg.includes("failed") || msg.includes("error") ? "text-red-600" : "text-emerald-600"}`}>{msg}</p>}
      </div>

      {/* Task table */}
      {!tasks?.length
        ? <div className="card text-center py-10 text-slate-400">No tasks found. <button className="underline text-indigo-600 ml-1" onClick={() => router.push("/upload")}>Process a meeting</button> to get started.</div>
        : (
          <div className="card overflow-x-auto mb-5">
            <table className="w-full text-sm">
              <thead>
                <tr className="text-left text-xs text-slate-400 border-b border-slate-100">
                  <th className="pb-2 w-6"></th>
                  <th className="pb-2">Task</th>
                  <th className="pb-2 w-28">Owner</th>
                  <th className="pb-2 w-28">Due date</th>
                  <th className="pb-2 w-24">Priority</th>
                  <th className="pb-2 w-28">Status</th>
                  <th className="pb-2 w-28">Live</th>
                  <th className="pb-2 w-24">Meeting</th>
                </tr>
              </thead>
              <tbody>
                {tasks.map(t => {
                  const e = edits[t.id] ?? {};
                  return (
                    <tr key={t.id} className="border-b border-slate-50 hover:bg-slate-50">
                      <td className="py-2"><input type="checkbox" checked={selected.has(t.id)} onChange={() => toggleSelect(t.id)} /></td>
                      <td className="py-2 pr-2">
                        <input className="input py-1 text-xs w-full" value={e.description ?? t.description}
                          onChange={ev => updateLocal(t.id, "description", ev.target.value)} />
                      </td>
                      <td className="py-2 pr-2">
                        <input className="input py-1 text-xs w-full" value={e.owner ?? t.owner ?? ""}
                          onChange={ev => updateLocal(t.id, "owner", ev.target.value)} />
                      </td>
                      <td className="py-2 pr-2">
                        <input className="input py-1 text-xs font-mono w-full" placeholder="YYYY-MM-DD"
                          value={e.due_date !== undefined ? e.due_date : (t.due_date ?? "")}
                          onChange={ev => updateLocal(t.id, "due_date", ev.target.value)} />
                      </td>
                      <td className="py-2 pr-2">
                        <select className="input py-1 text-xs w-full" value={e.priority ?? t.priority ?? ""}
                          onChange={ev => updateLocal(t.id, "priority", ev.target.value)}>
                          {PRIORITIES.map(p => <option key={p} value={p}>{p || "—"}</option>)}
                        </select>
                      </td>
                      <td className="py-2 pr-2">
                        <select className="input py-1 text-xs w-full" value={e.status ?? t.status}
                          onChange={ev => updateLocal(t.id, "status", ev.target.value)}>
                          {["Pending","In Progress","Completed"].map(s => <option key={s} value={s}>{s}</option>)}
                        </select>
                      </td>
                      <td className="py-2 pr-2"><StatusBadge status={t.effective_status} /></td>
                      <td className="py-2 text-xs text-slate-400 truncate max-w-[6rem]">{t.meeting_title ?? ""}</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}

      {/* Actions bar */}
      <div className="flex flex-wrap gap-3 mb-6">
        <button className="btn-primary" disabled={Object.keys(edits).length === 0 || saving} onClick={saveChanges}>
          <Save size={15} /> {saving ? "Saving…" : "Save changes"}
        </button>
        <button className="btn-secondary" disabled={!selTasks.length} onClick={pushTrello}>
          <Pin size={15} /> Push to Trello ({selTasks.length})
        </button>
        <button className="btn-secondary" disabled={!selTasks.length} onClick={downloadIcs}>
          <Calendar size={15} /> .ics for selected
        </button>
        <NotifyPanel selTasks={selTasks} />
      </div>

      {/* Overdue section */}
      {overdue.length > 0 && (
        <div className="card border-red-200">
          <h2 className="text-red-700 mb-2">⏰ Overdue follow-up ({overdue.length})</h2>
          <p className="text-sm text-slate-600 mb-4">These tasks are past their deadline and not completed.</p>
          <OverdueActions />
        </div>
      )}
    </div>
  );
}

function NotifyPanel({ selTasks }: { selTasks: TaskItem[] }) {
  const [open, setOpen] = useState(false);
  const [channel, setChannel] = useState("slack");
  const [recipient, setRecipient] = useState("");
  const [msg, setMsg] = useState("");

  const send = async () => {
    try {
      await tasksApi.notify(selTasks.map(t => t.id), channel, recipient || undefined);
      setMsg("Notifications sent.");
    } catch { setMsg("Failed to send."); }
  };

  return (
    <div className="relative">
      <button className="btn-secondary" disabled={!selTasks.length} onClick={() => setOpen(!open)}>
        <Bell size={15} /> Notify ({selTasks.length})
      </button>
      {open && (
        <div className="absolute bottom-full mb-2 left-0 bg-white border border-slate-200 rounded-xl shadow-lg p-4 w-64 z-10">
          <div className="mb-3">
            <label className="block text-xs font-medium mb-1">Channel</label>
            <select className="input text-sm" value={channel} onChange={e => setChannel(e.target.value)}>
              <option value="slack">Slack</option>
              <option value="email">Email</option>
            </select>
          </div>
          {channel === "email" && (
            <div className="mb-3">
              <label className="block text-xs font-medium mb-1">Recipient</label>
              <input className="input text-sm" placeholder="owner@company.com" value={recipient} onChange={e => setRecipient(e.target.value)} />
            </div>
          )}
          <button className="btn-primary w-full justify-center text-sm" onClick={send}>Send</button>
          {msg && <p className="text-xs text-emerald-600 mt-2">{msg}</p>}
        </div>
      )}
    </div>
  );
}

function OverdueActions() {
  const [channel, setChannel] = useState("slack");
  const [recipient, setRecipient] = useState("");
  const [msg, setMsg] = useState("");

  const send = async () => {
    try {
      await tasksApi.overdueReminders(channel, recipient || undefined);
      setMsg("Reminder sent.");
    } catch { setMsg("Failed."); }
  };

  return (
    <div className="flex flex-wrap items-end gap-3">
      <select className="input w-28 text-sm" value={channel} onChange={e => setChannel(e.target.value)}>
        <option value="slack">Slack</option>
        <option value="email">Email</option>
      </select>
      {channel === "email" && (
        <input className="input w-48 text-sm" placeholder="recipient@company.com" value={recipient} onChange={e => setRecipient(e.target.value)} />
      )}
      <button className="btn-primary text-sm" onClick={send}><Bell size={14}/> Send reminders</button>
      {msg && <p className="text-sm text-emerald-600">{msg}</p>}
    </div>
  );
}
