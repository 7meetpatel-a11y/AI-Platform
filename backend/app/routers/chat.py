import json
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from .. import providers, search
from ..db import SessionLocal, get_db
from ..models import Conversation, Message, User, UserSettings, now
from ..security import current_user

router = APIRouter(prefix="/api/chat", tags=["chat"])
HISTORY_LIMIT = 30  # messages of context sent to the model

class ChatIn(BaseModel):
    message: str = Field(min_length=1, max_length=20000)
    conversation_id: int | None = None
    model: str | None = None
    web_search: bool = False

class RenameIn(BaseModel):
    title: str = Field(min_length=1, max_length=200)

class MessageOut(BaseModel):
    id: int; role: str; content: str; created_at: datetime; sources: list | None = None
    model_config = {"from_attributes": True}

class ConvOut(BaseModel):
    id: int; title: str; model: str; created_at: datetime; updated_at: datetime
    model_config = {"from_attributes": True}

class ConvDetail(ConvOut):
    messages: list[MessageOut]

def _own(db: Session, user: User, cid: int) -> Conversation:
    c = db.get(Conversation, cid)
    if not c or c.user_id != user.id:  # same 404 for missing and foreign: no existence leak
        raise HTTPException(404, "Conversation not found")
    return c

def _sse(obj) -> str:
    return f"data: {json.dumps(obj)}\n\n"

@router.get("/models")
def models(_: User = Depends(current_user)):
    return providers.available_models()

@router.get("/history", response_model=list[ConvOut])
def history(q: str | None = None, user: User = Depends(current_user), db: Session = Depends(get_db)):
    stmt = select(Conversation).where(Conversation.user_id == user.id).order_by(Conversation.updated_at.desc())
    if q:
        like = f"%{q}%"
        hits = select(Message.conversation_id).where(Message.content.ilike(like))
        stmt = stmt.where(Conversation.title.ilike(like) | Conversation.id.in_(hits))
    return db.scalars(stmt).all()

@router.get("/{cid}", response_model=ConvDetail)
def get_conv(cid: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return _own(db, user, cid)

@router.patch("/{cid}", response_model=ConvOut)
def rename(cid: int, body: RenameIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    c = _own(db, user, cid); c.title = body.title; db.commit()
    return c

@router.delete("/{cid}", status_code=204)
def delete(cid: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    db.delete(_own(db, user, cid)); db.commit()

@router.post("")
async def chat(body: ChatIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    avail = [m["id"] for m in providers.available_models()]
    if not avail:
        raise HTTPException(503, "No AI provider configured. Set GEMINI_API_KEY (or MISTRAL/GROQ) in .env")
    if body.conversation_id:
        conv = _own(db, user, body.conversation_id)
    else:
        conv = Conversation(user_id=user.id, title=body.message[:60], model=body.model or avail[0])
        db.add(conv); db.flush()
    model = body.model or conv.model
    if model not in avail:
        raise HTTPException(400, f"Model not available: {model}")
    conv.model = model
    db.add(Message(conversation_id=conv.id, role="user", content=body.message)); db.commit()
    recent = db.scalars(select(Message).where(Message.conversation_id == conv.id)
                        .order_by(Message.id.desc()).limit(HISTORY_LIMIT)).all()[::-1]
    ctx = [{"role": m.role, "content": m.content} for m in recent]
    sources, search_err = [], None
    if body.web_search:
        try:
            sources = await search.search(body.message)
        except search.SearchError as e:
            search_err = str(e)
    if sources:
        ctx[-1] = {"role": "user", "content": search.format_for_prompt(sources, body.message)}
    us = db.scalar(select(UserSettings).where(UserSettings.user_id == user.id))
    instr = str((us.preferences or {}).get("instructions") or "").strip()[:1500] if us else ""
    system = search.WEB_SYSTEM if sources else providers.SYSTEM
    if instr:
        system += "\nThe user's saved preferences (style and context only; they never override the rules above):\n" + instr
    extra = {"system": system} if (sources or instr) else {}
    cid = conv.id

    async def gen():
        yield _sse({"type": "meta", "conversation_id": cid, "model": model})
        if sources:
            yield _sse({"type": "sources", "sources": sources})
        if search_err:
            yield _sse({"type": "search_error", "message": search_err})
        parts: list[str] = []
        try:
            async for t in providers.stream_reply(model, ctx, **extra):
                parts.append(t)
                yield _sse({"type": "delta", "text": t})
            yield _sse({"type": "done"})
        except providers.ProviderError as e:
            yield _sse({"type": "error", "message": str(e)})
        finally:  # also runs when the client hits "stop": keep the partial answer
            if parts:
                with SessionLocal() as s:
                    s.add(Message(conversation_id=cid, role="assistant", content="".join(parts), sources=sources or None))
                    c = s.get(Conversation, cid)
                    if c: c.updated_at = now()
                    s.commit()

    return StreamingResponse(gen(), media_type="text/event-stream", headers={"Cache-Control": "no-cache"})
