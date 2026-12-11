import json
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session
from ..db import get_db
from ..models import User, UserSettings
from ..security import current_user

router = APIRouter(prefix="/api/settings", tags=["settings"])

class SettingsOut(BaseModel):
    theme: str; preferred_model: str | None; preferences: dict
    model_config = {"from_attributes": True}

class SettingsPatch(BaseModel):
    theme: Literal["system", "light", "dark"] | None = None
    preferred_model: str | None = None
    preferences: dict | None = None

def _get(db, user) -> UserSettings:
    s = db.scalar(select(UserSettings).where(UserSettings.user_id == user.id))
    if not s:
        s = UserSettings(user_id=user.id); db.add(s); db.commit()
    return s

@router.get("", response_model=SettingsOut)
def read(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return _get(db, user)

@router.patch("", response_model=SettingsOut)
def update(body: SettingsPatch, user: User = Depends(current_user), db: Session = Depends(get_db)):
    s = _get(db, user)
    for k, v in body.model_dump(exclude_unset=True).items():
        if k == "preferences" and (v is None or len(json.dumps(v)) > 5000):
            raise HTTPException(400, "preferences must be an object under 5 KB")
        setattr(s, k, v)
    db.commit()
    return s
