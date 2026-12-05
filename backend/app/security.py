import uuid
from datetime import UTC, datetime, timedelta

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import Argon2Error, InvalidHashError

from app.config import get_settings

TOKEN_LIFETIME = timedelta(minutes=30)
_hasher = PasswordHasher()


class InvalidToken(Exception):
    pass


def hash_password(p: str) -> str:
    return _hasher.hash(p)


def verify_password(p: str, h: str) -> bool:
    try:
        return _hasher.verify(h, p)
    except (Argon2Error, InvalidHashError):
        return False


def create_token(user_id: uuid.UUID, version: int = 0) -> str:
    claims = {"sub": str(user_id), "ver": version, "exp": datetime.now(UTC) + TOKEN_LIFETIME}
    return jwt.encode(claims, get_settings().jwt_secret, algorithm="HS256")


def read_token(t: str) -> tuple[uuid.UUID, object]:
    """The user and token version a valid token claims. The version is checked against the database."""
    try:
        claims = jwt.decode(t, get_settings().jwt_secret, algorithms=["HS256"], options={"require": ["exp", "sub"]})
        return uuid.UUID(claims["sub"]), claims.get("ver")
    except (jwt.InvalidTokenError, ValueError) as error:
        raise InvalidToken from error


def decode_token(t: str) -> uuid.UUID:
    return read_token(t)[0]
