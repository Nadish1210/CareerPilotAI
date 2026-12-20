import os
os.environ["USE_MEMORY_DB"] = "true"
os.environ["JWT_SECRET"] = "test-secret"
import pytest
from fastapi.testclient import TestClient
from app.db import MemoryDB, set_db, get_db
from app.security import hash_password
from app.main import app
from app.services import ai_service


@pytest.fixture()
def c():
    db = MemoryDB(); set_db(db)
    db.table("cv_templates").insert([{"id": t, "name": t, "is_enabled": True, "sort_order": i} for i, t in enumerate(["modern", "corporate", "minimalist", "executive", "creative", "ats"])]).execute()
    db.table("ai_settings").insert({"id": 1, "provider": "gemini", "model": "m", "enabled": False, "system_instructions": "x", "daily_limit_per_user": 3, "total_requests": 0, "total_errors": 0}).execute()
    a = db.table("profiles").insert({"username": "admin", "password_hash": hash_password("Admin1234"), "is_active": True}).execute().data[0]
    db.table("user_roles").insert({"user_id": a["id"], "role": "admin"}).execute()
    return TestClient(app)


def reg(c, name):
    r = c.post("/api/auth/register", json={"username": name, "password": "Passw0rd!x"})
    assert r.status_code == 200, r.text
    return {"Authorization": "Bearer " + r.json()["token"]}, r.json()["user"]["id"]


def admin(c):
    r = c.post("/api/auth/login", json={"username": "admin", "password": "Admin1234"})
    return {"Authorization": "Bearer " + r.json()["token"]}


CV = {"title": "My CV", "template_id": "modern", "personal": {"full_name": "Ali Khan", "title": "Engineer", "email": "a@b.co"},
      "settings": {"margin": 15}, "sections": {"summary": [{"text": "Hello"}], "skills": [{"name": "Python"}],
      "experience": [{"company": "Acme", "role": "Dev", "start": "2020", "end": "2023", "description": "Built things\nShipped more"}],
      "education": [{"school": "MIT", "degree": "BSc", "field": "CS", "start": "2016", "end": "2020"}]}}


def test_register_login_validation(c):
    h, _ = reg(c, "nadish")
    assert c.post("/api/auth/register", json={"username": "NADISH", "password": "Passw0rd!x"}).status_code == 409
    assert c.post("/api/auth/register", json={"username": "x", "password": "Passw0rd!x"}).status_code == 422
    assert c.post("/api/auth/register", json={"username": "weakpw", "password": "short"}).status_code == 422
    assert c.post("/api/auth/login", json={"username": "nadish", "password": "bad"}).status_code == 401
    assert c.get("/api/auth/me", headers=h).json()["role"] == "user"
    assert c.get("/api/auth/me").status_code == 401


def test_passwords_hashed_and_hidden(c):
    reg(c, "bob")
    assert get_db().table("profiles").select("*").eq("username", "bob").execute().data[0]["password_hash"].startswith("$2")
    h = admin(c)
    users = c.get("/api/admin/users", headers=h).json()
    assert all("password_hash" not in u for u in users)
    uid = [u for u in users if u["username"] == "bob"][0]["id"]
    assert "password_hash" not in str(c.get(f"/api/admin/users/{uid}", headers=h).json())


def test_cv_crud_and_isolation(c):
    h1, _ = reg(c, "user1"); h2, _ = reg(c, "user2")
    cv = c.post("/api/cvs", json=CV, headers=h1).json()
    assert cv["sections"]["skills"][0]["name"] == "Python"
    cv["sections"]["skills"].append({"name": "SQL"})
    up = c.put(f"/api/cvs/{cv['id']}", json={**CV, "sections": cv["sections"]}, headers=h1).json()
    assert len(up["sections"]["skills"]) == 2
    assert c.get(f"/api/cvs/{cv['id']}", headers=h2).status_code == 404
    assert c.put(f"/api/cvs/{cv['id']}", json=CV, headers=h2).status_code == 404
    assert c.delete(f"/api/cvs/{cv['id']}", headers=h2).status_code == 404
    assert c.get(f"/api/cvs/{cv['id']}/export/pdf", headers=h2).status_code == 404
    assert len(c.get("/api/cvs", headers=h2).json()) == 0


@pytest.mark.parametrize("tpl", ["modern", "corporate", "minimalist", "executive", "creative", "ats"])
def test_exports(c, tpl):
    h, _ = reg(c, "exp" + tpl)
    cv = c.post("/api/cvs", json={**CV, "template_id": tpl}, headers=h).json()
    p = c.get(f"/api/cvs/{cv['id']}/export/pdf", headers=h)
    assert p.status_code == 200 and p.content[:4] == b"%PDF"
    d = c.get(f"/api/cvs/{cv['id']}/export/docx", headers=h)
    assert d.status_code == 200 and d.content[:2] == b"PK"
    assert b"CareerPilot" not in p.content and b"Nadish" not in p.content


def test_admin_permissions_and_delete(c):
    h, uid = reg(c, "victim")
    assert c.get("/api/admin/users", headers=h).status_code == 403
    assert c.get("/api/admin/users").status_code == 401
    c.post("/api/cvs", json=CV, headers=h)
    a = admin(c)
    assert c.patch(f"/api/admin/users/{uid}", json={"is_active": False}, headers=a).status_code == 200
    assert c.post("/api/auth/login", json={"username": "victim", "password": "Passw0rd!x"}).status_code == 403
    assert c.get("/api/auth/me", headers=h).status_code == 403
    assert c.delete(f"/api/admin/users/{uid}", headers=a).status_code == 200
    db = get_db()
    assert not db.table("cvs").select("id").eq("user_id", uid).execute().data
    assert not db.table("cv_sections").select("id").execute().data
    assert c.get("/api/admin/logs/admin", headers=a).json()


def test_reset_flow(c):
    reg(c, "forgetful")
    a = admin(c)
    uid = [u for u in c.get("/api/admin/users", headers=a).json() if u["username"] == "forgetful"][0]["id"]
    tok = c.post(f"/api/admin/users/{uid}/reset-link", headers=a).json()["token"]
    assert c.post("/api/auth/reset", json={"token": "wrong", "new_password": "Newpass123"}).status_code == 400
    assert c.post("/api/auth/reset", json={"token": tok, "new_password": "Newpass123"}).status_code == 200
    assert c.post("/api/auth/reset", json={"token": tok, "new_password": "Newpass456"}).status_code == 400
    assert c.post("/api/auth/login", json={"username": "forgetful", "password": "Newpass123"}).status_code == 200


def test_change_credentials(c):
    h, _ = reg(c, "changer")
    assert c.post("/api/auth/credentials", json={"current_password": "nope", "new_username": "zzz1"}, headers=h).status_code == 403
    assert c.post("/api/auth/credentials", json={"current_password": "Passw0rd!x", "new_username": "renamed", "new_password": "Another123"}, headers=h).status_code == 200
    assert c.post("/api/auth/login", json={"username": "renamed", "password": "Another123"}).status_code == 200


def test_announcements_public(c):
    a = admin(c)
    r = c.post("/api/admin/announcements", json={"title": "Hi", "body": "Welcome", "is_published": False}, headers=a).json()
    assert c.get("/api/public/announcements").json() == []
    c.put(f"/api/admin/announcements/{r['id']}", json={"title": "Hi", "body": "Welcome", "is_published": True}, headers=a)
    assert len(c.get("/api/public/announcements").json()) == 1
    c.delete(f"/api/admin/announcements/{r['id']}", headers=a)
    assert c.get("/api/public/announcements").json() == []


def test_ai_disabled_then_chat_with_tools(c, monkeypatch):
    h, uid = reg(c, "aiuser")
    conv = c.post("/api/assistant/conversations", headers=h).json()
    assert c.post(f"/api/assistant/conversations/{conv['id']}/messages", json={"message": "hi"}, headers=h).status_code == 503
    a = admin(c)
    assert c.put("/api/admin/ai", json={"enabled": True}, headers=a).status_code == 422
    r = c.put("/api/admin/ai", json={"api_key": "SECRETKEY123", "enabled": True, "model": "gemini-2.0-flash"}, headers=a).json()
    assert r["has_api_key"] and "SECRETKEY123" not in str(r)
    assert "SECRETKEY123" not in str(get_db().table("ai_settings").select("*").execute().data)  # encrypted at rest
    cv = c.post("/api/cvs", json=CV, headers=h).json()
    calls = []

    def fake(s, body):
        calls.append(body)
        if len(calls) == 1:
            return {"candidates": [{"content": {"parts": [{"functionCall": {"name": "get_my_cv", "args": {}}}]}}]}
        fr = body["contents"][-1]["parts"][0]["functionResponse"]["response"]
        assert "Ali Khan" in fr["cv"] and "Python" in fr["cv"]
        return {"candidates": [{"content": {"parts": [{"text": "Your CV shows Python skills."}]}}]}
    monkeypatch.setattr(ai_service, "_call", fake)
    out = c.post(f"/api/assistant/conversations/{conv['id']}/messages", json={"message": "Analyze my CV"}, headers=h).json()
    assert out["reply"] == "Your CV shows Python skills."
    full = c.get(f"/api/assistant/conversations/{conv['id']}", headers=h).json()
    assert [m["role"] for m in full["messages"]] == ["user", "assistant"]
    # isolation: another user cannot read the conversation; admin can
    h2, _ = reg(c, "other")
    assert c.get(f"/api/assistant/conversations/{conv['id']}", headers=h2).status_code == 404
    assert c.get(f"/api/admin/conversations/{conv['id']}", headers=a).status_code == 200
    # tool never leaks another user's CV
    assert ai_service._run_tool("get_my_cv", {"cv_id": cv["id"]}, "someone-else") == {"error": "CV not found"}
    # daily limit (3)
    monkeypatch.setattr(ai_service, "_call", lambda s, b: {"candidates": [{"content": {"parts": [{"text": "ok"}]}}]})
    codes = [c.post(f"/api/assistant/conversations/{conv['id']}/messages", json={"message": "q"}, headers=h).status_code for _ in range(4)]
    assert 429 in codes


def test_import_docx_and_approve(c, monkeypatch):
    import io
    from docx import Document
    d = Document(); d.add_paragraph("Sara Ahmed"); d.add_paragraph("sara@example.com  +92 300 1234567")
    d.add_paragraph("Experienced software engineer with five years building web applications.")
    b = io.BytesIO(); d.save(b)
    h, _ = reg(c, "importer")
    r = c.post("/api/imports", files={"file": ("cv.docx", b.getvalue(), "application/vnd.openxmlformats-officedocument.wordprocessingml.document")}, headers=h)
    assert r.status_code == 200, r.text
    j = r.json()
    assert j["parsed"]["personal"]["email"] == "sara@example.com" and j["used_ai"] is False
    assert c.post("/api/imports", files={"file": ("x.txt", b"hello world" * 10, "text/plain")}, headers=h).status_code == 422
    ap = c.post(f"/api/imports/{j['document_id']}/approve", json={"title": "Imported", "personal": j["parsed"]["personal"], "sections": j["parsed"]["sections"]}, headers=h)
    assert ap.status_code == 200 and c.get(f"/api/cvs/{ap.json()['cv_id']}", headers=h).status_code == 200
