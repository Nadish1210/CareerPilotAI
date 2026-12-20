"""Supabase PostgREST/Storage client plus an auto-seeded in-memory fallback for Streamlit Cloud."""
import json
import uuid
from datetime import datetime, timezone
from types import SimpleNamespace
import httpx
from .config import get_settings
from .security import hash_password, encrypt


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


DEFAULT_TEMPLATES = [
    {"id": "modern", "name": "Modern Professional", "description": "Clean layout with emerald accents", "accent_color": "#10b981", "sort_order": 1, "is_active": True},
    {"id": "corporate", "name": "Corporate", "description": "Classic navy header, conservative structure", "accent_color": "#1e3a8a", "sort_order": 2, "is_active": True},
    {"id": "minimalist", "name": "Minimalist", "description": "Clean typography, lots of white space", "accent_color": "#334155", "sort_order": 3, "is_active": True},
    {"id": "executive", "name": "Executive", "description": "Serif headings, authoritative tone", "accent_color": "#7c2d12", "sort_order": 4, "is_active": True},
    {"id": "creative", "name": "Creative", "description": "Bold colour header for design roles", "accent_color": "#0d9488", "sort_order": 5, "is_active": True},
    {"id": "ats", "name": "ATS-Friendly", "description": "Single column, plain text, no graphics", "accent_color": "#000000", "sort_order": 6, "is_active": True},
]

DEFAULT_SYSTEM_INSTRUCTIONS = (
    "You are CareerPilot AI, an expert career coach and CV reviewer. "
    "Use the provided tools (list_my_cvs, get_my_cv, get_my_profile) whenever the user asks about their own CV or profile. "
    "Give concise, actionable, honest advice without inventing experience they don't have."
)


class Query:
    def __init__(self, db, table):
        self.db, self.t = db, table
        self.op, self.payload, self.cols = "select", None, "*"
        self.filters, self._order, self._limit, self._count = [], None, None, False

    def select(self, cols="*", count=False):
        self.op, self.cols, self._count = "select", cols, count
        return self

    def insert(self, row):
        self.op, self.payload = "insert", row
        return self

    def update(self, row):
        self.op, self.payload = "update", row
        return self

    def upsert(self, row):
        self.op, self.payload = "upsert", row
        return self

    def delete(self):
        self.op = "delete"
        return self

    def eq(self, c, v):
        self.filters.append((c, "eq", v))
        return self

    def in_(self, c, v):
        self.filters.append((c, "in", list(v)))
        return self

    def gte(self, c, v):
        self.filters.append((c, "gte", v))
        return self

    def ilike(self, c, v):
        self.filters.append((c, "ilike", v))
        return self

    def order(self, c, desc=False):
        self._order = (c, desc)
        return self

    def limit(self, n):
        self._limit = n
        return self

    def execute(self):
        return self.db.run(self)


class SupabaseDB:
    is_memory = False

    def __init__(self):
        s = get_settings()
        self.base = s.supabase_url.rstrip("/")
        self.h = {
            "apikey": s.supabase_service_role_key,
            "Authorization": f"Bearer {s.supabase_service_role_key}",
        }
        self.http = httpx.Client(timeout=30)

    def table(self, name):
        return Query(self, name)

    def run(self, q: Query):
        url = f"{self.base}/rest/v1/{q.t}"
        params, headers = {}, dict(self.h, **{"Content-Type": "application/json"})
        for c, op, v in q.filters:
            if op == "in":
                params[c] = "in.(" + ",".join(str(x) for x in v) + ")"
            else:
                params.setdefault(c, f"{op}.{v}")
        if q._order:
            params["order"] = f"{q._order[0]}.{'desc' if q._order[1] else 'asc'}"
        if q._limit:
            params["limit"] = q._limit
        if q.op == "select":
            params["select"] = q.cols
            if q._count:
                headers["Prefer"] = "count=exact"
            r = self.http.get(url, params=params, headers=headers)
        elif q.op == "insert":
            headers["Prefer"] = "return=representation"
            r = self.http.post(url, json=q.payload, headers=headers)
        elif q.op == "upsert":
            headers["Prefer"] = "return=representation,resolution=merge-duplicates"
            r = self.http.post(url, json=q.payload, headers=headers)
        elif q.op == "update":
            headers["Prefer"] = "return=representation"
            r = self.http.patch(url, params=params, json=q.payload, headers=headers)
        else:
            headers["Prefer"] = "return=representation"
            r = self.http.delete(url, params=params, headers=headers)
        if r.status_code >= 300:
            raise RuntimeError(f"Supabase error {r.status_code}: {r.text[:300]}")
        data = r.json() if r.text else []
        count = None
        if q._count and "content-range" in r.headers:
            count = int(r.headers["content-range"].split("/")[-1])
        return SimpleNamespace(data=data, count=count)

    def upload(self, bucket, path, content: bytes, mime: str):
        r = self.http.post(
            f"{self.base}/storage/v1/object/{bucket}/{path}",
            content=content,
            headers=dict(self.h, **{"Content-Type": mime, "x-upsert": "true"}),
        )
        if r.status_code >= 300:
            raise RuntimeError(f"Storage upload failed: {r.text[:200]}")

    def download(self, bucket, path) -> bytes | None:
        r = self.http.get(f"{self.base}/storage/v1/object/{bucket}/{path}", headers=self.h)
        return r.content if r.status_code == 200 else None

    def remove(self, bucket, path):
        self.http.request(
            "DELETE",
            f"{self.base}/storage/v1/object/{bucket}",
            json={"prefixes": [path]},
            headers=self.h,
        )


class MemoryDB:
    """In-memory database mirroring Supabase tables and FK cascades for instant demo mode."""
    is_memory = True
    CASCADE = {
        "profiles": [
            ("user_roles", "user_id"),
            ("cvs", "user_id"),
            ("uploaded_documents", "user_id"),
            ("ai_conversations", "user_id"),
            ("ai_messages", "user_id"),
            ("user_activity_logs", "user_id"),
        ],
        "cvs": [("cv_sections", "cv_id")],
        "ai_conversations": [("ai_messages", "conversation_id")],
    }
    DEFAULTS = {
        "profiles": {
            "is_active": True,
            "reset_token_hash": None,
            "reset_token_expires": None,
            "last_login_at": None,
            "avatar_path": None,
            "headline": "",
            "bio": "",
        },
        "cvs": {"photo_path": None},
        "announcements": {"is_published": False},
    }

    def __init__(self):
        self.tables: dict[str, list[dict]] = {}
        self.files: dict[tuple[str, str], tuple[bytes, str]] = {}
        self._seed()

    def _seed(self):
        s = get_settings()
        self.tables["cv_templates"] = [dict(t) for t in DEFAULT_TEMPLATES]
        self.tables["platform_settings"] = [
            {"key": "site_name", "value": "CareerPilot AI"},
            {"key": "footer_text", "value": "Developed by Nadish"},
            {"key": "registration_open", "value": True},
            {"key": "business_logo_path", "value": None},
            {"key": "admin_avatar_path", "value": None},
        ]
        api_key_enc = encrypt(s.gemini_api_key) if s.gemini_api_key else None
        self.tables["ai_settings"] = [
            {
                "id": 1,
                "enabled": bool(s.gemini_api_key),
                "model": s.gemini_model or "gemini-3.5-flash-lite",
                "api_key_encrypted": api_key_enc,
                "system_instructions": DEFAULT_SYSTEM_INSTRUCTIONS,
                "daily_limit_per_user": 50,
                "total_requests": 0,
                "total_errors": 0,
                "last_error": None,
                "last_error_at": None,
            }
        ]
        self.tables["announcements"] = [
            {
                "id": str(uuid.uuid4()),
                "title": "Welcome to CareerPilot AI (Streamlit Cloud Edition)",
                "body": "Create professional CVs with 6 templates, export to PDF/DOCX, and chat with the AI Career Assistant. Configure SUPABASE_SERVICE_ROLE_KEY in Streamlit Secrets for persistent cloud database storage.",
                "is_published": True,
                "created_at": _now(),
                "updated_at": _now(),
            }
        ]
        # Create default admin user
        admin_id = str(uuid.uuid4())
        self.tables["profiles"] = [
            {
                "id": admin_id,
                "username": s.admin_username.lower(),
                "email": s.admin_email.lower(),
                "full_name": "Administrator",
                "password_hash": hash_password(s.admin_password),
                "headline": "Platform Administrator",
                "bio": "Managing CareerPilot AI",
                "is_active": True,
                "reset_token_hash": None,
                "reset_token_expires": None,
                "last_login_at": None,
                "avatar_path": None,
                "created_at": _now(),
                "updated_at": _now(),
            }
        ]
        self.tables["user_roles"] = [{"user_id": admin_id, "role": "admin"}]

        # Create a sample CV for the admin so preview/export works out of the box
        cv_id = str(uuid.uuid4())
        self.tables["cvs"] = [
            {
                "id": cv_id,
                "user_id": admin_id,
                "title": "Sample Professional CV",
                "template_id": "modern",
                "personal": {
                    "full_name": "Nadish Ahmed",
                    "title": "Full-Stack Developer & Control Engineer",
                    "email": "nadish@example.com",
                    "phone": "+92 300 1234567",
                    "location": "Karachi, Pakistan",
                    "links": "linkedin.com/in/nadish | github.com/nadish",
                },
                "settings": {"margin": 18},
                "photo_path": None,
                "created_at": _now(),
                "updated_at": _now(),
            }
        ]
        self.tables["cv_sections"] = [
            {
                "id": str(uuid.uuid4()),
                "cv_id": cv_id,
                "section_type": "summary",
                "position": 0,
                "content": [
                    {
                        "text": "Results-driven engineer with experience building scalable web apps, automation tools, and AI-powered productivity software."
                    }
                ],
            },
            {
                "id": str(uuid.uuid4()),
                "cv_id": cv_id,
                "section_type": "experience",
                "position": 1,
                "content": [
                    {
                        "company": "Smart Tech Solutions",
                        "role": "Software Engineer",
                        "location": "Karachi, Pakistan",
                        "start": "2023",
                        "end": "Present",
                        "description": "Designed and deployed commercial offline-first desktop and web applications.\nIntegrated AI assistants and automated PDF/DOCX report generation.",
                    }
                ],
            },
            {
                "id": str(uuid.uuid4()),
                "cv_id": cv_id,
                "section_type": "skills",
                "position": 2,
                "content": [
                    {"name": "Python"},
                    {"name": "Streamlit"},
                    {"name": "FastAPI"},
                    {"name": "Supabase"},
                    {"name": "React"},
                    {"name": "SQL"},
                ],
            },
        ]

    def table(self, name):
        return Query(self, name)

    def _match(self, row, q):
        for c, op, v in q.filters:
            x = row.get(c)
            if op == "eq" and str(x) != str(v):
                return False
            if op == "in" and str(x) not in [str(i) for i in v]:
                return False
            if op == "gte" and not (x is not None and str(x) >= str(v)):
                return False
            if op == "ilike" and str(v).strip("%").lower() not in str(x or "").lower():
                return False
        return True

    def run(self, q):
        rows = self.tables.setdefault(q.t, [])
        if q.op == "insert":
            items = q.payload if isinstance(q.payload, list) else [q.payload]
            out = []
            for it in items:
                r = dict(it)
                if "id" not in r:
                    if q.t not in ("user_roles", "platform_settings", "cv_templates"):
                        r["id"] = str(uuid.uuid4())
                r.setdefault("created_at", _now())
                r.setdefault("updated_at", _now())
                for k, v in self.DEFAULTS.get(q.t, {}).items():
                    r.setdefault(k, v)
                rows.append(r)
                out.append(dict(r))
            return SimpleNamespace(data=out, count=None)
        if q.op == "upsert":
            items = q.payload if isinstance(q.payload, list) else [q.payload]
            key = {"platform_settings": "key", "user_roles": "user_id"}.get(q.t, "id")
            for it in items:
                ex = next((r for r in rows if r.get(key) == it.get(key)), None)
                if ex:
                    ex.update(it)
                else:
                    rows.append(dict(it))
            return SimpleNamespace(data=items, count=None)
        sel = [r for r in rows if self._match(r, q)]
        if q.op == "update":
            for r in sel:
                r.update(q.payload)
                r["updated_at"] = _now()
            return SimpleNamespace(data=[dict(r) for r in sel], count=None)
        if q.op == "delete":
            for r in sel:
                rows.remove(r)
                for ct, col in self.CASCADE.get(q.t, []):
                    cq = Query(self, ct).delete().eq(col, r["id"])
                    self.run(cq)
            return SimpleNamespace(data=sel, count=None)
        if q._order:
            sel.sort(key=lambda r: str(r.get(q._order[0]) or ""), reverse=q._order[1])
        total = len(sel)
        if q._limit:
            sel = sel[: q._limit]
        if q.cols not in ("*", ""):
            cols = [c.strip() for c in q.cols.split(",")]
            sel = [{c: r.get(c) for c in cols} for r in sel]
        return SimpleNamespace(data=[dict(r) for r in sel], count=total if q._count else None)

    def upload(self, bucket, path, content, mime):
        self.files[(bucket, path)] = (content, mime)

    def download(self, bucket, path):
        f = self.files.get((bucket, path))
        return f[0] if f else None

    def remove(self, bucket, path):
        self.files.pop((bucket, path), None)


_db = None


def get_db():
    global _db
    if _db is None:
        s = get_settings()
        _db = MemoryDB() if s.use_memory_db else SupabaseDB()
    return _db


def get_platform_settings() -> dict:
    try:
        rows = get_db().table("platform_settings").select("*").execute().data
    except Exception:
        return {"site_name": "CareerPilot AI", "footer_text": "Developed by Nadish", "registration_open": True}
    out = {}
    for r in rows:
        v = r.get("value")
        if isinstance(v, str):
            try:
                v = json.loads(v)
            except Exception:
                pass
        out[r["key"]] = v
    out.setdefault("site_name", "CareerPilot AI")
    out.setdefault("footer_text", "Developed by Nadish")
    out.setdefault("registration_open", True)
    return out


def log_activity(user_id: str | None, action: str, detail: str = ""):
    try:
        get_db().table("user_activity_logs").insert(
            {"user_id": user_id, "action": action, "detail": detail[:500]}
        ).execute()
    except Exception:
        pass
