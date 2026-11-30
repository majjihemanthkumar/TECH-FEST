from typing import Callable, Optional
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import get_db
from app.core.security import RoleEnum, decode_access_token
from app.models.user import User

bearer_scheme = HTTPBearer(auto_error=False)


def get_token_from_request(
    request: Request,
    bearer_token: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
) -> Optional[str]:
    """Extract token from Authorization Bearer header or signed HTTP-only cookie."""
    if bearer_token and bearer_token.credentials:
        return bearer_token.credentials
    cookie_token = request.cookies.get(settings.COOKIE_NAME)
    if cookie_token:
        return cookie_token
    return None


def get_current_user(
    token: Optional[str] = Depends(get_token_from_request),
    db: Session = Depends(get_db),
) -> User:
    """Validate token and resolve current authenticated user."""
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    if not token:
        raise credentials_exception

    payload = decode_access_token(token)
    if payload is None:
        raise credentials_exception

    user_id = payload.get("sub")
    if user_id is None:
        raise credentials_exception

    user = db.query(User).filter(User.id == int(user_id)).first()
    if user is None:
        raise credentials_exception
    return user


def get_current_active_user(
    current_user: User = Depends(get_current_user),
) -> User:
    """Ensure the authenticated user account is active."""
    if not current_user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Inactive user account"
        )
    return current_user


def get_optional_current_user(
    token: Optional[str] = Depends(get_token_from_request),
    db: Session = Depends(get_db),
) -> Optional[User]:
    """Resolve current user if valid session exists; otherwise return None."""
    if not token:
        return None
    payload = decode_access_token(token)
    if not payload:
        return None
    user_id = payload.get("sub")
    if not user_id:
        return None
    try:
        user = db.query(User).filter(User.id == int(user_id)).first()
        if user and user.is_active:
            return user
    except Exception:
        return None
    return None


def normalize_role(role_str: Optional[str]) -> str:
    """Normalize role string, mapping aliases to authoritative canonical names."""
    if not role_str:
        return ""
    r = role_str.strip().upper()
    if r in ("JURY_MEMBER", "JUROR"):
        return RoleEnum.JURY.value
    return r


def require_roles(*allowed_roles) -> Callable:
    """Dependency factory checking that current user has one of the required roles."""
    def role_checker(current_user: User = Depends(get_current_active_user)) -> User:
        flat_roles = []
        for r in allowed_roles:
            if isinstance(r, (list, tuple, set)):
                flat_roles.extend(r)
            else:
                flat_roles.append(r)
        allowed_values = set()
        for r in flat_roles:
            val = r.value if isinstance(r, RoleEnum) else str(r)
            allowed_values.add(val)
            # Expand aliases
            if val == RoleEnum.JURY.value:
                allowed_values.add("JURY_MEMBER")
            elif val == "JURY_MEMBER":
                allowed_values.add(RoleEnum.JURY.value)

        user_role_norm = normalize_role(current_user.role)
        if current_user.role not in allowed_values and user_role_norm not in allowed_values:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Operation not permitted for role '{current_user.role}'. Required: {sorted(list(allowed_values))}"
            )
        return current_user
    return role_checker


# Scope Guards for Multi-Tenant Scoping (Institution / Section / Zone)
def assert_institution_scope(user: User, target_institution_id: int) -> None:
    """Assert user has permission to access the target institution's resources."""
    if user.role in [RoleEnum.SUPER_ADMIN.value, RoleEnum.ADMIN.value, RoleEnum.STATE_DIRECTOR.value]:
        return  # Global/statewide scope
    if user.institution_id != target_institution_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Access denied: user is scoped to institution ID {user.institution_id}, requested {target_institution_id}"
        )


def assert_section_scope(user: User, target_department_id: int) -> None:
    """Assert user has permission to access the target department/section."""
    if user.role in [RoleEnum.SUPER_ADMIN.value, RoleEnum.ADMIN.value, RoleEnum.STATE_DIRECTOR.value]:
        return
    if user.role == RoleEnum.PRINCIPAL.value:
        return  # Principal has full visibility across all departments in their own institution
    if user.department_id != target_department_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Access denied: user is scoped to department ID {user.department_id}, requested {target_department_id}"
        )


def assert_zone_scope(user: User, target_zone_id: int) -> None:
    """Assert user has permission to access the target zone."""
    if user.role in [RoleEnum.SUPER_ADMIN.value, RoleEnum.ADMIN.value, RoleEnum.STATE_DIRECTOR.value]:
        return
    if user.role == RoleEnum.ZONAL_PRINCIPAL.value:
        if user.assigned_zone_id != target_zone_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Access denied: user is scoped to zone ID {user.assigned_zone_id}, requested {target_zone_id}"
            )
