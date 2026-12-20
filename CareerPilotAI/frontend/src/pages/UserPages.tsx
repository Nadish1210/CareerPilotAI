import { FormEvent, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Files, MessagesSquare, Sparkles, FilePlus2 } from "lucide-react";
import { api, upload } from "../lib/api";
import { useAuth } from "../lib/auth";
import { Alert, AuthImg, Field, Page, Spinner } from "../components/ui";

export function Overview() {
  const { user } = useAuth(); const [d, setD] = useState<any>();
  useEffect(() => { Promise.all([api("/cvs"), api("/assistant/conversations"), api("/assistant/status")]).then(([cvs, convs, st]) => setD({ cvs, convs, ai: st.enabled })); }, []);
  if (!d) return <Spinner />;
  const card = "card transition-colors hover:border-emerald-500/50";
  return <Page title={`Hello, ${user?.full_name || user?.username}`} sub="Here is where your career work stands.">
    <div className="grid gap-4 sm:grid-cols-3">
      <Link to="/app/cvs" className={card}><Files className="mb-3 text-emerald-400" /><p className="text-3xl font-extrabold text-white">{d.cvs.length}</p><p className="text-sm text-slate-400">Saved CVs</p></Link>
      <Link to="/app/history" className={card}><MessagesSquare className="mb-3 text-teal-400" /><p className="text-3xl font-extrabold text-white">{d.convs.length}</p><p className="text-sm text-slate-400">Conversations</p></Link>
      <Link to="/app/assistant" className={card}><Sparkles className="mb-3 text-emerald-400" /><p className="text-lg font-bold text-white">{d.ai ? "Assistant is ready" : "Assistant is off"}</p><p className="text-sm text-slate-400">{d.ai ? "Ask about your CV" : "Waiting for the administrator"}</p></Link>
    </div>
    <h2 className="mb-3 mt-8 font-bold text-white">Recent CVs</h2>
    {d.cvs.length === 0 ? <div className="card text-center"><p className="mb-3 text-sm text-slate-400">You have no CVs yet.</p><Link to="/app/cv/new" className="btn btn-primary"><FilePlus2 className="h-4 w-4" />Create your first CV</Link></div>
      : <div className="space-y-2">{d.cvs.slice(0, 5).map((c: any) => <Link key={c.id} to={`/app/cv/${c.id}`} className="card flex items-center justify-between py-3 hover:border-emerald-500/50"><span className="font-semibold text-white">{c.title}</span><span className="text-xs text-slate-500">Updated {new Date(c.updated_at).toLocaleDateString()}</span></Link>)}</div>}
  </Page>;
}

export function Profile() {
  const { user, refresh } = useAuth(); const [f, setF] = useState<any>({ ...user }); const [msg, setMsg] = useState(""); const [err, setErr] = useState("");
  const save = async (e: FormEvent) => { e.preventDefault(); setErr(""); setMsg("");
    try { await api("/auth/me", "PATCH", { full_name: f.full_name, email: f.email, phone: f.phone, headline: f.headline, bio: f.bio }); await refresh(); setMsg("Profile saved"); } catch (x: any) { setErr(x.message); } };
  const pic = async (file?: File) => { if (!file) return; try { await upload("/auth/avatar", file); await refresh(); setMsg("Photo updated"); } catch (x: any) { setErr(x.message); } };
  const set = (k: string) => (e: any) => setF({ ...f, [k]: e.target.value });
  return <Page title="My profile" sub="Your account details. The CV builder uses these as a starting point.">
    <form onSubmit={save} className="card max-w-2xl space-y-4">{err && <Alert>{err}</Alert>}{msg && <Alert kind="ok">{msg}</Alert>}
      <div className="flex items-center gap-4"><AuthImg path={user?.avatar_path ? `/files/avatars/${user.id}/avatar` : null} className="h-16 w-16 rounded-full object-cover" fallback={<div className="flex h-16 w-16 items-center justify-center rounded-full bg-teal-500/20 text-xl font-bold text-teal-300">{user?.username[0].toUpperCase()}</div>} />
        <label className="btn btn-ghost cursor-pointer">Change photo<input type="file" hidden accept="image/png,image/jpeg,image/webp" onChange={e => pic(e.target.files?.[0])} /></label></div>
      <div className="grid gap-4 sm:grid-cols-2"><Field label="Full name"><input className="input" value={f.full_name || ""} onChange={set("full_name")} /></Field>
        <Field label="Headline"><input className="input" value={f.headline || ""} onChange={set("headline")} placeholder="e.g. Data analyst" /></Field>
        <Field label="Email"><input className="input" type="email" value={f.email || ""} onChange={set("email")} /></Field>
        <Field label="Phone"><input className="input" value={f.phone || ""} onChange={set("phone")} /></Field></div>
      <Field label="About you"><textarea className="input min-h-28" value={f.bio || ""} onChange={set("bio")} /></Field>
      <button className="btn btn-primary">Save profile</button></form></Page>;
}

export function AccountSettings() {
  const { user, refresh } = useAuth(); const [f, setF] = useState({ cur: "", un: "", pw: "", pw2: "" }); const [msg, setMsg] = useState(""); const [err, setErr] = useState("");
  const submit = async (e: FormEvent) => { e.preventDefault(); setErr(""); setMsg("");
    if (f.pw && f.pw !== f.pw2) return setErr("New passwords do not match");
    try { await api("/auth/credentials", "POST", { current_password: f.cur, new_username: f.un || undefined, new_password: f.pw || undefined });
      await refresh(); setMsg("Saved. Use the new details next time you log in."); setF({ cur: "", un: "", pw: "", pw2: "" }); } catch (x: any) { setErr(x.message); } };
  return <Page title="Account settings" sub={`Signed in as ${user?.username}`}>
    <form onSubmit={submit} className="card max-w-md space-y-4">{err && <Alert>{err}</Alert>}{msg && <Alert kind="ok">{msg}</Alert>}
      <Field label="Current password (required)"><input className="input" type="password" value={f.cur} onChange={e => setF({ ...f, cur: e.target.value })} required autoComplete="current-password" /></Field>
      <Field label="New username (optional)"><input className="input" value={f.un} onChange={e => setF({ ...f, un: e.target.value })} /></Field>
      <Field label="New password (optional)"><input className="input" type="password" value={f.pw} onChange={e => setF({ ...f, pw: e.target.value })} autoComplete="new-password" /></Field>
      <Field label="Confirm new password"><input className="input" type="password" value={f.pw2} onChange={e => setF({ ...f, pw2: e.target.value })} autoComplete="new-password" /></Field>
      <button className="btn btn-primary">Save changes</button></form></Page>;
}
