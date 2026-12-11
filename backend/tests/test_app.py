import json
from conftest import signup
from app import providers

def fake_stream(chunks=("Hel", "lo")):
    async def f(model, messages):
        for c in chunks:
            yield c
    return f

def events(resp):
    return [json.loads(l[5:]) for l in resp.text.splitlines() if l.startswith("data:")]

def test_register_login_me(client):
    h = signup(client)
    assert client.get("/api/auth/me", headers=h).json()["email"] == "a@x.com"
    assert client.post("/api/auth/login", json={"email": "a@x.com", "password": "password123"}).status_code == 200

def test_duplicate_and_bad_credentials(client):
    signup(client)
    assert client.post("/api/auth/register", json={"name": "A", "email": "a@x.com", "password": "password123"}).status_code == 409
    assert client.post("/api/auth/login", json={"email": "a@x.com", "password": "wrongwrong"}).status_code == 401

def test_unauthorized(client):
    assert client.get("/api/chat/history").status_code == 401
    assert client.get("/api/auth/me", headers={"Authorization": "Bearer junk"}).status_code == 401

def test_models_listed_only_when_configured(client):
    h = signup(client)
    assert client.get("/api/chat/models", headers=h).json()[0]["id"].startswith("gemini:")

def test_streaming_chat_history_rename_delete(client, monkeypatch):
    monkeypatch.setattr(providers, "stream_reply", fake_stream())
    h = signup(client)
    ev = events(client.post("/api/chat", json={"message": "hi"}, headers=h))
    assert [e["type"] for e in ev] == ["meta", "delta", "delta", "done"]
    cid = ev[0]["conversation_id"]
    # follow-up in same conversation
    client.post("/api/chat", json={"message": "more", "conversation_id": cid}, headers=h)
    msgs = client.get(f"/api/chat/{cid}", headers=h).json()["messages"]
    assert [m["role"] for m in msgs] == ["user", "assistant", "user", "assistant"]
    assert msgs[1]["content"] == "Hello"
    assert len(client.get("/api/chat/history?q=more", headers=h).json()) == 1
    assert client.patch(f"/api/chat/{cid}", json={"title": "T"}, headers=h).json()["title"] == "T"
    assert client.delete(f"/api/chat/{cid}", headers=h).status_code == 204
    assert client.get(f"/api/chat/{cid}", headers=h).status_code == 404

def test_user_isolation(client, monkeypatch):
    monkeypatch.setattr(providers, "stream_reply", fake_stream())
    a, b = signup(client, "a@x.com"), signup(client, "b@x.com")
    cid = events(client.post("/api/chat", json={"message": "secret"}, headers=a))[0]["conversation_id"]
    assert client.get(f"/api/chat/{cid}", headers=b).status_code == 404
    assert client.delete(f"/api/chat/{cid}", headers=b).status_code == 404
    assert client.get("/api/chat/history", headers=b).json() == []

def test_unknown_model_rejected(client):
    h = signup(client)
    assert client.post("/api/chat", json={"message": "x", "model": "gemini:nope"}, headers=h).status_code == 400

def test_provider_error_streamed(client, monkeypatch):
    async def boom(model, messages):
        raise providers.ProviderError("Provider error 429")
        yield
    monkeypatch.setattr(providers, "stream_reply", boom)
    h = signup(client)
    ev = events(client.post("/api/chat", json={"message": "hi"}, headers=h))
    assert ev[-1]["type"] == "error"
