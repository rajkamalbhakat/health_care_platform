"""
Security helpers: encryption, password hashing and login tokens.

1. ENCRYPTION (AES-256-GCM)
   Health data (symptoms, photos, chats, prescriptions) is encrypted before it
   is saved. If someone copies the database file, they see only random bytes.
   GCM mode also detects if the data was tampered with.

2. PASSWORD HASHING (Argon2)
   We never store passwords. We store a "hash": a one-way scrambled version.
   At login we hash what the user typed and compare.

3. TOKENS
   After login the user gets a long random token. The browser sends it with
   every request. We store only a SHA-256 hash of it, so a leaked database
   cannot be used to log in.
"""

import base64
import re
import hashlib
import os
import secrets

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from . import config

# ---------------------------------------------------------------- encryption


def _load_key() -> bytes:
    """Return the 32-byte encryption key (from DATA_KEY, or a dev key file)."""
    if config.DATA_KEY:
        # 64 hex characters, or the base64 text that Render's "Generate" button makes.
        is_hex = re.fullmatch(r"[0-9a-fA-F]{64}", config.DATA_KEY)
        key = bytes.fromhex(config.DATA_KEY) if is_hex else base64.b64decode(config.DATA_KEY)
    else:
        config.DATA_DIR.mkdir(parents=True, exist_ok=True)
        key_file = config.DATA_DIR / ".dev-data-key"
        if not key_file.exists():
            key_file.write_text(secrets.token_hex(32))
            print(f"[security] DATA_KEY not set - created a development key at {key_file}")
        key = bytes.fromhex(key_file.read_text().strip())
    if len(key) != 32:
        raise ValueError("DATA_KEY must be 32 bytes, written as 64 hex characters or as base64")
    return key


_aes = None


def _cipher() -> AESGCM:
    # Load the key the first time it is needed, then reuse it.
    global _aes
    if _aes is None:
        _aes = AESGCM(_load_key())
    return _aes


def encrypt_bytes(data: bytes) -> bytes:
    """Encrypt bytes. Output = 12-byte random nonce + encrypted data."""
    nonce = os.urandom(12)  # must be different every time
    return nonce + _cipher().encrypt(nonce, data, None)


def decrypt_bytes(blob: bytes) -> bytes:
    """Reverse of encrypt_bytes."""
    nonce, encrypted = blob[:12], blob[12:]
    return _cipher().decrypt(nonce, encrypted, None)


# ------------------------------------------------------------------ passwords

_hasher = PasswordHasher()


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def check_password(password: str, stored_hash: str) -> bool:
    try:
        return _hasher.verify(stored_hash, password)
    except VerifyMismatchError:
        return False


# --------------------------------------------------------------------- tokens


def new_token() -> str:
    """A long random string that is practically impossible to guess."""
    return secrets.token_urlsafe(32)


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def new_room_id() -> str:
    """Random name for a video-call room."""
    return "gc-" + secrets.token_hex(9)
