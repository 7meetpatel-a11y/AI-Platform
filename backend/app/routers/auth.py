from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from .. import mailer
from ..config import settings
from ..db import get_db
from ..models import User, UserSettings
from ..security import create_token, current_user, hash_password, make_token, read_token, verify_password

router = APIRouter(prefix="/api/auth", tags=["auth"])

class RegisterIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    email: EmailStr
    password: str = Field(min_length=8, max_length=72)

class LoginIn(BaseModel):
    email: EmailStr
    password: str = Field(max_length=72)

class UserOut(BaseModel):
    id: int; name: str; email: str; email_verified: bool = False
    model_config = {"from_attributes": True}

class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut

class TokenIn(BaseModel):
    token: str = Field(max_length=2000)

class ForgotIn(BaseModel):
    email: EmailStr

class ResetIn(BaseModel):
    token: str = Field(max_length=2000)
    password: str = Field(min_length=8, max_length=72)

def _send_verification(bg: BackgroundTasks, u: User):
    link = f"{settings.frontend_url}/verify?token={make_token('verify', u, 60 * 24)}"
    bg.add_task(mailer.send_email, u.email, "Verify your email", f"Hi {u.name},\n\nConfirm your email address:\n{link}\n\nThis link works for 24 hours.")

@router.post("/register", response_model=TokenOut, status_code=201)
def register(body: RegisterIn, bg: BackgroundTasks, db: Session = Depends(get_db)):
    email = body.email.lower()
    if db.scalar(select(User).where(User.email == email)):
        raise HTTPException(409, "Email already registered")
    u = User(name=body.name, email=email, password_hash=hash_password(body.password))
    db.add(u); db.flush()
    db.add(UserSettings(user_id=u.id)); db.commit()
    _send_verification(bg, u)
    return TokenOut(access_token=create_token(u.id), user=u)

@router.post("/login", response_model=TokenOut)
def login(body: LoginIn, db: Session = Depends(get_db)):
    u = db.scalar(select(User).where(User.email == body.email.lower()))
    if not u or not verify_password(body.password, u.password_hash):
        raise HTTPException(401, "Invalid email or password")
    if settings.require_email_verification and not u.email_verified:
        raise HTTPException(403, "Please verify your email first. Check your inbox for the link.")
    return TokenOut(access_token=create_token(u.id), user=u)

@router.post("/logout", status_code=204)
def logout(_: User = Depends(current_user)):
    return None  # JWT is stateless: the client discards the token

@router.get("/me", response_model=UserOut)
def me(u: User = Depends(current_user)):
    return u

class ChangePwIn(BaseModel):
    current_password: str = Field(max_length=72)
    new_password: str = Field(min_length=8, max_length=72)

@router.post("/change-password")
def change_password(body: ChangePwIn, u: User = Depends(current_user), db: Session = Depends(get_db)):
    if not verify_password(body.current_password, u.password_hash):
        raise HTTPException(400, "Current password is incorrect")
    u.password_hash = hash_password(body.new_password); db.commit()
    return {"detail": "Password updated"}

@router.post("/verify-email", response_model=UserOut)
def verify_email(body: TokenIn, db: Session = Depends(get_db)):
    u = read_token(body.token, "verify", db)
    if not u:
        raise HTTPException(400, "This verification link is invalid or has expired.")
    u.email_verified = True; db.commit()  # idempotent: re-clicking the link is fine
    return u

@router.post("/resend-verification", status_code=202)
def resend(bg: BackgroundTasks, u: User = Depends(current_user)):
    if not u.email_verified:
        _send_verification(bg, u)
    return {"detail": "Verification email sent" if not u.email_verified else "Already verified"}

@router.post("/forgot-password", status_code=202)
def forgot(body: ForgotIn, bg: BackgroundTasks, db: Session = Depends(get_db)):
    u = db.scalar(select(User).where(User.email == body.email.lower()))
    if u:
        link = f"{settings.frontend_url}/reset?token={make_token('reset', u, 60)}"
        bg.add_task(mailer.send_email, u.email, "Reset your password", f"Reset your password:\n{link}\n\nThis link works once, for 1 hour. If you didn't ask for this, ignore this email.")
    return {"detail": "If that email has an account, a reset link is on its way."}  # same answer either way: no account enumeration

@router.post("/reset-password")
def reset(body: ResetIn, db: Session = Depends(get_db)):
    u = read_token(body.token, "reset", db)
    if not u:
        raise HTTPException(400, "This reset link is invalid, already used, or has expired.")
    u.password_hash = hash_password(body.password); u.email_verified = True  # they proved control of the inbox
    db.commit()
    return {"detail": "Password updated. You can log in now."}
