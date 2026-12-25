from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session

from flowcraft.config import get_settings
from flowcraft.database import get_db
from flowcraft.deps import get_current_user
from flowcraft.models import User
from flowcraft.ratelimit import AttemptLimiter
from flowcraft.schemas import LoginIn, TokenOut, UserOut
from flowcraft.security import create_access_token, verify_password

router = APIRouter(prefix="/api/auth", tags=["auth"])

_settings = get_settings()
_login_limiter = AttemptLimiter(_settings.login_max_failures, _settings.login_window_seconds)


@router.post("/login", response_model=TokenOut)
def login(body: LoginIn, request: Request, db: Session = Depends(get_db)):
    email = body.email.lower()
    client_ip = request.client.host if request.client else "unknown"
    throttle_key = f"{client_ip}:{email}"
    _login_limiter.check(throttle_key)

    user = db.query(User).filter(User.email == email).first()
    if not user or not verify_password(body.password, user.password_hash):
        _login_limiter.record(throttle_key)
        raise HTTPException(status_code=401, detail="Bad email or password")

    _login_limiter.reset(throttle_key)
    token = create_access_token(user_id=user.id, role=user.role)
    return TokenOut(access_token=token, role=user.role, email=user.email)


@router.get("/me", response_model=UserOut)
def me(user: User = Depends(get_current_user)):
    return user
