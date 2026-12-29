from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from threading import Barrier, Lock
import httpx
import pytest
from cryptography.fernet import Fernet
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from app.database import Base
from app.models import Post, PublicationAttempt, SocialAccount
from app.token_crypto import encrypt_token
from app.worker import run_once, claim
from app.providers.linkedin import LinkedInProvider, ProviderError

@pytest.fixture
def db_setup(tmp_path, monkeypatch):
    monkeypatch.setenv("TOKEN_ENCRYPTION_KEY",Fernet.generate_key().decode())
    monkeypatch.setenv("PUBLISHING_ENABLED","true")
    engine=create_engine(f"sqlite:///{(tmp_path / 'test.db').as_posix()}",connect_args={"check_same_thread":False,"timeout":10})
    Base.metadata.create_all(engine)
    Session=sessionmaker(bind=engine,expire_on_commit=False)
    yield Session
    engine.dispose()

def seed(Session):
    now=datetime.now(timezone.utc)
    with Session() as db:
        db.add_all([Post(content="Due",status="approved",publish_at=now-timedelta(minutes=1)),Post(content="Future",status="approved",publish_at=now+timedelta(days=1)),Post(content="Draft",status="draft",publish_at=now-timedelta(days=1)),Post(content="Cancelled",status="cancelled",publish_at=now-timedelta(days=1))])
        db.add(SocialAccount(provider="linkedin",member_id="person",display_name="Test",encrypted_token=encrypt_token("secret"),expires_at=now+timedelta(days=1)))
        db.commit()

def test_simulation_eligible_without_network_and_keeps_approval(db_setup,monkeypatch):
    seed(db_setup)
    def no_network(*args,**kwargs): raise AssertionError("Network forbidden in simulation")
    monkeypatch.setattr(LinkedInProvider,"publish",no_network)
    with db_setup() as db:
        assert run_once(db)==1
        assert db.get(Post,1).status=="approved"
        attempt=db.scalar(select(PublicationAttempt));assert attempt.mode=="simulation" and attempt.outcome=="simulated"

def test_uncertain_is_never_retried(db_setup):
    seed(db_setup)
    class Uncertain:
        count=0
        def publish(self,*args):
            self.count+=1
            raise TimeoutError("sensitive exception must not be stored")
    provider=Uncertain()
    with db_setup() as db:
        assert run_once(db,simulation=False,provider=provider)==1
        assert db.get(Post,1).status=="failed"
        attempt=db.scalar(select(PublicationAttempt)); assert attempt.outcome=="uncertain" and "sensitive" not in attempt.error
        assert run_once(db,simulation=False,provider=provider)==0
    assert provider.count==1

def test_disabled_mode_and_preflight_never_call_provider(db_setup,monkeypatch):
    seed(db_setup)
    class Never:
        def publish(self,*args): raise AssertionError("should not publish")
    monkeypatch.setenv("PUBLISHING_ENABLED","false")
    with db_setup() as db:
        with pytest.raises(RuntimeError):run_once(db,simulation=False,provider=Never())
        assert db.get(Post,1).status=="approved"
    monkeypatch.setenv("PUBLISHING_ENABLED","true")
    with db_setup() as db:
        db.get(Post,1).image_url="https://example.org/image.jpg";db.commit()
        assert run_once(db,simulation=False,provider=Never())==1
        assert db.get(Post,1).status=="failed"
        assert db.scalar(select(PublicationAttempt)).outcome=="failed"

def test_competing_workers_claim_only_once(db_setup):
    seed(db_setup)
    barrier=Barrier(2)
    def attempt():
        with db_setup() as db:
            barrier.wait()
            return claim(db,1,datetime.now(timezone.utc))
    with ThreadPoolExecutor(max_workers=2) as pool:
        result=list(pool.map(lambda _:attempt(), range(2)))
    assert sum(x is not None for x in result)==1
    with db_setup() as db:
        assert db.get(Post,1).status=="publishing"
        assert len(list(db.scalars(select(PublicationAttempt))))==1
        assert run_once(db,simulation=False)==0

def test_confirmed_result_and_provider_http_contract(db_setup,monkeypatch):
    seed(db_setup)
    requests=[]
    def handler(request):
        requests.append(request)
        assert request.url.path=="/rest/posts"
        assert request.headers["authorization"]=="Bearer secret"
        return httpx.Response(201,headers={"x-restli-id":"urn:li:share:123"})
    client=httpx.Client
    monkeypatch.setattr("app.providers.linkedin.httpx.Client",lambda **kwargs:client(transport=httpx.MockTransport(handler)))
    with db_setup() as db:
        assert run_once(db,simulation=False)==1
        assert db.get(Post,1).status=="published"
        assert db.scalar(select(PublicationAttempt)).remote_id=="urn:li:share:123"
    assert len(requests)==1

def test_provider_handles_unconfirmed_201(monkeypatch):
    client=httpx.Client
    monkeypatch.setattr("app.providers.linkedin.httpx.Client",lambda **kwargs:client(transport=httpx.MockTransport(lambda req:httpx.Response(201))))
    with pytest.raises(ProviderError):LinkedInProvider().publish("token","person","content")
