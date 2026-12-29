from sqlalchemy.orm import Session
from . import repositories

def create_draft(db: Session, data):
    return repositories.create_post(db, data)
