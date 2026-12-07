from datetime import datetime, timedelta, timezone
from typing import Literal

from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from jose import JWTError, jwt
from pwdlib import PasswordHash
from sqlalchemy.orm import Session

from app import config
from app.database import get_db
from app.models.user import User

TokenType = Literal["access", "refresh"]

password_hash = PasswordHash.recommended()

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/login")


def _secret_key() -> str:
    """Fail loudly if SECRET_KEY is missing, instead of signing tokens with None."""
    if not config.SECRET_KEY:
        raise RuntimeError("SECRET_KEY environment variable is not set.")
    return config.SECRET_KEY


def hash_password(password: str) -> str:
    return password_hash.hash(password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    return password_hash.verify(plain_password, hashed_password)


def _create_token(user_id: int, token_type: TokenType, expires_delta: timedelta) -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "sub": str(user_id),        # who the token belongs to
        "type": token_type,         # "access" or "refresh"
        "iat": now,                 # issued at
        "exp": now + expires_delta, # expires at
    }
    return jwt.encode(payload, _secret_key(), algorithm=config.ALGORITHM)


def create_access_token(user_id: int) -> str:
    return _create_token(
        user_id,
        "access",
        timedelta(minutes=config.ACCESS_TOKEN_EXPIRE_MINUTES),
    )


def create_refresh_token(user_id: int) -> str:
    return _create_token(
        user_id,
        "refresh",
        timedelta(days=config.REFRESH_TOKEN_EXPIRE_DAYS),
    )


def create_token_pair(user_id: int) -> dict:
    return {
        "access_token": create_access_token(user_id),
        "refresh_token": create_refresh_token(user_id),
        "token_type": "bearer",
        "expires_in": config.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
    }


def _credentials_exception() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )


def decode_token(token: str, expected_type: TokenType) -> int:
    """Validate a JWT and return the user ID it was issued for.

    Rejects expired tokens, bad signatures and tokens of the wrong type,
    so a refresh token can't be used to call the API and vice versa.
    """
    try:
        payload = jwt.decode(token, _secret_key(), algorithms=[config.ALGORITHM])
        if payload.get("type") != expected_type:
            raise _credentials_exception()
        user_id = payload.get("sub")
        if user_id is None:
            raise _credentials_exception()
        return int(user_id)
    except (JWTError, ValueError):
        raise _credentials_exception()


def get_user_by_id(db: Session, user_id: int) -> User:
    user = db.get(User, user_id)
    if user is None:
        raise _credentials_exception()
    return user


def get_current_user(
    token: str = Depends(oauth2_scheme),
    db: Session = Depends(get_db),
) -> User:
    user_id = decode_token(token, "access")
    return get_user_by_id(db, user_id)