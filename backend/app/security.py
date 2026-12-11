from datetime import datetime, timedelta, timezone
import bcrypt, jwt
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session
from .config import settings
from .db import get_db
from .models import User

bearer = HTTPBearer(auto_error=False)

def hash_password(p: str) -> str:
    return bcrypt.hashpw(p.encode(), bcrypt.gensalt()).decode()

def verify_password(p: str, h: str) -> bool:
    return bcrypt.checkpw(p.encode(), h.encode())

def create_token(user_id: int) -> str:
    exp = datetime.now(timezone.utc) + timedelta(minutes=settings.jwt_minutes)
    return jwt.encode({"sub": str(user_id), "exp": exp}, settings.jwt_secret, algorithm="HS256")

def current_user(cred: HTTPAuthorizationCredentials | None = Depends(bearer), db: Session = Depends(get_db)) -> User:
    if not cred:
        raise HTTPException(401, "Not authenticated")
    try:
        claims = jwt.decode(cred.credentials, settings.jwt_secret, algorithms=["HS256"])
        if "pur" in claims:  # email-verify / password-reset tokens must never work as login tokens
            raise ValueError
        uid = int(claims["sub"])
    except Exception:
        raise HTTPException(401, "Invalid or expired token")
    user = db.get(User, uid)
    if not user:
        raise HTTPException(401, "User not found")
    return user

def make_token(purpose: str, user: User, minutes: int) -> str:
    claims = {"sub": str(user.id), "pur": purpose, "exp": datetime.now(timezone.utc) + timedelta(minutes=minutes)}
    if purpose == "reset":
        claims["ph"] = user.password_hash[-12:]  # changes when the password changes -> link works once
    return jwt.encode(claims, settings.jwt_secret, algorithm="HS256")

def read_token(token: str, purpose: str, db: Session) -> User | None:
    try:
        c = jwt.decode(token, settings.jwt_secret, algorithms=["HS256"])
        user = db.get(User, int(c["sub"]))
    except Exception:
        return None
    if not user or c.get("pur") != purpose:
        return None
    if purpose == "reset" and c.get("ph") != user.password_hash[-12:]:
        return None
    return user
