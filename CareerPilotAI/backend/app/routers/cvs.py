from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Response
from pydantic import BaseModel
from ..db import get_db
from ..deps import current_user, log_user
from ..services.cv_service import load_cv, save_sections
from ..services.cv_export import export_pdf, export_docx

router = APIRouter(prefix="/cvs", tags=["cvs"])


class CVIn(BaseModel):
    title: str = "Untitled CV"
    template_id: str = "modern"
    personal: dict = {}
    settings: dict = {"margin": 18}
    sections: dict = {}


def _valid_template(tid):
    if not get_db().table("cv_templates").select("id").eq("id", tid).eq("is_enabled", True).execute().data:
        raise HTTPException(422, "This template is not available")


@router.get("")
def list_cvs(user=Depends(current_user)):
    return get_db().table("cvs").select("id,title,template_id,updated_at,created_at").eq("user_id", user["id"]).order("updated_at", desc=True).execute().data


@router.post("")
def create_cv(b: CVIn, user=Depends(current_user)):
    _valid_template(b.template_id)
    cv = get_db().table("cvs").insert({"user_id": user["id"], "title": b.title, "template_id": b.template_id,
                                      "personal": b.personal, "settings": b.settings}).execute().data[0]
    save_sections(cv["id"], b.sections)
    log_user(user["id"], "cv_created", {"cv_id": cv["id"]})
    return load_cv(cv["id"], user["id"])


@router.get("/{cv_id}")
def get_cv(cv_id: str, user=Depends(current_user)):
    return load_cv(cv_id, user["id"])


@router.put("/{cv_id}")
def update_cv(cv_id: str, b: CVIn, user=Depends(current_user)):
    load_cv(cv_id, user["id"])
    _valid_template(b.template_id)
    get_db().table("cvs").update({"title": b.title, "template_id": b.template_id, "personal": b.personal,
                                  "settings": b.settings}).eq("id", cv_id).eq("user_id", user["id"]).execute()
    save_sections(cv_id, b.sections)
    log_user(user["id"], "cv_updated", {"cv_id": cv_id})
    return load_cv(cv_id, user["id"])


@router.post("/{cv_id}/duplicate")
def duplicate(cv_id: str, user=Depends(current_user)):
    cv = load_cv(cv_id, user["id"])
    new = get_db().table("cvs").insert({"user_id": user["id"], "title": cv["title"] + " (copy)", "template_id": cv["template_id"],
                                       "personal": cv["personal"], "settings": cv["settings"]}).execute().data[0]
    save_sections(new["id"], cv["sections"])
    return load_cv(new["id"], user["id"])


@router.delete("/{cv_id}")
def delete_cv(cv_id: str, user=Depends(current_user)):
    cv = load_cv(cv_id, user["id"])
    if cv.get("photo_path"):
        get_db().remove("cv-photos", cv["photo_path"])
    get_db().table("cvs").delete().eq("id", cv_id).eq("user_id", user["id"]).execute()
    log_user(user["id"], "cv_deleted", {"cv_id": cv_id})
    return {"ok": True}


@router.post("/{cv_id}/photo")
async def photo(cv_id: str, file: UploadFile = File(...), user=Depends(current_user)):
    load_cv(cv_id, user["id"])
    data = await file.read()
    if file.content_type not in ("image/png", "image/jpeg") or len(data) > 3_000_000:
        raise HTTPException(422, "Use a PNG or JPG image under 3 MB")
    path = f"{user['id']}/{cv_id}"
    get_db().upload("cv-photos", path, data, file.content_type)
    get_db().table("cvs").update({"photo_path": path}).eq("id", cv_id).execute()
    return {"photo_path": path}


@router.delete("/{cv_id}/photo")
def remove_photo(cv_id: str, user=Depends(current_user)):
    cv = load_cv(cv_id, user["id"])
    if cv.get("photo_path"):
        get_db().remove("cv-photos", cv["photo_path"])
    get_db().table("cvs").update({"photo_path": None}).eq("id", cv_id).execute()
    return {"ok": True}


def _file(cv_id, user, kind):
    cv = load_cv(cv_id, user["id"])
    photo = get_db().download("cv-photos", cv["photo_path"]) if cv.get("photo_path") else None
    name = "".join(c for c in cv["title"] if c.isalnum() or c in " _-").strip() or "cv"
    if kind == "pdf":
        return Response(export_pdf(cv, photo), media_type="application/pdf", headers={"Content-Disposition": f'attachment; filename="{name}.pdf"'})
    return Response(export_docx(cv, photo), media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                    headers={"Content-Disposition": f'attachment; filename="{name}.docx"'})


@router.get("/{cv_id}/export/pdf")
def pdf(cv_id: str, user=Depends(current_user)):
    return _file(cv_id, user, "pdf")


@router.get("/{cv_id}/export/docx")
def docx(cv_id: str, user=Depends(current_user)):
    return _file(cv_id, user, "docx")
