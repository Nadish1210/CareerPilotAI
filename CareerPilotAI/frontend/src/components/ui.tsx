import { ReactNode, useEffect, useState } from "react";
import { blob } from "../lib/api";
import { Loader2 } from "lucide-react";

export function Spinner() { return <Loader2 className="h-5 w-5 animate-spin text-emerald-400" aria-label="Loading" />; }
export function Page({ title, sub, actions, children }: { title: string; sub?: string; actions?: ReactNode; children: ReactNode }) {
  return <div className="animate-rise">
    <div className="mb-6 flex flex-wrap items-end justify-between gap-3">
      <div><h1 className="text-2xl font-bold text-white">{title}</h1>{sub && <p className="mt-1 text-sm text-slate-400">{sub}</p>}</div>
      <div className="flex gap-2">{actions}</div></div>{children}</div>;
}
export function Alert({ kind = "error", children }: { kind?: "error" | "ok" | "info"; children: ReactNode }) {
  const c = kind === "error" ? "border-red-500/40 bg-red-500/10 text-red-200" : kind === "ok" ? "border-emerald-500/40 bg-emerald-500/10 text-emerald-200" : "border-teal-500/40 bg-teal-500/10 text-teal-200";
  return <div role="alert" className={`mb-4 rounded-lg border px-3 py-2 text-sm ${c}`}>{children}</div>;
}
export function Field({ label, children }: { label: string; children: ReactNode }) { return <div><label className="label">{label}</label>{children}</div>; }
export function Empty({ text, action }: { text: string; action?: ReactNode }) { return <div className="card text-center text-sm text-slate-400"><p className="mb-3">{text}</p>{action}</div>; }

/** Image from an authenticated endpoint (img tags cannot send the Bearer token). */
export function AuthImg({ path, className, fallback }: { path?: string | null; className?: string; fallback?: ReactNode }) {
  const [src, setSrc] = useState<string>();
  useEffect(() => { let u: string; setSrc(undefined);
    if (path) blob(path).then(b => { u = URL.createObjectURL(b); setSrc(u); }).catch(() => {});
    return () => { if (u) URL.revokeObjectURL(u); }; }, [path]);
  return src ? <img src={src} className={className} alt="" /> : <>{fallback}</>;
}
export function Confirm({ text, onYes, onNo }: { text: string; onYes(): void; onNo(): void }) {
  return <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 p-4" role="dialog" aria-modal="true">
    <div className="card w-full max-w-sm animate-pop"><p className="mb-4 text-sm text-slate-200">{text}</p>
      <div className="flex justify-end gap-2"><button className="btn btn-ghost" onClick={onNo}>Cancel</button><button className="btn btn-danger" onClick={onYes}>Delete</button></div></div></div>;
}
