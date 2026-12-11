import os, pathlib, sys
os.environ["DATABASE_URL"] = "sqlite:///./test.db"
os.environ["GEMINI_API_KEY"] = "test-key"
os.environ["POLLINATIONS_API_KEY"] = "test-key"
os.environ["RATE_LIMIT_PER_MINUTE"] = "100000"
os.environ["RATE_LIMIT_AUTH_PER_MINUTE"] = "100000"
os.environ["AUTO_CREATE_TABLES"] = "true"
os.environ["STORAGE_DIR"] = "/tmp/ai_test_storage"
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import pytest
from fastapi.testclient import TestClient
from app.main import app
from app.db import Base, engine

@pytest.fixture()
def client():
    from app import ratelimit
    ratelimit.reset()
    Base.metadata.drop_all(engine); Base.metadata.create_all(engine)
    with TestClient(app) as c:
        yield c

def signup(client, email="a@x.com"):
    r = client.post("/api/auth/register", json={"name": "A", "email": email, "password": "password123"})
    return {"Authorization": f"Bearer {r.json()['access_token']}"}

@pytest.fixture(autouse=True)
def no_real_embeddings(monkeypatch):
    from app import embeddings
    async def boom(texts, task="RETRIEVAL_DOCUMENT"):
        raise embeddings.EmbeddingError("disabled in tests")
    monkeypatch.setattr(embeddings, "embed_texts", boom)
