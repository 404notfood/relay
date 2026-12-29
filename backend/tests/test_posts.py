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
            assert c.put('/api/posts/1', json={"content":"ModifiÃ©"}, headers=headers).status_code == 200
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


def test_approval_batch_atomic_and_cancel():
    engine = create_engine("sqlite://", connect_args={"check_same_thread":False}, poolclass=StaticPool)
    Base.metadata.create_all(engine); Session=sessionmaker(bind=engine,expire_on_commit=False)
    with Session() as db:
        db.add(Admin(username="admin",password_hash=hash_password("un-mot-de-passe-solide")));db.commit()
    def override():
        with Session() as db: yield db
    app.dependency_overrides[get_db]=override
    try:
        with TestClient(app) as c:
            origin={"origin":"http://127.0.0.1:5173"}
            login=c.post("/api/auth/login",headers=origin,json={"username":"admin","password":"un-mot-de-passe-solide"})
            headers={**origin,"X-CSRF-Token":login.json()["csrf_token"]}
            for data in [{"content":"a","publish_at":"2027-01-01T10:00:00Z"},{"content":"b"}]:
                assert c.post("/api/posts",headers=headers,json=data).status_code==201
            assert c.post("/api/posts/approve",headers=headers,json={"ids":[1,2]}).status_code==409
            assert all(p["status"]=="draft" for p in c.get("/api/posts").json())
            assert c.post("/api/posts/approve",headers=origin,json={"ids":[1]}).status_code==403
            assert c.post("/api/posts/approve",headers=headers,json={"ids":[1]}).status_code==200
            assert c.put("/api/posts/1",headers=headers,json={"content":"changed"}).status_code==409
            assert c.post("/api/posts/cancel",headers=headers,json={"ids":[1]}).status_code==200
            assert c.post("/api/posts/approve",headers=headers,json={"ids":[1]}).status_code==409
            assert c.get("/api/posts/1/attempts").json()==[]
    finally:
        app.dependency_overrides.clear();engine.dispose()
