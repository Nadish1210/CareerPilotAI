"""Gemini integration with server-side tool/function calling (Streamlit-friendly, no FastAPI)."""
import json
from datetime import datetime, timezone
import httpx
from .config import get_settings
from .db import get_db
from .security import decrypt
from .cv_service import load_cv, cv_to_text

GEMINI = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"

TOOLS = [
    {
        "functionDeclarations": [
            {
                "name": "list_my_cvs",
                "description": "List the logged-in user's saved CVs (id, title, template).",
            },
            {
                "name": "get_my_cv",
                "description": "Get the full content of one of the user's CVs. If cv_id is omitted the most recently updated CV is returned.",
                "parameters": {"type": "object", "properties": {"cv_id": {"type": "string"}}},
            },
            {
                "name": "get_my_profile",
                "description": "Get the user's account profile (name, headline, bio).",
            },
        ]
    }
]


def get_settings_row() -> dict:
    try:
        rows = get_db().table("ai_settings").select("*").eq("id", 1).execute().data
        return rows[0] if rows else {}
    except Exception:
        return {}


def _effective_api_key(s: dict) -> str:
    if s.get("api_key_encrypted"):
        try:
            return decrypt(s["api_key_encrypted"])
        except Exception:
            pass
    return get_settings().gemini_api_key


def _log(user_id, kind, ok, err=None):
    db = get_db()
    try:
        db.table("ai_usage_log").insert(
            {"user_id": user_id, "kind": kind, "success": ok, "error": (err or "")[:500] or None}
        ).execute()
        s = get_settings_row()
        upd = {"total_requests": (s.get("total_requests") or 0) + 1}
        if not ok:
            upd.update(
                total_errors=(s.get("total_errors") or 0) + 1,
                last_error=(err or "")[:500],
                last_error_at=datetime.now(timezone.utc).isoformat(),
            )
        db.table("ai_settings").update(upd).eq("id", 1).execute()
    except Exception:
        pass


def _check_ready(user_id):
    s = get_settings_row()
    key = _effective_api_key(s)
    enabled = s.get("enabled") or bool(get_settings().gemini_api_key)
    if not enabled or not key:
        raise RuntimeError(
            "AI is not enabled yet. Add GEMINI_API_KEY in Streamlit Secrets or enable it in Admin → AI Settings."
        )
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    used = (
        get_db()
        .table("ai_usage_log")
        .select("id", count=True)
        .eq("user_id", user_id)
        .gte("created_at", today)
        .execute()
        .count
        or 0
    )
    if used >= (s.get("daily_limit_per_user") or 50):
        raise RuntimeError("Daily AI usage limit reached. Try again tomorrow.")
    return s, key


def _call(model: str, key: str, body: dict):
    r = httpx.post(GEMINI.format(model=model), json=body, headers={"x-goog-api-key": key}, timeout=60)
    if r.status_code >= 300:
        raise RuntimeError(f"Gemini {r.status_code}: {r.text[:300]}")
    return r.json()


def _run_tool(name, args, user_id):
    db = get_db()
    if name == "list_my_cvs":
        rows = (
            db.table("cvs")
            .select("id,title,template_id,updated_at")
            .eq("user_id", user_id)
            .order("updated_at", desc=True)
            .execute()
            .data
        )
        return {"cvs": rows}
    if name == "get_my_cv":
        cid = args.get("cv_id")
        if not cid:
            rows = (
                db.table("cvs")
                .select("id")
                .eq("user_id", user_id)
                .order("updated_at", desc=True)
                .limit(1)
                .execute()
                .data
            )
            if not rows:
                return {"error": "The user has no saved CV yet."}
            cid = rows[0]["id"]
        try:
            return {"cv": cv_to_text(load_cv(cid, user_id))}
        except ValueError:
            return {"error": "CV not found"}
    if name == "get_my_profile":
        r = db.table("profiles").select("full_name,headline,bio,email").eq("id", user_id).execute().data
        return r[0] if r else {}
    return {"error": "unknown tool"}


def chat(user_id: str, history: list[dict], message: str) -> str:
    s, key = _check_ready(user_id)
    model = s.get("model") or get_settings().gemini_model or "gemini-3.5-flash-lite"
    sys_inst = s.get("system_instructions") or "You are CareerPilot AI, a helpful career coach and CV expert."
    contents = [
        {"role": "user" if m["role"] == "user" else "model", "parts": [{"text": m["content"]}]}
        for m in history
        if m["role"] in ("user", "assistant")
    ]
    contents.append({"role": "user", "parts": [{"text": message}]})
    body = {"systemInstruction": {"parts": [{"text": sys_inst}]}, "contents": contents, "tools": TOOLS}
    try:
        for _ in range(5):
            data = _call(model, key, body)
            cand = (data.get("candidates") or [{}])[0].get("content", {})
            parts = cand.get("parts", [])
            calls = [p["functionCall"] for p in parts if "functionCall" in p]
            if not calls:
                text = "".join(p.get("text", "") for p in parts).strip()
                _log(user_id, "chat", True)
                return text or "I could not produce an answer. Please rephrase your question."
            contents.append({"role": "model", "parts": parts})
            contents.append(
                {
                    "role": "user",
                    "parts": [
                        {
                            "functionResponse": {
                                "name": c["name"],
                                "response": _run_tool(c["name"], c.get("args", {}), user_id),
                            }
                        }
                        for c in calls
                    ],
                }
            )
        raise RuntimeError("Too many tool-call rounds")
    except Exception as e:
        _log(user_id, "chat", False, str(e))
        raise RuntimeError(f"AI request failed: {str(e)[:220]}")


def generate_json(user_id: str, prompt: str) -> dict:
    s, key = _check_ready(user_id)
    model = s.get("model") or get_settings().gemini_model or "gemini-3.5-flash-lite"
    try:
        data = _call(
            model,
            key,
            {
                "contents": [{"role": "user", "parts": [{"text": prompt}]}],
                "generationConfig": {"responseMimeType": "application/json", "temperature": 0.1},
            },
        )
        text = "".join(p.get("text", "") for p in data["candidates"][0]["content"]["parts"])
        _log(user_id, "parse", True)
        return json.loads(text)
    except Exception as e:
        _log(user_id, "parse", False, str(e))
        raise RuntimeError(f"AI parsing failed: {str(e)[:220]}")


def test_connection(model: str, api_key: str) -> tuple[bool, str]:
    try:
        r = httpx.post(
            GEMINI.format(model=model),
            headers={"x-goog-api-key": api_key},
            timeout=30,
            json={"contents": [{"role": "user", "parts": [{"text": "Reply with the single word OK"}]}]},
        )
        if r.status_code >= 300:
            return False, f"{r.status_code}: {r.text[:200]}"
        return True, "Connection successful"
    except Exception as e:
        return False, str(e)[:200]
