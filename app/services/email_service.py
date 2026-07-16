import time
from dataclasses import dataclass
from email.message import EmailMessage
from typing import Literal

import aiosmtplib
import anyio

from app.core.config import Settings
from app.core.logging import app_logger
from app.schemas.contact import AIAnalysis, ContactRequest

SENTIMENT_RU = {"positive": "позитивная", "neutral": "нейтральная", "negative": "негативная"}
CATEGORY_RU = {
    "question": "вопрос",
    "offer": "предложение",
    "complaint": "жалоба",
    "spam": "спам",
    "other": "другое",
}


@dataclass(frozen=True)
class EmailResult:
    mode: Literal["smtp", "outbox", "failed"]
    detail: str | None = None


def _header_safe(value: str) -> str:
    """Защита от header injection в темах писем."""
    return value.replace("\r", " ").replace("\n", " ")


class EmailService:
    """Отправка уведомлений: письмо владельцу сайта + копия пользователю.

    При пустом SMTP_HOST работает outbox-режим: письма сохраняются как .eml
    в data/outbox/ — сервис полностью работоспособен без внешних зависимостей.
    При ошибке SMTP письма также сохраняются в outbox, а запрос не падает.
    """

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._outbox_dir = settings.resolved_data_dir / "outbox"

    def _build_owner_message(
        self, submission_id: str, req: ContactRequest, analysis: AIAnalysis
    ) -> EmailMessage:
        msg = EmailMessage()
        msg["From"] = self._settings.email_from
        msg["To"] = self._settings.owner_email
        msg["Subject"] = _header_safe(
            f"Новая заявка ({CATEGORY_RU[analysis.category]}): {req.name}"
        )
        msg.set_content(
            f"""Новая заявка с формы обратной связи.

ID заявки: {submission_id}
Имя: {req.name}
Email: {req.email}
Телефон: {req.phone or "не указан"}

Сообщение:
{req.comment}

--- AI-анализ ---
Тональность: {SENTIMENT_RU[analysis.sentiment]}
Категория: {CATEGORY_RU[analysis.category]}
Вероятность спама: {analysis.spam_score:.2f}
Суть: {analysis.summary}
Режим: {"эвристика (AI недоступен)" if analysis.used_fallback else analysis.model}

Черновик ответа:
{analysis.suggested_reply}
"""
        )
        return msg

    def _build_user_message(self, submission_id: str, req: ContactRequest) -> EmailMessage:
        msg = EmailMessage()
        msg["From"] = self._settings.email_from
        msg["To"] = req.email
        msg["Subject"] = "Ваше сообщение получено"
        msg.set_content(
            f"""Здравствуйте, {req.name}!

Спасибо за обращение — ваше сообщение получено (номер заявки {submission_id}).
Я отвечу вам в ближайшее время.

Копия вашего сообщения:
{req.comment}

--
Ричард, backend-разработчик
Это автоматическое письмо, отвечать на него не нужно.
"""
        )
        return msg

    def _write_outbox_sync(
        self, submission_id: str, messages: list[tuple[str, EmailMessage]]
    ) -> None:
        self._outbox_dir.mkdir(parents=True, exist_ok=True)
        for recipient_kind, msg in messages:
            path = self._outbox_dir / f"{int(time.time())}_{submission_id}_{recipient_kind}.eml"
            path.write_bytes(msg.as_bytes())

    async def _send_smtp(self, msg: EmailMessage) -> None:
        await aiosmtplib.send(
            msg,
            hostname=self._settings.smtp_host,
            port=self._settings.smtp_port,
            username=self._settings.smtp_user or None,
            password=self._settings.smtp_password or None,
            start_tls=self._settings.smtp_starttls,
        )

    async def send_contact_emails(
        self, submission_id: str, req: ContactRequest, analysis: AIAnalysis
    ) -> EmailResult:
        """Отправляет оба письма. Ошибки доставки не роняют обработку заявки."""
        messages = [
            ("owner", self._build_owner_message(submission_id, req, analysis)),
            ("user", self._build_user_message(submission_id, req)),
        ]
        if not self._settings.smtp_host:
            await anyio.to_thread.run_sync(self._write_outbox_sync, submission_id, messages)
            app_logger().info(
                "SMTP не настроен: письма по заявке %s сохранены в outbox", submission_id
            )
            return EmailResult(mode="outbox")
        try:
            for _, msg in messages:
                await self._send_smtp(msg)
            app_logger().info("Письма по заявке %s отправлены через SMTP", submission_id)
            return EmailResult(mode="smtp")
        except Exception as exc:
            app_logger().error("Ошибка отправки email по заявке %s: %s", submission_id, exc)
            # Резервная копия, чтобы заявка не потерялась
            await anyio.to_thread.run_sync(self._write_outbox_sync, submission_id, messages)
            return EmailResult(mode="failed", detail=str(exc))
