"""In-memory sliding-window limiter (per process). Use Redis if you run several API instances."""
import hashlib, time
from collections import defaultdict, deque
from fastapi import HTTPException, Request
from .config import settings

_hits: dict = defaultdict(deque)

def reset():
    _hits.clear()

async def rate_limit(request: Request):
    auth = request.headers.get("authorization")
    ident = hashlib.sha256(auth.encode()).hexdigest()[:16] if auth else (request.client.host if request.client else "?")
    login = request.method == "POST" and request.url.path.startswith("/api/auth/")
    limit = settings.rate_limit_auth_per_minute if login else settings.rate_limit_per_minute
    q = _hits[(ident, login)]
    now = time.monotonic()
    while q and now - q[0] > 60:
        q.popleft()
    if len(q) >= limit:
        raise HTTPException(429, "Too many requests. Please wait a minute and try again.", headers={"Retry-After": "60"})
    q.append(now)
