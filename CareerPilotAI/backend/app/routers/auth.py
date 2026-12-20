import re, time
from datetime import datetime, timedelta, timezone
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File
from pydantic import BaseModel, Field
from ..db import get_db
from ..deps import current_user, public_user, log_user
from ..security import hash_password, verify_password, create_token, new_reset_token, hash_reset

router = APIRouter(prefix="/auth", tags=["auth"])
USERNAME_RE = re.compile(r"^[A-Za-z0-9_.-]{3,40}$")
_attempts: dict[str, list[float]] = {}


def _check_pw(pw: str):
    if len(pw) < 8 or not re.search(r"[A-Za-z]", pw) or not re.search(r"\d", pw):
        raise HTTPException(422, "Password must be at least 8 characters and include a letter and a number")


def _throttle(key: str):
    now = time.time()
    hits = [t for t in _attempts.get(key, []) if now - t < 900]
    if len(hits) >= 8:
        raise HTTPException(429, "Too many attempts. Try again in 15 minutes.")
    hits.append(now); _attempts[key] = hits


class Register(BaseModel):
    username: str
    password: str
    full_name: str = ""
    email: str = ""


class Login(BaseModel):
    username: str
    password: str


@router.post("/register")
def register(b: Register):
    db = get_db()
    ps = db.table("platform_settings").select("value").eq("key", "registration_open").execute().data
    if ps and ps[0]["value"] is False:
        raise HTTPException(403, "Registration is currently closed")
    if not USERNAME_RE.match(b.username):
        raise HTTPException(422, "Username must be 3-40 characters: letters, numbers, . _ -")
    _check_pw(b.password)
    if db.table("profiles").select("id").ilike("username", b.username).execute().data:
        raise HTTPException(409, "Username is already taken")
    u = db.table("profiles").insert({"username": b.username, "password_hash": hash_password(b.password),
                                     "full_name": b.full_name, "email": b.email}).execute().data[0]
    db.table("user_roles").insert({"user_id": u["id"], "role": "user"}).execute()
    log_user(u["id"], "register")
    u["role"] = "user"
    return {"token": create_token(u["id"], "user"), "user": public_user(u)}


@router.post("/login")
def login(b: Login):
    _throttle(b.username.lower())
    db = get_db()
    rows = db.table("profiles").select("*").ilike("username", b.username).execute().data
    rows = [r for r in rows if r["username"].lower() == b.username.lower()]
    if not rows or not verify_password(b.password, rows[0]["password_hash"]):
        raise HTTPException(401, "Incorrect username or password")
    u = rows[0]
    if not u["is_active"]:
        raise HTTPException(403, "This account has been deactivated. Contact the administrator.")
    r = db.table("user_roles").select("role").eq("user_id", u["id"]).execute().data
    u["role"] = r[0]["role"] if r else "user"
    db.table("profiles").update({"last_login_at": datetime.now(timezone.utc).isoformat()}).eq("id", u["id"]).execute()
    _attempts.pop(b.username.lower(), None)
    log_user(u["id"], "login")
    return {"token": create_token(u["id"], u["role"]), "user": public_user(u)}


@router.get("/me")
def me(user=Depends(current_user)):
    return public_user(user)


class ProfileUpdate(BaseModel):
    full_name: str | None = None
    email: str | None = None
    phone: str | None = None
    headline: str | None = None
    bio: str | None = None


@router.patch("/me")
def update_me(b: ProfileUpdate, user=Depends(current_user)):
    data = {k: v for k, v in b.model_dump().items() if v is not None}
    if data:
        get_db().table("profiles").update(data).eq("id", user["id"]).execute()
    log_user(user["id"], "profile_update")
    return public_user({**user, **data})


class Credentials(BaseModel):
    current_password: str
    new_username: str | None = None
    new_password: str | None = Field(default=None)


@router.post("/credentials")
def change_credentials(b: Credentials, user=Depends(current_user)):
    if not verify_password(b.current_password, user["password_hash"]):
        raise HTTPException(403, "Current password is incorrect")
    db, upd = get_db(), {}
    if b.new_username and b.new_username != user["username"]:
        if not USERNAME_RE.match(b.new_username):
            raise HTTPException(422, "Invalid username format")
        other = [r for r in db.table("profiles").select("id,username").ilike("username", b.new_username).execute().data
                 if r["username"].lower() == b.new_username.lower() and r["id"] != user["id"]]
        if other:
            raise HTTPException(409, "Username is already taken")
        upd["username"] = b.new_username
    if b.new_password:
        _check_pw(b.new_password)
        upd["password_hash"] = hash_password(b.new_password)
    if upd:
        db.table("profiles").update(upd).eq("id", user["id"]).execute()
        log_user(user["id"], "credentials_changed", {"fields": list(upd.keys())})
    return {"ok": True}


@router.post("/avatar")
async def upload_avatar(file: UploadFile = File(...), user=Depends(current_user)):
    data = await file.read()
    if file.content_type not in ("image/png", "image/jpeg", "image/webp") or len(data) > 3_000_000:
        raise HTTPException(422, "Use a PNG, JPG or WebP image under 3 MB")
    path = f"{user['id']}/avatar"
    get_db().upload("avatars", path, data, file.content_type)
    get_db().table("profiles").update({"avatar_path": path}).eq("id", user["id"]).execute()
    return {"avatar_path": path}


class Forgot(BaseModel):
    username: str


@router.post("/forgot")
def forgot(b: Forgot):
    """No email service is required: this records a request the admin sees, who issues a one-time reset link."""
    _throttle("forgot:" + b.username.lower())
    rows = [r for r in get_db().table("profiles").select("id,username").ilike("username", b.username).execute().data
            if r["username"].lower() == b.username.lower()]
    if rows:
        log_user(rows[0]["id"], "password_reset_requested")
    return {"message": "If the account exists, the administrator has been notified and will send you a reset link."}


class Reset(BaseModel):
    token: str
    new_password: str


@router.post("/reset")
def reset(b: Reset):
    _check_pw(b.new_password)
    db = get_db()
    rows = db.table("profiles").select("*").eq("reset_token_hash", hash_reset(b.token)).execute().data
    if not rows or datetime.fromisoformat(rows[0]["reset_token_expires"].replace("Z", "+00:00")) < datetime.now(timezone.utc):
        raise HTTPException(400, "This reset link is invalid or has expired")
    db.table("profiles").update({"password_hash": hash_password(b.new_password), "reset_token_hash": None,
                                 "reset_token_expires": None}).eq("id", rows[0]["id"]).execute()
    log_user(rows[0]["id"], "password_reset_completed")
    return {"ok": True}
