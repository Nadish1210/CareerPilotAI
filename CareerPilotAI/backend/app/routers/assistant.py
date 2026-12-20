from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from ..db import get_db
from ..deps import current_user, log_user
from ..services import ai_service

router = APIRouter(prefix="/assistant", tags=["assistant"])


def _conv(cid, uid):
    r = get_db().table("ai_conversations").select("*").eq("id", cid).eq("user_id", uid).execute().data
    if not r:
        raise HTTPException(404, "Conversation not found")
    return r[0]


@router.get("/status")
def status(user=Depends(current_user)):
    s = ai_service.get_settings_row()
    return {"enabled": bool(s.get("enabled") and s.get("api_key_encrypted"))}


@router.get("/conversations")
def conversations(user=Depends(current_user)):
    return get_db().table("ai_conversations").select("*").eq("user_id", user["id"]).order("updated_at", desc=True).execute().data


@router.post("/conversations")
def new_conv(user=Depends(current_user)):
    return get_db().table("ai_conversations").insert({"user_id": user["id"], "title": "New conversation"}).execute().data[0]


@router.get("/conversations/{cid}")
def messages(cid: str, user=Depends(current_user)):
    c = _conv(cid, user["id"])
    c["messages"] = get_db().table("ai_messages").select("*").eq("conversation_id", cid).order("created_at").execute().data
    return c


class Rename(BaseModel):
    title: str


@router.patch("/conversations/{cid}")
def rename(cid: str, b: Rename, user=Depends(current_user)):
    _conv(cid, user["id"])
    return get_db().table("ai_conversations").update({"title": b.title[:80]}).eq("id", cid).execute().data[0]


@router.delete("/conversations/{cid}")
def delete_conv(cid: str, user=Depends(current_user)):
    _conv(cid, user["id"])
    get_db().table("ai_conversations").delete().eq("id", cid).execute()
    return {"ok": True}


class Msg(BaseModel):
    message: str


@router.post("/conversations/{cid}/messages")
def send(cid: str, b: Msg, user=Depends(current_user)):
    c = _conv(cid, user["id"])
    text = b.message.strip()
    if not text or len(text) > 4000:
        raise HTTPException(422, "Message must be 1-4000 characters")
    db = get_db()
    hist = db.table("ai_messages").select("role,content").eq("conversation_id", cid).order("created_at").execute().data[-20:]
    reply = ai_service.chat(user["id"], hist, text)  # raises if AI is off / limit reached; nothing saved then
    db.table("ai_messages").insert([{"conversation_id": cid, "user_id": user["id"], "role": "user", "content": text},
                                    {"conversation_id": cid, "user_id": user["id"], "role": "assistant", "content": reply}]).execute()
    upd = {"title": text[:60]} if c["title"] == "New conversation" else {}
    db.table("ai_conversations").update(upd or {"title": c["title"]}).eq("id", cid).execute()
    log_user(user["id"], "ai_message")
    return {"reply": reply, "title": upd.get("title", c["title"])}


QUICK = {"analyze_cv": "Analyze my CV: strengths, weaknesses, and concrete improvements.",
         "careers": "Based on my CV, suggest suitable career paths and roles.",
         "skills_gap": "Do a skills gap analysis for my CV against my target role and list what to learn.",
         "summary": "Rewrite my professional summary to be stronger and more specific.",
         "interview": "Prepare me for interviews: likely questions for my background with sample answers."}


@router.post("/analysis/{kind}")
def analysis(kind: str, user=Depends(current_user)):
    """One-click Career Analysis; saved as a conversation so it also appears in Chat History."""
    if kind not in QUICK:
        raise HTTPException(404, "Unknown analysis type")
    db = get_db()
    c = db.table("ai_conversations").insert({"user_id": user["id"], "title": QUICK[kind][:60]}).execute().data[0]
    reply = ai_service.chat(user["id"], [], QUICK[kind])
    db.table("ai_messages").insert([{"conversation_id": c["id"], "user_id": user["id"], "role": "user", "content": QUICK[kind]},
                                    {"conversation_id": c["id"], "user_id": user["id"], "role": "assistant", "content": reply}]).execute()
    return {"conversation_id": c["id"], "reply": reply}
