import httpx
from .config import settings

class EmbeddingError(Exception):
    pass

async def embed_texts(texts: list[str], task: str = "RETRIEVAL_DOCUMENT") -> list[list[float]]:
    """Gemini embeddings (free tier). Raises EmbeddingError so callers can fall back to keyword search."""
    if not settings.gemini_api_key:
        raise EmbeddingError("GEMINI_API_KEY not set")
    m = settings.embedding_model
    out: list[list[float]] = []
    try:
        async with httpx.AsyncClient(timeout=60) as c:
            for i in range(0, len(texts), 50):
                reqs = [{"model": f"models/{m}", "content": {"parts": [{"text": t}]}, "taskType": task,
                         "outputDimensionality": settings.embedding_dim} for t in texts[i:i + 50]]
                r = await c.post(f"https://generativelanguage.googleapis.com/v1beta/models/{m}:batchEmbedContents",
                                 json={"requests": reqs}, headers={"x-goog-api-key": settings.gemini_api_key})
                if r.status_code >= 400:
                    raise EmbeddingError(f"Embedding API {r.status_code}: {r.text[:200]}")
                out += [e["values"] for e in r.json()["embeddings"]]
    except httpx.HTTPError as e:
        raise EmbeddingError(str(e))
    return out
