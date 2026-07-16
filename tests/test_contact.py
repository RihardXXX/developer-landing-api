import json
from types import SimpleNamespace

import pytest

from app.core import config
from tests.conftest import VALID_PAYLOAD


def test_contact_success_full_cycle(client, data_dir):
    response = client.post("/api/contact", json=VALID_PAYLOAD)

    assert response.status_code == 201
    assert response.headers.get("x-request-id")
    body = response.json()
    assert body["id"]
    assert body["email_delivery"] == "outbox"
    assert body["ai"]["used_fallback"] is True
    assert body["ai"]["sentiment"] in {"positive", "neutral", "negative"}

    # Письма сохранены: владельцу и пользователю
    outbox = sorted((data_dir / "outbox").glob("*.eml"))
    assert len(outbox) == 2

    # Заявка записана в журнал
    lines = (data_dir / "submissions.jsonl").read_text(encoding="utf-8").strip().splitlines()
    assert len(lines) == 1
    record = json.loads(lines[0])
    assert record["id"] == body["id"]
    assert record["email"] == VALID_PAYLOAD["email"]


@pytest.mark.parametrize(
    ("override", "bad_field"),
    [
        ({"email": "not-an-email"}, "email"),
        ({"comment": "коротко"}, "comment"),
        ({"name": "А"}, "name"),
        ({"phone": "abc!!!"}, "phone"),
        ({"unexpected": "field"}, "unexpected"),
    ],
)
def test_contact_validation_errors(client, override, bad_field):
    payload = {**VALID_PAYLOAD, **override}
    response = client.post("/api/contact", json=payload)

    assert response.status_code == 422
    error = response.json()["error"]
    assert error["code"] == "validation_error"
    assert error["request_id"]
    assert any(bad_field in detail["field"] for detail in error["details"])


def test_contact_missing_required_field(client):
    payload = {k: v for k, v in VALID_PAYLOAD.items() if k != "email"}
    response = client.post("/api/contact", json=payload)

    assert response.status_code == 422
    assert any(
        d["field"] == "email" for d in response.json()["error"]["details"]
    )


def test_ai_live_path_with_mocked_anthropic(tmp_path, monkeypatch):
    """Проверяет ветку реального AI: клиент Anthropic подменён фейком,
    возвращающим structured output."""
    analysis = {
        "sentiment": "positive",
        "category": "offer",
        "spam_score": 0.05,
        "summary": "Предложение о сотрудничестве.",
        "suggested_reply": "Здравствуйте! Спасибо за предложение, отвечу в ближайшее время.",
    }

    class FakeMessages:
        async def create(self, **kwargs):
            assert kwargs["output_config"]["format"]["type"] == "json_schema"
            return SimpleNamespace(
                stop_reason="end_turn",
                content=[SimpleNamespace(type="text", text=json.dumps(analysis))],
            )

    class FakeAsyncAnthropic:
        def __init__(self, **kwargs):
            self.messages = FakeMessages()

    import app.services.ai_service as ai_module

    monkeypatch.setattr(ai_module.anthropic, "AsyncAnthropic", FakeAsyncAnthropic)
    monkeypatch.setenv("DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("LOGS_DIR", str(tmp_path / "logs"))
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key")
    monkeypatch.setenv("SMTP_HOST", "")
    config.get_settings.cache_clear()

    from fastapi.testclient import TestClient

    from app.main import create_app

    with TestClient(create_app()) as client:
        response = client.post("/api/contact", json=VALID_PAYLOAD)

    config.get_settings.cache_clear()
    assert response.status_code == 201
    ai = response.json()["ai"]
    assert ai["used_fallback"] is False
    assert ai["model"] == "claude-opus-4-8"
    assert ai["sentiment"] == "positive"
    assert ai["category"] == "offer"


def test_ai_failure_falls_back_to_heuristic(tmp_path, monkeypatch):
    """Graceful fallback: ошибка AI-провайдера не роняет сервис."""

    class FakeMessages:
        async def create(self, **kwargs):
            raise RuntimeError("simulated provider outage")

    class FakeAsyncAnthropic:
        def __init__(self, **kwargs):
            self.messages = FakeMessages()

    import app.services.ai_service as ai_module

    monkeypatch.setattr(ai_module.anthropic, "AsyncAnthropic", FakeAsyncAnthropic)
    monkeypatch.setenv("DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("LOGS_DIR", str(tmp_path / "logs"))
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key")
    monkeypatch.setenv("SMTP_HOST", "")
    config.get_settings.cache_clear()

    from fastapi.testclient import TestClient

    from app.main import create_app

    with TestClient(create_app()) as client:
        response = client.post("/api/contact", json=VALID_PAYLOAD)

    config.get_settings.cache_clear()
    assert response.status_code == 201
    assert response.json()["ai"]["used_fallback"] is True
