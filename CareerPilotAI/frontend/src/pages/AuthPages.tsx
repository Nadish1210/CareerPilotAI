import { FormEvent, ReactNode, useEffect, useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { Megaphone } from "lucide-react";
import { useAuth } from "../lib/auth";
import { api } from "../lib/api";
import { Alert, Field } from "../components/ui";
import { Footer } from "../components/Layout";

function Shell({ title, sub, children, showNews }: { title: string; sub: string; children: ReactNode; showNews?: boolean }) {
  const [news, setNews] = useState<any[]>([]); const [footer, setFooter] = useState("Developed by Nadish");
  useEffect(() => { api("/public/settings").then(s => setFooter(s.footer_text)).catch(() => {});
    if (showNews) api("/public/announcements").then(setNews).catch(() => {}); }, [showNews]);
  return <div className="flex min-h-screen flex-col bg-[radial-gradient(ellipse_at_top_left,#0d3b34_0%,#08131f_55%)]">
    <div className="mx-auto grid w-full max-w-5xl flex-1 items-center gap-10 p-6 lg:grid-cols-2">
      <div className="hidden lg:block animate-rise">
        <img src="/logo.png" alt="CareerPilot AI" className="mb-8 w-64 rounded-[2.4rem] shadow-[0_0_80px_-10px_rgba(16,185,129,.55)]" />
        <h2 className="max-w-sm text-3xl font-extrabold leading-tight text-white">Build the CV. Then ask an assistant that has actually read it.</h2>
        <p className="mt-3 max-w-sm text-slate-400">Six templates, PDF and Word export, and career advice based on your real experience.</p>
        {news.length > 0 && <div className="mt-8 max-w-sm space-y-3">{news.map(n => <div key={n.id} className="rounded-xl border border-teal-500/30 bg-teal-500/5 p-4">
          <p className="flex items-center gap-2 text-sm font-bold text-teal-300"><Megaphone className="h-4 w-4" />{n.title}</p><p className="mt-1 whitespace-pre-line text-sm text-slate-300">{n.body}</p></div>)}</div>}
      </div>
      <div className="animate-rise">
        <div className="mb-6 flex items-center gap-3 lg:hidden"><img src="/logo.png" alt="CareerPilot AI" className="h-14 w-14 rounded-2xl" /><span className="text-xl font-extrabold text-white">CareerPilot <span className="text-emerald-400">AI</span></span></div>
        <div className="card p-7 sm:p-8"><h1 className="text-2xl font-bold text-white">{title}</h1><p className="mb-6 mt-1 text-sm text-slate-400">{sub}</p>{children}</div>
        {news.length > 0 && <div className="mt-4 space-y-2 lg:hidden">{news.map(n => <div key={n.id} className="rounded-xl border border-teal-500/30 bg-teal-500/5 p-3 text-sm"><b className="text-teal-300">{n.title}</b><p className="whitespace-pre-line text-slate-300">{n.body}</p></div>)}</div>}
      </div></div><Footer text={footer} /></div>;
}

export function Login() {
  const { login } = useAuth(); const nav = useNavigate();
  const [u, setU] = useState(""); const [p, setP] = useState(""); const [err, setErr] = useState(""); const [busy, setBusy] = useState(false);
  const submit = async (e: FormEvent) => { e.preventDefault(); setErr(""); setBusy(true);
    try { const user = await login(u.trim(), p); nav(user.role === "admin" ? "/admin" : "/app"); } catch (x: any) { setErr(x.message); } setBusy(false); };
  return <Shell title="Welcome back" sub="Log in to continue to your dashboard." showNews>
    <form onSubmit={submit} className="space-y-4">{err && <Alert>{err}</Alert>}
      <Field label="Username"><input className="input" value={u} onChange={e => setU(e.target.value)} autoComplete="username" required /></Field>
      <Field label="Password"><input className="input" type="password" value={p} onChange={e => setP(e.target.value)} autoComplete="current-password" required /></Field>
      <button className="btn btn-primary w-full" disabled={busy}>{busy ? "Logging in…" : "Log in"}</button>
      <div className="flex justify-between text-sm"><Link className="text-teal-400 hover:underline" to="/forgot-password">Forgot password?</Link><Link className="text-teal-400 hover:underline" to="/register">Create account</Link></div>
    </form></Shell>;
}

export function Register() {
  const { register } = useAuth(); const nav = useNavigate();
  const [f, setF] = useState({ name: "", u: "", p: "", p2: "" }); const [err, setErr] = useState(""); const [busy, setBusy] = useState(false);
  const submit = async (e: FormEvent) => { e.preventDefault(); setErr("");
    if (f.p !== f.p2) return setErr("Passwords do not match");
    setBusy(true); try { await register(f.u.trim(), f.p, f.name); nav("/app"); } catch (x: any) { setErr(x.message); } setBusy(false); };
  const set = (k: string) => (e: any) => setF({ ...f, [k]: e.target.value });
  return <Shell title="Create your account" sub="Free to start. No Google account needed.">
    <form onSubmit={submit} className="space-y-4">{err && <Alert>{err}</Alert>}
      <Field label="Full name"><input className="input" value={f.name} onChange={set("name")} /></Field>
      <Field label="Username"><input className="input" value={f.u} onChange={set("u")} autoComplete="username" required /></Field>
      <Field label="Password (8+ characters, with a letter and a number)"><input className="input" type="password" value={f.p} onChange={set("p")} autoComplete="new-password" required /></Field>
      <Field label="Confirm password"><input className="input" type="password" value={f.p2} onChange={set("p2")} autoComplete="new-password" required /></Field>
      <button className="btn btn-primary w-full" disabled={busy}>{busy ? "Creating…" : "Create account"}</button>
      <p className="text-center text-sm text-slate-400">Already registered? <Link className="text-teal-400 hover:underline" to="/login">Log in</Link></p>
    </form></Shell>;
}

export function Forgot() {
  const [u, setU] = useState(""); const [msg, setMsg] = useState(""); const [err, setErr] = useState("");
  const submit = async (e: FormEvent) => { e.preventDefault(); setErr(""); try { setMsg((await api("/auth/forgot", "POST", { username: u })).message); } catch (x: any) { setErr(x.message); } };
  return <Shell title="Reset your password" sub="Enter your username. The administrator will send you a one-time reset link.">
    <form onSubmit={submit} className="space-y-4">{err && <Alert>{err}</Alert>}{msg && <Alert kind="ok">{msg}</Alert>}
      <Field label="Username"><input className="input" value={u} onChange={e => setU(e.target.value)} required /></Field>
      <button className="btn btn-primary w-full">Request reset link</button>
      <p className="text-center text-sm"><Link className="text-teal-400 hover:underline" to="/login">Back to login</Link></p></form></Shell>;
}

export function ResetPassword() {
  const [q] = useSearchParams(); const nav = useNavigate();
  const [p, setP] = useState(""); const [err, setErr] = useState(""); const [ok, setOk] = useState(false);
  const submit = async (e: FormEvent) => { e.preventDefault(); setErr("");
    try { await api("/auth/reset", "POST", { token: q.get("token"), new_password: p }); setOk(true); setTimeout(() => nav("/login"), 1500); } catch (x: any) { setErr(x.message); } };
  return <Shell title="Choose a new password" sub="This link works once and expires after one hour.">
    <form onSubmit={submit} className="space-y-4">{err && <Alert>{err}</Alert>}{ok && <Alert kind="ok">Password updated. Redirecting to login…</Alert>}
      <Field label="New password"><input className="input" type="password" value={p} onChange={e => setP(e.target.value)} autoComplete="new-password" required /></Field>
      <button className="btn btn-primary w-full">Save new password</button></form></Shell>;
}
