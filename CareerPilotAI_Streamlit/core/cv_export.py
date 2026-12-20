"""PDF (reportlab) and DOCX (python-docx) export. No CareerPilot branding is added to CVs."""
import io
from docx import Document
from docx.shared import Pt, Mm, RGBColor, Inches
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, HRFlowable, Image, Table, TableStyle, KeepTogether

TEMPLATES = {
    "modern": dict(font="Helvetica", head="Helvetica-Bold", accent="#10b981", rule=True, caps=False, center=False, band=False),
    "corporate": dict(font="Helvetica", head="Helvetica-Bold", accent="#1e3a8a", rule=True, caps=True, center=False, band=True),
    "minimalist": dict(font="Helvetica", head="Helvetica", accent="#334155", rule=False, caps=False, center=False, band=False),
    "executive": dict(font="Times-Roman", head="Times-Bold", accent="#7c2d12", rule=True, caps=True, center=True, band=False),
    "creative": dict(font="Helvetica", head="Helvetica-Bold", accent="#0d9488", rule=False, caps=False, center=False, band=True),
    "ats": dict(font="Helvetica", head="Helvetica-Bold", accent="#000000", rule=False, caps=True, center=False, band=False),
}
TITLES = {"summary": "Professional Summary", "experience": "Experience", "education": "Education", "skills": "Skills",
          "projects": "Projects", "certifications": "Certifications", "languages": "Languages", "achievements": "Achievements"}


def _esc(t):
    return str(t or "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _dates(it):
    a, b = it.get("start", ""), it.get("end", "")
    return " – ".join(x for x in (a, b) if x)


def _lines(it):
    """Return (heading, subheading, date, body_lines) for any section item."""
    if "school" in it:
        return it.get("degree", "") + (f", {it['field']}" if it.get("field") else ""), it.get("school", ""), _dates(it), (it.get("details") or "").splitlines()
    if "company" in it:
        return it.get("role", ""), it.get("company", "") + (f", {it['location']}" if it.get("location") else ""), _dates(it), (it.get("description") or "").splitlines()
    if "issuer" in it:
        return it.get("name", ""), it.get("issuer", ""), it.get("year", ""), []
    if "level" in it and "name" in it:
        return it["name"], it.get("level", ""), "", []
    if "name" in it and "description" in it:
        return it["name"], it.get("link", ""), "", (it.get("description") or "").splitlines()
    if "text" in it:
        return "", "", "", [it["text"]]
    return it.get("name", ""), "", "", []


def export_pdf(cv: dict, photo: bytes | None = None) -> bytes:
    t = TEMPLATES.get(cv.get("template_id"), TEMPLATES["modern"])
    m = float((cv.get("settings") or {}).get("margin", 18)) * mm
    p, secs = cv.get("personal") or {}, cv.get("sections") or {}
    acc = colors.HexColor(t["accent"])
    al = 1 if t["center"] else 0
    name = ParagraphStyle("n", fontName=t["head"], fontSize=24, leading=28, textColor=colors.white if t["band"] else acc, alignment=al)
    sub = ParagraphStyle("s", fontName=t["font"], fontSize=11, leading=14, textColor=colors.white if t["band"] else colors.HexColor("#334155"), alignment=al)
    contact = ParagraphStyle("c", fontName=t["font"], fontSize=9, leading=12, textColor=colors.white if t["band"] else colors.HexColor("#475569"), alignment=al)
    h = ParagraphStyle("h", fontName=t["head"], fontSize=11.5, leading=14, textColor=acc, spaceBefore=10, spaceAfter=3)
    body = ParagraphStyle("b", fontName=t["font"], fontSize=9.5, leading=13)
    bold = ParagraphStyle("bo", fontName=t["head"], fontSize=10, leading=13)
    small = ParagraphStyle("sm", fontName=t["font"], fontSize=9, leading=12, textColor=colors.HexColor("#475569"))
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=m, rightMargin=m, topMargin=m, bottomMargin=m,
                            title=cv.get("title") or "CV", author=p.get("full_name") or "")
    story = []
    info = [Paragraph(_esc(p.get("full_name") or "Your Name"), name)]
    if p.get("title"):
        info.append(Paragraph(_esc(p["title"]), sub))
    cl = " | ".join(_esc(p.get(k)) for k in ("email", "phone", "location", "links") if p.get(k))
    if cl:
        info.append(Paragraph(cl, contact))
    img = None
    if photo and cv.get("template_id") != "ats":
        try:
            img = Image(io.BytesIO(photo), width=26 * mm, height=26 * mm)
        except Exception:
            img = None
    width = A4[0] - 2 * m
    if img:
        head = Table([[info, img]], colWidths=[width - 30 * mm, 28 * mm])
    else:
        head = Table([[info]], colWidths=[width])
    st = [("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("LEFTPADDING", (0, 0), (-1, -1), 0), ("RIGHTPADDING", (0, 0), (-1, -1), 0)]
    if t["band"]:
        st += [("BACKGROUND", (0, 0), (-1, -1), acc), ("LEFTPADDING", (0, 0), (-1, -1), 8), ("TOPPADDING", (0, 0), (-1, -1), 8), ("BOTTOMPADDING", (0, 0), (-1, -1), 8), ("RIGHTPADDING", (0, 0), (-1, -1), 8)]
    head.setStyle(TableStyle(st))
    story += [head, Spacer(1, 4)]
    if t["rule"] and not t["band"]:
        story.append(HRFlowable(width="100%", color=acc, thickness=1.2))
    for key in ["summary", "experience", "education", "skills", "projects", "certifications", "languages", "achievements"]:
        items = secs.get(key) or []
        if not items:
            continue
        title = TITLES[key].upper() if t["caps"] else TITLES[key]
        story.append(Paragraph(title, h))
        if t["rule"]:
            story.append(HRFlowable(width="100%", color=colors.HexColor("#cbd5e1"), thickness=0.5, spaceAfter=3))
        if key == "summary":
            story.append(Paragraph(_esc(items[0].get("text", "")), body)); continue
        if key == "skills":
            story.append(Paragraph(" • ".join(_esc(i.get("name")) for i in items if i.get("name")), body)); continue
        for it in items:
            hd, sb, dt, lines = _lines(it)
            blk = []
            if hd or dt:
                row = Table([[Paragraph(_esc(hd), bold), Paragraph(_esc(dt), ParagraphStyle("d", parent=small, alignment=2))]],
                            colWidths=[width * 0.72, width * 0.28])
                row.setStyle(TableStyle([("LEFTPADDING", (0, 0), (-1, -1), 0), ("RIGHTPADDING", (0, 0), (-1, -1), 0), ("TOPPADDING", (0, 0), (-1, -1), 0), ("BOTTOMPADDING", (0, 0), (-1, -1), 0)]))
                blk.append(row)
            if sb:
                blk.append(Paragraph(_esc(sb), small))
            for ln in lines:
                if ln.strip():
                    blk.append(Paragraph("• " + _esc(ln.strip().lstrip("-•* ")), body))
            blk.append(Spacer(1, 4))
            story.append(KeepTogether(blk))
    doc.build(story)
    return buf.getvalue()


def export_docx(cv: dict, photo: bytes | None = None) -> bytes:
    t = TEMPLATES.get(cv.get("template_id"), TEMPLATES["modern"])
    d = Document()
    sec = d.sections[0]
    sec.page_width, sec.page_height = Mm(210), Mm(297)
    mm_ = float((cv.get("settings") or {}).get("margin", 18))
    sec.left_margin = sec.right_margin = sec.top_margin = sec.bottom_margin = Mm(mm_)
    p, secs = cv.get("personal") or {}, cv.get("sections") or {}
    rgb = RGBColor.from_string(t["accent"].lstrip("#").upper())
    font = "Times New Roman" if t["font"].startswith("Times") else "Calibri"
    d.styles["Normal"].font.name = font
    d.styles["Normal"].font.size = Pt(10)
    if photo and cv.get("template_id") != "ats":
        try:
            d.add_picture(io.BytesIO(photo), width=Inches(0.95))
        except Exception:
            pass
    para = d.add_paragraph()
    r = para.add_run(p.get("full_name") or "Your Name"); r.bold = True; r.font.size = Pt(22); r.font.color.rgb = rgb
    if t["center"]: para.alignment = 1
    if p.get("title"):
        q = d.add_paragraph(p["title"]); q.alignment = 1 if t["center"] else 0
    cl = " | ".join(p[k] for k in ("email", "phone", "location", "links") if p.get(k))
    if cl:
        q = d.add_paragraph(cl); q.alignment = 1 if t["center"] else 0
    for key in ["summary", "experience", "education", "skills", "projects", "certifications", "languages", "achievements"]:
        items = secs.get(key) or []
        if not items:
            continue
        hp = d.add_paragraph()
        hr = hp.add_run(TITLES[key].upper() if t["caps"] else TITLES[key]); hr.bold = True; hr.font.size = Pt(12); hr.font.color.rgb = rgb
        if key == "summary":
            d.add_paragraph(items[0].get("text", "")); continue
        if key == "skills":
            d.add_paragraph(" • ".join(i.get("name", "") for i in items if i.get("name"))); continue
        for it in items:
            hd, sb, dt, lines = _lines(it)
            if hd or dt:
                a = d.add_paragraph(); x = a.add_run(hd); x.bold = True
                if dt: a.add_run("   " + dt).italic = True
            if sb:
                d.add_paragraph(sb)
            for ln in lines:
                if ln.strip():
                    d.add_paragraph(ln.strip().lstrip("-•* "), style="List Bullet")
    d.core_properties.title = cv.get("title") or "CV"
    d.core_properties.author = p.get("full_name") or ""
    buf = io.BytesIO(); d.save(buf)
    return buf.getvalue()
