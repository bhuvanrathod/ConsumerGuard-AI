"""
auth.py
-------
Authentication utilities: password hashing, JWT token creation/verification.
"""

import os
import secrets
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional

from dotenv import load_dotenv
from jose import JWTError, jwt
from passlib.context import CryptContext

load_dotenv()

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parent.parent
_SECRET_FILE = PROJECT_ROOT / "data" / ".jwt_secret"


def _load_secret_key() -> str:
    """
    Return the JWT signing key.

    JWT_SECRET_KEY from the environment wins. Otherwise a random key is
    generated once and stored in data/.jwt_secret (git-ignored), so sessions
    survive restarts without a publicly known default key.
    """
    configured = os.environ.get("JWT_SECRET_KEY", "").strip()
    if configured:
        return configured

    _SECRET_FILE.parent.mkdir(parents=True, exist_ok=True)
    try:
        # "x" mode: only one process can create the file.
        with open(_SECRET_FILE, "x", encoding="utf-8") as handle:
            handle.write(secrets.token_urlsafe(48))
    except FileExistsError:
        pass

    key = _SECRET_FILE.read_text(encoding="utf-8").strip()
    if not key:
        raise RuntimeError(f"JWT secret file '{_SECRET_FILE}' is empty. Delete it and restart.")
    return key


SECRET_KEY = _load_secret_key()
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 60 * 24  # 24 hours

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


# ---------------------------------------------------------------------------
# Password utilities
# ---------------------------------------------------------------------------

def hash_password(password: str) -> str:
    return pwd_context.hash(password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    return pwd_context.verify(plain_password, hashed_password)


# ---------------------------------------------------------------------------
# JWT utilities
# ---------------------------------------------------------------------------

def create_access_token(data: dict, expires_delta: Optional[timedelta] = None) -> str:
    to_encode = data.copy()
    expire = datetime.utcnow() + (expires_delta or timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES))
    to_encode.update({"exp": expire})
    return jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)


def decode_access_token(token: str) -> Optional[dict]:
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        return payload
    except JWTError:
        return None
