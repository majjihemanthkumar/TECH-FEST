import bcrypt
from datetime import datetime, timedelta, timezone
from enum import Enum
from typing import Any, Dict, Optional
from jose import JWTError, jwt
from app.core.config import settings


class RoleEnum(str, Enum):
    SUPER_ADMIN = "SUPER_ADMIN"
    STATE_DIRECTOR = "STATE_DIRECTOR"
    ADMIN = "ADMIN"
    VALIDATOR = "VALIDATOR"
    HOS = "HOS"
    PRINCIPAL = "PRINCIPAL"
    ZONAL_PRINCIPAL = "ZONAL_PRINCIPAL"
    JURY = "JURY"
    JURY_MEMBER = "JURY"
    STUDENT = "STUDENT"
    FACULTY_MENTOR = "FACULTY_MENTOR"



def hash_password(password: str) -> str:
    """Hash password using native bcrypt with secure salt generation."""
    # Bcrypt maximum input length is 72 bytes
    pwd_bytes = password.encode("utf-8")[:72]
    salt = bcrypt.gensalt(rounds=12)
    hashed = bcrypt.hashpw(pwd_bytes, salt)
    return hashed.decode("utf-8")


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify plain password against stored bcrypt hash."""
    try:
        pwd_bytes = plain_password.encode("utf-8")[:72]
        hash_bytes = hashed_password.encode("utf-8")
        return bcrypt.checkpw(pwd_bytes, hash_bytes)
    except Exception:
        return False


def create_access_token(
    data: Dict[str, Any],
    expires_delta: Optional[timedelta] = None
) -> str:
    """Create signed JWT access token for session management."""
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.now(timezone.utc) + expires_delta
    else:
        expire = datetime.now(timezone.utc) + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(to_encode, settings.SECRET_KEY, algorithm=settings.ALGORITHM)
    return encoded_jwt


def decode_access_token(token: str) -> Optional[Dict[str, Any]]:
    """Decode and validate a signed JWT session token."""
    try:
        payload = jwt.decode(
            token,
            settings.SECRET_KEY,
            algorithms=[settings.ALGORITHM]
        )
        return payload
    except JWTError:
        return None
