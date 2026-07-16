from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent.parent.parent


class Settings(BaseSettings):
    """Конфигурация сервиса.

    Все значения переопределяются переменными окружения или файлом .env
    (см. .env.example). Сервис работоспособен с настройками по умолчанию:
    без AI-ключа включается эвристический fallback, без SMTP письма
    сохраняются в data/outbox/.
    """

    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", extra="ignore"
    )

    app_name: str = "Developer Landing API"
    app_version: str = "1.0.0"
    debug: bool = False

    # Файловое хранилище (логи, заявки, метрики, rate limiting)
    data_dir: Path = Path("data")
    logs_dir: Path = Path("logs")

    # CORS: список origin через запятую или "*"
    cors_origins: str = "*"

    # Доверять заголовку X-Forwarded-For (работа за прокси: Render, ngrok)
    trust_proxy: bool = True

    # AI (Anthropic)
    anthropic_api_key: str = ""
    ai_model: str = "claude-opus-4-8"
    ai_timeout_seconds: float = 15.0
    ai_max_retries: int = 1

    # Email: при пустом smtp_host письма складываются в data/outbox/ (*.eml)
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""
    smtp_starttls: bool = True
    email_from: str = "Developer Landing <noreply@example.com>"
    owner_email: str = "owner@example.com"

    # Rate limiting: max_requests запросов с одного IP за window_seconds
    rate_limit_max_requests: int = 5
    rate_limit_window_seconds: int = 600

    @property
    def cors_origins_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def resolved_data_dir(self) -> Path:
        return self.data_dir if self.data_dir.is_absolute() else BASE_DIR / self.data_dir

    @property
    def resolved_logs_dir(self) -> Path:
        return self.logs_dir if self.logs_dir.is_absolute() else BASE_DIR / self.logs_dir


@lru_cache
def get_settings() -> Settings:
    return Settings()
