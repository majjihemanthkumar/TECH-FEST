import os
from fastapi import Request
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import decode_access_token
from app.models.user import User

# Configure templates relative to app directory
templates_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), "templates")
templates = Jinja2Templates(directory=templates_path)
templates.env.globals["settings"] = settings


def get_optional_user(request: Request, db: Session) -> User | None:
    """Helper to optionally resolve an authenticated user from session cookie or Authorization header."""
    token = request.cookies.get(settings.COOKIE_NAME)
    if not token:
        auth = request.headers.get("Authorization")
        if auth and auth.startswith("Bearer "):
            token = auth.split("Bearer ", 1)[1].strip()
    if not token:
        return None
    payload = decode_access_token(token)
    if not payload:
        return None
    user_id = payload.get("sub")
    if not user_id:
        return None
    return db.query(User).filter(User.id == int(user_id)).first()
