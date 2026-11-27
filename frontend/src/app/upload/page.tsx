"use client";
import { useState, useRef } from "react";
import { useRouter } from "next/navigation";
import { meetingsApi, ActionItem } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { Upload, FlaskConical, CheckCircle2, AlertTriangle, Info, ArrowRight } from "lucide-react";
import { ChipList } from "@/components/ui/Chip";

type Stage = 1 | 2 | 3;

const LANGUAGES: Record<string, string> = {
  auto: "Auto-detect", en: "English", hi: "Hindi", es: "Spanish",
  fr: "French", de: "German", pt: "Portuguese", ru: "Russian",
  zh: "Chinese", ja: "Japanese", ar: "Arabic",
};

export default function UploadPage() {
  const { user, loading } = useAuth();
  const router = useRouter();
  const [stage, setStage] = useState<Stage>(1);
  const [wiz, setWiz] = useState<Record<string, any>>({});
  const [err, setErr] = useState("");

  if (loading) return <div className="flex items-center justify-center h-64 text-slate-400">Loading…</div>;
  if (!user) { router.push("/login"); return null; }

  const reset = () => { setStage(1); setWiz({}); setErr(""); };

  return (
    <div className="max-w-3xl mx-auto">
      <h1 className="mb-6">New Meeting</h1>
      {/* Stage indicator */}
      <div className="flex items-center gap-2 mb-8 text-sm">
        {["Upload", "Review Transcript", "Confirm & Save"].map((s, i) => (
          <div key={s} className="flex items-center gap-2">
            <span className={`w-6 h-6 rounded-full flex items-center justify-center text-xs font-bold
              ${stage === i + 1 ? "bg-indigo-600 text-white" : stage > i + 1 ? "bg-emerald-500 text-white" : "bg-slate-200 text-slate-500"}`}>
              {stage > i + 1 ? "✓" : i + 1}
            </span>
            <span className={stage === i + 1 ? "font-semibold text-slate-900" : "text-slate-400"}>{s}</span>
            {i < 2 && <span className="text-slate-300">›</span>}
          </div>
        ))}
      </div>

      {err && <div className="mb-4 p-3 bg-red-50 border border-red-200 rounded-xl text-red-700 text-sm flex gap-2"><AlertTriangle size={16} className="shrink-0 mt-0.5"/>{err}</div>}

      {stage === 1 && <Stage1 setStage={setStage} setWiz={setWiz} setErr={setErr} />}
      {stage === 2 && <Stage2 wiz={wiz} setWiz={setWiz} setStage={setStage} setErr={setErr} reset={reset} />}
      {stage === 3 && <Stage3 wiz={wiz} setWiz={setWiz} setStage={setStage} reset={reset} user={user} />}
    </div>
  );
}

// ---------------------------------------------------------------- Stage 1 — Upload
function Stage1({ setStage, setWiz, setErr }: any) {
  const [tab, setTab] = useState<"file" | "paste">("file");
  const [title, setTitle] = useState("");
  const [language, setLanguage] = useState("auto");
  const [file, setFile] = useState<File | null>(null);
  const [pasteText, setPasteText] = useState("");
  const [pasteTitle, setPasteTitle] = useState("");
  const [loading, setLoading] = useState(false);
  const fileRef = useRef<HTMLInputElement>(null);

  const handleUpload = async () => {
    if (!file) { return; }
    setLoading(true);
    try {
      const r = await meetingsApi.upload(file, language);
      const d = r.data;
      setWiz({ title: title.trim() || file.name.replace(/\.[^.]+$/, "").replace(/[_-]/g, " "),
               transcript: d.transcript, source_type: d.source_type,
               engine: `${d.engine} · ${d.model}${d.cached ? " · cached" : ""}`,
               language: d.language, filename: file.name });
      setStage(2);
    } catch (e: any) {
      const msg = e?.response?.data?.detail || e?.response?.data?.error || (typeof e?.response?.data === "string" ? e.response.data : "") || e?.message || "Upload/transcription failed.";
      setErr(typeof msg === "string" ? msg : JSON.stringify(msg));
    } finally { setLoading(false); }
  };

  const handlePaste = () => {
    if (!pasteTitle.trim() || pasteText.trim().length < 30) {
      setErr("Please provide a title and transcript of at least a few sentences."); return;
    }
    setErr("");
    setWiz({ title: pasteTitle.trim(), transcript: pasteText.trim(), source_type: "manual",
             engine: "pasted transcript", language: "auto", filename: "" });
    setStage(2);
  };

  const handleSample = async () => {
    setLoading(true);
    try {
      const r = await meetingsApi.sample("team_standup");
      setWiz({ title: "Weekly product sync (sample)", transcript: r.data.transcript,
               source_type: "transcript", engine: "sample transcript", language: "en", filename: "team_standup.txt" });
      setStage(2);
    } catch { setErr("Could not load sample."); }
    finally { setLoading(false); }
  };

  return (
    <div className="card">
      <div className="flex border-b border-slate-200 mb-6">
        {(["file", "paste"] as const).map(t => (
          <button key={t} onClick={() => setTab(t)}
            className={`px-4 py-2 text-sm font-medium border-b-2 transition-colors ${
              tab === t ? "border-indigo-600 text-indigo-600" : "border-transparent text-slate-500 hover:text-slate-700"}`}>
            {t === "file" ? "Upload recording / transcript" : "Paste transcript"}
          </button>
        ))}
      </div>

      {tab === "file" ? (
        <div className="space-y-4">
          <div>
            <label className="block text-sm font-medium mb-1">Meeting title</label>
            <input className="input" placeholder="e.g. Weekly product sync" value={title} onChange={e => setTitle(e.target.value)} />
          </div>
          <div>
            <label className="block text-sm font-medium mb-1">Language</label>
            <select className="input" value={language} onChange={e => setLanguage(e.target.value)}>
              {Object.entries(LANGUAGES).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
            </select>
          </div>
          <div>
            <label className="block text-sm font-medium mb-1">Meeting file</label>
            <div className="border-2 border-dashed border-slate-200 rounded-xl p-8 text-center hover:border-indigo-300 cursor-pointer transition-colors"
              onClick={() => fileRef.current?.click()}>
              <Upload className="mx-auto text-slate-400 mb-2" size={28} />
              <p className="text-sm text-slate-500">{file ? file.name : "Click to browse or drag a file here"}</p>
              <p className="text-xs text-slate-400 mt-1">WAV · MP3 · M4A · MP4 · MOV · MKV · TXT · MD</p>
              <input ref={fileRef} type="file" className="hidden"
                accept=".wav,.mp3,.m4a,.mp4,.mov,.mkv,.txt,.md"
                onChange={e => setFile(e.target.files?.[0] ?? null)} />
            </div>
          </div>
          <button className="btn-primary w-full justify-center" disabled={!file || loading} onClick={handleUpload}>
            {loading ? "Processing…" : "Process meeting"}
          </button>
        </div>
      ) : (
        <div className="space-y-4">
          <div>
            <label className="block text-sm font-medium mb-1">Meeting title</label>
            <input className="input" placeholder="e.g. Sprint planning" value={pasteTitle} onChange={e => setPasteTitle(e.target.value)} />
          </div>
          <div>
            <label className="block text-sm font-medium mb-1">Transcript</label>
            <textarea className="input h-48 resize-none" placeholder="Priya: Let's start…&#10;Arjun: I will send the report by Friday."
              value={pasteText} onChange={e => setPasteText(e.target.value)} />
          </div>
          <div className="flex gap-3">
            <button className="btn-primary flex-1 justify-center" onClick={handlePaste}>
              <ArrowRight size={15} /> Continue
            </button>
            <button className="btn-secondary" disabled={loading} onClick={handleSample}>
              <FlaskConical size={15} /> Try a sample
            </button>
          </div>
        </div>
      )}
    </div>
  );
}

// ---------------------------------------------------------------- Stage 2 — Transcript review
function Stage2({ wiz, setWiz, setStage, setErr, reset }: any) {
  const [transcript, setTranscript] = useState(wiz.transcript ?? "");
  const [loading, setLoading] = useState(false);

  const analyze = async (forceMock = false) => {
    setLoading(true);
    setErr("");
    try {
      const r = await meetingsApi.analyze(transcript, undefined, forceMock);
      setWiz({ ...wiz, transcript, analysis: r.data });
      setStage(3);
    } catch (e: any) {
      setErr(e?.response?.data?.detail ?? "Analysis failed.");
    } finally { setLoading(false); }
  };

  const wordCount = transcript.trim().split(/\s+/).filter(Boolean).length;

  return (
    <div className="space-y-4">
      <div className="card">
        <div className="grid grid-cols-4 gap-4 mb-4">
          {[["Source", wiz.source_type], ["Engine", wiz.engine], ["Language", wiz.language ?? "auto"], ["Words", wordCount]].map(([k, v]) => (
            <div key={k} className="bg-slate-50 rounded-xl p-3">
              <p className="text-xs font-semibold uppercase tracking-wider text-slate-400">{k}</p>
              <p className="font-semibold text-slate-900 text-sm truncate">{v}</p>
            </div>
          ))}
        </div>
        <label className="block text-sm font-medium mb-1">Review / edit transcript before analysis</label>
        <textarea className="input h-56 resize-none font-mono text-xs" value={transcript} onChange={e => setTranscript(e.target.value)} />
      </div>
      <div className="flex gap-3">
        <button className="btn-primary flex-1 justify-center" disabled={loading} onClick={() => analyze(false)}>
          {loading ? "Analyzing…" : "Analyze with AI"}
        </button>
        <button className="btn-secondary" disabled={loading} onClick={() => analyze(true)}>
          <FlaskConical size={15} /> Demo mode
        </button>
        <button className="btn-secondary" onClick={reset}>Start over</button>
      </div>
    </div>
  );
}

// ---------------------------------------------------------------- Stage 3 — Confirm & Save
function Stage3({ wiz, reset, user }: any) {
  const router = useRouter();
  const analysis = wiz.analysis ?? {};
  const [items, setItems] = useState<any[]>((analysis.action_items ?? []).map((it: any, i: number) => ({
    ...it, include: true, _key: i,
  })));
  const [followUp, setFollowUp] = useState(analysis.follow_up_date ?? "");
  const [confirmed, setConfirmed] = useState(false);
  const [saving, setSaving] = useState(false);
  const [saved, setSaved] = useState(false);
  const [savedId, setSavedId] = useState<number | null>(null);

  const updateItem = (idx: number, field: string, val: any) => {
    setItems(prev => prev.map((it, i) => i === idx ? { ...it, [field]: val } : it));
  };

  const included = items.filter(it => it.include);
  const missingOwner = included.filter(it => !it.owner?.trim());
  const badDates = included.filter(it => it.due_date && !/^\d{4}-\d{2}-\d{2}$/.test(it.due_date));
  const canSave = included.length > 0 && missingOwner.length === 0 && badDates.length === 0 && confirmed;

  const save = async () => {
    setSaving(true);
    try {
      const payload = {
        title: wiz.title, source_filename: wiz.filename ?? "",
        source_type: wiz.source_type, language: wiz.language ?? "auto",
        engine: wiz.engine ?? "", transcript: wiz.transcript,
        analysis: { summary: analysis.summary, topics: analysis.topics,
                    key_discussions: analysis.key_discussions, decisions: analysis.decisions,
                    mode: analysis.mode, follow_up_date: followUp || null },
        follow_up_date: followUp || null,
        action_items: included.map(({ include, _key, ...rest }) => rest),
      };
      const r = await meetingsApi.save(payload);
      setSavedId(r.data.meeting_id);
      setSaved(true);
    } catch (e: any) {
      alert(e?.response?.data?.detail ?? "Save failed.");
    } finally { setSaving(false); }
  };

  if (saved) {
    return (
      <div className="card text-center py-10">
        <CheckCircle2 className="mx-auto text-emerald-500 mb-3" size={40} />
        <h2 className="mb-1">Meeting saved!</h2>
        <p className="text-slate-500 text-sm mb-5">{wiz.title} · {included.length} action item(s)</p>
        <div className="flex justify-center gap-3">
          <button className="btn-primary" onClick={() => router.push(`/meetings?id=${savedId}`)}>Open meeting</button>
          <button className="btn-secondary" onClick={() => router.push("/tasks")}>Manage tasks</button>
          <button className="btn-secondary" onClick={reset}>New meeting</button>
        </div>
      </div>
    );
  }

  return (
    <div className="space-y-5">
      {/* Summary card */}
      <div className="card">
        <h2 className="mb-2">{wiz.title}</h2>
        {analysis.mode === "mock" ? (
          <div className="flex items-start gap-2 text-amber-700 bg-amber-50 border border-amber-200 rounded-xl p-3 text-sm mb-3">
            <FlaskConical size={15} className="shrink-0 mt-0.5"/> Demo mode — heuristic extraction (no Groq key).
          </div>
        ) : (
          <div className="flex items-start gap-2 text-emerald-700 bg-emerald-50 border border-emerald-200 rounded-xl p-3 text-sm mb-3">
            <CheckCircle2 size={15} className="shrink-0 mt-0.5"/> Analyzed by GroqCloud.
          </div>
        )}
        <p className="text-sm text-slate-700 mb-3">{analysis.summary}</p>
        {analysis.topics?.length > 0 && <div className="mb-3"><p className="text-xs font-semibold text-slate-400 mb-1">TOPICS</p><ChipList items={analysis.topics} /></div>}
        <div className="grid grid-cols-2 gap-4">
          {analysis.decisions?.length > 0 && (
            <div>
              <p className="text-xs font-semibold text-slate-400 mb-1">DECISIONS</p>
              <ul className="text-sm space-y-1">{analysis.decisions.map((d: string, i: number) => <li key={i} className="text-slate-600">✓ {d}</li>)}</ul>
            </div>
          )}
          {analysis.key_discussions?.length > 0 && (
            <div>
              <p className="text-xs font-semibold text-slate-400 mb-1">DISCUSSIONS</p>
              <ul className="text-sm space-y-1">{analysis.key_discussions.map((d: string, i: number) => <li key={i} className="text-slate-600">· {d}</li>)}</ul>
            </div>
          )}
        </div>
        <div className="mt-4">
          <label className="block text-xs font-semibold text-slate-400 mb-1">FOLLOW-UP DATE</label>
          <input type="date" className="input w-48" value={followUp} onChange={e => setFollowUp(e.target.value)} />
        </div>
      </div>

      {/* Action items table */}
      <div className="card overflow-x-auto">
        <h2 className="mb-1">Action items — confirm owners & deadlines</h2>
        <p className="text-xs text-slate-400 mb-4">Blank owner = must be filled before saving.</p>
        <table className="w-full text-sm border-collapse">
          <thead>
            <tr className="text-left text-xs text-slate-400 border-b border-slate-100">
              <th className="pb-2 w-8">✓</th>
              <th className="pb-2">Task</th>
              <th className="pb-2 w-28">Owner</th>
              <th className="pb-2 w-10 text-center">Conf</th>
              <th className="pb-2 w-28">Due date</th>
              <th className="pb-2 w-24">Priority</th>
            </tr>
          </thead>
          <tbody>
            {items.map((it, idx) => (
              <tr key={it._key} className="border-b border-slate-50">
                <td className="py-2"><input type="checkbox" checked={it.include} onChange={e => updateItem(idx, "include", e.target.checked)} /></td>
                <td className="py-2 pr-2">
                  <input className="input py-1 text-xs" value={it.task} onChange={e => updateItem(idx, "task", e.target.value)} />
                </td>
                <td className="py-2 pr-2">
                  <input className={`input py-1 text-xs ${it.include && !it.owner?.trim() ? "border-red-400" : ""}`}
                    placeholder="Assign owner…" value={it.owner ?? ""} onChange={e => updateItem(idx, "owner", e.target.value)} />
                </td>
                <td className="py-2 text-center">
                  <span className={`text-xs font-semibold ${it.owner_confidence === "high" ? "text-emerald-600" : "text-amber-500"}`}>
                    {it.owner_confidence === "high" ? "High" : "Low"}
                  </span>
                </td>
                <td className="py-2 pr-2">
                  <input className="input py-1 text-xs font-mono" placeholder="YYYY-MM-DD"
                    value={it.due_date ?? ""} onChange={e => updateItem(idx, "due_date", e.target.value)} />
                </td>
                <td className="py-2">
                  <select className="input py-1 text-xs" value={it.priority ?? ""} onChange={e => updateItem(idx, "priority", e.target.value)}>
                    <option value="">—</option>
                    <option value="high">High</option>
                    <option value="medium">Medium</option>
                    <option value="low">Low</option>
                  </select>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
        {/* Add row */}
        <button className="btn-secondary text-xs mt-3"
          onClick={() => setItems(prev => [...prev, { task: "", owner: "", owner_confidence: "low", due_date: "", priority: "", evidence: "", include: true, _key: Date.now() }])}>
          + Add action item
        </button>
      </div>

      {/* Validation messages */}
      {missingOwner.length > 0 && (
        <div className="p-3 bg-red-50 border border-red-200 rounded-xl text-red-700 text-sm flex gap-2">
          <AlertTriangle size={16} className="shrink-0 mt-0.5" />
          Assign an owner to: {missingOwner.map((it, i) => <em key={i}>"{it.task.slice(0, 40)}"</em>)}
        </div>
      )}
      {badDates.length > 0 && (
        <div className="p-3 bg-red-50 border border-red-200 rounded-xl text-red-700 text-sm flex gap-2">
          <AlertTriangle size={16} className="shrink-0 mt-0.5" />
          Invalid date(s) — use YYYY-MM-DD format.
        </div>
      )}
      {included.some(it => !it.due_date) && (
        <div className="p-3 bg-blue-50 border border-blue-200 rounded-xl text-blue-700 text-sm flex gap-2">
          <Info size={16} className="shrink-0 mt-0.5" />
          {included.filter(it => !it.due_date).length} item(s) have no deadline — they will be saved without one.
        </div>
      )}

      {/* Confirm checkbox */}
      <label className="flex items-center gap-3 cursor-pointer select-none">
        <input type="checkbox" checked={confirmed} onChange={e => setConfirmed(e.target.checked)} className="w-4 h-4" />
        <span className="text-sm text-slate-700">I confirm the owners and deadlines above are correct.</span>
      </label>

      {/* Actions */}
      <div className="flex gap-3">
        <button className="btn-primary flex-1 justify-center" disabled={!canSave || saving} onClick={save}>
          {saving ? "Saving…" : "Save meeting & tasks"}
        </button>
        <button className="btn-secondary" onClick={reset}>Start over</button>
      </div>
    </div>
  );
}
