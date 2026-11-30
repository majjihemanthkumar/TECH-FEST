from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_active_user, get_db
from app.core.audit import log_audit_event
from app.core.config import settings
from app.core.security import create_access_token, verify_password
from app.models.user import User
from app.schemas.auth import LoginRequest, TokenResponse, UserMeResponse

router = APIRouter(prefix="/auth", tags=["Authentication"])


from app.core.rate_limiter import RateLimiter

@router.post("/login", response_model=TokenResponse)
def login(
    payload: LoginRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
):
    """Authenticate user with email and password, returning JWT token and setting secure cookie."""
    client_ip = request.client.host if request.client else "unknown"
    rate_key = f"{client_ip}:{payload.email.lower().strip()}"

    # Enforce brute-force lockout protection
    RateLimiter.check_login_rate_limit(rate_key)

    user = db.query(User).filter(User.email == payload.email.lower().strip()).first()
    if not user or not verify_password(payload.password, user.password_hash):
        RateLimiter.record_login_attempt(rate_key, success=False)
        log_audit_event(
            db=db,
            action="LOGIN_FAILED",
            target_table="users",
            user_id=user.id if user else None,
            after_state={"attempted_email": payload.email},
            ip_address=client_ip,
        )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account is inactive. Contact system administrator.",
        )

    # Authentication successful: clear failure tracking
    RateLimiter.record_login_attempt(rate_key, success=True)

    # Record successful login timestamp
    user.last_login = datetime.now(timezone.utc)
    db.commit()

    # Generate token
    token_data = {
        "sub": str(user.id),
        "email": user.email,
        "role": user.role,
        "full_name": user.full_name,
        "institution_id": user.institution_id,
        "department_id": user.department_id,
        "assigned_zone_id": user.assigned_zone_id,
    }
    access_token = create_access_token(data=token_data)

    # Set hardened secure HTTP-only cookie
    response.set_cookie(
        key=settings.COOKIE_NAME,
        value=access_token,
        httponly=settings.SESSION_COOKIE_HTTPONLY,
        max_age=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        expires=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        samesite=settings.SESSION_COOKIE_SAMESITE,
        secure=settings.SESSION_COOKIE_SECURE or (not settings.DEBUG),
    )

    # Immutable audit event
    log_audit_event(
        db=db,
        action="LOGIN_SUCCESS",
        target_table="users",
        target_record_id=user.id,
        user_id=user.id,
        after_state={"role": user.role, "email": user.email},
        ip_address=request.client.host if request.client else None
    )

    return TokenResponse(
        access_token=access_token,
        token_type="bearer",
        role=user.role,
        full_name=user.full_name,
        user_id=user.id,
    )


@router.post("/logout")
def logout(
    request: Request,
    response: Response,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """Log out authenticated user, record audit event, and clear session cookie."""
    response.delete_cookie(key=settings.COOKIE_NAME)
    log_audit_event(
        db=db,
        action="LOGOUT",
        target_table="users",
        target_record_id=current_user.id,
        user_id=current_user.id,
        ip_address=request.client.host if request.client else None
    )
    return {"message": "Logged out successfully"}


@router.get("/me", response_model=UserMeResponse)
def get_me(current_user: User = Depends(get_current_active_user)):
    """Retrieve profile and scope attributes of currently authenticated user."""
    return UserMeResponse(
        id=current_user.id,
        email=current_user.email,
        full_name=current_user.full_name,
        role=current_user.role,
        institution_id=current_user.institution_id,
        institution_name=current_user.institution.name if current_user.institution else None,
        department_id=current_user.department_id,
        department_name=current_user.department.name if current_user.department else None,
        assigned_zone_id=current_user.assigned_zone_id,
        is_active=current_user.is_active,
    )
