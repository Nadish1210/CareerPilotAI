from fastapi import APIRouter, Depends, HTTPException, Response
from ..db import get_db
from ..deps import current_user

router = APIRouter(tags=["public"])


@router.get("/public/announcements")
def announcements():
    return get_db().table("announcements").select("id,title,body,created_at").eq("is_published", True).order("created_at", desc=True).execute().data


@router.get("/public/settings")
def settings():
    rows = get_db().table("platform_settings").select("*").execute().data
    s = {r["key"]: r["value"] for r in rows}
    return {"site_name": s.get("site_name", "CareerPilot AI"), "footer_text": s.get("footer_text", "Developed by Nadish"),
            "registration_open": s.get("registration_open", True), "has_business_logo": bool(s.get("business_logo_path"))}


@router.get("/public/business-logo")
def business_logo():
    rows = get_db().table("platform_settings").select("value").eq("key", "business_logo_path").execute().data
    path = rows[0]["value"] if rows else None
    data = get_db().download("branding", path) if path else None
    if not data:
        raise HTTPException(404, "No business logo")
    return Response(data, media_type="image/png")


@router.get("/templates")
def templates(user=Depends(current_user)):
    return get_db().table("cv_templates").select("*").eq("is_enabled", True).order("sort_order").execute().data


@router.get("/files/{bucket}/{owner}/{name}")
def get_file(bucket: str, owner: str, name: str, user=Depends(current_user)):
    if bucket not in ("avatars", "cv-photos"):
        raise HTTPException(404, "Not found")
    if owner != user["id"] and user["role"] != "admin":
        raise HTTPException(403, "Forbidden")
    data = get_db().download(bucket, f"{owner}/{name}")
    if not data:
        raise HTTPException(404, "Not found")
    return Response(data, media_type="image/jpeg", headers={"Cache-Control": "private, max-age=60"})
