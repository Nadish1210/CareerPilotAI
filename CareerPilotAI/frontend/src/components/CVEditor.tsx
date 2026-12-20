import { Plus, Trash2 } from "lucide-react";
import type { Personal, Sections } from "../lib/types";
import { Field } from "./ui";

type F = { k: string; label: string; area?: boolean; half?: boolean };
export const SCHEMA: Record<string, { title: string; fields: F[]; single?: boolean }> = {
  summary: { title: "Professional summary", single: true, fields: [{ k: "text", label: "Summary", area: true }] },
  experience: { title: "Experience", fields: [{ k: "role", label: "Job title", half: true }, { k: "company", label: "Company", half: true }, { k: "location", label: "Location", half: true }, { k: "start", label: "Start", half: true }, { k: "end", label: "End (or Present)", half: true }, { k: "description", label: "What you did (one bullet per line)", area: true }] },
  education: { title: "Education", fields: [{ k: "school", label: "School", half: true }, { k: "degree", label: "Degree", half: true }, { k: "field", label: "Field of study", half: true }, { k: "start", label: "Start", half: true }, { k: "end", label: "End", half: true }, { k: "details", label: "Details (one per line)", area: true }] },
  skills: { title: "Skills", fields: [{ k: "name", label: "Skill" }] },
  projects: { title: "Projects", fields: [{ k: "name", label: "Project name", half: true }, { k: "link", label: "Link", half: true }, { k: "description", label: "Description (one bullet per line)", area: true }] },
  certifications: { title: "Certifications", fields: [{ k: "name", label: "Certificate", half: true }, { k: "issuer", label: "Issuer", half: true }, { k: "year", label: "Year", half: true }] },
  languages: { title: "Languages", fields: [{ k: "name", label: "Language", half: true }, { k: "level", label: "Level", half: true }] },
  achievements: { title: "Achievements", fields: [{ k: "text", label: "Achievement", area: true }] },
};

export function PersonalEditor({ value, onChange }: { value: Personal; onChange(p: Personal): void }) {
  const f = (k: keyof Personal, label: string) => <Field label={label}><input className="input" value={value[k] || ""} onChange={e => onChange({ ...value, [k]: e.target.value })} /></Field>;
  return <div className="grid gap-3 sm:grid-cols-2">{f("full_name", "Full name")}{f("title", "Professional title")}{f("email", "Email")}{f("phone", "Phone")}{f("location", "Location")}{f("links", "Links (LinkedIn, portfolio)")}</div>;
}

export function SectionsEditor({ sections, onChange }: { sections: Sections; onChange(s: Sections): void }) {
  return <div className="space-y-5">{Object.entries(SCHEMA).map(([key, def]) => {
    const items = sections[key] || [];
    const set = (list: any[]) => onChange({ ...sections, [key]: list });
    const list = def.single && items.length === 0 ? [{}] : items;
    return <div key={key} className="card">
      <div className="mb-3 flex items-center justify-between"><h3 className="font-bold text-white">{def.title}</h3>
        {!def.single && <button type="button" className="btn btn-ghost !py-1.5" onClick={() => set([...items, {}])}><Plus className="h-4 w-4" />Add</button>}</div>
      {list.length === 0 && <p className="text-sm text-slate-500">Nothing added yet.</p>}
      <div className="space-y-3">{list.map((it: any, i: number) => <div key={i} className="rounded-lg border border-navy-600 bg-navy-950/40 p-3">
        <div className="grid gap-3 sm:grid-cols-2">{def.fields.map(fd => <div key={fd.k} className={fd.half ? "" : "sm:col-span-2"}>
          <Field label={fd.label}>{fd.area
            ? <textarea className="input min-h-20" value={it[fd.k] || ""} onChange={e => { const n = [...list]; n[i] = { ...it, [fd.k]: e.target.value }; set(n); }} />
            : <input className="input" value={it[fd.k] || ""} onChange={e => { const n = [...list]; n[i] = { ...it, [fd.k]: e.target.value }; set(n); }} />}</Field></div>)}</div>
        {!def.single && <button type="button" aria-label="Remove" className="btn btn-danger mt-3 !py-1.5" onClick={() => set(items.filter((_: any, j: number) => j !== i))}><Trash2 className="h-4 w-4" />Remove</button>}
      </div>)}</div></div>; })}</div>;
}
