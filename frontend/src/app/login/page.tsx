"use client";
import { useState, useEffect } from "react";
import { useRouter } from "next/navigation";
import { useAuth } from "@/lib/auth";
import { Mic } from "lucide-react";

export default function LoginPage() {
  const { user, loading, login, register } = useAuth();
  const router = useRouter();
  const [tab, setTab] = useState<"login" | "register">("login");
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [password2, setPassword2] = useState("");
  const [email, setEmail] = useState("");
  const [err, setErr] = useState("");
  const [submitting, setSubmitting] = useState(false);

  // If already authenticated, redirect to dashboard
  useEffect(() => {
    if (!loading && user) {
      router.push("/dashboard");
    }
  }, [user, loading, router]);

  const handleLogin = async (e: React.FormEvent) => {
    e.preventDefault();
    setErr("");
    setSubmitting(true);
    try {
      await login(username.trim(), password);
      router.push("/dashboard");
    } catch (ex: any) {
      const msg = ex?.response?.data?.detail || ex?.response?.data?.error || ex?.message || "Login failed.";
      setErr(typeof msg === "string" ? msg : JSON.stringify(msg));
    } finally {
      setSubmitting(false);
    }
  };

  const handleRegister = async (e: React.FormEvent) => {
    e.preventDefault();
    setErr("");
    const trimmedUser = username.trim().toLowerCase();
    if (trimmedUser.length < 3 || trimmedUser.length > 30) {
      setErr("Username must be between 3 and 30 characters.");
      return;
    }
    if (password.length < 6) {
      setErr("Password must be at least 6 characters.");
      return;
    }
    if (password !== password2) {
      setErr("Passwords do not match.");
      return;
    }
    setSubmitting(true);
    try {
      await register(trimmedUser, password, email.trim() || undefined);
      router.push("/dashboard");
    } catch (ex: any) {
      const msg = ex?.response?.data?.detail || ex?.response?.data?.error || ex?.message || "Registration failed.";
      setErr(typeof msg === "string" ? msg : JSON.stringify(msg));
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="min-h-screen flex items-center justify-center bg-slate-50 p-4">
      <div className="w-full max-w-sm">
        {/* Brand */}
        <div className="text-center mb-8">
          <div className="inline-flex items-center justify-center w-14 h-14 rounded-2xl bg-indigo-600 mb-4 shadow-sm">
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
            {(["login", "register"] as const).map((t) => (
              <button
                key={t}
                onClick={() => {
                  setTab(t);
                  setErr("");
                }}
                className={`pb-3 mr-6 text-sm font-medium border-b-2 capitalize transition-colors ${
                  tab === t ? "border-indigo-600 text-indigo-600" : "border-transparent text-slate-400"
                }`}
              >
                {t === "login" ? "Login" : "Register"}
              </button>
            ))}
          </div>

          {err && <div className="mb-4 p-3 bg-red-50 border border-red-200 rounded-xl text-red-700 text-sm">{err}</div>}

          {tab === "login" ? (
            <form onSubmit={handleLogin} className="space-y-4">
              <div>
                <label className="block text-xs font-medium mb-1">Username</label>
                <input
                  className="input"
                  autoFocus
                  value={username}
                  onChange={(e) => setUsername(e.target.value)}
                  required
                />
              </div>
              <div>
                <label className="block text-xs font-medium mb-1">Password</label>
                <input
                  className="input"
                  type="password"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  required
                />
              </div>
              <button className="btn-primary w-full justify-center" disabled={submitting} type="submit">
                {submitting ? "Logging in…" : "Login"}
              </button>
            </form>
          ) : (
            <form onSubmit={handleRegister} className="space-y-4">
              <div>
                <label className="block text-xs font-medium mb-1">
                  Username <span className="text-slate-400">(letters, numbers, underscores)</span>
                </label>
                <input
                  className="input"
                  autoFocus
                  value={username}
                  onChange={(e) => setUsername(e.target.value)}
                  required
                />
              </div>
              <div>
                <label className="block text-xs font-medium mb-1">
                  Email <span className="text-slate-400">(optional)</span>
                </label>
                <input
                  className="input"
                  type="email"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                />
              </div>
              <div>
                <label className="block text-xs font-medium mb-1">
                  Password <span className="text-slate-400">(min 6 chars)</span>
                </label>
                <input
                  className="input"
                  type="password"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  required
                />
              </div>
              <div>
                <label className="block text-xs font-medium mb-1">Confirm password</label>
                <input
                  className="input"
                  type="password"
                  value={password2}
                  onChange={(e) => setPassword2(e.target.value)}
                  required
                />
              </div>
              <button className="btn-primary w-full justify-center" disabled={submitting} type="submit">
                {submitting ? "Creating account…" : "Create account"}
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
