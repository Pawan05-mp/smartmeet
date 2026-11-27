"use client";
import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { useRouter } from "next/navigation";
import { settingsApi } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { Save, TestTube, RefreshCw } from "lucide-react";

const DEFAULT_SETTINGS = {
  ai: { groq_key_configured: false, model: "openai/gpt-oss-120b", mock_mode_default: true },
  transcription: { engine: "auto", model: "base", ffmpeg: true, whisper_model: "base" },
  trello: { key: "", token: "", list_id: "", configured: false },
  smtp: { host: "", port: 587, user: "", from_addr: "", configured: false },
  slack: { webhook_configured: false, configured: false },
};

export default function SettingsPage() {
  const { data: s } = useQuery({
    queryKey: ["settings"],
    queryFn: () => settingsApi.get().then(r => r.data),
    staleTime: 30000,
  });

  const settings = s || DEFAULT_SETTINGS;

  return (
    <div className="max-w-2xl space-y-8">
      <div>
        <h1 className="mb-1">Settings & Integrations</h1>
        <p className="text-sm text-slate-500">Configure AI engine, speech-to-text and external integrations.</p>
      </div>

      <AISection ai={settings.ai} transcription={settings.transcription} />
      <TrelloSection trello={settings.trello} />
      <SmtpSection smtp={settings.smtp} />
      <SlackSection slack={settings.slack} />
      <CalendarNote />
      <SecurityNote />
    </div>
  );
}

function Section({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <div className="card">
      <h2 className="mb-4">{title}</h2>
      {children}
    </div>
  );
}

function StatusPill({ ok, label }: { ok: boolean; label: string }) {
  return (
    <span className={`inline-flex items-center gap-1 text-xs font-semibold rounded-full px-2.5 py-0.5 ${ok ? "bg-emerald-100 text-emerald-700" : "bg-amber-100 text-amber-700"}`}>
      {ok ? "✓" : "!"} {label}
    </span>
  );
}

function AISection({ ai, transcription }: any) {
  return (
    <Section title="AI Engine (GroqCloud)">
      <StatusPill ok={ai.groq_key_configured} label={ai.groq_key_configured ? "API key loaded" : "No API key — demo mode"} />
      {!ai.groq_key_configured && (
        <p className="text-sm text-slate-500 mt-2">
          Add <code className="bg-slate-100 px-1 rounded">GROQ_API_KEY</code> to <code className="bg-slate-100 px-1 rounded">backend/.env</code> and restart.{" "}
          <a href="https://console.groq.com" target="_blank" rel="noreferrer" className="text-indigo-600 underline">Get a free key.</a>
        </p>
      )}
      <div className="mt-4 grid grid-cols-3 gap-3">
        {[
          ["Engine", transcription.engine || "not installed"],
          ["Whisper model", transcription.model],
          ["FFmpeg", transcription.ffmpeg ? "available" : "missing"],
        ].map(([k, v]) => (
          <div key={k} className="bg-slate-50 rounded-xl p-3">
            <p className="text-xs font-semibold uppercase tracking-wider text-slate-400">{k}</p>
            <p className="text-sm font-medium text-slate-900 truncate">{v}</p>
          </div>
        ))}
      </div>
    </Section>
  );
}

function TrelloSection({ trello }: any) {
  const [key, setKey] = useState(trello?.key ?? "");
  const [token, setToken] = useState("");
  const [listId, setListId] = useState(trello?.list_id ?? "");
  const [msg, setMsg] = useState("");
  const [lists, setLists] = useState<any[]>([]);

  const save = async () => {
    await settingsApi.saveTrello(key, token, listId);
    setMsg("Saved.");
  };
  const test = async () => {
    const r = await settingsApi.testTrello();
    setMsg(r.data.ok ? r.data.message : r.data.message);
  };
  const fetchLists = async () => {
    const r = await settingsApi.fetchTrelloLists();
    if (r.data.error) setMsg(r.data.error);
    else setLists(r.data.lists);
  };

  return (
    <Section title="Trello">
      <p className="text-xs text-slate-500 mb-4">
        Get your key at <a href="https://trello.com/power-ups/admin" target="_blank" rel="noreferrer" className="underline text-indigo-600">trello.com/power-ups/admin</a> → generate a token with write access.
      </p>
      <div className="space-y-3">
        <div><label className="block text-xs font-medium mb-1">API key</label>
          <input className="input" value={key} onChange={e => setKey(e.target.value)} /></div>
        <div><label className="block text-xs font-medium mb-1">API token</label>
          <input className="input" type="password" value={token} onChange={e => setToken(e.target.value)} placeholder="Leave blank to keep existing" /></div>
        <div><label className="block text-xs font-medium mb-1">List ID</label>
          <input className="input" value={listId} onChange={e => setListId(e.target.value)} /></div>
        <div className="flex gap-2 flex-wrap">
          <button className="btn-primary text-sm" onClick={save}><Save size={14}/> Save</button>
          <button className="btn-secondary text-sm" onClick={test}><TestTube size={14}/> Test</button>
          <button className="btn-secondary text-sm" onClick={fetchLists}><RefreshCw size={14}/> Load lists</button>
        </div>
        {lists.length > 0 && (
          <div className="mt-2">
            <label className="block text-xs font-medium mb-1">Pick a list</label>
            <select className="input" onChange={e => setListId(e.target.value)}>
              {lists.map(l => <option key={l.id} value={l.id}>{l.board} → {l.list}</option>)}
            </select>
          </div>
        )}
        {msg && <p className="text-sm text-slate-600">{msg}</p>}
      </div>
    </Section>
  );
}

function SmtpSection({ smtp }: any) {
  const [host, setHost] = useState(smtp?.host ?? "");
  const [port, setPort] = useState(smtp?.port ?? 587);
  const [smtpUser, setSmtpUser] = useState(smtp?.user ?? "");
  const [password, setPassword] = useState("");
  const [from, setFrom] = useState(smtp?.from_addr ?? "");
  const [testTo, setTestTo] = useState("");
  const [msg, setMsg] = useState("");

  const save = async () => {
    await settingsApi.saveSmtp({ host, port, user: smtpUser, password, from_addr: from });
    setMsg("Saved.");
  };
  const test = async () => {
    const r = await settingsApi.testSmtp(testTo);
    setMsg(r.data.ok ? "Test email sent!" : r.data.error);
  };

  return (
    <Section title="Email Notifications (SMTP)">
      <div className="grid grid-cols-3 gap-3 mb-3">
        <div className="col-span-2"><label className="block text-xs font-medium mb-1">Host</label><input className="input" value={host} onChange={e => setHost(e.target.value)} placeholder="smtp.gmail.com" /></div>
        <div><label className="block text-xs font-medium mb-1">Port</label><input className="input" type="number" value={port} onChange={e => setPort(+e.target.value)} /></div>
      </div>
      <div className="grid grid-cols-2 gap-3 mb-3">
        <div><label className="block text-xs font-medium mb-1">Username</label><input className="input" value={smtpUser} onChange={e => setSmtpUser(e.target.value)} /></div>
        <div><label className="block text-xs font-medium mb-1">Password / app password</label><input className="input" type="password" value={password} onChange={e => setPassword(e.target.value)} /></div>
      </div>
      <div className="mb-3"><label className="block text-xs font-medium mb-1">From address</label><input className="input" value={from} onChange={e => setFrom(e.target.value)} /></div>
      <button className="btn-primary text-sm mb-4" onClick={save}><Save size={14}/> Save</button>
      <div className="flex gap-2">
        <input className="input flex-1 text-sm" placeholder="test@company.com" value={testTo} onChange={e => setTestTo(e.target.value)} />
        <button className="btn-secondary text-sm" disabled={!testTo.includes("@")} onClick={test}>Send test</button>
      </div>
      {msg && <p className="text-sm text-slate-600 mt-2">{msg}</p>}
    </Section>
  );
}

function SlackSection({ slack }: any) {
  const [hook, setHook] = useState("");
  const [msg, setMsg] = useState("");

  const save = async () => { await settingsApi.saveSlack(hook); setMsg("Saved."); };
  const test = async () => {
    const r = await settingsApi.testSlack();
    setMsg(r.data.ok ? "Test message sent!" : r.data.error);
  };

  return (
    <Section title="Slack (Optional)">
      <label className="block text-xs font-medium mb-1">Incoming webhook URL</label>
      <input className="input mb-3" type="password" value={hook} onChange={e => setHook(e.target.value)}
        placeholder={slack?.webhook_configured ? "••••••••••• (configured)" : "https://hooks.slack.com/services/…"} />
      <div className="flex gap-2">
        <button className="btn-primary text-sm" onClick={save}><Save size={14}/> Save</button>
        <button className="btn-secondary text-sm" onClick={test}>Send test</button>
      </div>
      {msg && <p className="text-sm text-slate-600 mt-2">{msg}</p>}
    </Section>
  );
}

function CalendarNote() {
  return (
    <Section title="Google Calendar">
      <p className="text-sm text-slate-600">
        This prototype exports <strong>.ics files</strong> (Meetings → Export, or Tasks → bulk actions).
        Import them via Google Calendar → Settings → Import & export. Each deadline becomes an all-day event with a 1-day reminder.
        Full OAuth sync is planned for v2.
      </p>
    </Section>
  );
}

function SecurityNote() {
  return (
    <div className="p-4 bg-amber-50 border border-amber-200 rounded-xl text-sm text-amber-800">
      <strong>Security note:</strong> Integration credentials are stored in the backend SQLite database.
      Passwords are bcrypt-hashed. For production: use a secrets manager, encrypt integration tokens, and never commit <code>.env</code>.
    </div>
  );
}
