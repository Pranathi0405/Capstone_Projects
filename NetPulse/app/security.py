from datetime import datetime, timezone
import secrets

import jwt
from pwdlib import PasswordHash
from pwdlib.exceptions import PwdlibError
from pwdlib.hashers.argon2 import Argon2Hasher

from app.config import JWT_ACCESS_TOKEN_TTL, JWT_ALGORITHM, JWT_SECRET_KEY


_password_hash = PasswordHash((Argon2Hasher(),))
_dummy_hash = _password_hash.hash(secrets.token_urlsafe(32))


def hash_password(password: str) -> str:
    return _password_hash.hash(password)


def verify_password(password: str, hashed_password: str | None) -> bool:
    candidate_hash = hashed_password if hashed_password is not None else _dummy_hash
    try:
        matches = _password_hash.verify(password, candidate_hash)
    except PwdlibError:
        return False
    return hashed_password is not None and matches


def create_access_token(user_id: str) -> str:
    now = datetime.now(timezone.utc)
    return jwt.encode(
        {"sub": user_id, "iat": now, "exp": now + JWT_ACCESS_TOKEN_TTL},
        JWT_SECRET_KEY,
        algorithm=JWT_ALGORITHM,
    )


def decode_access_token(token: str) -> str | None:
    try:
        claims = jwt.decode(
            token,
            JWT_SECRET_KEY,
            algorithms=[JWT_ALGORITHM],
            options={"require": ["sub", "iat", "exp"]},
        )
    except (jwt.InvalidTokenError, TypeError, OverflowError):
        return None
    return claims["sub"]
