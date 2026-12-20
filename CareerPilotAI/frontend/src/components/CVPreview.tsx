import type { CV } from "../lib/types";
import { AuthImg } from "./ui";

export const STYLES: Record<string, { font: string; accent: string; caps?: boolean; center?: boolean; band?: boolean; rule?: boolean }> = {
  modern: { font: "Helvetica, Arial, sans-serif", accent: "#10b981", rule: true },
  corporate: { font: "Helvetica, Arial, sans-serif", accent: "#1e3a8a", caps: true, band: true, rule: true },
  minimalist: { font: "Helvetica, Arial, sans-serif", accent: "#334155" },
  executive: { font: "'Times New Roman', serif", accent: "#7c2d12", caps: true, center: true, rule: true },
  creative: { font: "Helvetica, Arial, sans-serif", accent: "#0d9488", band: true },
  ats: { font: "Arial, sans-serif", accent: "#000000", caps: true },
};
const TITLES: Record<string, string> = { summary: "Professional Summary", experience: "Experience", education: "Education", skills: "Skills", projects: "Projects", certifications: "Certifications", languages: "Languages", achievements: "Achievements" };
const ORDER = ["summary", "experience", "education", "skills", "projects", "certifications", "languages", "achievements"];

function Item({ k, it }: { k: string; it: any }) {
  const dates = [it.start, it.end].filter(Boolean).join(" – ");
  let head = "", sub = "", date = dates, body: string[] = [];
  if (k === "education") { head = [it.degree, it.field].filter(Boolean).join(", "); sub = it.school; body = (it.details || "").split("\n"); }
  else if (k === "experience") { head = it.role; sub = [it.company, it.location].filter(Boolean).join(", "); body = (it.description || "").split("\n"); }
  else if (k === "certifications") { head = it.name; sub = it.issuer; date = it.year; }
  else if (k === "languages") { head = it.name; sub = it.level; }
  else if (k === "projects") { head = it.name; sub = it.link; body = (it.description || "").split("\n"); }
  else if (k === "achievements") { body = [it.text]; }
  return <div style={{ marginBottom: 8 }}>
    {(head || date) && <div style={{ display: "flex", justifyContent: "space-between", fontWeight: 700, fontSize: 13 }}><span>{head}</span><span style={{ fontWeight: 400, fontSize: 12, color: "#475569" }}>{date}</span></div>}
    {sub && <div style={{ fontSize: 12, color: "#475569" }}>{sub}</div>}
    {body.filter(l => l.trim()).map((l, i) => <div key={i} style={{ fontSize: 12.5, paddingLeft: 12, textIndent: -10 }}>• {l.replace(/^[-•*\s]+/, "")}</div>)}
  </div>;
}

export default function CVPreview({ cv }: { cv: CV }) {
  const s = STYLES[cv.template_id] || STYLES.modern, p = cv.personal, m = cv.settings.margin * 3.78;
  const contact = [p.email, p.phone, p.location, p.links].filter(Boolean).join(" | ");
  const photo = cv.template_id !== "ats" && cv.photo_path ? `/files/cv-photos/${cv.photo_path}` : null;
  return <div className="a4" style={{ fontFamily: s.font, padding: m }}>
    <div style={{ display: "flex", alignItems: "center", gap: 16, textAlign: s.center ? "center" : "left", justifyContent: s.center ? "center" : "space-between",
      ...(s.band ? { background: s.accent, color: "#fff", padding: 14, margin: `-${m / 4}px -${m / 4}px 8px` } : {}) }}>
      <div style={{ flex: 1 }}>
        <div style={{ fontSize: 28, fontWeight: 800, color: s.band ? "#fff" : s.accent }}>{p.full_name || "Your name"}</div>
        {p.title && <div style={{ fontSize: 14 }}>{p.title}</div>}
        {contact && <div style={{ fontSize: 11.5, color: s.band ? "#e2e8f0" : "#475569" }}>{contact}</div>}
      </div>
      {photo && <AuthImg path={photo} className="h-24 w-24 rounded object-cover" fallback={null} />}
    </div>
    {s.rule && !s.band && <div style={{ borderTop: `2px solid ${s.accent}`, margin: "6px 0" }} />}
    {ORDER.map(k => { const items = cv.sections[k] || []; if (!items.length) return null;
      return <div key={k} style={{ marginTop: 12 }}>
        <div style={{ color: s.accent, fontWeight: 700, fontSize: 14, textTransform: s.caps ? "uppercase" : "none", borderBottom: s.rule ? "1px solid #cbd5e1" : "none", marginBottom: 4 }}>{TITLES[k]}</div>
        {k === "summary" ? <div style={{ fontSize: 12.5 }}>{items[0]?.text}</div>
          : k === "skills" ? <div style={{ fontSize: 12.5 }}>{items.map(i => i.name).filter(Boolean).join(" • ")}</div>
          : items.map((it, i) => <Item key={i} k={k} it={it} />)}
      </div>; })}
  </div>;
}
