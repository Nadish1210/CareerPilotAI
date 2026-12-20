import { FormEvent, useEffect, useState } from "react";
import { Search, Trash2, KeyRound, Ban, CheckCircle2, ArrowLeft, Eye, Download } from "lucide-react";
import { api, download, openBlob, upload } from "../lib/api";
import { useAuth } from "../lib/auth";
import { Alert, AuthImg, Confirm, Empty, Field, Page, Spinner } from "../components/ui";

const when = (s?: string) => (s ? new Date(s).toLocaleString() : "—");

export function AdminHome() {
  const [s, setS] = useState<any>(); const [logs, setLogs] = useState<any[]>([]); const [ulogs, setUlogs] = useState<any[]>([]); const [tab, setTab] = useState<"admin" | "users">("users");
  useEffect(() => { api("/admin/stats").then(setS); api("/admin/logs/admin").then(setLogs); api("/admin/logs/users").then(setUlogs); }, []);
  if (!s) return <Spinner />;
  const tiles = [["Users", s.users], ["Active users", s.active_users], ["Saved CVs", s.cvs], ["Uploaded files", s.documents], ["Conversations", s.conversations], ["AI messages", s.messages], ["AI requests", s.ai_requests], ["AI errors", s.ai_errors], ["Logins today", s.logins_today]];
  const rows = tab === "admin" ? logs : ulogs;
  return <Page title="Admin overview" sub="Live numbers from the database.">
    <div className="grid grid-cols-2 gap-3 md:grid-cols-3 lg:grid-cols-5">{tiles.map(([l, v]) => <div key={l as string} className="card !p-4"><p className="text-2xl font-extrabold text-white">{v}</p><p className="text-xs text-slate-400">{l}</p></div>)}</div>
    <div className="mb-3 mt-8 flex gap-2">{(["users", "admin"] as const).map(t => <button key={t} onClick={() => setTab(t)} className={`btn ${tab === t ? "btn-primary" : "btn-ghost"}`}>{t === "users" ? "User activity" : "Admin activity"}</button>)}</div>
    <div className="card overflow-x-auto !p-0"><table className="w-full text-left text-sm"><thead className="text-xs text-slate-400"><tr><th className="p-3">Time</th><th className="p-3">Action</th><th className="p-3">Target / details</th></tr></thead>
      <tbody>{rows.length === 0 && <tr><td className="p-4 text-slate-500" colSpan={3}>No activity yet.</td></tr>}
        {rows.map(r => <tr key={r.id} className="border-t border-navy-700"><td className="whitespace-nowrap p-3 text-slate-400">{when(r.created_at)}</td><td className="p-3 font-semibold text-white">{r.action}</td><td className="max-w-md truncate p-3 text-xs text-slate-500">{r.target || r.user_id} {r.details && Object.keys(r.details).length ? JSON.stringify(r.details) : ""}</td></tr>)}</tbody></table></div></Page>;
}

function UserDetail({ id, onBack }: { id: string; onBack(): void }) {
  const { user: me } = useAuth(); const [d, setD] = useState<any>(); const [err, setErr] = useState(""); const [link, setLink] = useState(""); const [conv, setConv] = useState<any>(); const [cv, setCv] = useState<any>();
  const [del, setDel] = useState<{ text: string; run: () => Promise<any> } | null>(null);
  const load = () => api(`/admin/users/${id}`).then(setD).catch(e => setErr(e.message)); useEffect(() => { load(); }, [id]);
  const act = (fn: () => Promise<any>) => fn().then(load).catch(e => setErr(e.message));
  if (!d) return err ? <Alert>{err}</Alert> : <Spinner />;
  const p = d.profile; const self = p.id === me?.id;
  return <div className="animate-rise space-y-5"><button className="btn btn-ghost" onClick={onBack}><ArrowLeft className="h-4 w-4" />All users</button>{err && <Alert>{err}</Alert>}
    <div className="card"><div className="flex flex-wrap items-center gap-4">
      <AuthImg path={p.avatar_path ? `/files/avatars/${p.id}/avatar` : null} className="h-14 w-14 rounded-full object-cover" fallback={<div className="flex h-14 w-14 items-center justify-center rounded-full bg-teal-500/20 text-lg font-bold text-teal-300">{p.username[0].toUpperCase()}</div>} />
      <div className="min-w-0 flex-1"><h2 className="text-lg font-bold text-white">{p.full_name || p.username} <span className="text-sm font-normal text-slate-500">@{p.username}</span></h2>
        <p className="text-sm text-slate-400">{p.email || "No email"} · {p.phone || "No phone"} · {p.role} · {p.is_active ? "Active" : "Deactivated"}</p><p className="text-xs text-slate-500">Joined {when(p.created_at)} · Last login {when(p.last_login_at)}</p></div></div>
      {p.headline && <p className="mt-3 text-sm"><b className="text-slate-300">Headline:</b> {p.headline}</p>}{p.bio && <p className="mt-1 whitespace-pre-line text-sm text-slate-400">{p.bio}</p>}
      <p className="mt-3 text-xs text-slate-500">Passwords are stored as one-way hashes and cannot be viewed. Issue a reset link instead.</p>
      {!self && <div className="mt-4 flex flex-wrap gap-2">
        <button className="btn btn-ghost" onClick={() => act(() => api(`/admin/users/${id}`, "PATCH", { is_active: !p.is_active }))}>{p.is_active ? <><Ban className="h-4 w-4" />Deactivate</> : <><CheckCircle2 className="h-4 w-4" />Activate</>}</button>
        <button className="btn btn-ghost" onClick={() => api(`/admin/users/${id}/reset-link`, "POST").then(r => setLink(`${location.origin}${r.path}`)).catch(e => setErr(e.message))}><KeyRound className="h-4 w-4" />Create reset link</button>
        <button className="btn btn-ghost" onClick={() => act(() => api(`/admin/users/${id}`, "PATCH", { role: p.role === "admin" ? "user" : "admin" }))}>Make {p.role === "admin" ? "user" : "admin"}</button>
        <button className="btn btn-danger" onClick={() => setDel({ text: `Delete ${p.username} and ALL their data (CVs, files, chats)? This cannot be undone.`, run: async () => { await api(`/admin/users/${id}`, "DELETE"); onBack(); } })}><Trash2 className="h-4 w-4" />Delete user</button></div>}
      {link && <div className="mt-4"><Alert kind="ok">Send this one-time link to the user (valid 1 hour):<br /><code className="break-all text-xs">{link}</code> <button className="underline" onClick={() => navigator.clipboard.writeText(link)}>Copy</button></Alert></div>}</div>

    <div className="card"><h3 className="mb-3 font-bold text-white">Saved CVs ({d.cvs.length})</h3>{d.cvs.length === 0 && <p className="text-sm text-slate-500">None.</p>}
      {d.cvs.map((c: any) => <div key={c.id} className="flex items-center justify-between gap-2 border-t border-navy-700 py-2 first:border-0"><span className="text-sm text-white">{c.title} <span className="text-xs text-slate-500">{c.template_id}</span></span>
        <span className="flex gap-2"><button className="btn btn-ghost !py-1" onClick={() => api(`/admin/cvs/${c.id}`).then(setCv)}><Eye className="h-4 w-4" />Data</button>
          <button className="btn btn-ghost !py-1" onClick={() => openBlob(`/admin/cvs/${c.id}/pdf`).catch(e => setErr(e.message))}>PDF</button>
          <button className="btn btn-danger !py-1" aria-label="Delete CV" onClick={() => setDel({ text: `Delete CV "${c.title}"?`, run: () => api(`/admin/cvs/${c.id}`, "DELETE") })}><Trash2 className="h-4 w-4" /></button></span></div>)}
      {cv && <pre className="mt-3 max-h-72 overflow-auto rounded-lg bg-navy-950 p-3 text-xs text-slate-300">{JSON.stringify({ personal: cv.personal, sections: cv.sections }, null, 2)}</pre>}</div>

    <div className="card"><h3 className="mb-3 font-bold text-white">Uploaded documents ({d.documents.length})</h3>{d.documents.length === 0 && <p className="text-sm text-slate-500">None.</p>}
      {d.documents.map((x: any) => <div key={x.id} className="flex items-center justify-between gap-2 border-t border-navy-700 py-2 first:border-0"><span className="truncate text-sm text-white">{x.filename} <span className="text-xs text-slate-500">{x.status}</span></span>
        <span className="flex gap-2"><button className="btn btn-ghost !py-1" onClick={() => download(`/admin/documents/${x.id}/download`, x.filename).catch(e => setErr(e.message))}><Download className="h-4 w-4" /></button>
          <button className="btn btn-danger !py-1" aria-label="Delete file" onClick={() => setDel({ text: `Delete file "${x.filename}"?`, run: () => api(`/admin/documents/${x.id}`, "DELETE") })}><Trash2 className="h-4 w-4" /></button></span></div>)}</div>

    <div className="card"><h3 className="mb-3 font-bold text-white">AI conversations ({d.conversations.length})</h3>{d.conversations.length === 0 && <p className="text-sm text-slate-500">None.</p>}
      {d.conversations.map((c: any) => <div key={c.id} className="flex items-center justify-between gap-2 border-t border-navy-700 py-2 first:border-0"><span className="truncate text-sm text-white">{c.title}</span>
        <span className="flex gap-2"><button className="btn btn-ghost !py-1" onClick={() => api(`/admin/conversations/${c.id}`).then(setConv)}><Eye className="h-4 w-4" />Read</button>
          <button className="btn btn-danger !py-1" aria-label="Delete conversation" onClick={() => setDel({ text: "Delete this conversation?", run: () => api(`/admin/conversations/${c.id}`, "DELETE").then(() => setConv(undefined)) })}><Trash2 className="h-4 w-4" /></button></span></div>)}
      {conv && <div className="mt-3 max-h-80 space-y-2 overflow-auto rounded-lg bg-navy-950 p-3">{conv.messages.map((m: any) => <div key={m.id} className="flex items-start justify-between gap-2 text-sm"><p><b className={m.role === "user" ? "text-emerald-300" : "text-teal-300"}>{m.role}:</b> <span className="whitespace-pre-wrap text-slate-300">{m.content}</span></p>
        <button aria-label="Delete message" className="text-slate-500 hover:text-red-400" onClick={() => setDel({ text: "Delete this message?", run: () => api(`/admin/messages/${m.id}`, "DELETE").then(() => api(`/admin/conversations/${conv.id}`).then(setConv)) })}><Trash2 className="h-4 w-4" /></button></div>)}</div>}</div>
    {del && <Confirm text={del.text} onNo={() => setDel(null)} onYes={() => { const r = del.run; setDel(null); act(r); }} />}</div>;
}

export function AdminUsers() {
  const [q, setQ] = useState(""); const [rows, setRows] = useState<any[]>(); const [sel, setSel] = useState<string | null>(null); const [err, setErr] = useState("");
  const [picked, setPicked] = useState<Set<string>>(new Set()); const [bulk, setBulk] = useState(false);
  const load = () => api(`/admin/users?q=${encodeURIComponent(q)}`).then(setRows).catch(e => setErr(e.message)); useEffect(() => { const t = setTimeout(load, 250); return () => clearTimeout(t); }, [q, sel]);
  if (sel) return <Page title="User details"><UserDetail id={sel} onBack={() => setSel(null)} /></Page>;
  const toggle = (id: string) => { const n = new Set(picked); n.has(id) ? n.delete(id) : n.add(id); setPicked(n); };
  return <Page title="Users" sub="Search, review and manage accounts." actions={picked.size > 0 ? <button className="btn btn-danger" onClick={() => setBulk(true)}><Trash2 className="h-4 w-4" />Delete {picked.size} selected</button> : null}>
    {err && <Alert>{err}</Alert>}
    <div className="relative mb-4 max-w-md"><Search className="absolute left-3 top-3 h-4 w-4 text-slate-500" /><input className="input !pl-9" placeholder="Search username, name or email" value={q} onChange={e => setQ(e.target.value)} /></div>
    {!rows ? <Spinner /> : rows.length === 0 ? <Empty text="No users match your search." /> :
      <div className="card overflow-x-auto !p-0"><table className="w-full text-left text-sm"><thead className="text-xs text-slate-400"><tr><th className="p-3 w-8"></th><th className="p-3">User</th><th className="p-3">Role</th><th className="p-3">Status</th><th className="p-3">Last login</th></tr></thead>
        <tbody>{rows.map(r => <tr key={r.id} className="cursor-pointer border-t border-navy-700 hover:bg-navy-700/40">
          <td className="p-3"><input type="checkbox" aria-label={`Select ${r.username}`} disabled={r.role === "admin"} checked={picked.has(r.id)} onChange={() => toggle(r.id)} className="accent-emerald-500" /></td>
          <td className="p-3" onClick={() => setSel(r.id)}><p className="font-semibold text-white">{r.username}</p><p className="text-xs text-slate-500">{r.full_name || r.email}</p></td>
          <td className="p-3" onClick={() => setSel(r.id)}>{r.role}</td><td className="p-3" onClick={() => setSel(r.id)}><span className={r.is_active ? "text-emerald-400" : "text-red-400"}>{r.is_active ? "Active" : "Deactivated"}</span></td>
          <td className="p-3 text-slate-400" onClick={() => setSel(r.id)}>{when(r.last_login_at)}</td></tr>)}</tbody></table></div>}
    {bulk && <Confirm text={`Delete ${picked.size} user(s) and all of their data? This cannot be undone.`} onNo={() => setBulk(false)} onYes={async () => {
      setBulk(false); for (const id of picked) { try { await api(`/admin/users/${id}`, "DELETE"); } catch (e: any) { setErr(e.message); } } setPicked(new Set()); load(); }} />}</Page>;
}

export function AdminAI() {
  const [s, setS] = useState<any>(); const [key, setKey] = useState(""); const [msg, setMsg] = useState(""); const [err, setErr] = useState(""); const [usage, setUsage] = useState<any[]>([]);
  const load = () => { api("/admin/ai").then(setS); api("/admin/ai/usage").then(setUsage); }; useEffect(load, []);
  if (!s) return <Spinner />;
  const save = async (e?: FormEvent) => { e?.preventDefault(); setErr(""); setMsg("");
    try { const r = await api("/admin/ai", "PUT", { provider: s.provider, model: s.model, enabled: s.enabled, system_instructions: s.system_instructions, daily_limit_per_user: +s.daily_limit_per_user, api_key: key || undefined });
      setS(r); setKey(""); setMsg("AI settings saved"); load(); } catch (x: any) { setErr(x.message); } };
  const test = async () => { setErr(""); setMsg(""); try { const r = await api("/admin/ai/test", "POST", { api_key: key || undefined, model: s.model }); r.ok ? setMsg(r.message) : setErr(r.message); } catch (x: any) { setErr(x.message); } };
  return <Page title="AI settings" sub="The API key is encrypted on the server and never sent back to the browser.">
    <form onSubmit={save} className="card max-w-2xl space-y-4">{err && <Alert>{err}</Alert>}{msg && <Alert kind="ok">{msg}</Alert>}
      <div className="grid gap-4 sm:grid-cols-2"><Field label="Provider"><select className="input" value={s.provider} onChange={e => setS({ ...s, provider: e.target.value })}><option value="gemini">Google Gemini</option></select></Field>
        <Field label="Model name"><input className="input" value={s.model} onChange={e => setS({ ...s, model: e.target.value })} /></Field></div>
      <Field label={s.has_api_key ? "Gemini API key (saved — enter a new one to replace)" : "Gemini API key"}><input className="input" type="password" autoComplete="off" value={key} onChange={e => setKey(e.target.value)} placeholder={s.has_api_key ? "••••••••••••" : "Paste key"} /></Field>
      <Field label="Daily message limit per user"><input className="input" type="number" min={1} value={s.daily_limit_per_user} onChange={e => setS({ ...s, daily_limit_per_user: e.target.value })} /></Field>
      <Field label="System instructions"><textarea className="input min-h-32" value={s.system_instructions} onChange={e => setS({ ...s, system_instructions: e.target.value })} /></Field>
      <label className="flex items-center gap-2 text-sm"><input type="checkbox" className="accent-emerald-500" checked={s.enabled} onChange={e => setS({ ...s, enabled: e.target.checked })} />AI features enabled for users</label>
      <div className="flex gap-2"><button className="btn btn-primary">Save settings</button><button type="button" className="btn btn-ghost" onClick={test}>Test connection</button></div></form>
    <div className="mt-6 grid gap-3 sm:grid-cols-3"><div className="card !p-4"><p className="text-2xl font-bold text-white">{s.total_requests}</p><p className="text-xs text-slate-400">Total requests</p></div><div className="card !p-4"><p className="text-2xl font-bold text-white">{s.total_errors}</p><p className="text-xs text-slate-400">Errors</p></div><div className="card !p-4"><p className="truncate text-sm text-red-300">{s.last_error || "No errors"}</p><p className="text-xs text-slate-400">{s.last_error_at ? when(s.last_error_at) : "Last error"}</p></div></div>
    <div className="card mt-4 overflow-x-auto !p-0"><table className="w-full text-left text-sm"><thead className="text-xs text-slate-400"><tr><th className="p-3">Time</th><th className="p-3">Type</th><th className="p-3">Result</th></tr></thead><tbody>
      {usage.length === 0 && <tr><td className="p-4 text-slate-500" colSpan={3}>No AI requests yet.</td></tr>}
      {usage.map(u => <tr key={u.id} className="border-t border-navy-700"><td className="p-3 text-slate-400">{when(u.created_at)}</td><td className="p-3">{u.kind}</td><td className={`p-3 ${u.success ? "text-emerald-400" : "text-red-300"}`}>{u.success ? "OK" : u.error}</td></tr>)}</tbody></table></div></Page>;
}

export function AdminAnnouncements() {
  const [rows, setRows] = useState<any[]>(); const [f, setF] = useState<any>({ title: "", body: "", is_published: true }); const [editing, setEditing] = useState<string | null>(null); const [err, setErr] = useState(""); const [del, setDel] = useState<string | null>(null);
  const load = () => api("/admin/announcements").then(setRows); useEffect(() => { load(); }, []);
  const save = async (e: FormEvent) => { e.preventDefault(); setErr(""); try { editing ? await api(`/admin/announcements/${editing}`, "PUT", f) : await api("/admin/announcements", "POST", f); setF({ title: "", body: "", is_published: true }); setEditing(null); load(); } catch (x: any) { setErr(x.message); } };
  return <Page title="Login announcements" sub="Published announcements appear on the login page.">
    <form onSubmit={save} className="card mb-6 max-w-2xl space-y-3">{err && <Alert>{err}</Alert>}
      <Field label="Title"><input className="input" required value={f.title} onChange={e => setF({ ...f, title: e.target.value })} /></Field>
      <Field label="Message"><textarea className="input min-h-24" required value={f.body} onChange={e => setF({ ...f, body: e.target.value })} /></Field>
      <label className="flex items-center gap-2 text-sm"><input type="checkbox" className="accent-emerald-500" checked={f.is_published} onChange={e => setF({ ...f, is_published: e.target.checked })} />Published</label>
      <div className="flex gap-2"><button className="btn btn-primary">{editing ? "Update announcement" : "Create announcement"}</button>{editing && <button type="button" className="btn btn-ghost" onClick={() => { setEditing(null); setF({ title: "", body: "", is_published: true }); }}>Cancel</button>}</div></form>
    {!rows ? <Spinner /> : rows.length === 0 ? <Empty text="No announcements yet." /> : <div className="space-y-2">{rows.map(a => <div key={a.id} className="card flex flex-wrap items-start justify-between gap-3">
      <div className="min-w-0"><p className="font-bold text-white">{a.title} <span className={`ml-2 text-xs ${a.is_published ? "text-emerald-400" : "text-slate-500"}`}>{a.is_published ? "Published" : "Draft"}</span></p><p className="whitespace-pre-line text-sm text-slate-400">{a.body}</p></div>
      <div className="flex gap-2"><button className="btn btn-ghost !py-1.5" onClick={() => { setEditing(a.id); setF({ title: a.title, body: a.body, is_published: a.is_published }); window.scrollTo(0, 0); }}>Edit</button>
        <button className="btn btn-ghost !py-1.5" onClick={async () => { await api(`/admin/announcements/${a.id}`, "PUT", { title: a.title, body: a.body, is_published: !a.is_published }); load(); }}>{a.is_published ? "Unpublish" : "Publish"}</button>
        <button className="btn btn-danger !py-1.5" aria-label="Delete" onClick={() => setDel(a.id)}><Trash2 className="h-4 w-4" /></button></div></div>)}</div>}
    {del && <Confirm text="Delete this announcement?" onNo={() => setDel(null)} onYes={async () => { await api(`/admin/announcements/${del}`, "DELETE"); setDel(null); load(); }} />}</Page>;
}

export function AdminSite() {
  const { refresh, user } = useAuth(); const [s, setS] = useState<any>(); const [tpls, setTpls] = useState<any[]>([]); const [msg, setMsg] = useState(""); const [err, setErr] = useState(""); const [v, setV] = useState(0);
  const load = () => { api("/admin/settings").then(setS); api("/admin/templates").then(setTpls); }; useEffect(load, []);
  if (!s) return <Spinner />;
  const ok = (m: string) => { setMsg(m); setErr(""); }; const bad = (e: any) => { setErr(e.message); setMsg(""); };
  return <Page title="Site & templates" sub="Branding, website settings and CV templates.">
    {err && <Alert>{err}</Alert>}{msg && <Alert kind="ok">{msg}</Alert>}
    <div className="grid gap-5 lg:grid-cols-2">
      <div className="card space-y-3"><h3 className="font-bold text-white">Website settings</h3>
        <Field label="Site name"><input className="input" value={s.site_name || ""} onChange={e => setS({ ...s, site_name: e.target.value })} /></Field>
        <Field label="Footer text"><input className="input" value={s.footer_text || ""} onChange={e => setS({ ...s, footer_text: e.target.value })} /></Field>
        <label className="flex items-center gap-2 text-sm"><input type="checkbox" className="accent-emerald-500" checked={s.registration_open !== false} onChange={e => setS({ ...s, registration_open: e.target.checked })} />Allow new registrations</label>
        <button className="btn btn-primary" onClick={() => api("/admin/settings", "PUT", { site_name: s.site_name, footer_text: s.footer_text, registration_open: s.registration_open !== false }).then(() => ok("Settings saved")).catch(bad)}>Save settings</button></div>
      <div className="card space-y-4"><h3 className="font-bold text-white">Images</h3>
        <div className="flex items-center gap-3"><AuthImg key={v} path={user?.avatar_path ? `/files/avatars/${user.id}/avatar` : null} className="h-14 w-14 rounded-full object-cover" fallback={<div className="h-14 w-14 rounded-full bg-navy-600" />} />
          <label className="btn btn-ghost cursor-pointer">Admin profile picture<input hidden type="file" accept="image/*" onChange={e => e.target.files?.[0] && upload("/auth/avatar", e.target.files[0]).then(async () => { await refresh(); setV(v + 1); ok("Profile picture updated"); }).catch(bad)} /></label></div>
        <div><label className="btn btn-ghost cursor-pointer">Business logo<input hidden type="file" accept="image/*" onChange={e => e.target.files?.[0] && upload("/admin/branding/logo", e.target.files[0]).then(() => ok("Business logo uploaded")).catch(bad)} /></label>
          <p className="mt-2 text-xs text-slate-500">Stored privately; available to the website via /public/business-logo.</p></div></div></div>
    <h3 className="mb-3 mt-8 font-bold text-white">CV templates</h3>
    <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">{tpls.map(t => <div key={t.id} className="card space-y-2"><div className="flex items-center gap-2"><span className="h-4 w-4 rounded-full" style={{ background: t.accent_color }} /><input className="input !py-1.5" value={t.name} onChange={e => setTpls(tpls.map(x => x.id === t.id ? { ...x, name: e.target.value } : x))} /></div>
      <p className="text-xs text-slate-500">{t.description}</p>
      <label className="flex items-center gap-2 text-sm"><input type="checkbox" className="accent-emerald-500" checked={t.is_enabled} onChange={e => setTpls(tpls.map(x => x.id === t.id ? { ...x, is_enabled: e.target.checked } : x))} />Available to users</label>
      <button className="btn btn-ghost !py-1.5" onClick={() => api(`/admin/templates/${t.id}`, "PATCH", { name: t.name, is_enabled: t.is_enabled }).then(() => ok(`${t.name} saved`)).catch(bad)}>Save</button></div>)}</div></Page>;
}
