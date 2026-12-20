"""Live HTML A4 preview renderer matching the 6 PDF/DOCX export templates."""
import html
from .cv_export import TEMPLATES, TITLES, _lines
from .cv_service import SECTIONS


def _esc(val) -> str:
    return html.escape(str(val or ""))


def render_cv_html(cv: dict) -> str:
    tid = cv.get("template_id") or "modern"
    t = TEMPLATES.get(tid, TEMPLATES["modern"])
    accent = t["accent"]
    is_band = t["band"]
    is_center = t["center"]
    is_caps = t["caps"]
    is_rule = t["rule"]
    font_family = "'Georgia', serif" if "Times" in t["font"] else "'Inter', 'Helvetica Neue', Arial, sans-serif"

    p = cv.get("personal") or {}
    secs = cv.get("sections") or {}

    full_name = _esc(p.get("full_name") or "Your Name")
    title = _esc(p.get("title") or "")
    contact_parts = [p.get(k) for k in ("email", "phone", "location", "links") if p.get(k)]
    contact_html = " &nbsp;|&nbsp; ".join(_esc(c) for c in contact_parts)

    align = "center" if is_center else "left"
    if is_band:
        header = f"""
        <div style="background:{accent};color:#ffffff;padding:24px 28px;text-align:{align};border-radius:4px 4px 0 0;">
          <div style="font-size:26px;font-weight:700;letter-spacing:-0.3px;">{full_name}</div>
          {f'<div style="font-size:13px;opacity:0.92;margin-top:4px;">{title}</div>' if title else ''}
          {f'<div style="font-size:11px;opacity:0.85;margin-top:8px;">{contact_html}</div>' if contact_html else ''}
        </div>
        """
    else:
        border_bottom = f"border-bottom:2px solid {accent};padding-bottom:12px;" if is_rule else "padding-bottom:8px;"
        header = f"""
        <div style="padding:26px 30px 10px 30px;text-align:{align};">
          <div style="{border_bottom}">
            <div style="font-size:26px;font-weight:700;color:{accent};letter-spacing:-0.3px;">{full_name}</div>
            {f'<div style="font-size:13px;color:#334155;margin-top:3px;">{title}</div>' if title else ''}
            {f'<div style="font-size:11px;color:#64748b;margin-top:6px;">{contact_html}</div>' if contact_html else ''}
          </div>
        </div>
        """

    body_blocks = []
    for sec in SECTIONS:
        items = secs.get(sec) or []
        if not items:
            continue
        sec_label = TITLES.get(sec, sec.title())
        if is_caps:
            sec_label = sec_label.upper()
        rule_css = f"border-bottom:1px solid {accent}55;padding-bottom:3px;" if is_rule else ""
        block = [
            f'<div style="margin-top:16px;">',
            f'<div style="font-size:12px;font-weight:700;color:{accent};letter-spacing:0.6px;{rule_css}margin-bottom:7px;">{_esc(sec_label)}</div>',
        ]
        if sec == "skills":
            chips = [
                f'<span style="display:inline-block;background:{accent}18;color:#0f172a;border:1px solid {accent}44;border-radius:999px;padding:2px 10px;font-size:11px;margin:2px 4px 2px 0;">{_esc(it.get("name", ""))}</span>'
                for it in items
                if it.get("name")
            ]
            block.append(f"<div>{''.join(chips)}</div>")
        else:
            for it in items:
                head, sub, date, lines = _lines(it)
                if head or date:
                    block.append(
                        f'<div style="display:flex;justify-content:space-between;align-items:baseline;margin-top:6px;">'
                        f'<span style="font-size:12px;font-weight:700;color:#0f172a;">{_esc(head)}</span>'
                        f'<span style="font-size:10.5px;color:#64748b;white-space:nowrap;margin-left:8px;">{_esc(date)}</span>'
                        f"</div>"
                    )
                if sub:
                    block.append(f'<div style="font-size:11px;color:#475569;font-style:italic;margin-bottom:2px;">{_esc(sub)}</div>')
                for ln in lines:
                    ln = ln.strip().lstrip("•- ").strip()
                    if not ln:
                        continue
                    if sec == "summary":
                        block.append(f'<div style="font-size:11.5px;color:#1e293b;line-height:1.5;">{_esc(ln)}</div>')
                    else:
                        block.append(f'<div style="font-size:11px;color:#1e293b;line-height:1.45;padding-left:12px;text-indent:-8px;">• {_esc(ln)}</div>')
        block.append("</div>")
        body_blocks.append("".join(block))

    return f"""
    <div style="background:#ffffff;border:1px solid #cbd5e1;border-radius:6px;box-shadow:0 4px 18px rgba(15,23,42,0.08);
                font-family:{font_family};color:#0f172a;max-width:794px;margin:0 auto;overflow:hidden;">
      {header}
      <div style="padding:10px 30px 28px 30px;">
        {''.join(body_blocks) if body_blocks else '<div style="color:#94a3b8;font-size:12px;padding:18px 0;">Start adding sections to see your live CV preview.</div>'}
      </div>
    </div>
    """
