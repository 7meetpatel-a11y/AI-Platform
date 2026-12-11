import pathlib
from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.config import Config
from alembic.runtime.migration import MigrationContext
from sqlalchemy import create_engine, inspect
from conftest import signup
from app import providers
from app.db import Base

def test_migration_matches_models_and_downgrades(tmp_path):
    root = pathlib.Path(__file__).resolve().parents[1]
    url = f"sqlite:///{tmp_path}/m.db"
    cfg = Config(str(root / "alembic.ini")); cfg.set_main_option("sqlalchemy.url", url)
    cfg.set_main_option("script_location", str(root / "alembic"))
    command.upgrade(cfg, "head")
    eng = create_engine(url)
    with eng.connect() as c:
        assert compare_metadata(MigrationContext.configure(c), Base.metadata) == []  # schema == models
    command.downgrade(cfg, "base")
    assert inspect(eng).get_table_names() == ["alembic_version"]

def test_custom_instructions_reach_the_model(client, monkeypatch):
    seen = {}
    async def fake(model, messages, system=None):
        seen["system"] = system; yield "ok"
    monkeypatch.setattr(providers, "stream_reply", fake)
    h = signup(client)
    client.patch("/api/settings", json={"preferences": {"instructions": "Answer in one sentence."}}, headers=h)
    client.post("/api/chat", json={"message": "hi"}, headers=h)
    assert "Answer in one sentence." in seen["system"] and "never override" in seen["system"]

def test_change_password(client):
    h = signup(client)
    assert client.post("/api/auth/change-password", json={"current_password": "nope12345", "new_password": "newpass123"}, headers=h).status_code == 400
    assert client.post("/api/auth/change-password", json={"current_password": "password123", "new_password": "newpass123"}, headers=h).status_code == 200
    assert client.post("/api/auth/login", json={"email": "a@x.com", "password": "newpass123"}).status_code == 200
    assert client.post("/api/auth/login", json={"email": "a@x.com", "password": "password123"}).status_code == 401
