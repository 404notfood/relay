import io
import os
import secrets
import uuid
import warnings
from datetime import datetime, timedelta, timezone
from pathlib import Path
from fastapi import APIRouter, Depends, File, HTTPException, Request, Response, UploadFile
from fastapi.responses import FileResponse, RedirectResponse
from PIL import Image, ImageOps, UnidentifiedImageError
from sqlalchemy import delete
from sqlalchemy.orm import Session
from .database import get_db
from .models import OAuthAttempt, LoginSession, SocialAccount, ImageAsset
from .security import COOKIE_SECURE, current_session, require_csrf, digest
from .providers.linkedin import LinkedInProvider, ProviderError
from .token_crypto import get_cipher, encrypt_token, decrypt_token

router=APIRouter(prefix="/api", tags=["LinkedIn et images"])
OAUTH_COOKIE="relay_oauth"
MAX_IMAGE_BYTES=1500000
MAX_PIXELS=16000000
UPLOAD_DIR=Path(os.getenv("UPLOAD_DIR", "uploads")).resolve()

def aware(value):
    return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value.astimezone(timezone.utc)

def provider_configured():
    provider=LinkedInProvider()
    try: get_cipher()
    except ValueError: return False
    return provider.configured()

def image_path(asset_id): return UPLOAD_DIR / (asset_id + ".img")

@router.get("/linkedin/status")
def linkedin_status(db:Session=Depends(get_db), _=Depends(current_session)):
    account=db.get(SocialAccount,"linkedin")
    if not account: return {"connected":False,"configured":provider_configured()}
    expiry=aware(account.expires_at)
    return {"connected":True,"configured":provider_configured(),"name":account.display_name,"expires_at":expiry.isoformat(),"expiring":expiry <= datetime.now(timezone.utc)+timedelta(days=14),"expired":expiry <= datetime.now(timezone.utc)}

@router.post("/linkedin/connect")
def linkedin_connect(response:Response, session=Depends(require_csrf), db:Session=Depends(get_db)):
    if not provider_configured(): raise HTTPException(503,"Configurez les identifiants LinkedIn et la clé de chiffrement")
    state, browser=secrets.token_urlsafe(32), secrets.token_urlsafe(32)
    db.execute(delete(OAuthAttempt).where(OAuthAttempt.session_hash == session.token_hash))
    db.add(OAuthAttempt(state_hash=digest(state),browser_hash=digest(browser),session_hash=session.token_hash,expires_at=datetime.now(timezone.utc)+timedelta(minutes=10)))
    db.commit()
    response.set_cookie(OAUTH_COOKIE,browser,max_age=600,httponly=True,secure=COOKIE_SECURE,samesite="lax",path="/api/linkedin/callback")
    response.headers["Cache-Control"]="no-store"
    return {"url":LinkedInProvider().authorization_url(state)}

@router.get("/linkedin/callback", include_in_schema=False)
def linkedin_callback(request:Request, state:str="", code:str="", error:str="", db:Session=Depends(get_db)):
    result=RedirectResponse("/?linkedin=error",status_code=303,headers={"Cache-Control":"no-store","Referrer-Policy":"no-referrer"})
    result.delete_cookie(OAUTH_COOKIE,path="/api/linkedin/callback",secure=COOKIE_SECURE,httponly=True,samesite="lax")
    if not state or not request.cookies.get(OAUTH_COOKIE): return result
    attempt=db.get(OAuthAttempt,digest(state))
    if not attempt or not secrets.compare_digest(attempt.browser_hash,digest(request.cookies[OAUTH_COOKIE])): return result
    login=db.get(LoginSession,attempt.session_hash)
    if aware(attempt.expires_at) <= datetime.now(timezone.utc) or not login or aware(login.expires_at) <= datetime.now(timezone.utc): return result
    # Claim once before contacting LinkedIn; replay and parallel callbacks fail.
    claimed=db.execute(delete(OAuthAttempt).where(OAuthAttempt.state_hash == digest(state)))
    db.commit()
    if claimed.rowcount != 1 or error or not code or len(code)>4096: return result
    try:
        data=LinkedInProvider().exchange_code(code)
        encrypted=encrypt_token(data["token"])
        account=db.get(SocialAccount,"linkedin")
        if not account:
            account=SocialAccount(provider="linkedin"); db.add(account)
        account.member_id=data["member_id"]; account.display_name=data["name"]; account.encrypted_token=encrypted
        account.expires_at=datetime.now(timezone.utc)+timedelta(seconds=data["expires_in"])
        db.commit()
    except (ProviderError,ValueError,KeyError,OverflowError):
        db.rollback(); return result
    result.headers["location"]="/?linkedin=connected"
    return result

@router.post("/linkedin/disconnect")
def linkedin_disconnect(db:Session=Depends(get_db), _=Depends(require_csrf)):
    account=db.get(SocialAccount,"linkedin")
    if account: db.delete(account); db.commit()
    return {"ok":True}

@router.post("/images",status_code=201)
async def upload_image(file:UploadFile=File(...), db:Session=Depends(get_db), _=Depends(require_csrf)):
    data=await file.read(MAX_IMAGE_BYTES+1)
    if len(data)>MAX_IMAGE_BYTES: raise HTTPException(413,"Image trop volumineuse (1,5 Mo maximum)")
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error",Image.DecompressionBombWarning)
            with Image.open(io.BytesIO(data)) as original:
                if original.format not in ("JPEG","PNG","WEBP") or original.width*original.height>MAX_PIXELS or getattr(original,"n_frames",1)!=1: raise ValueError()
                image=ImageOps.exif_transpose(original); image.load()
                image=image.convert("RGB")
                output=io.BytesIO(); image.save(output,format="JPEG",quality=88,optimize=True)
                content=output.getvalue()
                if len(content)>8000000: raise ValueError()
    except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombWarning, Image.DecompressionBombError):
        raise HTTPException(422,"Image invalide, animée ou trop grande") from None
    asset_id=uuid.uuid4().hex; UPLOAD_DIR.mkdir(mode=0o700,parents=True,exist_ok=True)
    path=image_path(asset_id)
    try:
        with path.open("xb") as f: f.write(content)
        db.add(ImageAsset(id=asset_id,mime_type="image/jpeg")); db.commit()
    except Exception:
        path.unlink(missing_ok=True); db.rollback(); raise
    return {"id":asset_id,"url":f"/api/images/{asset_id}"}

@router.get("/images/{asset_id}")
def get_image(asset_id:str, db:Session=Depends(get_db), _=Depends(current_session)):
    if not __import__("re").fullmatch(r"[0-9a-f]{32}",asset_id): raise HTTPException(404)
    asset=db.get(ImageAsset,asset_id); path=image_path(asset_id)
    if not asset or not path.is_file(): raise HTTPException(404)
    return FileResponse(path,media_type=asset.mime_type,headers={"Cache-Control":"private, no-store","X-Content-Type-Options":"nosniff"})

@router.post("/images/{asset_id}/linkedin")
def send_image_to_linkedin(asset_id:str, db:Session=Depends(get_db), _=Depends(require_csrf)):
    if not __import__("re").fullmatch(r"[0-9a-f]{32}",asset_id): raise HTTPException(404)
    asset=db.get(ImageAsset,asset_id); account=db.get(SocialAccount,"linkedin")
    if not asset or not image_path(asset_id).is_file(): raise HTTPException(404,"Image introuvable")
    if not account or aware(account.expires_at)<=datetime.now(timezone.utc): raise HTTPException(409,"Reconnectez votre compte LinkedIn")
    try:
        token=decrypt_token(account.encrypted_token)
        urn=LinkedInProvider().upload_image(token,account.member_id,image_path(asset_id).read_bytes(),asset.mime_type)
    except (ValueError,ProviderError,OSError): raise HTTPException(502,"Transfert LinkedIn impossible") from None
    asset.linkedin_urn=urn; asset.linkedin_owner=account.member_id; db.commit()
    return {"status":"uploaded_processing_unverified"}
