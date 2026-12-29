import secrets
from fastapi import Depends, FastAPI, HTTPException, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import select
from sqlalchemy.orm import Session
from .database import get_db
from .models import Admin, Post, ImageAsset
from . import repositories, schemas, security, services

app = FastAPI(title="404Relay API", version="0.2.0")
app.add_middleware(CORSMiddleware, allow_origins=list(security.ALLOWED_ORIGINS), allow_credentials=True, allow_methods=["GET", "POST", "PUT"], allow_headers=["Content-Type", "X-CSRF-Token"])

@app.get("/api/health")
def health(): return {"status": "ok"}

@app.post("/api/auth/login")
def login(data: schemas.Credentials, request: Request, response: Response, db: Session = Depends(get_db)):
    security.require_origin(request)
    admin = db.scalar(select(Admin).where(Admin.username == data.username))
    # Perform password hashing even when the username does not exist.
    dummy = "scrypt$00000000000000000000000000000000$" + "00" * 64
    valid = security.verify_password(data.password, admin.password_hash if admin else dummy)
    if not admin or not valid: raise HTTPException(401, "Identifiants incorrects")
    return {"csrf_token": security.create_session(db, response)}

@app.get("/api/auth/session")
def session(request: Request, response: Response, existing=Depends(security.current_session), db: Session = Depends(get_db)):
    # Rotate CSRF on reload; keep the session cookie stable.
    csrf = secrets.token_urlsafe(32)
    existing.csrf_hash = security.digest(csrf)
    db.commit()
    response.headers["Cache-Control"] = "no-store"
    return {"csrf_token": csrf}

@app.post("/api/auth/logout")
def logout(response: Response, session=Depends(security.require_csrf), db: Session = Depends(get_db)):
    db.delete(session); db.commit()
    response.delete_cookie(security.COOKIE, path="/")
    return {"ok": True}

@app.get("/api/posts", response_model=list[schemas.PostRead])
def list_posts(db: Session = Depends(get_db), _=Depends(security.current_session)):
    return repositories.list_posts(db)

@app.post("/api/posts", response_model=schemas.PostRead, status_code=201)
def create_post(data: schemas.PostCreate, db: Session = Depends(get_db), _=Depends(security.require_csrf)):
    if data.image_id and not db.get(ImageAsset, data.image_id): raise HTTPException(422, "Image introuvable")
    return services.create_draft(db, data)

@app.put("/api/posts/{post_id}", response_model=schemas.PostRead)
def update_post(post_id: int, data: schemas.PostCreate, db: Session = Depends(get_db), _=Depends(security.require_csrf)):
    post = db.get(Post, post_id)
    if not post: raise HTTPException(404, "Publication introuvable")
    if post.status != "draft": raise HTTPException(409, "Seul un brouillon peut Ãªtre modifiÃ©")
    if data.image_id and not db.get(ImageAsset, data.image_id): raise HTTPException(422, "Image introuvable")
    post.content, post.publish_at, post.image_url, post.image_id = data.content, data.publish_at, str(data.image_url) if data.image_url else None, data.image_id
    db.commit(); db.refresh(post)
    return post

@app.post("/api/import/preview")
def preview_import(batch: schemas.ImportBatch, _=Depends(security.require_csrf)):
    return {"posts": [p.model_dump(mode="json") for p in batch.posts]}

@app.post("/api/import", status_code=201)
def import_posts(batch: schemas.ImportBatch, db: Session = Depends(get_db), _=Depends(security.require_csrf)):
    db.add_all([Post(content=p.content, publish_at=p.publish_at, image_url=str(p.image_url) if p.image_url else None, status="draft") for p in batch.posts])
    db.commit()
    return {"imported": len(batch.posts)}

@app.get("/api/export")
def export_posts(db: Session = Depends(get_db), _=Depends(security.current_session)):
    posts = repositories.list_posts(db)
    # The interchange format requires a date; undated drafts cannot be exported yet.
    return {"posts": [{"content": p.content, "publish_at": schemas.PostRead.model_validate(p).publish_at.isoformat(), **({"image_url": p.image_url} if p.image_url else {})} for p in posts if p.publish_at is not None], "omitted_undated": sum(p.publish_at is None for p in posts)}

from .linkedin_routes import router as linkedin_router
app.include_router(linkedin_router)
