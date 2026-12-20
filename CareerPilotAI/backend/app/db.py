"""Tiny PostgREST/Storage client for Supabase plus an in-memory twin used by tests."""
import uuid
from datetime import datetime, timezone
from types import SimpleNamespace
import httpx
from .config import get_settings


def _now():
    return datetime.now(timezone.utc).isoformat()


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
        self.filters.append((c, "eq", v)); return self

    def in_(self, c, v):
        self.filters.append((c, "in", list(v))); return self

    def gte(self, c, v):
        self.filters.append((c, "gte", v)); return self

    def ilike(self, c, v):
        self.filters.append((c, "ilike", v)); return self

    def order(self, c, desc=False):
        self._order = (c, desc); return self

    def limit(self, n):
        self._limit = n; return self

    def execute(self):
        return self.db.run(self)


class SupabaseDB:
    def __init__(self):
        s = get_settings()
        self.base = s.supabase_url.rstrip("/")
        self.h = {"apikey": s.supabase_service_role_key,
                  "Authorization": f"Bearer {s.supabase_service_role_key}"}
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

    # --- storage (private buckets) ---
    def upload(self, bucket, path, content: bytes, mime: str):
        r = self.http.post(f"{self.base}/storage/v1/object/{bucket}/{path}", content=content,
                           headers=dict(self.h, **{"Content-Type": mime, "x-upsert": "true"}))
        if r.status_code >= 300:
            raise RuntimeError(f"Storage upload failed: {r.text[:200]}")

    def download(self, bucket, path) -> bytes | None:
        r = self.http.get(f"{self.base}/storage/v1/object/{bucket}/{path}", headers=self.h)
        return r.content if r.status_code == 200 else None

    def remove(self, bucket, path):
        self.http.request("DELETE", f"{self.base}/storage/v1/object/{bucket}",
                          json={"prefixes": [path]}, headers=self.h)


class MemoryDB:
    """Same interface as SupabaseDB, backed by dicts. Mirrors FK cascades for tests."""
    CASCADE = {"profiles": [("user_roles", "user_id"), ("cvs", "user_id"), ("uploaded_documents", "user_id"),
                            ("ai_conversations", "user_id"), ("ai_messages", "user_id"), ("user_activity_logs", "user_id")],
               "cvs": [("cv_sections", "cv_id")], "ai_conversations": [("ai_messages", "conversation_id")]}

    DEFAULTS = {"profiles": {"is_active": True, "reset_token_hash": None, "reset_token_expires": None, "last_login_at": None,
                             "avatar_path": None}, "cvs": {"photo_path": None}, "announcements": {"is_published": False}}

    def __init__(self):
        self.tables, self.files = {}, {}

    def table(self, name):
        return Query(self, name)

    def _match(self, row, q):
        for c, op, v in q.filters:
            x = row.get(c)
            if op == "eq" and str(x) != str(v): return False
            if op == "in" and str(x) not in [str(i) for i in v]: return False
            if op == "gte" and not (x is not None and str(x) >= str(v)): return False
            if op == "ilike" and str(v).strip("%").lower() not in str(x or "").lower(): return False
        return True

    def run(self, q):
        rows = self.tables.setdefault(q.t, [])
        if q.op == "insert":
            items = q.payload if isinstance(q.payload, list) else [q.payload]
            out = []
            for it in items:
                r = dict(it)
                r.setdefault("id", str(uuid.uuid4()) if q.t not in ("user_roles", "platform_settings", "cv_templates") else None)
                if r.get("id") is None: r.pop("id")
                r.setdefault("created_at", _now()); r.setdefault("updated_at", _now())
                for k, v in self.DEFAULTS.get(q.t, {}).items(): r.setdefault(k, v)
                rows.append(r); out.append(dict(r))
            return SimpleNamespace(data=out, count=None)
        if q.op == "upsert":
            items = q.payload if isinstance(q.payload, list) else [q.payload]
            key = {"platform_settings": "key", "user_roles": "user_id"}.get(q.t, "id")
            for it in items:
                ex = next((r for r in rows if r.get(key) == it.get(key)), None)
                if ex: ex.update(it)
                else: rows.append(dict(it))
            return SimpleNamespace(data=items, count=None)
        sel = [r for r in rows if self._match(r, q)]
        if q.op == "update":
            for r in sel:
                r.update(q.payload); r["updated_at"] = _now()
            return SimpleNamespace(data=[dict(r) for r in sel], count=None)
        if q.op == "delete":
            for r in sel:
                rows.remove(r)
                for ct, col in self.CASCADE.get(q.t, []):
                    cq = Query(self, ct).delete().eq(col, r["id"]); self.run(cq)
            return SimpleNamespace(data=sel, count=None)
        if q._order:
            sel.sort(key=lambda r: str(r.get(q._order[0]) or ""), reverse=q._order[1])
        total = len(sel)
        if q._limit: sel = sel[:q._limit]
        if q.cols not in ("*", "") :
            cols = [c.strip() for c in q.cols.split(",")]
            sel = [{c: r.get(c) for c in cols} for r in sel]
        return SimpleNamespace(data=[dict(r) for r in sel], count=total if q._count else None)

    def upload(self, bucket, path, content, mime): self.files[(bucket, path)] = (content, mime)
    def download(self, bucket, path):
        f = self.files.get((bucket, path)); return f[0] if f else None
    def remove(self, bucket, path): self.files.pop((bucket, path), None)


_db = None


def get_db():
    global _db
    if _db is None:
        _db = MemoryDB() if get_settings().use_memory_db else SupabaseDB()
    return _db


def set_db(db):
    global _db
    _db = db
