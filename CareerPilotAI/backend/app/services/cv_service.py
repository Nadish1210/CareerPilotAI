from fastapi import HTTPException
from ..db import get_db

SECTIONS = ["summary", "experience", "education", "skills", "projects", "certifications", "languages", "achievements"]


def load_cv(cv_id: str, user_id: str | None = None) -> dict:
    db = get_db()
    q = db.table("cvs").select("*").eq("id", cv_id)
    if user_id:
        q = q.eq("user_id", user_id)
    rows = q.execute().data
    if not rows:
        raise HTTPException(404, "CV not found")
    cv = rows[0]
    secs = db.table("cv_sections").select("*").eq("cv_id", cv_id).execute().data
    cv["sections"] = {s: [] for s in SECTIONS}
    for s in secs:
        cv["sections"][s["section_type"]] = s["content"]
    return cv


def save_sections(cv_id: str, sections: dict):
    db = get_db()
    db.table("cv_sections").delete().eq("cv_id", cv_id).execute()
    rows = [{"cv_id": cv_id, "section_type": s, "content": sections.get(s, []), "position": i}
            for i, s in enumerate(SECTIONS) if sections.get(s)]
    if rows:
        db.table("cv_sections").insert(rows).execute()


def cv_to_text(cv: dict) -> str:
    p, s = cv.get("personal", {}), cv.get("sections", {})
    out = [f"CV title: {cv.get('title')}", f"Name: {p.get('full_name','')}", f"Target title: {p.get('title','')}",
           f"Location: {p.get('location','')}"]
    for sec in SECTIONS:
        items = s.get(sec) or []
        if not items:
            continue
        out.append(f"\n## {sec.upper()}")
        for it in items:
            out.append("- " + "; ".join(f"{k}: {v}" for k, v in it.items() if v))
    return "\n".join(out)
