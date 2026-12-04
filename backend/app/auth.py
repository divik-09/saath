"""Sign-in: Google proves the email, we check the campus domain, then issue our own session cookie."""
from datetime import datetime, timedelta, timezone

import jwt
from fastapi import Cookie, Depends, HTTPException
from sqlalchemy.orm import Session

from .config import get_settings
from .db import get_db
from .models import User

COOKIE = "saath_session"
SESSION_DAYS = 30


def verify_google_credential(credential: str) -> dict:
    """Validate a Google ID token (signature, audience, expiry) and return email + name."""
    from google.auth.transport import requests as google_requests
    from google.oauth2 import id_token

    info = id_token.verify_oauth2_token(credential, google_requests.Request(), get_settings().google_client_id)
    if not info.get("email_verified"):
        raise ValueError("email not verified")
    return {"email": info["email"], "name": info.get("name") or info["email"].split("@")[0]}


def email_allowed(email: str) -> bool:
    domains = get_settings().allowed_domains
    return not domains or email.lower().rsplit("@", 1)[-1] in domains


def create_session_token(user_id: int) -> str:
    exp = datetime.now(timezone.utc) + timedelta(days=SESSION_DAYS)
    return jwt.encode({"sub": str(user_id), "exp": exp}, get_settings().secret_key, algorithm="HS256")


def optional_user(saath_session: str | None = Cookie(default=None), db: Session = Depends(get_db)) -> User | None:
    if not saath_session:
        return None
    try:
        payload = jwt.decode(saath_session, get_settings().secret_key, algorithms=["HS256"])
    except jwt.PyJWTError:
        return None
    return db.get(User, int(payload["sub"]))


def current_user(user: User | None = Depends(optional_user)) -> User:
    if user is None:
        raise HTTPException(401, "Sign in to continue")
    return user


def onboarded_user(user: User = Depends(current_user)) -> User:
    if user.onboarded_at is None:
        raise HTTPException(403, "Add your name and WhatsApp number first")
    return user


def is_admin(user: User) -> bool:
    return user.email.lower() in get_settings().admins


def admin_user(user: User = Depends(current_user)) -> User:
    if not is_admin(user):
        raise HTTPException(403, "Admins only")
    return user
