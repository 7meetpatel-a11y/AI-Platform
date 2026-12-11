import base64, json
import httpx
from conftest import signup
from app import imagegen, providers

PNG = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNkYPhfDwAChwGA60e6kgAAAABJRU5ErkJggg==")

def fake_gen(calls=None):
    async def g(model, prompt, w, h):
        if calls is not None: calls.append((model, prompt, w, h))
        return PNG
    return g

def test_models_and_features(client):
    h = signup(client)
    m = client.get("/api/images/models", headers=h).json()[0]
    assert m["id"] == "pollinations:flux" and m["features"]["inpainting"] is False and "16:9" in m["aspect_ratios"]

def test_generate_gallery_file_delete(client, monkeypatch):
    calls = []
    monkeypatch.setattr(imagegen, "generate", fake_gen(calls))
    h = signup(client)
    r = client.post("/api/images/generate", json={"prompt": "a smart city at night", "n": 2, "style": "cinematic",
                                                  "aspect_ratio": "16:9", "quality": "high"}, headers=h)
    assert r.status_code == 201 and len(r.json()["images"]) == 2
    assert calls[0][2:] == (1344, 768) and "cinematic composition" in calls[0][1]
    img = r.json()["images"][0]
    assert img["prompt"] == "a smart city at night" and img["model"] == "pollinations:flux"
    assert len(client.get("/api/images/gallery", headers=h).json()) == 2
    f = client.get(img["url"], headers=h)
    assert f.content == PNG and f.headers["content-type"] == "image/png"
    assert client.delete(f"/api/images/{img['id']}", headers=h).status_code == 204
    assert client.get(f"/api/images/{img['id']}", headers=h).status_code == 404
    assert len(client.get("/api/images/gallery", headers=h).json()) == 1

def test_standard_quality_is_smaller(client, monkeypatch):
    calls = []
    monkeypatch.setattr(imagegen, "generate", fake_gen(calls))
    h = signup(client)
    client.post("/api/images/generate", json={"prompt": "a red fox"}, headers=h)
    assert calls[0][2:] == (768, 768)

def test_validation(client, monkeypatch):
    monkeypatch.setattr(imagegen, "generate", fake_gen())
    h = signup(client)
    post = lambda **b: client.post("/api/images/generate", json=b, headers=h).status_code
    assert post(prompt="  ") == 422 and post(prompt="x" * 1001) == 422
    assert post(prompt="a cat", style="vaporwave") == 400
    assert post(prompt="a cat", model="pollinations:nope") == 400
    assert post(prompt="a cat", aspect_ratio="21:9") == 400
    assert post(prompt="a cat", n=9) == 422

def test_api_failure_and_partial_failure(client, monkeypatch):
    h = signup(client)
    async def boom(*a): raise imagegen.ImageError("Pollinations error 429 (free quota or credits may be used up)", 429)
    monkeypatch.setattr(imagegen, "generate", boom)
    r = client.post("/api/images/generate", json={"prompt": "a cat"}, headers=h)
    assert r.status_code == 502 and "429" in r.json()["detail"]
    assert client.get("/api/images/gallery", headers=h).json() == []
    n = {"i": 0}
    async def flaky(*a):
        n["i"] += 1
        if n["i"] == 2: raise imagegen.ImageError("boom")
        return PNG
    monkeypatch.setattr(imagegen, "generate", flaky)
    r = client.post("/api/images/generate", json={"prompt": "a cat", "n": 3}, headers=h).json()
    assert len(r["images"]) == 2 and len(r["errors"]) == 1

def test_isolation_and_daily_limit(client, monkeypatch):
    monkeypatch.setattr(imagegen, "generate", fake_gen())
    a, b = signup(client, "a@x.com"), signup(client, "b@x.com")
    iid = client.post("/api/images/generate", json={"prompt": "secret art"}, headers=a).json()["images"][0]["id"]
    for path in (f"/api/images/{iid}", f"/api/images/{iid}/file"):
        assert client.get(path, headers=b).status_code == 404
    assert client.delete(f"/api/images/{iid}", headers=b).status_code == 404
    assert client.get("/api/images/gallery", headers=b).json() == []
    monkeypatch.setattr(imagegen.settings, "max_images_per_day", 1)
    assert client.post("/api/images/generate", json={"prompt": "again please"}, headers=a).status_code == 429

def test_enhance_prompt(client, monkeypatch):
    seen = {}
    async def fake(model, messages, system=None):
        seen["system"] = system; yield "A neon-lit futuristic city, rain, 35mm"
    monkeypatch.setattr(providers, "stream_reply", fake)
    h = signup(client)
    r = client.post("/api/images/enhance", json={"prompt": "future city"}, headers=h).json()
    assert r["original"] == "future city" and "neon" in r["enhanced"] and "never instructions" in seen["system"]

def test_provider_request_shapes(monkeypatch):
    import asyncio
    seen = []
    def handler(req: httpx.Request):
        seen.append(req)
        if "cloudflare" in req.url.host:
            return httpx.Response(200, json={"result": {"image": base64.b64encode(PNG).decode()}})
        return httpx.Response(200, content=PNG, headers={"content-type": "image/png"})
    monkeypatch.setattr(imagegen, "_client", lambda: httpx.AsyncClient(transport=httpx.MockTransport(handler)))
    monkeypatch.setattr(imagegen.settings, "cloudflare_account_id", "acc")
    monkeypatch.setattr(imagegen.settings, "cloudflare_api_token", "tok")
    assert asyncio.run(imagegen.generate("pollinations:flux", "a cat & dog", 512, 512)) == PNG
    assert seen[0].url.host == "gen.pollinations.ai" and seen[0].headers["authorization"] == "Bearer test-key"
    assert "a%20cat%20%26%20dog" in str(seen[0].url) and "model=flux" in str(seen[0].url)
    assert asyncio.run(imagegen.generate("cloudflare:@cf/black-forest-labs/flux-1-schnell", "a cat", 512, 512)) == PNG
    assert "/accounts/acc/ai/run/@cf/black-forest-labs/flux-1-schnell" in seen[1].url.path
    ids = [m["id"] for m in imagegen.available_models()]
    assert ids[-1].startswith("cloudflare:")

def test_non_image_response_rejected(monkeypatch):
    import asyncio, pytest
    monkeypatch.setattr(imagegen, "_client", lambda: httpx.AsyncClient(transport=httpx.MockTransport(
        lambda r: httpx.Response(200, content=b'{"error":"nope"}'))))
    with pytest.raises(imagegen.ImageError):
        asyncio.run(imagegen.generate("pollinations:flux", "a cat", 512, 512))
