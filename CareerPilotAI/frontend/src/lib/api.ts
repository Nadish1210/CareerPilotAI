const BASE = (import.meta.env.VITE_API_URL as string) || "http://localhost:8000/api";
const KEY = "cp_token";
export const getToken = () => localStorage.getItem(KEY);
export const setToken = (t: string | null) => (t ? localStorage.setItem(KEY, t) : localStorage.removeItem(KEY));

export class ApiError extends Error { constructor(public status: number, msg: string) { super(msg); } }

async function raw(path: string, opts: RequestInit = {}) {
  const headers: Record<string, string> = { ...(opts.headers as Record<string, string>) };
  const t = getToken();
  if (t) headers.Authorization = `Bearer ${t}`;
  let res: Response;
  try { res = await fetch(BASE + path, { ...opts, headers }); }
  catch { throw new ApiError(0, "Cannot reach the server. Check your connection or the API address."); }
  if (!res.ok) {
    let msg = res.statusText;
    try { const j = await res.json(); msg = typeof j.detail === "string" ? j.detail : Array.isArray(j.detail) ? j.detail.map((d: any) => d.msg).join(", ") : msg; } catch {}
    if (res.status === 401 && t) { setToken(null); if (!location.pathname.startsWith("/login")) location.href = "/login"; }
    throw new ApiError(res.status, msg);
  }
  return res;
}

export async function api<T = any>(path: string, method = "GET", body?: unknown): Promise<T> {
  const res = await raw(path, { method, headers: body ? { "Content-Type": "application/json" } : {}, body: body ? JSON.stringify(body) : undefined });
  return res.json();
}
export async function upload<T = any>(path: string, file: File): Promise<T> {
  const fd = new FormData(); fd.append("file", file);
  return (await raw(path, { method: "POST", body: fd })).json();
}
export async function blob(path: string): Promise<Blob> { return (await raw(path)).blob(); }
export async function download(path: string, filename: string) {
  const b = await blob(path); const a = document.createElement("a");
  a.href = URL.createObjectURL(b); a.download = filename; a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 2000);
}
export async function openBlob(path: string) { window.open(URL.createObjectURL(await blob(path)), "_blank"); }
export const API_BASE = BASE;
