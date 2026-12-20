from datetime import datetime, timedelta, timezone
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Response
from pydantic import BaseModel
from ..db import get_db
from ..deps import require_admin, public_user, log_admin
from ..security import new_reset_token, encrypt
from ..services import ai_service
from ..services.cv_service import load_cv
from ..services.cv_export import export_pdf

router = APIRouter(prefix="/admin", tags=["admin"], dependencies=[Depends(require_admin)])


def _user(uid):
    r = get_db().table("profiles").select("*").eq("id", uid).execute().data
    if not r:
        raise HTTPException(404, "User not found")
    role = get_db().table("user_roles").select("role").eq("user_id", uid).execute().data
    r[0]["role"] = role[0]["role"] if role else "user"
    return r[0]


@router.get("/stats")
def stats():
    db = get_db()
    c = lambda t, **f: (lambda q: q.execute().count)(__import__("functools").reduce(lambda q, kv: q.eq(*kv), f.items(), db.table(t).select("id", count=True)))
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    ai = ai_service.get_settings_row()
    return {"users": c("profiles"), "active_users": c("profiles", is_active=True), "cvs": c("cvs"),
            "documents": c("uploaded_documents"), "conversations": c("ai_conversations"), "messages": c("ai_messages"),
            "ai_requests": ai.get("total_requests", 0), "ai_errors": ai.get("total_errors", 0),
            "logins_today": db.table("user_activity_logs").select("id", count=True).eq("action", "login").gte("created_at", today).execute().count}


@router.get("/users")
def users(q: str = ""):
    qq = get_db().table("profiles").select("id,username,full_name,email,is_active,created_at,last_login_at").order("created_at", desc=True)
    if q:
        qq = qq.ilike("username", f"%{q}%")
    rows = qq.execute().data
    if q:  # also match name / email
        seen = {r["id"] for r in rows}
        for col in ("full_name", "email"):
            rows += [r for r in get_db().table("profiles").select("id,username,full_name,email,is_active,created_at,last_login_at").ilike(col, f"%{q}%").execute().data if r["id"] not in seen]
    roles = {r["user_id"]: r["role"] for r in get_db().table("user_roles").select("*").execute().data}
    for r in rows:
        r["role"] = roles.get(r["id"], "user")
    return rows


@router.get("/users/{uid}")
def user_detail(uid: str):
    u, db = _user(uid), get_db()
    return {"profile": public_user(u),
            "cvs": db.table("cvs").select("id,title,template_id,updated_at").eq("user_id", uid).order("updated_at", desc=True).execute().data,
            "documents": db.table("uploaded_documents").select("id,filename,status,size_bytes,created_at").eq("user_id", uid).execute().data,
            "conversations": db.table("ai_conversations").select("*").eq("user_id", uid).order("updated_at", desc=True).execute().data}


class UserPatch(BaseModel):
    is_active: bool | None = None
    role: str | None = None


@router.patch("/users/{uid}")
def patch_user(uid: str, b: UserPatch, admin=Depends(require_admin)):
    _user(uid)
    if uid == admin["id"] and (b.is_active is False or (b.role and b.role != "admin")):
        raise HTTPException(400, "You cannot deactivate or demote your own account")
    if b.is_active is not None:
        get_db().table("profiles").update({"is_active": b.is_active}).eq("id", uid).execute()
        log_admin(admin["id"], "user_activated" if b.is_active else "user_deactivated", uid)
    if b.role in ("user", "admin"):
        get_db().table("user_roles").update({"role": b.role}).eq("user_id", uid).execute()
        log_admin(admin["id"], "role_changed", uid, {"role": b.role})
    return public_user(_user(uid))


@router.delete("/users/{uid}")
def delete_user(uid: str, admin=Depends(require_admin)):
    u = _user(uid)
    if uid == admin["id"]:
        raise HTTPException(400, "You cannot delete your own account here")
    db = get_db()
    for d in db.table("uploaded_documents").select("storage_path").eq("user_id", uid).execute().data:
        db.remove("documents", d["storage_path"])
    for c in db.table("cvs").select("photo_path").eq("user_id", uid).execute().data:
        if c.get("photo_path"): db.remove("cv-photos", c["photo_path"])
    if u.get("avatar_path"): db.remove("avatars", u["avatar_path"])
    db.table("profiles").delete().eq("id", uid).execute()  # FK cascade removes all user data
    log_admin(admin["id"], "user_deleted", uid, {"username": u["username"]})
    return {"ok": True}


@router.post("/users/{uid}/reset-link")
def reset_link(uid: str, admin=Depends(require_admin)):
    _user(uid)
    raw, h = new_reset_token()
    exp = datetime.now(timezone.utc) + timedelta(hours=1)
    get_db().table("profiles").update({"reset_token_hash": h, "reset_token_expires": exp.isoformat()}).eq("id", uid).execute()
    log_admin(admin["id"], "reset_link_issued", uid)
    return {"token": raw, "expires_at": exp.isoformat(), "path": f"/reset-password?token={raw}"}


@router.get("/cvs/{cv_id}")
def view_cv(cv_id: str):
    return load_cv(cv_id)


@router.get("/cvs/{cv_id}/pdf")
def view_cv_pdf(cv_id: str):
    cv = load_cv(cv_id)
    photo = get_db().download("cv-photos", cv["photo_path"]) if cv.get("photo_path") else None
    return Response(export_pdf(cv, photo), media_type="application/pdf")


@router.delete("/cvs/{cv_id}")
def del_cv(cv_id: str, admin=Depends(require_admin)):
    load_cv(cv_id)
    get_db().table("cvs").delete().eq("id", cv_id).execute()
    log_admin(admin["id"], "cv_deleted", cv_id)
    return {"ok": True}


@router.get("/documents/{doc_id}/download")
def dl_doc(doc_id: str):
    d = get_db().table("uploaded_documents").select("*").eq("id", doc_id).execute().data
    if not d:
        raise HTTPException(404, "Not found")
    data = get_db().download("documents", d[0]["storage_path"])
    if data is None:
        raise HTTPException(404, "File missing from storage")
    return Response(data, media_type=d[0].get("mime_type") or "application/octet-stream",
                    headers={"Content-Disposition": f'attachment; filename="{d[0]["filename"]}"'})


@router.delete("/documents/{doc_id}")
def del_doc(doc_id: str, admin=Depends(require_admin)):
    d = get_db().table("uploaded_documents").select("*").eq("id", doc_id).execute().data
    if not d:
        raise HTTPException(404, "Not found")
    get_db().remove("documents", d[0]["storage_path"])
    get_db().table("uploaded_documents").delete().eq("id", doc_id).execute()
    log_admin(admin["id"], "document_deleted", doc_id)
    return {"ok": True}


@router.get("/conversations/{cid}")
def view_conv(cid: str):
    c = get_db().table("ai_conversations").select("*").eq("id", cid).execute().data
    if not c:
        raise HTTPException(404, "Not found")
    c[0]["messages"] = get_db().table("ai_messages").select("*").eq("conversation_id", cid).order("created_at").execute().data
    return c[0]


@router.delete("/conversations/{cid}")
def del_conv(cid: str, admin=Depends(require_admin)):
    get_db().table("ai_conversations").delete().eq("id", cid).execute()
    log_admin(admin["id"], "conversation_deleted", cid)
    return {"ok": True}


@router.delete("/messages/{mid}")
def del_msg(mid: str, admin=Depends(require_admin)):
    get_db().table("ai_messages").delete().eq("id", mid).execute()
    log_admin(admin["id"], "message_deleted", mid)
    return {"ok": True}


# ---- templates ----
class TemplatePatch(BaseModel):
    name: str | None = None
    description: str | None = None
    accent_color: str | None = None
    is_enabled: bool | None = None


@router.get("/templates")
def a_templates():
    return get_db().table("cv_templates").select("*").order("sort_order").execute().data


@router.patch("/templates/{tid}")
def patch_template(tid: str, b: TemplatePatch, admin=Depends(require_admin)):
    data = {k: v for k, v in b.model_dump().items() if v is not None}
    r = get_db().table("cv_templates").update(data).eq("id", tid).execute().data
    if not r:
        raise HTTPException(404, "Template not found")
    log_admin(admin["id"], "template_updated", tid, data)
    return r[0]


# ---- platform settings & branding ----
@router.get("/settings")
def get_settings():
    return {r["key"]: r["value"] for r in get_db().table("platform_settings").select("*").execute().data}


class SettingsIn(BaseModel):
    site_name: str | None = None
    footer_text: str | None = None
    registration_open: bool | None = None


@router.put("/settings")
def put_settings(b: SettingsIn, admin=Depends(require_admin)):
    for k, v in b.model_dump().items():
        if v is not None:
            get_db().table("platform_settings").upsert({"key": k, "value": v}).execute()
    log_admin(admin["id"], "settings_updated", None, b.model_dump(exclude_none=True))
    return get_settings()


@router.post("/branding/logo")
async def upload_logo(file: UploadFile = File(...), admin=Depends(require_admin)):
    data = await file.read()
    if file.content_type not in ("image/png", "image/jpeg", "image/webp") or len(data) > 3_000_000:
        raise HTTPException(422, "Use a PNG, JPG or WebP image under 3 MB")
    get_db().upload("branding", "business-logo", data, file.content_type)
    get_db().table("platform_settings").upsert({"key": "business_logo_path", "value": "business-logo"}).execute()
    log_admin(admin["id"], "business_logo_changed")
    return {"ok": True}


# ---- AI settings ----
class AIIn(BaseModel):
    provider: str | None = None
    model: str | None = None
    api_key: str | None = None
    enabled: bool | None = None
    system_instructions: str | None = None
    daily_limit_per_user: int | None = None


def _ai_public(s):
    return {**{k: s.get(k) for k in ("provider", "model", "enabled", "system_instructions", "daily_limit_per_user",
            "last_error", "last_error_at", "total_requests", "total_errors")}, "has_api_key": bool(s.get("api_key_encrypted"))}


@router.get("/ai")
def get_ai():
    return _ai_public(ai_service.get_settings_row())


@router.put("/ai")
def put_ai(b: AIIn, admin=Depends(require_admin)):
    d = b.model_dump(exclude_none=True)
    if d.get("provider", "gemini") != "gemini":
        raise HTTPException(422, "Only the Gemini provider is currently supported")
    key = d.pop("api_key", None)
    if key:
        d["api_key_encrypted"] = encrypt(key.strip())
    if d.get("enabled") and not (key or ai_service.get_settings_row().get("api_key_encrypted")):
        raise HTTPException(422, "Add an API key before enabling AI")
    get_db().table("ai_settings").update(d).eq("id", 1).execute()
    log_admin(admin["id"], "ai_settings_updated", None, {k: v for k, v in d.items() if k != "api_key_encrypted"} | ({"api_key": "changed"} if key else {}))
    return _ai_public(ai_service.get_settings_row())


class AITest(BaseModel):
    api_key: str | None = None
    model: str | None = None


@router.post("/ai/test")
def test_ai(b: AITest):
    from ..security import decrypt
    s = ai_service.get_settings_row()
    key = b.api_key or (decrypt(s["api_key_encrypted"]) if s.get("api_key_encrypted") else "")
    if not key:
        raise HTTPException(422, "No API key to test")
    ok, msg = ai_service.test_connection(b.model or s["model"], key)
    return {"ok": ok, "message": msg}


@router.get("/ai/usage")
def ai_usage():
    return get_db().table("ai_usage_log").select("*").order("created_at", desc=True).limit(100).execute().data


# ---- announcements ----
class Ann(BaseModel):
    title: str
    body: str
    is_published: bool = False


@router.get("/announcements")
def list_ann():
    return get_db().table("announcements").select("*").order("created_at", desc=True).execute().data


@router.post("/announcements")
def create_ann(b: Ann, admin=Depends(require_admin)):
    r = get_db().table("announcements").insert({**b.model_dump(), "created_by": admin["id"]}).execute().data[0]
    log_admin(admin["id"], "announcement_created", r["id"])
    return r


@router.put("/announcements/{aid}")
def edit_ann(aid: str, b: Ann, admin=Depends(require_admin)):
    r = get_db().table("announcements").update(b.model_dump()).eq("id", aid).execute().data
    if not r:
        raise HTTPException(404, "Not found")
    log_admin(admin["id"], "announcement_updated", aid)
    return r[0]


@router.delete("/announcements/{aid}")
def del_ann(aid: str, admin=Depends(require_admin)):
    get_db().table("announcements").delete().eq("id", aid).execute()
    log_admin(admin["id"], "announcement_deleted", aid)
    return {"ok": True}


# ---- logs ----
@router.get("/logs/admin")
def admin_logs():
    return get_db().table("admin_activity_logs").select("*").order("created_at", desc=True).limit(200).execute().data


@router.get("/logs/users")
def user_logs():
    return get_db().table("user_activity_logs").select("*").order("created_at", desc=True).limit(200).execute().data
