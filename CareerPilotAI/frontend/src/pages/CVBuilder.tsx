import { useEffect, useLayoutEffect, useRef, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { Download, Save, ImagePlus, Trash2 } from "lucide-react";
import { api, download, upload } from "../lib/api";
import { useAuth } from "../lib/auth";
import { CV, emptyCV } from "../lib/types";
import { Alert, Field, Page, Spinner } from "../components/ui";
import CVPreview from "../components/CVPreview";
import { PersonalEditor, SectionsEditor } from "../components/CVEditor";

function Scaled({ children }: { children: React.ReactNode }) {
  const box = useRef<HTMLDivElement>(null); const inner = useRef<HTMLDivElement>(null); const [s, setS] = useState(0.6); const [h, setH] = useState(1123);
  useLayoutEffect(() => { const ro = new ResizeObserver(() => { if (box.current) setS(Math.min(1, box.current.clientWidth / 794)); if (inner.current) setH(inner.current.offsetHeight); });
    box.current && ro.observe(box.current); inner.current && ro.observe(inner.current); return () => ro.disconnect(); }, []);
  return <div ref={box} className="w-full overflow-hidden"><div style={{ height: h * s }}><div ref={inner} style={{ width: 794, transform: `scale(${s})`, transformOrigin: "top left" }}>{children}</div></div></div>;
}

export default function CVBuilder() {
  const { id } = useParams(); const nav = useNavigate(); const { user } = useAuth();
  const [cv, setCv] = useState<CV>(); const [tpls, setTpls] = useState<any[]>([]); const [tab, setTab] = useState<"edit" | "preview">("edit");
  const [msg, setMsg] = useState(""); const [err, setErr] = useState(""); const [busy, setBusy] = useState(false); const [dirty, setDirty] = useState(false);
  useEffect(() => { api("/templates").then(setTpls);
    if (id) api(`/cvs/${id}`).then(setCv).catch(e => setErr(e.message));
    else { const c = emptyCV(); c.personal = { full_name: user?.full_name, email: user?.email, phone: user?.phone, title: user?.headline }; setCv(c); } }, [id]);
  if (err && !cv) return <Alert>{err}</Alert>;
  if (!cv) return <Spinner />;
  const upd = (p: Partial<CV>) => { setCv({ ...cv, ...p }); setDirty(true); setMsg(""); };
  const save = async (): Promise<string | undefined> => { setErr(""); setBusy(true);
    try { const body = { title: cv.title, template_id: cv.template_id, personal: cv.personal, settings: cv.settings, sections: cv.sections };
      const saved: CV = id ? await api(`/cvs/${id}`, "PUT", body) : await api("/cvs", "POST", body);
      setCv({ ...saved }); setDirty(false); setMsg("Saved"); if (!id) nav(`/app/cv/${saved.id}`, { replace: true }); return saved.id; }
    catch (x: any) { setErr(x.message); } finally { setBusy(false); } };
  const exp = async (kind: "pdf" | "docx") => { const cid = dirty || !id ? await save() : id; if (cid) try { await download(`/cvs/${cid}/export/${kind}`, `${cv.title || "cv"}.${kind}`); } catch (x: any) { setErr(x.message); } };
  const photo = async (f?: File) => { if (!f) return; const cid = id || (await save()); if (!cid) return;
    try { const r = await upload(`/cvs/${cid}/photo`, f); setCv(c => c && { ...c, photo_path: r.photo_path }); } catch (x: any) { setErr(x.message); } };
  const rmPhoto = async () => { if (id) { await api(`/cvs/${id}/photo`, "DELETE"); setCv({ ...cv, photo_path: null }); } };

  return <Page title={id ? "Edit CV" : "Create CV"} sub="Changes appear in the A4 preview as you type."
    actions={<><button className="btn btn-ghost" onClick={() => exp("pdf")}><Download className="h-4 w-4" />PDF</button>
      <button className="btn btn-ghost" onClick={() => exp("docx")}><Download className="h-4 w-4" />Word</button>
      <button className="btn btn-primary" onClick={save} disabled={busy}><Save className="h-4 w-4" />{busy ? "Saving…" : dirty ? "Save changes" : "Save"}</button></>}>
    {err && <Alert>{err}</Alert>}{msg && <Alert kind="ok">{msg}</Alert>}
    <div className="mb-4 flex gap-2 xl:hidden">{(["edit", "preview"] as const).map(t => <button key={t} onClick={() => setTab(t)} className={`btn flex-1 ${tab === t ? "btn-primary" : "btn-ghost"}`}>{t === "edit" ? "Edit" : "Preview"}</button>)}</div>
    <div className="grid gap-6 xl:grid-cols-2">
      <div className={`space-y-5 ${tab === "preview" ? "hidden xl:block" : ""}`}>
        <div className="card grid gap-3 sm:grid-cols-2">
          <Field label="CV name"><input className="input" value={cv.title} onChange={e => upd({ title: e.target.value })} /></Field>
          <Field label="Template"><select className="input" value={cv.template_id} onChange={e => upd({ template_id: e.target.value })}>{tpls.map(t => <option key={t.id} value={t.id}>{t.name}</option>)}</select></Field>
          <Field label={`Page margin: ${cv.settings.margin} mm`}><input type="range" min={8} max={30} value={cv.settings.margin} onChange={e => upd({ settings: { margin: +e.target.value } })} className="w-full accent-emerald-500" /></Field>
          <Field label="Profile picture (optional)"><div className="flex gap-2"><label className="btn btn-ghost cursor-pointer"><ImagePlus className="h-4 w-4" />{cv.photo_path ? "Replace" : "Upload"}<input hidden type="file" accept="image/png,image/jpeg" onChange={e => photo(e.target.files?.[0])} /></label>
            {cv.photo_path && <button className="btn btn-danger" onClick={rmPhoto}><Trash2 className="h-4 w-4" />Remove</button>}</div></Field>
        </div>
        <div className="card"><h3 className="mb-3 font-bold text-white">Personal details</h3><PersonalEditor value={cv.personal} onChange={p => upd({ personal: p })} /></div>
        <SectionsEditor sections={cv.sections} onChange={s => upd({ sections: s })} />
      </div>
      <div className={`xl:sticky xl:top-4 xl:self-start ${tab === "edit" ? "hidden xl:block" : ""}`}><Scaled><CVPreview cv={cv} /></Scaled>
        <p className="mt-2 text-xs text-slate-500">Dashed lines mark page breaks. Long CVs continue onto extra A4 pages in the exported file.</p></div>
    </div></Page>;
}
