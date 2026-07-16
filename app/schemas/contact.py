import re
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

PHONE_RE = re.compile(r"^\+?[\d\s()\-]{6,19}$")
CONTROL_CHARS_RE = re.compile(r"[\x00-\x1f\x7f]")


class ContactRequest(BaseModel):
    """Заявка с формы обратной связи. Неизвестные поля запрещены (extra=forbid)."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    name: str = Field(
        min_length=2, max_length=100, description="Имя отправителя", examples=["Анна"]
    )
    email: EmailStr = Field(
        description="Email для обратной связи", examples=["anna@example.com"]
    )
    phone: str | None = Field(
        None,
        max_length=20,
        description="Телефон (опционально): цифры, пробелы, +, скобки, дефисы",
        examples=["+7 999 123-45-67"],
    )
    comment: str = Field(
        min_length=10,
        max_length=5000,
        description="Текст обращения",
        examples=["Здравствуйте! Хочу обсудить разработку API для проекта."],
    )

    @field_validator("phone", mode="before")
    @classmethod
    def empty_phone_to_none(cls, value: object) -> object:
        return value or None

    @field_validator("phone")
    @classmethod
    def validate_phone(cls, value: str | None) -> str | None:
        if value is not None and not PHONE_RE.fullmatch(value):
            raise ValueError(
                "допустимы цифры, пробелы, +, скобки и дефисы (7-20 символов)"
            )
        return value

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str) -> str:
        if CONTROL_CHARS_RE.search(value):
            raise ValueError("имя содержит недопустимые символы")
        return value

    @field_validator("comment")
    @classmethod
    def validate_comment(cls, value: str) -> str:
        # Перевод строки и табуляция в тексте сообщения допустимы,
        # прочие управляющие символы — нет.
        if CONTROL_CHARS_RE.search(value.replace("\n", "").replace("\r", "").replace("\t", "")):
            raise ValueError("сообщение содержит недопустимые символы")
        return value


class AIAnalysis(BaseModel):
    """Результат AI-анализа обращения."""

    sentiment: Literal["positive", "neutral", "negative"] = Field(
        description="Тональность сообщения"
    )
    category: Literal["question", "offer", "complaint", "spam", "other"] = Field(
        description="Тип обращения"
    )
    spam_score: float = Field(ge=0.0, le=1.0, description="Вероятность спама (0-1)")
    summary: str = Field(description="Суть обращения одним предложением")
    suggested_reply: str = Field(description="Черновик ответа для владельца сайта")
    used_fallback: bool = Field(
        description="true — анализ выполнен эвристикой (AI был недоступен)"
    )
    model: str | None = Field(None, description="Модель AI, если использовалась")


class ContactResponse(BaseModel):
    id: str = Field(description="Идентификатор заявки")
    message: str = "Заявка принята"
    email_delivery: Literal["smtp", "outbox", "failed"] = Field(
        description="smtp — отправлено; outbox — сохранено в data/outbox (SMTP не настроен); failed — ошибка SMTP"
    )
    ai: AIAnalysis


class ErrorDetail(BaseModel):
    field: str
    message: str


class ErrorInfo(BaseModel):
    code: str = Field(examples=["validation_error"])
    message: str
    request_id: str | None = None
    details: list[ErrorDetail] | None = None


class ErrorResponse(BaseModel):
    """Единый формат ошибок API."""

    error: ErrorInfo


class HealthResponse(BaseModel):
    status: Literal["ok"]
    version: str
    uptime_seconds: float
    ai_mode: Literal["anthropic", "heuristic"] = Field(
        description="anthropic — внешний AI; heuristic — fallback без ключа"
    )
    email_mode: Literal["smtp", "outbox"]


class MetricsResponse(BaseModel):
    total_submissions: int
    by_sentiment: dict[str, int]
    by_category: dict[str, int]
    ai: dict[str, int] = Field(description="Счётчики режима анализа: anthropic / fallback")
    email: dict[str, int] = Field(description="Счётчики доставки: smtp / outbox / failed")
    last_submission_at: str | None
