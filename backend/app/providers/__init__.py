"""Provider abstraction. Model ids look like 'provider:model'. Only providers with a key are listed."""
import json
import httpx
from ..config import settings

SYSTEM = ("You are a helpful, accurate assistant. Use Markdown for structure and code blocks. "
          "Reply in the user's language. Say so when you are unsure.")

class ProviderError(Exception):
    def __init__(self, msg: str, status: int = 0):
        super().__init__(msg)
        self.status = status

CATALOG = {
    "gemini": ("Google Gemini", "gemini_api_key", "gemini_models"),
    "mistral": ("Mistral", "mistral_api_key", "mistral_models"),
    "groq": ("Groq", "groq_api_key", "groq_models"),
}
OPENAI_COMPAT = {"mistral": "https://api.mistral.ai/v1", "groq": "https://api.groq.com/openai/v1"}

def available_models() -> list[dict]:
    out = []
    for pid, (label, key_attr, models_attr) in CATALOG.items():
        if not getattr(settings, key_attr):
            continue
        for m in filter(None, (x.strip() for x in getattr(settings, models_attr).split(","))):
            out.append({"id": f"{pid}:{m}", "name": m, "provider": label, "available": True,
                        "description": f"{m} via {label} (free tier)"})
    return out

async def _check(r: httpx.Response):
    if r.status_code >= 400:
        body = (await r.aread()).decode(errors="ignore")[:300]
        raise ProviderError(f"Provider error {r.status_code}: {body}", r.status_code)

async def _gemini(model, messages, system):
    contents = [{"role": "model" if m["role"] == "assistant" else "user", "parts": [{"text": m["content"]}]} for m in messages]
    body = {"contents": contents, "systemInstruction": {"parts": [{"text": system}]}}
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:streamGenerateContent?alt=sse"
    async with httpx.AsyncClient(timeout=60) as c:
        async with c.stream("POST", url, json=body, headers={"x-goog-api-key": settings.gemini_api_key}) as r:
            await _check(r)
            async for line in r.aiter_lines():
                if line.startswith("data:"):
                    d = json.loads(line[5:])
                    for p in (d.get("candidates") or [{}])[0].get("content", {}).get("parts", []):
                        if p.get("text"):
                            yield p["text"]

async def _openai_compat(pid, model, messages, system):
    key = getattr(settings, CATALOG[pid][1])
    body = {"model": model, "stream": True, "messages": [{"role": "system", "content": system}, *messages]}
    async with httpx.AsyncClient(timeout=60) as c:
        async with c.stream("POST", f"{OPENAI_COMPAT[pid]}/chat/completions", json=body,
                            headers={"Authorization": f"Bearer {key}"}) as r:
            await _check(r)
            async for line in r.aiter_lines():
                if line.startswith("data:") and "[DONE]" not in line:
                    d = json.loads(line[5:])
                    delta = (d.get("choices") or [{}])[0].get("delta", {}).get("content")
                    if delta:
                        yield delta

async def _one(model_id, messages, system):
    pid, _, model = model_id.partition(":")
    gen = _gemini(model, messages, system) if pid == "gemini" else _openai_compat(pid, model, messages, system)
    async for t in gen:
        yield t

async def stream_reply(model_id: str, messages: list[dict], system: str = SYSTEM):
    """Stream text. If a provider fails (e.g. 429 free-tier limit) before any output, try the next configured model."""
    order = [model_id] + [m["id"] for m in available_models() if m["id"] != model_id]
    last = None
    for mid in order:
        started = False
        try:
            async for t in _one(mid, messages, system):
                started = True
                yield t
            return
        except (ProviderError, httpx.HTTPError) as e:
            if started:
                raise ProviderError(f"Stream interrupted: {e}")
            last = e
    raise ProviderError(str(last) if last else "No AI provider configured")

async def complete(model_id: str, messages: list[dict], system: str = SYSTEM) -> str:
    return "".join([t async for t in stream_reply(model_id, messages, system)])
