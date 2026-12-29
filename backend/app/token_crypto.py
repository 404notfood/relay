import os
from cryptography.fernet import Fernet, InvalidToken

def get_cipher():
    key=os.getenv("TOKEN_ENCRYPTION_KEY", "")
    if not key: raise ValueError("Clé de chiffrement absente")
    try: return Fernet(key.encode("ascii"))
    except (ValueError, UnicodeEncodeError): raise ValueError("Clé de chiffrement invalide") from None

def encrypt_token(token: str) -> str:
    return get_cipher().encrypt(token.encode()).decode()

def decrypt_token(value: str) -> str:
    try: return get_cipher().decrypt(value.encode()).decode()
    except (InvalidToken, ValueError, UnicodeError): raise ValueError("Impossible de déchiffrer le jeton") from None
