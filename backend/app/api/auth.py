from fastapi import APIRouter
from sqlalchemy import func, select

from app.core.config import settings
from app.core.deps import CurrentUser, DbSession
from app.core.errors import Forbidden, Unauthorized
from app.core.security import create_access_token, verify_password
from app.models import User
from app.schemas import AppConfigOut, LoginRequest, TokenResponse, UserOut

router = APIRouter(tags=["auth"])


@router.post("/auth/login", response_model=TokenResponse)
def login(data: LoginRequest, db: DbSession):
    user = db.scalar(select(User).where(func.lower(User.email) == data.email.lower()))
    if user is None or not verify_password(data.password, user.hashed_password):
        raise Unauthorized("invalid_credentials", "Incorrect email or password.")
    if not user.is_active:
        raise Forbidden("inactive_user", "This account has been deactivated.")
    return TokenResponse(access_token=create_access_token(user.id, user.role.value), user=user)


@router.get("/auth/me", response_model=UserOut)
def me(user: CurrentUser):
    return user


@router.get("/status")
def status():
    """Public: lets the website show an "expired" page before anyone signs in."""
    expires = settings.expires_at_utc
    return {"expired": settings.is_expired(), "expires_at": expires.isoformat() if expires else None}


@router.get("/config", response_model=AppConfigOut)
def app_config(_: CurrentUser):
    return AppConfigOut(
        approval_threshold=settings.approval_threshold,
        currency=settings.currency,
        mail_ui_url=settings.mail_ui_url,
    )
