import { useEffect, useRef, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { Plus, Send, Trash2, MessageSquare } from "lucide-react";
import { api } from "../lib/api";
import { Alert, Confirm, Empty, Page, Spinner } from "../components/ui";

export function Assistant() {
  const { id } = useParams(); const nav = useNavigate();
  const [convs, setConvs] = useState<any[]>([]); const [msgs, setMsgs] = useState<any[]>([]); const [text, setText] = useState("");
  const [busy, setBusy] = useState(false); const [err, setErr] = useState(""); const [on, setOn] = useState<boolean>(); const end = useRef<HTMLDivElement>(null);
  const loadConvs = () => api("/assistant/conversations").then(setConvs);
  useEffect(() => { loadConvs(); api("/assistant/status").then(s => setOn(s.enabled)); }, []);
  useEffect(() => { setErr(""); if (id) api(`/assistant/conversations/${id}`).then(c => setMsgs(c.messages)).catch(e => setErr(e.message)); else setMsgs([]); }, [id]);
  useEffect(() => { end.current?.scrollIntoView({ behavior: "smooth" }); }, [msgs, busy]);
  const send = async () => { const t = text.trim(); if (!t || busy) return; setErr(""); setBusy(true);
    try { let cid = id; if (!cid) { cid = (await api("/assistant/conversations", "POST")).id; }
      setMsgs(m => [...m, { role: "user", content: t }]); setText("");
      const r = await api(`/assistant/conversations/${cid}/messages`, "POST", { message: t });
      setMsgs(m => [...m, { role: "assistant", content: r.reply }]); loadConvs(); if (!id) nav(`/app/assistant/${cid}`, { replace: true }); }
    catch (x: any) { setErr(x.message); setMsgs(m => m.slice(0, -1)); setText(t); } setBusy(false); };
  return <Page title="Career assistant" sub="Answers come from the CVs you have saved." actions={<Link to="/app/assistant" className="btn btn-primary"><Plus className="h-4 w-4" />New chat</Link>}>
    <div className="grid gap-4 lg:grid-cols-[240px_1fr]">
      <div className="card hidden max-h-[70vh] space-y-1 overflow-y-auto !p-2 lg:block">{convs.length === 0 && <p className="p-2 text-xs text-slate-500">No conversations yet.</p>}
        {convs.map(c => <Link key={c.id} to={`/app/assistant/${c.id}`} className={`block truncate rounded-lg px-3 py-2 text-sm ${c.id === id ? "bg-emerald-500/15 text-emerald-300" : "text-slate-400 hover:bg-navy-700"}`}>{c.title}</Link>)}</div>
      <div className="card flex h-[70vh] flex-col !p-0">
        <div className="flex-1 space-y-4 overflow-y-auto p-4">
          {on === false && <Alert kind="info">The assistant is switched off. An administrator needs to add a Gemini API key in AI settings.</Alert>}
          {msgs.length === 0 && <div className="py-10 text-center text-sm text-slate-400"><p className="mb-4">Ask about your CV, for example:</p>
            <div className="flex flex-wrap justify-center gap-2">{["What are the weak points in my CV?", "Which roles suit my experience?", "Help me prepare for an interview"].map(q => <button key={q} className="btn btn-ghost" onClick={() => setText(q)}>{q}</button>)}</div></div>}
          {msgs.map((m, i) => <div key={i} className={`flex ${m.role === "user" ? "justify-end" : ""}`}><div className={`max-w-[85%] whitespace-pre-wrap rounded-2xl px-4 py-2.5 text-sm leading-relaxed ${m.role === "user" ? "bg-emerald-500 text-navy-950" : "bg-navy-700 text-slate-100"}`}>{m.content}</div></div>)}
          {busy && <div className="flex"><div className="rounded-2xl bg-navy-700 px-4 py-3"><Spinner /></div></div>}<div ref={end} /></div>
        {err && <div className="px-4"><Alert>{err}</Alert></div>}
        <form className="flex gap-2 border-t border-navy-700 p-3" onSubmit={e => { e.preventDefault(); send(); }}>
          <input className="input" placeholder="Ask your career assistant…" value={text} onChange={e => setText(e.target.value)} maxLength={4000} />
          <button className="btn btn-primary" disabled={busy || !text.trim()} aria-label="Send"><Send className="h-4 w-4" /></button></form></div></div></Page>;
}

export function ChatHistory() {
  const [convs, setConvs] = useState<any[]>(); const [del, setDel] = useState<string | null>(null);
  const load = () => api("/assistant/conversations").then(setConvs); useEffect(() => { load(); }, []);
  if (!convs) return <Spinner />;
  return <Page title="Chat history" sub="All your conversations with the assistant.">
    {convs.length === 0 ? <Empty text="No conversations yet." action={<Link className="btn btn-primary" to="/app/assistant">Start a chat</Link>} /> :
      <div className="space-y-2">{convs.map(c => <div key={c.id} className="card flex items-center justify-between gap-3 py-3">
        <Link to={`/app/assistant/${c.id}`} className="flex min-w-0 flex-1 items-center gap-3"><MessageSquare className="h-4 w-4 shrink-0 text-teal-400" /><span className="truncate font-semibold text-white">{c.title}</span><span className="hidden text-xs text-slate-500 sm:inline">{new Date(c.updated_at).toLocaleString()}</span></Link>
        <button className="btn btn-danger !py-1.5" aria-label="Delete" onClick={() => setDel(c.id)}><Trash2 className="h-4 w-4" /></button></div>)}</div>}
    {del && <Confirm text="Delete this conversation?" onNo={() => setDel(null)} onYes={async () => { await api(`/assistant/conversations/${del}`, "DELETE"); setDel(null); load(); }} />}</Page>;
}

const KINDS = [["analyze_cv", "CV analysis", "Strengths, weaknesses and fixes"], ["careers", "Career suggestions", "Roles that fit your background"], ["skills_gap", "Skills gap", "What to learn next"], ["summary", "Better summary", "Rewrite your professional summary"], ["interview", "Interview prep", "Likely questions and sample answers"]];
export function Analysis() {
  const [busy, setBusy] = useState(""); const [res, setRes] = useState<{ title: string; text: string }>(); const [err, setErr] = useState("");
  const run = async (k: string, title: string) => { setErr(""); setBusy(k); setRes(undefined); try { setRes({ title, text: (await api(`/assistant/analysis/${k}`, "POST")).reply }); } catch (x: any) { setErr(x.message); } setBusy(""); };
  return <Page title="Career analysis" sub="One-click reports based on your latest CV. Results are saved in Chat history.">
    {err && <Alert>{err}</Alert>}
    <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">{KINDS.map(([k, t, d]) => <button key={k} disabled={!!busy} onClick={() => run(k, t)} className="card text-left transition-colors hover:border-emerald-500/60 disabled:opacity-60">
      <p className="font-bold text-white">{t}</p><p className="mt-1 text-sm text-slate-400">{busy === k ? "Analysing…" : d}</p></button>)}</div>
    {res && <div className="card mt-6 animate-rise"><h2 className="mb-3 font-bold text-emerald-300">{res.title}</h2><div className="whitespace-pre-wrap text-sm leading-relaxed">{res.text}</div></div>}</Page>;
}
