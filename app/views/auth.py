from fastapi import APIRouter, Depends, Request, Response
from fastapi.responses import HTMLResponse, RedirectResponse
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import get_db
from app.views.deps import templates, get_optional_user

router = APIRouter(tags=["Web Auth Views"])


@router.get("/login", response_class=HTMLResponse)
def login_page(request: Request, db: Session = Depends(get_db)):
    user = get_optional_user(request, db)
    if user:
        return RedirectResponse(url="/dashboard", status_code=302)
    return templates.TemplateResponse(request=request, name="login.html", context={"user": None})


@router.post("/auth/logout")
def web_logout(response: Response):
    res = RedirectResponse(url="/login", status_code=303)
    res.delete_cookie(key=settings.COOKIE_NAME)
    return res
