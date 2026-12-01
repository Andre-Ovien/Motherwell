import hashlib
import hmac
import json

from cryptography.fernet import Fernet
from django.conf import settings


def fingerprint_json(value):
    """Keyed fingerprint; avoid plain hashes of low-entropy health answers."""
    raw = json.dumps(value, separators=(",", ":"), sort_keys=True).encode()
    return hmac.new(settings.SECRET_KEY.encode(), raw, hashlib.sha256).hexdigest()


def encrypt_json(value):
    raw = json.dumps(value, separators=(",", ":"), sort_keys=True).encode()
    return Fernet(settings.DATA_ENCRYPTION_KEY.encode()).encrypt(raw).decode()


def decrypt_json(ciphertext):
    raw = Fernet(settings.DATA_ENCRYPTION_KEY.encode()).decrypt(ciphertext.encode())
    return json.loads(raw)
