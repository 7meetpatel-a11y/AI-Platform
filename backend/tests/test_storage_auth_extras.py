import io, re
import pytest
from conftest import signup
from app import imagegen, mailer, storage
from app.config import settings

class FakeS3:
    def __init__(self): self.objs = {}
    def put_object(self, Bucket, Key, Body): self.objs[Key] = Body
    def get_object(self, Bucket, Key):
        if Key not in self.objs:
            class NoSuchKey(Exception): pass
            raise NoSuchKey()
        return {"Body": io.BytesIO(self.objs[Key])}
    def delete_object(self, Bucket, Key): self.objs.pop(Key, None)

def test_local_storage_blocks_traversal(tmp_path):
    s = storage.LocalStorage(str(tmp_path))
    s.save("a/b.txt", b"x"); assert s.read("a/b.txt") == b"x"
    with pytest.raises(ValueError): s.save("../evil.txt", b"x")
    with pytest.raises(FileNotFoundError): s.read("nope.txt")
    s.delete("a/b.txt"); s.delete("a/b.txt")  # deleting twice is fine

def test_documents_and_images_work_on_s3_storage(client, monkeypatch):
    fake = FakeS3(); s3 = storage.S3Storage(fake, "bkt")
    monkeypatch.setattr(storage, "get_storage", lambda: s3)
    h = signup(client)
    r = client.post("/api/documents/upload", files=[("files", ("n.txt", b"The mitochondria produce ATP."))], headers=h).json()
    did = r["documents"][0]["id"]
    assert client.get(f"/api/documents/{did}", headers=h).json()["processing_status"] == "ready"
    assert any(k.startswith("documents/") for k in fake.objs)
    PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 20
    async def g(*a): return PNG
    monkeypatch.setattr(imagegen, "generate", g)
    img = client.post("/api/images/generate", json={"prompt": "a red fox"}, headers=h).json()["images"][0]
    assert client.get(img["url"], headers=h).content == PNG
    client.delete(f"/api/images/{img['id']}", headers=h); client.delete(f"/api/documents/{did}", headers=h)
    assert fake.objs == {}  # nothing left behind
    assert client.get(img["url"], headers=h).status_code == 404

def outbox(monkeypatch):
    sent = []
    monkeypatch.setattr(mailer, "send_email", lambda to, subject, body: sent.append((to, subject, body)) or True)
    return sent

def token_in(mail): return re.search(r"token=([\w.\-]+)", mail[2])[1]

def test_email_verification_flow(client, monkeypatch):
    sent = outbox(monkeypatch)
    h = signup(client)
    assert client.get("/api/auth/me", headers=h).json()["email_verified"] is False
    assert sent[0][0] == "a@x.com" and "/verify?token=" in sent[0][2]
    assert client.post("/api/auth/verify-email", json={"token": "junk"}).status_code == 400
    assert client.post("/api/auth/verify-email", json={"token": token_in(sent[0])}).json()["email_verified"] is True
    assert client.post("/api/auth/verify-email", json={"token": token_in(sent[0])}).status_code == 200  # idempotent
    assert client.get("/api/auth/me", headers=h).json()["email_verified"] is True

def test_verify_and_reset_tokens_cannot_be_used_to_log_in(client, monkeypatch):
    sent = outbox(monkeypatch); signup(client)
    t = token_in(sent[0])
    assert client.get("/api/auth/me", headers={"Authorization": f"Bearer {t}"}).status_code == 401

def test_login_blocked_until_verified_when_required(client, monkeypatch):
    sent = outbox(monkeypatch); signup(client)
    monkeypatch.setattr(settings, "require_email_verification", True)
    creds = {"email": "a@x.com", "password": "password123"}
    assert client.post("/api/auth/login", json=creds).status_code == 403
    client.post("/api/auth/verify-email", json={"token": token_in(sent[0])})
    assert client.post("/api/auth/login", json=creds).status_code == 200

def test_password_reset_flow(client, monkeypatch):
    sent = outbox(monkeypatch); signup(client); sent.clear()
    r = client.post("/api/auth/forgot-password", json={"email": "nobody@x.com"})
    r2 = client.post("/api/auth/forgot-password", json={"email": "a@x.com"})
    assert r.status_code == r2.status_code == 202 and r.json() == r2.json()  # no account enumeration
    assert len(sent) == 1 and sent[0][0] == "a@x.com"
    t = token_in(sent[0])
    assert client.post("/api/auth/reset-password", json={"token": t, "password": "short"}).status_code == 422
    assert client.post("/api/auth/reset-password", json={"token": t, "password": "brandnewpass"}).status_code == 200
    assert client.post("/api/auth/login", json={"email": "a@x.com", "password": "password123"}).status_code == 401
    assert client.post("/api/auth/login", json={"email": "a@x.com", "password": "brandnewpass"}).status_code == 200
    assert client.post("/api/auth/reset-password", json={"token": t, "password": "anotherpass1"}).status_code == 400  # single use

def test_mailer_without_smtp_does_not_crash(monkeypatch):
    monkeypatch.setattr(settings, "smtp_host", "")
    assert mailer.send_email("a@x.com", "s", "b") is False
