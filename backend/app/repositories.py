from sqlalchemy import select
from sqlalchemy.orm import Session
from .models import Post

def list_posts(db: Session) -> list[Post]:
    return list(db.scalars(select(Post).order_by(Post.id.desc())))

def create_post(db: Session, data) -> Post:
    post = Post(content=data.content, publish_at=data.publish_at, image_url=str(data.image_url) if data.image_url else None, status="draft", image_id=data.image_id)
    db.add(post)
    db.commit()
    db.refresh(post)
    return post
