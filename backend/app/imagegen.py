"""Image provider abstraction. Model ids are 'provider:model'. Each provider declares what it supports,
so the UI/API only offer options that work (aspect ratios, count). Editing features are declared but off."""
import base64, random
from urllib.parse import quote
import httpx
from .config import settings

class ImageError(Exception):
    def __init__(self, msg: str, status: int = 0):
        super().__init__(msg); self.status = status

RATIOS = {"1:1": (1024, 1024), "16:9": (1344, 768), "9:16": (768, 1344), "4:3": (1152, 864), "3:2": (1152, 768)}
STYLES = {
    "photorealistic": "photorealistic, natural lighting, high detail",
    "cinematic": "cinematic composition, dramatic lighting, film still",
    "anime": "anime style, clean line art, vibrant colors",
    "digital art": "digital art, detailed, polished",
    "3d rendering": "3D render, physically based materials, soft studio lighting",
    "watercolor": "watercolor painting, soft washes, paper texture",
    "minimalist": "minimalist, simple shapes, plenty of negative space",
    "illustration": "editorial illustration, expressive linework",
    "fantasy": "fantasy art, epic, magical atmosphere",
    "architecture": "architectural visualization, precise geometry, realistic materials",
}
NO_EDITING = {"image_edit": False, "variation": False, "inpainting": False, "background_removal": False, "image_to_image": False}

def _models(attr): return [m.strip() for m in getattr(settings, attr).split(",") if m.strip()]

def available_models() -> list[dict]:
    out = []
    if settings.pollinations_api_key:
        out += [{"id": f"pollinations:{m}", "name": m, "provider": "Pollinations", "available": True,
                 "aspect_ratios": list(RATIOS), "max_images": 4, "features": {"text_to_image": True, **NO_EDITING}}
                for m in _models("pollinations_image_models")]
    if settings.cloudflare_account_id and settings.cloudflare_api_token:
        out += [{"id": f"cloudflare:{m}", "name": m.split("/")[-1], "provider": "Cloudflare Workers AI", "available": True,
                 "aspect_ratios": ["1:1"], "max_images": 4, "features": {"text_to_image": True, **NO_EDITING}}
                for m in _models("cloudflare_image_models")]
    return out

def _client() -> httpx.AsyncClient:  # indirection so tests can inject a mock transport
    return httpx.AsyncClient(timeout=120)

def image_ext(b: bytes) -> str | None:
    if b[:8] == b"\x89PNG\r\n\x1a\n": return "png"
    if b[:3] == b"\xff\xd8\xff": return "jpg"
    if b[:4] == b"RIFF" and b[8:12] == b"WEBP": return "webp"
    return None

def _fail(r: httpx.Response, who: str):
    hint = " (free quota or credits may be used up)" if r.status_code in (402, 429) else ""
    raise ImageError(f"{who} error {r.status_code}{hint}: {r.text[:200]}", r.status_code)

async def _pollinations(model, prompt, w, h) -> bytes:
    async with _client() as c:
        r = await c.get(f"https://gen.pollinations.ai/image/{quote(prompt, safe='')}",
                        params={"model": model, "width": w, "height": h, "seed": random.randint(1, 10**6)},
                        headers={"Authorization": f"Bearer {settings.pollinations_api_key}"})
    if r.status_code >= 400: _fail(r, "Pollinations")
    return r.content

async def _cloudflare(model, prompt, w, h) -> bytes:
    url = f"https://api.cloudflare.com/client/v4/accounts/{settings.cloudflare_account_id}/ai/run/{model}"
    async with _client() as c:
        r = await c.post(url, json={"prompt": prompt}, headers={"Authorization": f"Bearer {settings.cloudflare_api_token}"})
    if r.status_code >= 400: _fail(r, "Cloudflare")
    if r.headers.get("content-type", "").startswith("image/"): return r.content
    try:
        return base64.b64decode(r.json()["result"]["image"])
    except Exception:
        raise ImageError("Cloudflare returned an unexpected response")

async def generate(model_id: str, prompt: str, w: int, h: int) -> bytes:
    pid, _, model = model_id.partition(":")
    data = await (_pollinations if pid == "pollinations" else _cloudflare)(model, prompt, w, h)
    if not image_ext(data):
        raise ImageError("Provider did not return an image")
    return data
