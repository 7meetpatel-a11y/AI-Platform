import math, re
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import embeddings
from .models import Document, DocumentChunk

STOP = {"the", "and", "what", "which", "who", "how", "why", "are", "is", "was", "for", "with", "from", "that", "this",
        "about", "does", "did", "can", "you", "tell", "please", "give", "explain", "document", "in", "of", "to", "a", "an"}

def _tok(s): return {w for w in re.findall(r"\w+", s.lower()) if len(w) > 2 and w not in STOP}

def _cos(a, b):
    na, nb = math.sqrt(sum(x * x for x in a)), math.sqrt(sum(x * x for x in b))
    return sum(x * y for x, y in zip(a, b)) / (na * nb) if na and nb else 0.0

async def retrieve(db: Session, doc_ids: list[int], question: str, k: int = 6):
    """Returns [(chunk, filename)]. Uses pgvector when available, else Python cosine, else keyword overlap."""
    try:
        qv = (await embeddings.embed_texts([question], "RETRIEVAL_QUERY"))[0]
    except embeddings.EmbeddingError:
        qv = None
    base = select(DocumentChunk, Document.filename).join(Document).where(Document.id.in_(doc_ids))
    if qv and db.get_bind().dialect.name == "postgresql":
        rows = db.execute(base.where(DocumentChunk.embedding.is_not(None))
                          .order_by(DocumentChunk.embedding.cosine_distance(qv)).limit(k)).all()
        if rows:
            return [(c, f) for c, f in rows]
    rows = db.execute(base).all()
    if qv and any(c.embedding for c, _ in rows):
        scored = [(_cos(qv, c.embedding), c, f) for c, f in rows if c.embedding]
    else:
        q = _tok(question)
        scored = [(len(q & _tok(c.chunk_text)) / (len(q) or 1), c, f) for c, f in rows]
        scored = [s for s in scored if s[0] > 0]
    scored.sort(key=lambda s: -s[0])
    return [(c, f) for _, c, f in scored[:k]]
