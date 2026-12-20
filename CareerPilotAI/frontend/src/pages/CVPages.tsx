import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { Copy, Download, Pencil, Trash2, Upload, FilePlus2 } from "lucide-react";
import { api, download, upload } from "../lib/api";
import { Alert, Confirm, Empty, Page, Spinner } from "../components/ui";
import { PersonalEditor, SectionsEditor } from "../components/CVEditor";
import { Field } from "../components/ui";

export function MyCVs() {
  const [cvs, setCvs] = useState<any[]>(); const [del, setDel] = useState<string | null>(null); const [err, setErr] = useState(""); const nav = useNavigate();
  const load = () => api("/cvs").then(setCvs).catch(e => setErr(e.message)); useEffect(() => { load(); }, []);
  const run = (fn: () => Promise<any>) => fn().then(load).catch(e => setErr(e.message));
  if (!cvs) return err ? <Alert>{err}</Alert> : <Spinner />;
  return <Page title="My CVs" sub="Every CV you have saved." actions={<Link to="/app/cv/new" className="btn btn-primary"><FilePlus2 className="h-4 w-4" />New CV</Link>}>
    {err && <Alert>{err}</Alert>}
    {cvs.length === 0 ? <Empty text="You have not saved a CV yet." action={<Link to="/app/cv/new" className="btn btn-primary">Create a CV</Link>} /> :
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">{cvs.map(c => <div key={c.id} className="card">
        <h3 className="truncate font-bold text-white">{c.title}</h3><p className="mb-4 text-xs text-slate-500">{c.template_id} · updated {new Date(c.updated_at).toLocaleDateString()}</p>
        <div className="flex flex-wrap gap-2">
          <Link to={`/app/cv/${c.id}`} className="btn btn-primary !py-1.5"><Pencil className="h-4 w-4" />Edit</Link>
          <button className="btn btn-ghost !py-1.5" onClick={() => download(`/cvs/${c.id}/export/pdf`, `${c.title}.pdf`).catch(e => setErr(e.message))}><Download className="h-4 w-4" />PDF</button>
          <button className="btn btn-ghost !py-1.5" onClick={() => download(`/cvs/${c.id}/export/docx`, `${c.title}.docx`).catch(e => setErr(e.message))}><Download className="h-4 w-4" />Word</button>
          <button className="btn btn-ghost !py-1.5" aria-label="Duplicate" onClick={() => run(async () => { const n = await api(`/cvs/${c.id}/duplicate`, "POST"); nav(`/app/cv/${n.id}`); })}><Copy className="h-4 w-4" /></button>
          <button className="btn btn-danger !py-1.5" aria-label="Delete" onClick={() => setDel(c.id)}><Trash2 className="h-4 w-4" /></button></div></div>)}</div>}
    {del && <Confirm text="Delete this CV permanently?" onNo={() => setDel(null)} onYes={() => { run(() => api(`/cvs/${del}`, "DELETE")); setDel(null); }} />}
  </Page>;
}

export function ImportCV() {
  const nav = useNavigate(); const [busy, setBusy] = useState(false); const [err, setErr] = useState(""); const [res, setRes] = useState<any>(); const [title, setTitle] = useState("Imported CV");
  const pick = async (f?: File) => { if (!f) return; setErr(""); setBusy(true);
    try { const r = await upload("/imports", f); r.parsed.sections = { summary: [], experience: [], education: [], skills: [], projects: [], certifications: [], languages: [], achievements: [], ...r.parsed.sections }; setRes(r); setTitle(f.name.replace(/\.\w+$/, "")); }
    catch (x: any) { setErr(x.message); } setBusy(false); };
  const approve = async () => { setBusy(true); try { const r = await api(`/imports/${res.document_id}/approve`, "POST", { title, personal: res.parsed.personal, sections: res.parsed.sections }); nav(`/app/cv/${r.cv_id}`); } catch (x: any) { setErr(x.message); setBusy(false); } };
  return <Page title="Import CV" sub="Upload a PDF or Word file. Review what was extracted before anything is saved.">
    {err && <Alert>{err}</Alert>}
    {!res ? <label className="card flex cursor-pointer flex-col items-center gap-3 border-dashed py-14 text-center transition-colors hover:border-emerald-500">
      {busy ? <Spinner /> : <Upload className="h-8 w-8 text-emerald-400" />}<span className="font-semibold text-white">{busy ? "Reading your CV…" : "Choose a PDF or DOCX file"}</span><span className="text-xs text-slate-500">Up to 10 MB. Scanned images are not supported.</span>
      <input hidden type="file" accept=".pdf,.docx" onChange={e => pick(e.target.files?.[0])} /></label>
      : <div className="space-y-5">
        <Alert kind="info">{res.used_ai ? "Extracted with AI. Please check every field." : "AI is off, so only contact details were detected. Fill in the rest below, or ask an administrator to enable AI."}</Alert>
        <div className="card"><Field label="CV name"><input className="input" value={title} onChange={e => setTitle(e.target.value)} /></Field></div>
        <div className="card"><h3 className="mb-3 font-bold text-white">Personal details</h3><PersonalEditor value={res.parsed.personal} onChange={p => setRes({ ...res, parsed: { ...res.parsed, personal: p } })} /></div>
        <SectionsEditor sections={res.parsed.sections} onChange={s => setRes({ ...res, parsed: { ...res.parsed, sections: s } })} />
        <div className="flex gap-2"><button className="btn btn-primary" onClick={approve} disabled={busy}>Approve and save as CV</button>
          <button className="btn btn-ghost" onClick={() => { api(`/imports/${res.document_id}`, "DELETE").catch(() => {}); setRes(undefined); }}>Discard</button></div></div>}
  </Page>;
}
