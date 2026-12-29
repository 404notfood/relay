"""Configure LinkedIn locally without putting secrets in shell history."""
import getpass
import os
from pathlib import Path
from cryptography.fernet import Fernet
from dotenv import dotenv_values

def main():
    path=Path(".env")
    values=dotenv_values(path) if path.exists() else {}
    client_id=input("Identifiant client LinkedIn : ").strip()
    secret=getpass.getpass("Secret client LinkedIn : ").strip()
    if not client_id or not secret or any(c in client_id+secret for c in "\r\n\"\\"):
        raise SystemExit("Identifiants invalides")
    key=values.get("TOKEN_ENCRYPTION_KEY")
    if not key:
        from sqlalchemy import inspect, select
        from .database import engine, SessionLocal
        from .models import SocialAccount
        with SessionLocal() as db:
            has_account = inspect(engine).has_table("social_accounts") and db.scalar(select(SocialAccount.provider).limit(1)) is not None
        if values.get("LINKEDIN_CLIENT_ID") or has_account:
            raise SystemExit("Clé absente ; restaurer la clé précédente avant de continuer")
        key=Fernet.generate_key().decode()
    try: Fernet(key.encode())
    except ValueError: raise SystemExit("Clé existante invalide") from None
    updates={"LINKEDIN_CLIENT_ID":client_id,"LINKEDIN_CLIENT_SECRET":secret,"TOKEN_ENCRYPTION_KEY":key,"LINKEDIN_REDIRECT_URI":"https://relay404.test/api/linkedin/callback","LINKEDIN_API_VERSION":"202611"}
    lines=path.read_text(encoding="utf-8-sig").splitlines() if path.exists() else []
    lines=[line for line in lines if line.partition("=")[0].strip() not in updates]
    lines.extend(f'{name}="{value}"' for name,value in updates.items())
    path.write_text("\n".join(lines)+"\n",encoding="utf-8")
    try: os.chmod(path,0o600)
    except OSError: pass
    print("Configuration enregistrée. Redémarrez l’API ; sauvegardez la clé en lieu sûr.")

if __name__ == "__main__": main()
