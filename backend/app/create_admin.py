"""Create or reset the single local administrator without putting a password in shell history."""
import getpass
from sqlalchemy import select
from .database import SessionLocal
from .models import Admin, LoginSession
from .security import hash_password

def main():
    username = input("Identifiant administrateur : ").strip()
    if not username or len(username) > 80: raise SystemExit("Identifiant invalide")
    password = getpass.getpass("Mot de passe (12 caractères minimum) : ")
    if len(password) < 12 or password != getpass.getpass("Confirmer : "):
        raise SystemExit("Mot de passe trop court ou confirmation incorrecte")
    with SessionLocal() as db:
        admin = db.scalar(select(Admin))
        if admin:
            admin.username = username
            admin.password_hash = hash_password(password)
            db.query(LoginSession).delete()
        else: db.add(Admin(username=username, password_hash=hash_password(password)))
        db.commit()
    print("Administrateur configuré.")

if __name__ == "__main__": main()
