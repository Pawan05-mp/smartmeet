"use client";
import { useState } from "react";
import { useRouter } from "next/navigation";
import { useAuth } from "@/lib/auth";
import { Mic } from "lucide-react";

export default function LoginPage() {
  const { login, register } = useAuth();
  const router = useRouter();
  const [tab, setTab] = useState<"login" | "register">("login");
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [password2, setPassword2] = useState("");
  const [email, setEmail] = useState("");
  const [err, setErr] = useState("");
  const [loading, setLoading] = useState(false);

  const handleLogin = async (e: React.FormEvent) => {
    e.preventDefault();
    setErr(""); setLoading(true);
    try {
      await login(username, password);
      router.push("/dashboard");
    } catch (ex: any) {
      setErr(ex?.response?.data?.detail ?? "Login failed.");
    } finally { setLoading(false); }
  };

  const handleRegister = async (e: React.FormEvent) => {
    e.preventDefault();
    if (password !== password2) { setErr("Passwords do not match."); return; }
    setErr(""); setLoading(true);
    try {
      await register(username, password, email);
      router.push("/dashboard");
    } catch (ex: any) {
      setErr(ex?.response?.data?.detail ?? "Registration failed.");
    } finally { setLoading(false); }
  };

  return (
    <div className="min-h-screen flex items-center justify-center bg-slate-50 p-4">
      <div className="w-full max-w-sm">
        {/* Brand */}
        <div className="text-center mb-8">
          <div className="inline-flex items-center justify-center w-14 h-14 rounded-2xl bg-indigo-600 mb-4">
            <Mic className="text-white" size={28} />
          </div>
          <h1 className="text-3xl font-extrabold bg-gradient-to-r from-indigo-600 via-purple-600 to-pink-600 bg-clip-text text-transparent">
            SMARTMEET
          </h1>
          <p className="text-slate-500 text-sm mt-1">Autonomous Meeting-to-Action-Items Agent</p>
        </div>

        <div className="card">
          {/* Tabs */}
          <div className="flex border-b border-slate-200 mb-5 -mx-5 px-5">
            {(["login", "register"] as const).map(t => (
              <button key={t} onClick={() => { setTab(t); setErr(""); }}
                className={`pb-3 mr-6 text-sm font-medium border-b-2 capitalize transition-colors ${
                  tab === t ? "border-indigo-600 text-indigo-600" : "border-transparent text-slate-400"}`}>
                {t === "login" ? "Login" : "Register"}
              </button>
            ))}
          </div>

          {err && <div className="mb-4 p-3 bg-red-50 border border-red-200 rounded-xl text-red-700 text-sm">{err}</div>}

          {tab === "login" ? (
            <form onSubmit={handleLogin} className="space-y-4">
              <div>
                <label className="block text-xs font-medium mb-1">Username</label>
                <input className="input" autoFocus value={username} onChange={e => setUsername(e.target.value)} required />
              </div>
              <div>
                <label className="block text-xs font-medium mb-1">Password</label>
                <input className="input" type="password" value={password} onChange={e => setPassword(e.target.value)} required />
              </div>
              <button className="btn-primary w-full justify-center" disabled={loading} type="submit">
                {loading ? "Logging in…" : "Login"}
              </button>
            </form>
          ) : (
            <form onSubmit={handleRegister} className="space-y-4">
              <div>
                <label className="block text-xs font-medium mb-1">Username <span className="text-slate-400">(3–30 chars, a-z, 0-9, _)</span></label>
                <input className="input" autoFocus value={username} onChange={e => setUsername(e.target.value)} required />
              </div>
              <div>
                <label className="block text-xs font-medium mb-1">Email <span className="text-slate-400">(optional)</span></label>
                <input className="input" type="email" value={email} onChange={e => setEmail(e.target.value)} />
              </div>
              <div>
                <label className="block text-xs font-medium mb-1">Password <span className="text-slate-400">(min 6 chars)</span></label>
                <input className="input" type="password" value={password} onChange={e => setPassword(e.target.value)} required />
              </div>
              <div>
                <label className="block text-xs font-medium mb-1">Confirm password</label>
                <input className="input" type="password" value={password2} onChange={e => setPassword2(e.target.value)} required />
              </div>
              <button className="btn-primary w-full justify-center" disabled={loading} type="submit">
                {loading ? "Creating account…" : "Create account"}
              </button>
            </form>
          )}

          <p className="text-xs text-slate-400 text-center mt-5">
            Demo account: <strong>demo</strong> / <strong>demo1234</strong> (after seeding)
          </p>
        </div>
      </div>
    </div>
  );
}
