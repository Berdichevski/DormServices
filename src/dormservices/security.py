import uuid
from datetime import UTC, datetime, timedelta

import jwt
from pwdlib import PasswordHash

from dormservices.config import get_settings

ALGORITHM = "HS256"
password_hash = PasswordHash.recommended()
DUMMY_HASH = password_hash.hash("not-a-real-password")


def hash_password(password: str) -> str:
    return password_hash.hash(password)


def verify_password(password: str, hashed_password: str) -> bool:
    return password_hash.verify(password, hashed_password)


def verify_dummy_password(password: str) -> None:
    password_hash.verify(password, DUMMY_HASH)


def create_access_token(user_id: uuid.UUID, auth_version: int) -> str:
    settings = get_settings()
    now = datetime.now(UTC)
    expires_at = now + timedelta(minutes=settings.access_token_expire_minutes)
    payload = {
        "sub": str(user_id),
        "iat": now,
        "exp": expires_at,
        "type": "access",
        "ver": auth_version,
    }
    return jwt.encode(payload, settings.secret_key, algorithm=ALGORITHM)


def decode_access_token(token: str) -> tuple[uuid.UUID, int]:
    settings = get_settings()
    payload = jwt.decode(token, settings.secret_key, algorithms=[ALGORITHM])
    if payload.get("type") != "access" or not payload.get("sub"):
        raise jwt.InvalidTokenError("Некорректные данные токена")
    auth_version = payload.get("ver")
    if not isinstance(auth_version, int):
        raise jwt.InvalidTokenError("Некорректная версия токена")
    return uuid.UUID(payload["sub"]), auth_version
