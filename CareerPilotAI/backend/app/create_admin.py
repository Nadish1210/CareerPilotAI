"""Create the first admin:  python -m app.create_admin <username> <password>"""
import sys
from .db import get_db
from .security import hash_password

if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("Usage: python -m app.create_admin <username> <password>")
    u, p = sys.argv[1:]
    db = get_db()
    ex = db.table("profiles").select("id").eq("username", u).execute().data
    if ex:
        db.table("user_roles").upsert({"user_id": ex[0]["id"], "role": "admin"}).execute()
        print("Existing user promoted to admin")
    else:
        row = db.table("profiles").insert({"username": u, "password_hash": hash_password(p), "full_name": "Administrator"}).execute().data[0]
        db.table("user_roles").insert({"user_id": row["id"], "role": "admin"}).execute()
        print("Admin created:", u)
