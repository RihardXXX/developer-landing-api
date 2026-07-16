from datetime import datetime, timezone
from uuid import uuid4

from app.repositories.metrics import MetricsRepository
from app.repositories.submissions import SubmissionRepository
from app.schemas.contact import ContactRequest, ContactResponse
from app.services.ai_service import AIService
from app.services.email_service import EmailService
from app.services.rate_limiter import FileRateLimiter


class ContactService:
    """Оркестрация полного цикла обработки заявки:

    rate limit -> AI-анализ -> отправка писем -> сохранение -> ответ.
    (Валидация выполняется раньше, на границе API, средствами Pydantic.)
    """

    def __init__(
        self,
        rate_limiter: FileRateLimiter,
        ai: AIService,
        email: EmailService,
        submissions: SubmissionRepository,
        metrics: MetricsRepository,
    ) -> None:
        self._rate_limiter = rate_limiter
        self._ai = ai
        self._email = email
        self._submissions = submissions
        self._metrics = metrics

    async def handle(
        self, req: ContactRequest, ip: str, request_id: str | None
    ) -> ContactResponse:
        await self._rate_limiter.acquire(ip)

        analysis = await self._ai.analyze(req)
        submission_id = uuid4().hex
        email_result = await self._email.send_contact_emails(submission_id, req, analysis)

        await self._submissions.add(
            {
                "id": submission_id,
                "created_at": datetime.now(timezone.utc).isoformat(),
                "request_id": request_id,
                "ip": ip,
                "name": req.name,
                "email": str(req.email),
                "phone": req.phone,
                "comment": req.comment,
                "ai": analysis.model_dump(),
                "email_delivery": email_result.mode,
            }
        )
        await self._metrics.record(
            sentiment=analysis.sentiment,
            category=analysis.category,
            used_fallback=analysis.used_fallback,
            email_mode=email_result.mode,
        )
        return ContactResponse(id=submission_id, email_delivery=email_result.mode, ai=analysis)
