import io
from urllib.parse import parse_qs, urlsplit
import httpx
import pytest
from cryptography.fernet import Fernet
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from app.database import Base, get_db
from app.main import app
from app.models import Admin, SocialAccount
from app.security import hash_password
from app.providers.linkedin import LinkedInProvider, ProviderError
from app import linkedin_routes

@pytest.fixture
def client(monkeypatch, tmp_path):
    monkeypatch.setenv("TOKEN_ENCRYPTION_KEY", Fernet.generate_key().decode())
    monkeypatch.setenv("LINKEDIN_CLIENT_ID", "test-client")
    monkeypatch.setenv("LINKEDIN_CLIENT_SECRET", "test-secret")
    monkeypatch.setattr(linkedin_routes,"UPLOAD_DIR",tmp_path)
    engine=create_engine("sqlite://",connect_args={"check_same_thread":False},poolclass=StaticPool)
    Base.metadata.create_all(engine); Session=sessionmaker(bind=engine,expire_on_commit=False)
    with Session() as db: db.add(Admin(username="admin",password_hash=hash_password("temporary-password"))); db.commit()
    def override():
        with Session() as db: yield db
    app.dependency_overrides[get_db]=override
    with TestClient(app) as c:
        yield c, Session
    app.dependency_overrides.clear();engine.dispose()

def test_oauth_state_encryption_and_images(client,monkeypatch):
    c, Session=client
    origin={"origin":"http://127.0.0.1:5173"}
    result=c.post("/api/auth/login",json={"username":"admin","password":"temporary-password"},headers=origin)
    headers={**origin,"X-CSRF-Token":result.json()["csrf_token"]}
    assert c.post("/api/linkedin/connect",headers=origin).status_code==403
    connect=c.post("/api/linkedin/connect",headers=headers); assert connect.status_code==200
    state=parse_qs(urlsplit(connect.json()["url"]).query)["state"][0]
    assert c.get("/api/linkedin/callback",params={"state":"wrong","code":"test"},follow_redirects=False).headers["location"]=="/?linkedin=error"
    # Invalid callback clears its browser cookie, requiring a fresh attempt.
    connect=c.post("/api/linkedin/connect",headers=headers)
    state=parse_qs(urlsplit(connect.json()["url"]).query)["state"][0]
    monkeypatch.setattr(LinkedInProvider,"exchange_code",lambda self,code: {"token":"private-token","expires_in":3600,"member_id":"member123","name":"Camille"})
    r=c.get("/api/linkedin/callback",params={"state":state,"code":"test"},follow_redirects=False)
    assert r.headers["location"]=="/?linkedin=connected"
    assert c.get("/api/linkedin/callback",params={"state":state,"code":"test"},follow_redirects=False).headers["location"]=="/?linkedin=error"
    with Session() as db:
        account=db.get(SocialAccount,"linkedin"); assert "private-token" not in account.encrypted_token
    status=c.get("/api/linkedin/status").json(); assert status["name"]=="Camille" and status["expiring"] and "token" not in str(status)
    assert c.post("/api/images",headers=headers,files={"file":("bad.png",b"fake","image/png")}).status_code==422
    raw=io.BytesIO();Image.new("RGB",(5,5),"red").save(raw,format="PNG")
    result=c.post("/api/images",headers=headers,files={"file":("image.png",raw.getvalue(),"image/png")}); assert result.status_code==201
    image_id=result.json()["id"]; assert c.get('/api/images/'+image_id).headers['content-type'].startswith('image/jpeg')
    assert c.post("/api/posts",headers=headers,json={"content":"test", "image_id":image_id}).json()["image_id"]==image_id
    called=[]
    monkeypatch.setattr(LinkedInProvider,"upload_image",lambda self,token,member_id,data,mime: called.append((token,member_id,mime)) or "urn:li:image:123")
    assert c.post(f"/api/images/{image_id}/linkedin",headers=headers).json()["status"]=="uploaded_processing_unverified"
    assert called==[("private-token","member123","image/jpeg")]
    assert c.post("/api/linkedin/disconnect",headers=headers).status_code==200
    assert not c.get("/api/linkedin/status").json()["connected"]

def test_upload_refuses_untrusted_url(monkeypatch):
    calls=[]
    def handler(request):
        calls.append(str(request.url))
        return httpx.Response(200,json={"value":{"uploadUrl":"https://evil.example/steal","image":"urn:li:image:123"}})
    real_client=httpx.Client
    monkeypatch.setattr("app.providers.linkedin.httpx.Client",lambda **kwargs: real_client(transport=httpx.MockTransport(handler)))
    with pytest.raises(ProviderError): LinkedInProvider().upload_image("secret","member",b"data","image/jpeg")
    assert len(calls)==1


def test_linkedin_http_contract(monkeypatch):
    monkeypatch.setenv("LINKEDIN_CLIENT_ID","client")
    monkeypatch.setenv("LINKEDIN_CLIENT_SECRET","secret")
    requests=[]
    def handler(request):
        requests.append(request)
        if request.url.path.endswith("/accessToken"):
            return httpx.Response(200,json={"access_token":"access-token","expires_in":3600})
        if request.url.path.endswith("/userinfo"):
            assert request.headers["authorization"]=="Bearer access-token"
            return httpx.Response(200,json={"sub":"member123","name":"Camille"})
        if request.url.path == "/rest/images":
            assert request.headers["linkedin-version"]
            assert b"urn:li:person:member123" in request.content
            return httpx.Response(200,json={"value":{"uploadUrl":"https://www.linkedin.com/dms-uploads/123","image":"urn:li:image:123"}})
        if request.url.host == "www.linkedin.com" and request.method == "PUT":
            assert request.content==b"image-data" and request.headers["authorization"]=="Bearer access-token"
            return httpx.Response(201)
        raise AssertionError(str(request.url))
    real_client=httpx.Client
    monkeypatch.setattr("app.providers.linkedin.httpx.Client",lambda **kwargs: real_client(transport=httpx.MockTransport(handler)))
    provider=LinkedInProvider()
    profile=provider.exchange_code("temporary-code")
    assert profile["member_id"]=="member123"
    assert provider.upload_image(profile["token"],profile["member_id"],b"image-data","image/jpeg")=="urn:li:image:123"
    assert len(requests)==4
