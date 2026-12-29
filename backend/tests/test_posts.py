import os
os.environ["ALLOWED_ORIGINS"] = "http://127.0.0.1:5173"
os.environ["COOKIE_SECURE"] = "false"
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from app.database import Base, get_db
from app.main import app
from app.models import Admin
from app.security import hash_password

ORIGIN = {"origin": "http://127.0.0.1:5173"}

def test_auth_csrf_calendar_import_export():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine, expire_on_commit=False)
    with Session() as db:
        db.add(Admin(username="admin", password_hash=hash_password("un-mot-de-passe-solide"))); db.commit()
    def override():
        with Session() as db: yield db
    app.dependency_overrides[get_db] = override
    try:
        with TestClient(app) as c:
            assert c.get("/api/posts").status_code == 401
            assert c.post("/api/auth/login", json={"username":"admin", "password":"wrong"}, headers=ORIGIN).status_code == 401
            result = c.post("/api/auth/login", json={"username":"admin", "password":"un-mot-de-passe-solide"}, headers=ORIGIN)
            assert result.status_code == 200
            headers = {**ORIGIN, "X-CSRF-Token": result.json()["csrf_token"]}
            assert c.post("/api/posts", json={"content":"test"}, headers=ORIGIN).status_code == 403
            assert c.post("/api/posts", json={"content":"test"}, headers={**headers, "origin":"http://evil.example"}).status_code == 403
            assert c.post("/api/posts", json={"content":"test", "publish_at":"2026-03-01T10:00:00"}, headers=headers).status_code == 422
            post = c.post("/api/posts", json={"content":" Bonjour ", "publish_at":"2026-03-01T10:00:00+01:00", "status":"approved"}, headers=headers)
            assert post.status_code == 201 and post.json()["status"] == "draft"
            assert post.json()["publish_at"].startswith("2026-03-01T09:00:00")
            assert c.put('/api/posts/1', json={"content":"Modifié"}, headers=headers).status_code == 200
            batch = {"posts":[{"content":"Import", "publish_at":"2026-10-25T02:30:00+02:00", "status":"approved"}]}
            assert c.post("/api/import/preview", json=batch, headers=headers).status_code == 200
            assert len(c.get("/api/posts").json()) == 1
            assert c.post("/api/import", json=batch, headers=headers).status_code == 201
            assert c.get("/api/posts").json()[0]["status"] == "draft"
            exported = c.get("/api/export").json()
            assert len(exported["posts"]) == 1 and exported["omitted_undated"] == 1
            assert c.post("/api/auth/logout", headers=headers).status_code == 200
            assert c.get("/api/posts").status_code == 401
    finally:
        app.dependency_overrides.clear(); engine.dispose()
