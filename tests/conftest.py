from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.core import config

VALID_PAYLOAD = {
    "name": "Анна",
    "email": "anna@example.com",
    "phone": "+7 999 123-45-67",
    "comment": "Здравствуйте! Хочу обсудить разработку API для проекта.",
}


@pytest.fixture()
def data_dir(tmp_path: Path) -> Path:
    return tmp_path / "data"


@pytest.fixture()
def client(tmp_path: Path, data_dir: Path, monkeypatch: pytest.MonkeyPatch):
    """Приложение с изолированным файловым хранилищем и без внешних зависимостей:
    AI — эвристика (нет ключа), почта — outbox (нет SMTP)."""
    monkeypatch.setenv("DATA_DIR", str(data_dir))
    monkeypatch.setenv("LOGS_DIR", str(tmp_path / "logs"))
    monkeypatch.setenv("ANTHROPIC_API_KEY", "")
    monkeypatch.setenv("SMTP_HOST", "")
    monkeypatch.setenv("RATE_LIMIT_MAX_REQUESTS", "3")
    monkeypatch.setenv("RATE_LIMIT_WINDOW_SECONDS", "60")
    config.get_settings.cache_clear()

    from app.main import create_app

    with TestClient(create_app()) as test_client:
        yield test_client

    config.get_settings.cache_clear()
