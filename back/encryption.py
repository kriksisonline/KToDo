from cryptography.fernet import Fernet
import base64


def get_fernet(key: str):
    return Fernet(key)

def encrypt_data(data: str, key: str) -> str:
    f = get_fernet(key)
    return f.encrypt(data.encode()).decode()

def decrypt_data(token: str, key: str) -> str:
    f = get_fernet(key)
    return f.decrypt(token.encode()).decode()