import uuid
from datetime import datetime, timedelta, timezone

import bcrypt
import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from config import ACCESS_TOKEN_EXPIRE_MINUTES, ALGORITHM, REFRESH_TOKEN_DAYS, SECRET_KEY
from database.database import RefreshTokenDB, UserDB, get_db

bearer_scheme = HTTPBearer(auto_error=False)


def _unauthorized(message: str) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail=message,
        headers={"WWW-Authenticate": "Bearer"},
    )


# ---------- Password ----------
def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode()[:72], bcrypt.gensalt()).decode()


def verify_password(password: str, password_hash: str) -> bool:
    return bcrypt.checkpw(password.encode()[:72], password_hash.encode())


# ---------- Tokens ----------
def create_access_token(user_id: int) -> str:
    payload = {
        "sub": str(user_id),
        "type": "access",
        "exp": datetime.now(timezone.utc) + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES),
    }
    return jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)


def create_refresh_token(db: Session, user_id: int) -> str:
    expires = datetime.now(timezone.utc) + timedelta(days=REFRESH_TOKEN_DAYS)
    payload = {
        "sub": str(user_id),
        "type": "refresh",
        "jti": uuid.uuid4().hex,  # darek token alag banave
        "exp": expires,
    }
    token = jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)

    db.add(RefreshTokenDB(
        refresh_token=token,
        user_id=user_id,
        expires_at=expires.replace(tzinfo=None),
    ))
    db.commit()
    return token


def decode_token(token: str, expected_type: str) -> dict:
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
    except jwt.ExpiredSignatureError:
        raise _unauthorized("Token expired")
    except jwt.InvalidTokenError:
        raise _unauthorized("Invalid token")

    if payload.get("type") != expected_type:
        raise _unauthorized("Wrong token type")
    return payload


def issue_token_pair(db: Session, user_id: int) -> dict:
    return {
        "access_token": create_access_token(user_id),
        "refresh_token": create_refresh_token(db, user_id),
        "token_type": "bearer",
    }


def rotate_refresh_token(db: Session, refresh_token: str) -> dict:
    """Juno refresh token delete karine navi jodi aape."""
    payload = decode_token(refresh_token, "refresh")

    record = db.query(RefreshTokenDB).filter(RefreshTokenDB.refresh_token == refresh_token).first()
    if record is None:
        raise _unauthorized("Refresh token is no longer valid")

    db.delete(record)
    db.commit()
    return issue_token_pair(db, int(payload["sub"]))


def revoke_refresh_token(db: Session, refresh_token: str) -> None:
    """Logout mate."""
    record = db.query(RefreshTokenDB).filter(RefreshTokenDB.refresh_token == refresh_token).first()
    if record:
        db.delete(record)
        db.commit()


# ---------- Current user ----------
def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> UserDB:
    if credentials is None:
        raise _unauthorized("Not authenticated")

    payload = decode_token(credentials.credentials, "access")
    user = db.get(UserDB, int(payload["sub"]))
    if user is None:
        raise _unauthorized("User not found")
    return user