from fastapi import Depends, HTTPException, Header
from .db import get_db
from .security import decode_token


def current_user(authorization: str = Header(default="")):
    if not authorization.lower().startswith("bearer "):
        raise HTTPException(401, "Not authenticated")
    try:
        claims = decode_token(authorization[7:])
    except Exception:
        raise HTTPException(401, "Invalid or expired session")
    db = get_db()
    rows = db.table("profiles").select("*").eq("id", claims["sub"]).execute().data
    if not rows:
        raise HTTPException(401, "Account not found")
    user = rows[0]
    if not user.get("is_active", True):
        raise HTTPException(403, "Account is deactivated")
    role = db.table("user_roles").select("role").eq("user_id", user["id"]).execute().data
    user["role"] = role[0]["role"] if role else "user"
    return user


def require_admin(user=Depends(current_user)):
    if user["role"] != "admin":
        raise HTTPException(403, "Admin access required")
    return user


def public_user(u: dict) -> dict:
    return {k: u.get(k) for k in ("id", "username", "full_name", "email", "phone", "headline", "bio",
                                  "avatar_path", "is_active", "role", "created_at", "last_login_at")}


def log_user(user_id, action, details=None):
    get_db().table("user_activity_logs").insert({"user_id": user_id, "action": action, "details": details or {}}).execute()


def log_admin(admin_id, action, target=None, details=None):
    get_db().table("admin_activity_logs").insert(
        {"admin_id": admin_id, "action": action, "target": target, "details": details or {}}).execute()
