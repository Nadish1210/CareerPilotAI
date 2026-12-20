import uuid
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File
from pydantic import BaseModel
from ..config import get_settings
from ..db import get_db
from ..deps import current_user, log_user
from ..services import cv_parser, ai_service
from ..services.cv_service import save_sections

router = APIRouter(prefix="/imports", tags=["import"])


@router.post("")
async def upload(file: UploadFile = File(...), user=Depends(current_user)):
    data = await file.read()
    if len(data) > get_settings().max_upload_mb * 1024 * 1024:
        raise HTTPException(413, "File is too large")
    fname = file.filename or "cv"
    try:
        text = cv_parser.extract_text(fname, data)
    except ValueError as e:
        raise HTTPException(422, str(e))
    except Exception:
        raise HTTPException(422, "Could not read this file. Make sure it is a valid, non-encrypted PDF or DOCX.")
    if len(text) < 30:
        raise HTTPException(422, "No readable text found (scanned PDFs are not supported).")
    path = f"{user['id']}/{uuid.uuid4()}-{fname.replace('/', '_')}"
    get_db().upload("documents", path, data, file.content_type or "application/octet-stream")
    parsed, used_ai = None, False
    try:
        parsed = ai_service.generate_json(user["id"], cv_parser.PROMPT + text[:20000])
        used_ai = True
    except HTTPException:
        parsed = cv_parser.heuristic_parse(text)
    doc = get_db().table("uploaded_documents").insert({"user_id": user["id"], "filename": fname, "storage_path": path,
        "mime_type": file.content_type, "size_bytes": len(data), "extracted_text": text, "parsed_data": parsed,
        "status": "parsed"}).execute().data[0]
    log_user(user["id"], "cv_import_uploaded", {"doc_id": doc["id"], "ai": used_ai})
    return {"document_id": doc["id"], "parsed": parsed, "used_ai": used_ai}


@router.get("")
def list_docs(user=Depends(current_user)):
    return get_db().table("uploaded_documents").select("id,filename,status,size_bytes,created_at").eq("user_id", user["id"]).order("created_at", desc=True).execute().data


class Approve(BaseModel):
    title: str = "Imported CV"
    template_id: str = "modern"
    personal: dict
    sections: dict


@router.post("/{doc_id}/approve")
def approve(doc_id: str, b: Approve, user=Depends(current_user)):
    db = get_db()
    d = db.table("uploaded_documents").select("id").eq("id", doc_id).eq("user_id", user["id"]).execute().data
    if not d:
        raise HTTPException(404, "Document not found")
    cv = db.table("cvs").insert({"user_id": user["id"], "title": b.title, "template_id": b.template_id, "personal": b.personal}).execute().data[0]
    save_sections(cv["id"], b.sections)
    db.table("uploaded_documents").update({"status": "approved"}).eq("id", doc_id).execute()
    log_user(user["id"], "cv_import_approved", {"cv_id": cv["id"]})
    return {"cv_id": cv["id"]}


@router.delete("/{doc_id}")
def delete_doc(doc_id: str, user=Depends(current_user)):
    d = get_db().table("uploaded_documents").select("*").eq("id", doc_id).eq("user_id", user["id"]).execute().data
    if not d:
        raise HTTPException(404, "Document not found")
    get_db().remove("documents", d[0]["storage_path"])
    get_db().table("uploaded_documents").delete().eq("id", doc_id).execute()
    return {"ok": True}
