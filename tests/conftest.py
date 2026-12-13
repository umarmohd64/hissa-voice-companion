import pytest

from app import ai, config, store, tts


@pytest.fixture()
def db(monkeypatch, tmp_path):
    """A fresh database per test, with AI and neural speech off so tests are deterministic and offline."""
    monkeypatch.setattr(config, "DB_PATH", str(tmp_path / "hissa-test.db"))
    monkeypatch.setattr(config, "AI_MODE", "off")
    monkeypatch.setattr(config, "NEURAL_TTS_MODE", "off")
    monkeypatch.setattr(config, "GROQ_API_KEY", "")
    monkeypatch.setattr(config, "GEMINI_API_KEY", "")
    for breaker in ai.BREAKERS.values():
        breaker.ok()
    ai._cache.clear()
    ai._model_down.clear()
    store.init_db()
    return store


@pytest.fixture()
def client(db):
    from fastapi.testclient import TestClient

    from app.main import app

    with TestClient(app) as c:
        yield c
