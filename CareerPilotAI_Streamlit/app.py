"""CareerPilot AI — Streamlit Community Cloud Edition.

Single-process deployment replacing the React/Vercel + FastAPI/Render split.
Reuses the original PDF/DOCX export, CV parser, Gemini function-calling agent,
bcrypt security, and Supabase database layer (with automatic in-memory demo fallback).
"""
from __future__ import annotations

import json
import os
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import streamlit as st

from core.config import get_settings
from core.db import get_db, get_platform_settings, log_activity
from core.security import hash_password, verify_password, encrypt, decrypt
from core.cv_service import SECTIONS, load_cv, save_sections
from core.cv_export import export_pdf, export_docx, TEMPLATES
from core.cv_parser import extract_text, PROMPT as PARSE_PROMPT, heuristic_parse
from core.ai_service import (
    chat as ai_chat,
    generate_json as ai_generate_json,
    get_settings_row as get_ai_settings,
    test_connection as ai_test_connection,
    _effective_api_key,
)
from core.preview import render_cv_html

ROOT = Path(__file__).resolve().parent
LOGO_PATH = ROOT / "assets" / "logo.png"
ICON_PATH = ROOT / "assets" / "icon-128.png"

st.set_page_config(
    page_title="CareerPilot AI",
    page_icon=str(ICON_PATH) if ICON_PATH.exists() else "🚀",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ---------- Custom Styling ----------
st.markdown(
    """
    <style>
      .cp-hero {
        background: linear-gradient(135deg, #064e3b 0%, #0f766e 100%);
        color: #ffffff;
        padding: 1.4rem 1.8rem;
        border-radius: 12px;
        margin-bottom: 1.2rem;
      }
      .cp-hero h1 { margin: 0; font-size: 1.7rem; font-weight: 700; color: #fff; }
      .cp-hero p { margin: 0.3rem 0 0 0; opacity: 0.9; font-size: 0.95rem; }
      .cp-card {
        background: #ffffff;
        border: 1px solid #e2e8f0;
        border-radius: 10px;
        padding: 1rem 1.2rem;
        margin-bottom: 0.8rem;
      }
      .cp-badge {
        display: inline-block;
        padding: 2px 10px;
        border-radius: 999px;
        font-size: 0.75rem;
        font-weight: 600;
        background: #d1fae5;
        color: #065f46;
      }
      .cp-badge-warn {
        background: #fef3c7;
        color: #92400e;
      }
      .stDownloadButton button {
        width: 100%;
      }
    </style>
    """,
    unsafe_allow_html=True,
)


# ---------- Helper Utilities ----------
def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _safe_filename(name: str, ext: str) -> str:
    clean = re.sub(r"[^a-zA-Z0-9_-]+", "_", (name or "cv").strip()).strip("_") or "cv"
    return f"{clean}.{ext}"


def _get_user_role(user_id: str) -> str:
    rows = get_db().table("user_roles").select("role").eq("user_id", user_id).execute().data
    return rows[0]["role"] if rows else "user"


def _refresh_user():
    user = st.session_state.get("user")
    if not user:
        return
    rows = get_db().table("profiles").select("*").eq("id", user["id"]).execute().data
    if rows:
        u = dict(rows[0])
        u["role"] = _get_user_role(u["id"])
        u.pop("password_hash", None)
        st.session_state["user"] = u


def _get_templates() -> list[dict]:
    try:
        rows = get_db().table("cv_templates").select("*").order("sort_order").execute().data
        if rows:
            return [r for r in rows if r.get("is_active", True)]
    except Exception:
        pass
    return [
        {"id": k, "name": k.title(), "description": "", "accent_color": v["accent"]}
        for k, v in TEMPLATES.items()
    ]


def _init_state():
    defaults = {
        "user": None,
        "page": "Dashboard",
        "active_cv_id": None,
        "active_conv_id": None,
        "imported_draft": None,
    }
    for k, v in defaults.items():
        if k not in st.session_state:
            st.session_state[k] = v


# ---------- Auth Screen ----------
def render_auth():
    db = get_db()
    settings = get_settings()
    plat = get_platform_settings()
    site_name = plat.get("site_name") or "CareerPilot AI"

    left, mid, right = st.columns([1, 2.2, 1])
    with mid:
        if LOGO_PATH.exists():
            c1, c2, c3 = st.columns([1, 1, 1])
            with c2:
                st.image(str(LOGO_PATH), width=120)
        st.markdown(
            f"""
            <div class="cp-hero" style="text-align:center;">
              <h1>{site_name}</h1>
              <p>AI-assisted CV Builder &amp; Career Coach</p>
            </div>
            """,
            unsafe_allow_html=True,
        )

        if db.is_memory:
            st.info(
                f"**Demo Mode (In-Memory Database)** — Supabase key not configured yet. "
                f"Default Admin login: username **`{settings.admin_username}`**, "
                f"password **`{settings.admin_password}`**."
            )

        tab_login, tab_signup = st.tabs(["Sign In", "Create Account"])

        with tab_login:
            with st.form("login_form"):
                identifier = st.text_input("Username or Email", placeholder="admin or you@example.com")
                password = st.text_input("Password", type="password")
                submitted = st.form_submit_button("Sign In", type="primary", use_container_width=True)
            if submitted:
                ident = identifier.strip().lower()
                if not ident or not password:
                    st.error("Please enter both username/email and password.")
                else:
                    rows = db.table("profiles").select("*").eq("username", ident).execute().data
                    if not rows:
                        rows = db.table("profiles").select("*").eq("email", ident).execute().data
                    if not rows or not verify_password(password, rows[0].get("password_hash") or ""):
                        st.error("Invalid username/email or password.")
                    elif not rows[0].get("is_active", True):
                        st.error("Your account has been deactivated. Contact an administrator.")
                    else:
                        u = dict(rows[0])
                        db.table("profiles").update({"last_login_at": _now()}).eq("id", u["id"]).execute()
                        u["role"] = _get_user_role(u["id"])
                        u.pop("password_hash", None)
                        st.session_state["user"] = u
                        st.session_state["page"] = "Dashboard"
                        log_activity(u["id"], "login", "Signed in via Streamlit")
                        st.rerun()

        with tab_signup:
            reg_open = bool(plat.get("registration_open", True))
            if not reg_open:
                st.warning("New user registration is currently closed by the administrator.")
            else:
                with st.form("signup_form"):
                    full_name = st.text_input("Full Name")
                    username = st.text_input("Username", placeholder="lowercase, letters/numbers")
                    email = st.text_input("Email")
                    pw = st.text_input("Password (min 6 chars)", type="password")
                    pw2 = st.text_input("Confirm Password", type="password")
                    reg_btn = st.form_submit_button("Create Account", type="primary", use_container_width=True)
                if reg_btn:
                    un = username.strip().lower()
                    em = email.strip().lower()
                    if not full_name.strip() or not un or not em:
                        st.error("All fields are required.")
                    elif not re.match(r"^[a-z0-9_.-]{3,30}$", un):
                        st.error("Username must be 3–30 chars (letters, numbers, _, ., -).")
                    elif len(pw) < 6:
                        st.error("Password must be at least 6 characters.")
                    elif pw != pw2:
                        st.error("Passwords do not match.")
                    elif db.table("profiles").select("id").eq("username", un).execute().data:
                        st.error("Username is already taken.")
                    elif db.table("profiles").select("id").eq("email", em).execute().data:
                        st.error("Email is already registered.")
                    else:
                        new_user = db.table("profiles").insert(
                            {
                                "username": un,
                                "email": em,
                                "full_name": full_name.strip(),
                                "password_hash": hash_password(pw),
                                "headline": "",
                                "bio": "",
                                "is_active": True,
                            }
                        ).execute().data[0]
                        db.table("user_roles").insert({"user_id": new_user["id"], "role": "user"}).execute()
                        new_user["role"] = "user"
                        new_user.pop("password_hash", None)
                        st.session_state["user"] = new_user
                        st.session_state["page"] = "Dashboard"
                        log_activity(new_user["id"], "register", f"Registered {un}")
                        st.success("Account created!")
                        st.rerun()

        st.caption(f"{plat.get('footer_text') or 'Developed by Nadish'}")


# ---------- Pages ----------
def render_dashboard():
    db = get_db()
    user = st.session_state["user"]
    plat = get_platform_settings()

    st.markdown(
        f"""
        <div class="cp-hero">
          <h1>Welcome back, {user.get('full_name') or user.get('username')}</h1>
          <p>{plat.get('site_name') or 'CareerPilot AI'} — Build ATS-ready CVs and get AI career guidance.</p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    cvs = db.table("cvs").select("id,title,template_id,updated_at").eq("user_id", user["id"]).order("updated_at", desc=True).execute().data
    convs = db.table("ai_conversations").select("id").eq("user_id", user["id"]).execute().data
    ai_s = get_ai_settings()
    ai_ready = bool(_effective_api_key(ai_s)) and (ai_s.get("enabled") or bool(get_settings().gemini_api_key))

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("My CVs", len(cvs))
    c2.metric("AI Chats", len(convs))
    c3.metric("Templates", len(_get_templates()))
    c4.metric("AI Status", "Ready" if ai_ready else "Setup Needed")

    st.subheader("Quick Actions")
    qa1, qa2, qa3 = st.columns(3)
    if qa1.button("➕ Create New CV", type="primary", use_container_width=True):
        st.session_state["active_cv_id"] = None
        st.session_state["page"] = "CV Builder"
        st.rerun()
    if qa2.button("📥 Import PDF / DOCX", use_container_width=True):
        st.session_state["page"] = "Import CV"
        st.rerun()
    if qa3.button("🤖 Ask AI Assistant", use_container_width=True):
        st.session_state["page"] = "AI Assistant"
        st.rerun()

    st.subheader("Recent CVs")
    if not cvs:
        st.info("You don't have any CVs yet. Click **Create New CV** or **Import PDF / DOCX** to get started.")
    else:
        for cv in cvs[:5]:
            with st.container(border=True):
                col1, col2, col3 = st.columns([4, 2, 1])
                col1.markdown(f"**{cv.get('title', 'Untitled CV')}**  \nTemplate: `{cv.get('template_id', 'modern')}`")
                col2.caption(f"Updated: {(cv.get('updated_at') or '')[:10]}")
                if col3.button("Edit", key=f"dash_edit_{cv['id']}", use_container_width=True):
                    st.session_state["active_cv_id"] = cv["id"]
                    st.session_state["page"] = "CV Builder"
                    st.rerun()

    try:
        anns = db.table("announcements").select("*").eq("is_published", True).order("created_at", desc=True).limit(3).execute().data
        if anns:
            st.subheader("Announcements")
            for a in anns:
                with st.expander(f"📢 {a.get('title', '')}", expanded=True):
                    st.write(a.get("body", ""))
    except Exception:
        pass


def render_my_cvs():
    db = get_db()
    user = st.session_state["user"]
    st.title("📄 My CVs")

    top1, top2 = st.columns([3, 1])
    with top2:
        if st.button("➕ New CV", type="primary", use_container_width=True):
            row = db.table("cvs").insert(
                {
                    "user_id": user["id"],
                    "title": "Untitled CV",
                    "template_id": "modern",
                    "personal": {
                        "full_name": user.get("full_name", ""),
                        "title": user.get("headline", ""),
                        "email": user.get("email", ""),
                        "phone": "",
                        "location": "",
                        "links": "",
                    },
                    "settings": {"margin": 18},
                }
            ).execute().data[0]
            st.session_state["active_cv_id"] = row["id"]
            st.session_state["page"] = "CV Builder"
            log_activity(user["id"], "create_cv", row["id"])
            st.rerun()

    cvs = db.table("cvs").select("*").eq("user_id", user["id"]).order("updated_at", desc=True).execute().data
    if not cvs:
        st.info("No CVs yet. Click **New CV** to create your first CV.")
        return

    for cv in cvs:
        with st.container(border=True):
            c1, c2, c3, c4, c5 = st.columns([3.5, 1.2, 1.2, 1.2, 1])
            c1.markdown(
                f"**{cv.get('title', 'Untitled CV')}**  \n"
                f"Template: `{cv.get('template_id', 'modern')}` • Updated: `{(cv.get('updated_at') or '')[:10]}`"
            )
            if c2.button("✏️ Edit", key=f"edit_{cv['id']}", use_container_width=True):
                st.session_state["active_cv_id"] = cv["id"]
                st.session_state["page"] = "CV Builder"
                st.rerun()
            if c3.button("📋 Duplicate", key=f"dup_{cv['id']}", use_container_width=True):
                full = load_cv(cv["id"], user["id"])
                copy = db.table("cvs").insert(
                    {
                        "user_id": user["id"],
                        "title": f"{full.get('title', 'CV')} (Copy)",
                        "template_id": full.get("template_id", "modern"),
                        "personal": full.get("personal") or {},
                        "settings": full.get("settings") or {"margin": 18},
                    }
                ).execute().data[0]
                save_sections(copy["id"], full.get("sections") or {})
                st.rerun()
            with c4:
                full = load_cv(cv["id"], user["id"])
                photo = db.download("cv-photos", full["photo_path"]) if full.get("photo_path") else None
                st.download_button(
                    "⬇️ PDF",
                    data=export_pdf(full, photo),
                    file_name=_safe_filename(full.get("title"), "pdf"),
                    mime="application/pdf",
                    key=f"pdf_{cv['id']}",
                    use_container_width=True,
                )
            if c5.button("🗑️", key=f"del_{cv['id']}", use_container_width=True):
                db.table("cvs").delete().eq("id", cv["id"]).eq("user_id", user["id"]).execute()
                if st.session_state.get("active_cv_id") == cv["id"]:
                    st.session_state["active_cv_id"] = None
                st.rerun()


def render_cv_builder():
    db = get_db()
    user = st.session_state["user"]
    st.title("🛠️ CV Builder")

    cvs = db.table("cvs").select("id,title,template_id").eq("user_id", user["id"]).order("updated_at", desc=True).execute().data
    cv_id = st.session_state.get("active_cv_id")
    if not cvs:
        row = db.table("cvs").insert(
            {
                "user_id": user["id"],
                "title": "My Professional CV",
                "template_id": "modern",
                "personal": {
                    "full_name": user.get("full_name", ""),
                    "title": user.get("headline", ""),
                    "email": user.get("email", ""),
                    "phone": "",
                    "location": "",
                    "links": "",
                },
                "settings": {"margin": 18},
            }
        ).execute().data[0]
        cvs = [row]
        cv_id = row["id"]
        st.session_state["active_cv_id"] = cv_id

    id_list = [c["id"] for c in cvs]
    if cv_id not in id_list:
        cv_id = id_list[0]
        st.session_state["active_cv_id"] = cv_id

    title_map = {c["id"]: c.get("title", "Untitled CV") for c in cvs}
    selected_id = st.selectbox(
        "Select CV to edit",
        options=id_list,
        index=id_list.index(cv_id),
        format_func=lambda x: title_map.get(x, x),
    )
    if selected_id != st.session_state["active_cv_id"]:
        st.session_state["active_cv_id"] = selected_id
        st.rerun()

    cv = load_cv(selected_id, user["id"])
    templates = _get_templates()
    t_ids = [t["id"] for t in templates]
    t_names = {t["id"]: t["name"] for t in templates}

    col_edit, col_prev = st.columns([1.05, 1.0], gap="large")

    with col_edit:
        st.subheader("Edit CV")
        new_title = st.text_input("CV Title", value=cv.get("title") or "Untitled CV", key=f"t_{cv_id}")
        cur_tid = cv.get("template_id") if cv.get("template_id") in t_ids else t_ids[0]
        new_tid = st.selectbox(
            "Template",
            options=t_ids,
            index=t_ids.index(cur_tid),
            format_func=lambda x: t_names.get(x, x),
            key=f"tpl_{cv_id}",
        )
        margin_mm = st.slider(
            "PDF Margin (mm)",
            min_value=10,
            max_value=26,
            value=int((cv.get("settings") or {}).get("margin", 18)),
            key=f"mrg_{cv_id}",
        )

        # Optional Photo Upload
        photo_file = st.file_uploader("Profile Photo (optional, PNG/JPG)", type=["png", "jpg", "jpeg"], key=f"ph_{cv_id}")
        if photo_file is not None:
            ext = photo_file.name.split(".")[-1].lower()
            path = f"{user['id']}/{cv_id}.{ext}"
            try:
                db.upload("cv-photos", path, photo_file.getvalue(), photo_file.type or "image/jpeg")
                db.table("cvs").update({"photo_path": path}).eq("id", cv_id).execute()
                cv["photo_path"] = path
                st.success("Photo updated!")
            except Exception as e:
                st.warning(f"Could not upload photo: {e}")

        p = dict(cv.get("personal") or {})
        with st.expander("👤 Personal Information", expanded=True):
            p["full_name"] = st.text_input("Full Name", value=p.get("full_name", ""), key=f"pf_n_{cv_id}")
            p["title"] = st.text_input("Professional Title", value=p.get("title", ""), key=f"pf_t_{cv_id}")
            pc1, pc2 = st.columns(2)
            p["email"] = pc1.text_input("Email", value=p.get("email", ""), key=f"pf_e_{cv_id}")
            p["phone"] = pc2.text_input("Phone", value=p.get("phone", ""), key=f"pf_p_{cv_id}")
            p["location"] = st.text_input("Location", value=p.get("location", ""), key=f"pf_l_{cv_id}")
            p["links"] = st.text_input("Links (LinkedIn, GitHub, Portfolio)", value=p.get("links", ""), key=f"pf_w_{cv_id}")

        secs = {s: list((cv.get("sections") or {}).get(s) or []) for s in SECTIONS}

        with st.expander("📝 Professional Summary", expanded=False):
            cur_sum = secs["summary"][0].get("text", "") if secs["summary"] else ""
            sum_txt = st.text_area("Summary", value=cur_sum, height=110, key=f"sum_{cv_id}")
            secs["summary"] = [{"text": sum_txt.strip()}] if sum_txt.strip() else []

        with st.expander("💼 Experience", expanded=False):
            exp_rows = secs["experience"]
            n_exp = st.number_input("Number of roles", min_value=0, max_value=15, value=len(exp_rows), step=1, key=f"n_exp_{cv_id}")
            new_exp = []
            for i in range(int(n_exp)):
                item = exp_rows[i] if i < len(exp_rows) else {}
                st.markdown(f"**Role #{i+1}**")
                ec1, ec2 = st.columns(2)
                role = ec1.text_input("Job Title", value=item.get("role", ""), key=f"er_{cv_id}_{i}")
                comp = ec2.text_input("Company", value=item.get("company", ""), key=f"ec_{cv_id}_{i}")
                ec3, ec4, ec5 = st.columns(3)
                loc = ec3.text_input("Location", value=item.get("location", ""), key=f"el_{cv_id}_{i}")
                start = ec4.text_input("Start", value=item.get("start", ""), key=f"es_{cv_id}_{i}")
                end = ec5.text_input("End", value=item.get("end", ""), key=f"ee_{cv_id}_{i}")
                desc = st.text_area("Highlights (one bullet per line)", value=item.get("description", ""), height=90, key=f"ed_{cv_id}_{i}")
                if role or comp or desc:
                    new_exp.append({"role": role, "company": comp, "location": loc, "start": start, "end": end, "description": desc})
            secs["experience"] = new_exp

        with st.expander("🎓 Education", expanded=False):
            edu_rows = secs["education"]
            n_edu = st.number_input("Number of entries", min_value=0, max_value=10, value=len(edu_rows), step=1, key=f"n_edu_{cv_id}")
            new_edu = []
            for i in range(int(n_edu)):
                item = edu_rows[i] if i < len(edu_rows) else {}
                st.markdown(f"**Education #{i+1}**")
                dc1, dc2 = st.columns(2)
                school = dc1.text_input("School / University", value=item.get("school", ""), key=f"ds_{cv_id}_{i}")
                degree = dc2.text_input("Degree", value=item.get("degree", ""), key=f"dd_{cv_id}_{i}")
                dc3, dc4, dc5 = st.columns(3)
                field = dc3.text_input("Field", value=item.get("field", ""), key=f"df_{cv_id}_{i}")
                start = dc4.text_input("Start", value=item.get("start", ""), key=f"d1_{cv_id}_{i}")
                end = dc5.text_input("End", value=item.get("end", ""), key=f"d2_{cv_id}_{i}")
                details = st.text_input("Details (optional)", value=item.get("details", ""), key=f"dt_{cv_id}_{i}")
                if school or degree:
                    new_edu.append({"school": school, "degree": degree, "field": field, "start": start, "end": end, "details": details})
            secs["education"] = new_edu

        with st.expander("⚡ Skills", expanded=False):
            cur_sk = ", ".join(it.get("name", "") for it in secs["skills"] if it.get("name"))
            sk_txt = st.text_area("Skills (comma-separated)", value=cur_sk, height=80, key=f"sk_{cv_id}")
            secs["skills"] = [{"name": s.strip()} for s in sk_txt.split(",") if s.strip()]

        with st.expander("🚀 Projects", expanded=False):
            prj_rows = secs["projects"]
            n_prj = st.number_input("Number of projects", min_value=0, max_value=12, value=len(prj_rows), step=1, key=f"n_prj_{cv_id}")
            new_prj = []
            for i in range(int(n_prj)):
                item = prj_rows[i] if i < len(prj_rows) else {}
                st.markdown(f"**Project #{i+1}**")
                pc1, pc2 = st.columns(2)
                name = pc1.text_input("Project Name", value=item.get("name", ""), key=f"pn_{cv_id}_{i}")
                link = pc2.text_input("Link", value=item.get("link", ""), key=f"pl_{cv_id}_{i}")
                desc = st.text_area("Description", value=item.get("description", ""), height=70, key=f"pd_{cv_id}_{i}")
                if name or desc:
                    new_prj.append({"name": name, "link": link, "description": desc})
            secs["projects"] = new_prj

        with st.expander("🏅 Certifications", expanded=False):
            cert_rows = secs["certifications"]
            n_cert = st.number_input("Number of certifications", min_value=0, max_value=12, value=len(cert_rows), step=1, key=f"n_cert_{cv_id}")
            new_cert = []
            for i in range(int(n_cert)):
                item = cert_rows[i] if i < len(cert_rows) else {}
                cc1, cc2, cc3 = st.columns([2, 2, 1])
                cn = cc1.text_input("Name", value=item.get("name", ""), key=f"cn_{cv_id}_{i}")
                ci = cc2.text_input("Issuer", value=item.get("issuer", ""), key=f"ci_{cv_id}_{i}")
                cy = cc3.text_input("Year", value=item.get("year", ""), key=f"cy_{cv_id}_{i}")
                if cn:
                    new_cert.append({"name": cn, "issuer": ci, "year": cy})
            secs["certifications"] = new_cert

        with st.expander("🌐 Languages", expanded=False):
            lang_rows = secs["languages"]
            n_lang = st.number_input("Number of languages", min_value=0, max_value=10, value=len(lang_rows), step=1, key=f"n_lang_{cv_id}")
            new_lang = []
            for i in range(int(n_lang)):
                item = lang_rows[i] if i < len(lang_rows) else {}
                lc1, lc2 = st.columns(2)
                ln = lc1.text_input("Language", value=item.get("name", ""), key=f"ln_{cv_id}_{i}")
                ll = lc2.text_input("Level", value=item.get("level", ""), placeholder="Native / Fluent / Basic", key=f"ll_{cv_id}_{i}")
                if ln:
                    new_lang.append({"name": ln, "level": ll})
            secs["languages"] = new_lang

        with st.expander("🏆 Achievements", expanded=False):
            cur_ach = "\n".join(it.get("text", "") for it in secs["achievements"] if it.get("text"))
            ach_txt = st.text_area("Achievements (one per line)", value=cur_ach, height=80, key=f"ach_{cv_id}")
            secs["achievements"] = [{"text": a.strip()} for a in ach_txt.splitlines() if a.strip()]

        if st.button("💾 Save CV", type="primary", use_container_width=True):
            db.table("cvs").update(
                {
                    "title": new_title.strip() or "Untitled CV",
                    "template_id": new_tid,
                    "personal": p,
                    "settings": {"margin": margin_mm},
                }
            ).eq("id", cv_id).eq("user_id", user["id"]).execute()
            save_sections(cv_id, secs)
            log_activity(user["id"], "update_cv", cv_id)
            st.success("CV saved!")

    draft_cv = {
        **cv,
        "title": new_title,
        "template_id": new_tid,
        "personal": p,
        "sections": secs,
        "settings": {"margin": margin_mm},
    }

    with col_prev:
        st.subheader("Live Preview & Export")
        photo_bytes = db.download("cv-photos", cv["photo_path"]) if cv.get("photo_path") else None
        ex1, ex2 = st.columns(2)
        with ex1:
            st.download_button(
                "⬇️ Download PDF",
                data=export_pdf(draft_cv, photo_bytes),
                file_name=_safe_filename(new_title, "pdf"),
                mime="application/pdf",
                type="primary",
                use_container_width=True,
            )
        with ex2:
            st.download_button(
                "⬇️ Download DOCX",
                data=export_docx(draft_cv, photo_bytes),
                file_name=_safe_filename(new_title, "docx"),
                mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                use_container_width=True,
            )
        st.markdown(render_cv_html(draft_cv), unsafe_allow_html=True)


def render_import_cv():
    db = get_db()
    user = st.session_state["user"]
    st.title("📥 Import Existing CV (PDF / DOCX)")
    st.write("Upload your current CV. If Gemini AI is enabled, we'll parse every section automatically; otherwise we extract contact details and you can fill the rest in the CV Builder.")

    up = st.file_uploader("Upload PDF or DOCX", type=["pdf", "docx"])
    if up is not None:
        raw = up.getvalue()
        max_mb = get_settings().max_upload_mb
        if len(raw) > max_mb * 1024 * 1024:
            st.error(f"File exceeds {max_mb} MB limit.")
            return
        if st.button("Extract & Parse CV", type="primary"):
            with st.spinner("Extracting text..."):
                try:
                    text = extract_text(up.name, raw)
                except Exception as e:
                    st.error(f"Failed to read file: {e}")
                    return
            if not text:
                st.warning("Could not extract any text from this file (it may be a scanned image PDF).")
                return
            ai_s = get_ai_settings()
            used_ai = False
            if _effective_api_key(ai_s) and (ai_s.get("enabled") or bool(get_settings().gemini_api_key)):
                with st.spinner("Parsing with Gemini AI..."):
                    try:
                        parsed = ai_generate_json(user["id"], PARSE_PROMPT + text[:15000])
                        used_ai = True
                    except Exception as e:
                        st.warning(f"AI parsing failed ({e}). Using basic contact parser instead.")
                        parsed = heuristic_parse(text)
            else:
                parsed = heuristic_parse(text)

            st.session_state["imported_draft"] = {
                "filename": up.name,
                "used_ai": used_ai,
                "parsed": parsed,
                "raw_text": text[:3000],
            }

    draft = st.session_state.get("imported_draft")
    if draft:
        parsed = draft["parsed"]
        st.success(f"Parsed **{draft['filename']}** ({'Gemini AI' if draft['used_ai'] else 'Heuristic Contact Parser'}).")
        with st.expander("Preview Extracted JSON", expanded=True):
            st.json(parsed)
        cv_title = st.text_input("Title for imported CV", value=Path(draft["filename"]).stem or "Imported CV")
        if st.button("Create CV from Import", type="primary"):
            row = db.table("cvs").insert(
                {
                    "user_id": user["id"],
                    "title": cv_title.strip() or "Imported CV",
                    "template_id": "modern",
                    "personal": parsed.get("personal") or {},
                    "settings": {"margin": 18},
                }
            ).execute().data[0]
            save_sections(row["id"], parsed.get("sections") or {})
            st.session_state["imported_draft"] = None
            st.session_state["active_cv_id"] = row["id"]
            st.session_state["page"] = "CV Builder"
            log_activity(user["id"], "import_cv", draft["filename"])
            st.rerun()


def render_ai_assistant():
    db = get_db()
    user = st.session_state["user"]
    st.title("🤖 AI Career Assistant")

    ai_s = get_ai_settings()
    ai_ready = bool(_effective_api_key(ai_s)) and (ai_s.get("enabled") or bool(get_settings().gemini_api_key))
    if not ai_ready:
        st.warning(
            "Gemini AI is not enabled yet. Add `GEMINI_API_KEY` in **Streamlit Secrets** "
            "or ask an Admin to enable it in **Admin → AI Settings**."
        )

    convs = (
        db.table("ai_conversations")
        .select("*")
        .eq("user_id", user["id"])
        .order("updated_at", desc=True)
        .execute()
        .data
    )

    c_new, c_sel, c_del = st.columns([1.2, 3, 1])
    with c_new:
        if st.button("➕ New Chat", use_container_width=True):
            conv = db.table("ai_conversations").insert(
                {"user_id": user["id"], "title": "Career Chat"}
            ).execute().data[0]
            st.session_state["active_conv_id"] = conv["id"]
            st.rerun()

    if not convs:
        st.info("Click **New Chat** to start talking with CareerPilot AI. It can read your saved CVs and profile automatically.")
        return

    ids = [c["id"] for c in convs]
    if st.session_state.get("active_conv_id") not in ids:
        st.session_state["active_conv_id"] = ids[0]

    with c_sel:
        cid = st.selectbox(
            "Conversation",
            options=ids,
            index=ids.index(st.session_state["active_conv_id"]),
            format_func=lambda x: next((c.get("title", "Chat") for c in convs if c["id"] == x), x),
            label_visibility="collapsed",
        )
        st.session_state["active_conv_id"] = cid
    with c_del:
        if st.button("🗑️ Delete", use_container_width=True):
            db.table("ai_conversations").delete().eq("id", cid).eq("user_id", user["id"]).execute()
            st.session_state["active_conv_id"] = None
            st.rerun()

    msgs = (
        db.table("ai_messages")
        .select("*")
        .eq("conversation_id", cid)
        .order("created_at")
        .execute()
        .data
    )

    for m in msgs:
        with st.chat_message("user" if m["role"] == "user" else "assistant"):
            st.markdown(m["content"])

    prompt = st.chat_input("Ask to review your CV, improve bullets, tailor for a job, or practice interviews...")
    if prompt:
        with st.chat_message("user"):
            st.markdown(prompt)
        db.table("ai_messages").insert(
            {"conversation_id": cid, "user_id": user["id"], "role": "user", "content": prompt}
        ).execute()
        if len(msgs) == 0:
            db.table("ai_conversations").update({"title": prompt[:48]}).eq("id", cid).execute()
        with st.chat_message("assistant"):
            with st.spinner("Thinking..."):
                try:
                    reply = ai_chat(user["id"], msgs, prompt)
                except Exception as e:
                    reply = f"⚠️ {e}"
                st.markdown(reply)
        db.table("ai_messages").insert(
            {"conversation_id": cid, "user_id": user["id"], "role": "assistant", "content": reply}
        ).execute()
        st.rerun()


def render_profile():
    db = get_db()
    user = st.session_state["user"]
    st.title("👤 Profile & Settings")

    with st.form("profile_form"):
        full_name = st.text_input("Full Name", value=user.get("full_name", ""))
        headline = st.text_input("Headline", value=user.get("headline", ""))
        bio = st.text_area("Bio", value=user.get("bio", ""), height=100)
        if st.form_submit_button("Save Profile", type="primary"):
            db.table("profiles").update(
                {"full_name": full_name.strip(), "headline": headline.strip(), "bio": bio.strip()}
            ).eq("id", user["id"]).execute()
            _refresh_user()
            st.success("Profile updated!")

    st.subheader("Change Password")
    with st.form("pw_form"):
        cur = st.text_input("Current Password", type="password")
        new1 = st.text_input("New Password", type="password")
        new2 = st.text_input("Confirm New Password", type="password")
        if st.form_submit_button("Update Password"):
            row = db.table("profiles").select("password_hash").eq("id", user["id"]).execute().data[0]
            if not verify_password(cur, row.get("password_hash") or ""):
                st.error("Current password is incorrect.")
            elif len(new1) < 6:
                st.error("New password must be at least 6 characters.")
            elif new1 != new2:
                st.error("Passwords do not match.")
            else:
                db.table("profiles").update({"password_hash": hash_password(new1)}).eq("id", user["id"]).execute()
                st.success("Password changed!")


def render_admin():
    db = get_db()
    if st.session_state["user"].get("role") != "admin":
        st.error("Admin access required.")
        return
    st.title("🛡️ Admin Console")

    t_over, t_users, t_ai, t_ann, t_plat, t_logs = st.tabs(
        ["Overview", "Users", "AI Settings", "Announcements", "Platform", "Logs"]
    )

    with t_over:
        users = db.table("profiles").select("id,username,is_active").execute().data
        cvs = db.table("cvs").select("id").execute().data
        convs = db.table("ai_conversations").select("id").execute().data
        ai_s = get_ai_settings()
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Total Users", len(users))
        c2.metric("Total CVs", len(cvs))
        c3.metric("AI Conversations", len(convs))
        c4.metric("AI Requests", ai_s.get("total_requests") or 0)
        st.caption(f"Database Mode: **{'In-Memory Demo' if db.is_memory else 'Supabase PostgreSQL'}**")

    with t_users:
        users = db.table("profiles").select("id,username,email,full_name,is_active,created_at").order("created_at", desc=True).execute().data
        roles = {r["user_id"]: r["role"] for r in db.table("user_roles").select("user_id,role").execute().data}
        for u in users:
            role = roles.get(u["id"], "user")
            with st.container(border=True):
                c1, c2, c3, c4 = st.columns([3, 1.5, 1.5, 1.5])
                c1.markdown(f"**{u.get('full_name') or u['username']}** (`{u['username']}`)  \n{u.get('email', '')}")
                c2.markdown(f"Role: `{role}`  \nActive: `{'Yes' if u.get('is_active', True) else 'No'}`")
                if u["id"] != st.session_state["user"]["id"]:
                    new_active = not u.get("is_active", True)
                    if c3.button("Activate" if new_active else "Deactivate", key=f"act_{u['id']}", use_container_width=True):
                        db.table("profiles").update({"is_active": new_active}).eq("id", u["id"]).execute()
                        st.rerun()
                    next_role = "admin" if role == "user" else "user"
                    if c4.button(f"Make {next_role}", key=f"rol_{u['id']}", use_container_width=True):
                        db.table("user_roles").upsert({"user_id": u["id"], "role": next_role}).execute()
                        st.rerun()

    with t_ai:
        ai_s = get_ai_settings()
        with st.form("ai_settings_form"):
            enabled = st.checkbox("Enable AI Assistant & AI CV Parsing", value=bool(ai_s.get("enabled", False)))
            model = st.selectbox(
                "Gemini Model",
                options=["gemini-2.0-flash", "gemini-2.5-flash", "gemini-1.5-flash", "gemini-1.5-pro"],
                index=0 if ai_s.get("model") not in ("gemini-2.0-flash", "gemini-2.5-flash", "gemini-1.5-flash", "gemini-1.5-pro") else ["gemini-2.0-flash", "gemini-2.5-flash", "gemini-1.5-flash", "gemini-1.5-pro"].index(ai_s.get("model")),
            )
            new_key = st.text_input("Gemini API Key (leave blank to keep current)", type="password")
            limit = st.number_input("Daily limit per user", min_value=1, max_value=1000, value=int(ai_s.get("daily_limit_per_user") or 50))
            sys_inst = st.text_area("System Instructions", value=ai_s.get("system_instructions") or "", height=120)
            save_ai = st.form_submit_button("Save AI Settings", type="primary")
        if save_ai:
            upd = {"enabled": enabled, "model": model, "daily_limit_per_user": int(limit), "system_instructions": sys_inst}
            if new_key.strip():
                upd["api_key_encrypted"] = encrypt(new_key.strip())
            db.table("ai_settings").update(upd).eq("id", 1).execute()
            st.success("AI settings saved!")
        if st.button("Test Gemini Connection"):
            test_key = new_key.strip() if new_key.strip() else _effective_api_key(ai_s)
            if not test_key:
                st.error("No Gemini API key configured yet.")
            else:
                ok, msg = ai_test_connection(model, test_key)
                if ok:
                    st.success(msg)
                else:
                    st.error(msg)
        if ai_s.get("last_error"):
            st.caption(f"Last error ({ai_s.get('last_error_at', '')}): {ai_s['last_error']}")

    with t_ann:
        with st.form("new_ann"):
            at = st.text_input("Title")
            ab = st.text_area("Message")
            pub = st.checkbox("Publish immediately", value=True)
            if st.form_submit_button("Post Announcement", type="primary") and at.strip():
                db.table("announcements").insert({"title": at.strip(), "body": ab.strip(), "is_published": pub}).execute()
                st.success("Announcement posted!")
                st.rerun()
        anns = db.table("announcements").select("*").order("created_at", desc=True).execute().data
        for a in anns:
            with st.container(border=True):
                c1, c2 = st.columns([5, 1])
                c1.markdown(f"**{a.get('title')}** ({'Published' if a.get('is_published') else 'Draft'})  \n{a.get('body')}")
                if c2.button("Delete", key=f"dann_{a['id']}", use_container_width=True):
                    db.table("announcements").delete().eq("id", a["id"]).execute()
                    st.rerun()

    with t_plat:
        plat = get_platform_settings()
        with st.form("plat_form"):
            sn = st.text_input("Site Name", value=str(plat.get("site_name", "CareerPilot AI")))
            ft = st.text_input("Footer Text", value=str(plat.get("footer_text", "Developed by Nadish")))
            ro = st.checkbox("Open Registration", value=bool(plat.get("registration_open", True)))
            if st.form_submit_button("Save Platform Settings", type="primary"):
                db.table("platform_settings").upsert({"key": "site_name", "value": json.dumps(sn)}).execute()
                db.table("platform_settings").upsert({"key": "footer_text", "value": json.dumps(ft)}).execute()
                db.table("platform_settings").upsert({"key": "registration_open", "value": json.dumps(ro)}).execute()
                st.success("Platform settings saved!")

    with t_logs:
        st.subheader("Recent Activity Logs")
        logs = db.table("user_activity_logs").select("*").order("created_at", desc=True).limit(30).execute().data
        if logs:
            st.dataframe(logs, use_container_width=True)
        else:
            st.info("No activity logs yet.")
        st.subheader("AI Usage Logs")
        alogs = db.table("ai_usage_log").select("*").order("created_at", desc=True).limit(30).execute().data
        if alogs:
            st.dataframe(alogs, use_container_width=True)
        else:
            st.info("No AI usage logs yet.")


# ---------- Main Shell ----------
def main():
    _init_state()
    if not st.session_state["user"]:
        render_auth()
        return

    user = st.session_state["user"]
    plat = get_platform_settings()
    db = get_db()

    with st.sidebar:
        if LOGO_PATH.exists():
            st.image(str(LOGO_PATH), width=72)
        st.markdown(f"### {plat.get('site_name') or 'CareerPilot AI'}")
        badge = "Demo DB" if db.is_memory else "Supabase DB"
        badge_cls = "cp-badge cp-badge-warn" if db.is_memory else "cp-badge"
        st.markdown(f'<span class="{badge_cls}">{badge}</span>', unsafe_allow_html=True)
        st.caption(f"Signed in as **{user.get('username')}** ({user.get('role', 'user')})")
        st.divider()

        nav_items = ["Dashboard", "My CVs", "CV Builder", "Import CV", "AI Assistant", "Profile"]
        if user.get("role") == "admin":
            nav_items.append("Admin")

        cur_page = st.session_state.get("page", "Dashboard")
        if cur_page not in nav_items:
            cur_page = "Dashboard"
        choice = st.radio("Navigation", nav_items, index=nav_items.index(cur_page), label_visibility="collapsed")
        if choice != cur_page:
            st.session_state["page"] = choice
            st.rerun()

        st.divider()
        if st.button("🚪 Sign Out", use_container_width=True):
            st.session_state["user"] = None
            st.session_state["active_cv_id"] = None
            st.session_state["active_conv_id"] = None
            st.rerun()
        st.caption(plat.get("footer_text") or "Developed by Nadish")

    page = st.session_state.get("page", "Dashboard")
    if page == "Dashboard":
        render_dashboard()
    elif page == "My CVs":
        render_my_cvs()
    elif page == "CV Builder":
        render_cv_builder()
    elif page == "Import CV":
        render_import_cv()
    elif page == "AI Assistant":
        render_ai_assistant()
    elif page == "Profile":
        render_profile()
    elif page == "Admin":
        render_admin()


if __name__ == "__main__":
    main()
