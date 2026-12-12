from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from . import models  # noqa: F401  (register tables)
from .config import settings
from .db import Base, engine
from sqlalchemy import text
from fastapi import Depends
from .ratelimit import rate_limit
from .routers import auth, chat, documents, images, search as search_router, settings as settings_router

@asynccontextmanager
async def lifespan(_):
    if settings.auto_create_tables:
        if engine.dialect.name == "postgresql":
            with engine.begin() as c:
                c.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
        Base.metadata.create_all(engine)
    yield

app = FastAPI(title="All-in-One AI Platform", lifespan=lifespan, dependencies=[Depends(rate_limit)])

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        origin.strip()
        for origin in settings.cors_origins.split(",")
        if origin.strip()
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(chat.router)
app.include_router(documents.router)
app.include_router(images.router)
app.include_router(search_router.router)
app.include_router(settings_router.router)

@app.get("/api/health")
def health():
    return {"ok": True}
