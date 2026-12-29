"""One scheduler run. Defaults to simulation; never automatically retries an uncertain post."""
import argparse
import os
from datetime import datetime, timezone
from sqlalchemy import select, update
from sqlalchemy.orm import Session
from .database import SessionLocal
from .models import ImageAsset, Post, PublicationAttempt, SocialAccount
from .providers.linkedin import LinkedInProvider, ProviderError
from .token_crypto import decrypt_token

def utcnow(): return datetime.now(timezone.utc)

def aware(value):
    return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value.astimezone(timezone.utc)

def eligible_ids(db: Session, now: datetime, limit: int):
    return list(db.scalars(select(Post.id).where(Post.status == "approved",Post.publish_at.is_not(None),Post.publish_at <= now).order_by(Post.publish_at,Post.id).limit(limit)))

def simulate(db: Session, now: datetime, limit: int):
    ids=eligible_ids(db,now,limit)
    for post_id in ids:
        db.add(PublicationAttempt(post_id=post_id,mode="simulation",outcome="simulated",started_at=now,finished_at=now))
    db.commit()
    return len(ids)

def claim(db: Session, post_id: int, now: datetime):
    # The conditional UPDATE is the lock: PostgreSQL and SQLite serialize writers.
    result=db.execute(update(Post).where(Post.id==post_id,Post.status=="approved",Post.publish_at.is_not(None),Post.publish_at<=now).values(status="publishing").returning(Post.id)).scalar_one_or_none()
    if result is None:
        db.rollback(); return None
    attempt=PublicationAttempt(post_id=post_id,mode="live",outcome="pending",started_at=now)
    db.add(attempt); db.commit()
    return attempt.id

def finish(db: Session, post: Post, attempt: PublicationAttempt, outcome: str, error: str | None = None, remote_id: str | None = None):
    post.status = "published" if outcome == "published" else "failed"
    attempt.outcome=outcome; attempt.error=error; attempt.remote_id=remote_id; attempt.finished_at=utcnow()
    db.commit()

def run_once(db: Session, simulation: bool = True, limit: int = 100, provider=None):
    if limit < 1 or limit > 500: raise ValueError("Limite invalide")
    now=utcnow()
    if simulation: return simulate(db,now,limit)
    # Defence in depth, including when invoked programmatically.
    if os.getenv("PUBLISHING_ENABLED", "false").lower() != "true":
        raise RuntimeError("Publication réelle désactivée")
    ids=eligible_ids(db,now,limit); db.rollback()
    handled=0
    for post_id in ids:
        attempt_id=claim(db,post_id,now)
        if attempt_id is None: continue
        handled+=1
        post=db.get(Post,post_id); attempt=db.get(PublicationAttempt,attempt_id)
        account=db.get(SocialAccount,"linkedin")
        if not account or aware(account.expires_at)<=utcnow():
            finish(db,post,attempt,"failed","Compte LinkedIn absent ou expiré ; aucune requête envoyée."); continue
        asset=db.get(ImageAsset,post.image_id) if post.image_id else None
        if (post.image_url and not post.image_id) or (post.image_id and (not asset or not asset.linkedin_urn or asset.linkedin_owner!=account.member_id)):
            finish(db,post,attempt,"failed","Image non transférée vers ce compte ; aucune requête envoyée."); continue
        try: token=decrypt_token(account.encrypted_token)
        except ValueError:
            finish(db,post,attempt,"failed","Jeton illisible ; aucune requête envoyée."); continue
        # Commit the publishing state before any network call. No automatic retry on any uncertain outcome.
        try:
            remote_id=(provider or LinkedInProvider()).publish(token,account.member_id,post.content,asset.linkedin_urn if asset else None)
        except Exception:
            finish(db,post,attempt,"uncertain","Résultat incertain : vérifiez LinkedIn avant toute action."); continue
        finish(db,post,attempt,"published",remote_id=remote_id)
    return handled

def main():
    parser=argparse.ArgumentParser(description="Exécute le planificateur une fois (simulation par défaut).")
    parser.add_argument("--live",action="store_true",help="Mode réel ; nécessite aussi PUBLISHING_ENABLED=true")
    parser.add_argument("--limit",type=int,default=100)
    args=parser.parse_args()
    with SessionLocal() as db:
        count=run_once(db,simulation=not args.live,limit=args.limit)
    print(f"{count} publication(s) examinée(s) — {'réel' if args.live else 'simulation'}.")

if __name__ == "__main__": main()
