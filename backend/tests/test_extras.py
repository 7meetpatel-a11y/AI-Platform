import io, json
import httpx
from conftest import signup
from app import providers, ratelimit, search
from app.config import settings

def events(resp):
    return [json.loads(l[5:]) for l in resp.text.splitlines() if l.startswith("data:")]

SRC = [{"title": "Result", "url": "https://example.com/a", "snippet": "Paris is the capital of France."}]

def test_search_endpoints(client, monkeypatch):
    async def fake(q, n=5): return SRC
    monkeypatch.setattr(search, "search", fake)
    h = signup(client)
    assert client.post("/api/search", json={"query": "capital of France"}, headers=h).json()["results"][0]["url"].startswith("https://")
    assert client.get("/api/search/sources", headers=h).json()[0]["id"] == "duckduckgo"
    async def boom(q, n=5): raise search.SearchError("down")
    monkeypatch.setattr(search, "search", boom)
    assert client.post("/api/search", json={"query": "x y"}, headers=h).status_code == 502
    assert client.post("/api/search", json={"query": "x"}).status_code == 401

def test_chat_with_web_search_saves_sources(client, monkeypatch):
    async def fake_search(q, n=5): return SRC
    monkeypatch.setattr(search, "search", fake_search)
    seen = {}
    async def fake(model, messages, system=None):
        seen["prompt"], seen["system"] = messages[-1]["content"], system
        yield "Paris [1]"
    monkeypatch.setattr(providers, "stream_reply", fake)
    h = signup(client)
    ev = events(client.post("/api/chat", json={"message": "capital of France?", "web_search": True}, headers=h))
    assert [e["type"] for e in ev] == ["meta", "sources", "delta", "done"]
    assert "untrusted" in seen["prompt"] and "untrusted" in seen["system"] and "[1]" in seen["prompt"]
    msgs = client.get(f"/api/chat/{ev[0]['conversation_id']}", headers=h).json()["messages"]
    assert msgs[0]["content"] == "capital of France?"  # stored question has no injected web text
    assert msgs[1]["sources"][0]["url"] == "https://example.com/a"

def test_chat_survives_search_failure(client, monkeypatch):
    async def boom(q, n=5): raise search.SearchError("down")
    monkeypatch.setattr(search, "search", boom)
    async def fake(model, messages, system=None): yield "answer"
    monkeypatch.setattr(providers, "stream_reply", fake)
    h = signup(client)
    ev = events(client.post("/api/chat", json={"message": "hi", "web_search": True}, headers=h))
    assert "search_error" in [e["type"] for e in ev] and ev[-1]["type"] == "done"

def test_search_providers_and_url_filtering(monkeypatch):
    import asyncio
    monkeypatch.setattr(settings, "tavily_api_key", "tv")
    def handler(req):
        assert req.headers["authorization"] == "Bearer tv"
        return httpx.Response(200, json={"results": [{"title": "A", "url": "https://a.com", "content": "x"},
                                                      {"title": "Evil", "url": "javascript:alert(1)", "content": "y"}]})
    monkeypatch.setattr(search, "_client", lambda: httpx.AsyncClient(transport=httpx.MockTransport(handler)))
    r = asyncio.run(search.search("q"))
    assert [x["url"] for x in r] == ["https://a.com"]

def test_settings(client):
    h = signup(client)
    assert client.get("/api/settings", headers=h).json()["theme"] == "system"
    r = client.patch("/api/settings", json={"theme": "light", "preferences": {"tone": "brief"}}, headers=h).json()
    assert r["theme"] == "light" and r["preferences"] == {"tone": "brief"}
    assert client.patch("/api/settings", json={"theme": "pink"}, headers=h).status_code == 422
    assert client.patch("/api/settings", json={"preferences": {"x": "y" * 6000}}, headers=h).status_code == 400

def test_export_formats_and_isolation(client):
    a, b = signup(client, "a@x.com"), signup(client, "b@x.com")
    did = client.post("/api/documents/upload", files=[("files", ("n.txt", b"hello"))], headers=a).json()["documents"][0]["id"]
    md = "# Notes\n- point one\n- point **two**\n\nPlain text."
    for fmt, magic in [("pdf", b"%PDF"), ("docx", b"PK"), ("md", b"# Doc")]:
        r = client.post(f"/api/documents/{did}/export", json={"format": fmt, "title": "Doc", "content": md}, headers=a)
        assert r.status_code == 200 and r.content.startswith(magic) and "n." in r.headers["content-disposition"]
    import docx
    d = docx.Document(io.BytesIO(client.post(f"/api/documents/{did}/export", json={"format": "docx", "title": "Doc", "content": md}, headers=a).content))
    assert "point two" in [p.text for p in d.paragraphs]
    import fitz
    pdf = fitz.open(stream=client.post(f"/api/documents/{did}/export", json={"format": "pdf", "title": "Doc", "content": md}, headers=a).content)
    assert "point one" in pdf[0].get_text()
    assert client.post(f"/api/documents/{did}/export", json={"format": "pdf", "content": "x"}, headers=b).status_code == 404
    assert client.post(f"/api/documents/{did}/export", json={"format": "exe", "content": "x"}, headers=a).status_code == 422

def test_rate_limit(client, monkeypatch):
    monkeypatch.setattr(settings, "rate_limit_auth_per_minute", 3)
    codes = [client.post("/api/auth/login", json={"email": "a@x.com", "password": "wrongwrong"}).status_code for _ in range(4)]
    assert codes == [401, 401, 401, 429]
    h = signup  # other (non-auth) traffic uses a separate bucket
    monkeypatch.setattr(settings, "rate_limit_per_minute", 2)
    assert [client.get("/api/health").status_code for _ in range(3)] == [200, 200, 429]
