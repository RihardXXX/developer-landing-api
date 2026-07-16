import time

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.api import contact, health, metrics
from app.core.config import BASE_DIR, get_settings
from app.core.errors import register_error_handlers
from app.core.logging import app_logger, setup_logging
from app.middleware import RequestLoggingMiddleware
from app.repositories.metrics import MetricsRepository
from app.repositories.submissions import SubmissionRepository
from app.services.ai_service import AIService
from app.services.contact_service import ContactService
from app.services.email_service import EmailService
from app.services.rate_limiter import FileRateLimiter

DESCRIPTION = """\
Backend лендинга-презентации разработчика: приём заявок с формы обратной связи,
AI-анализ обращений (Anthropic API с graceful fallback на эвристику),
email-уведомления владельцу и отправителю, rate limiting и файловое хранение
логов, заявок и статистики.
"""


def create_app() -> FastAPI:
    settings = get_settings()
    setup_logging(settings.resolved_logs_dir, settings.debug)
    data_dir = settings.resolved_data_dir
    data_dir.mkdir(parents=True, exist_ok=True)

    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description=DESCRIPTION,
    )

    # Сборка слоёв: Repositories -> Services -> Controllers (routers)
    ai_service = AIService(settings)
    metrics_repo = MetricsRepository(data_dir / "metrics.json")
    app.state.settings = settings
    app.state.started_at = time.monotonic()
    app.state.ai_service = ai_service
    app.state.metrics_repo = metrics_repo
    app.state.contact_service = ContactService(
        rate_limiter=FileRateLimiter(
            data_dir / "rate_limits.json",
            max_requests=settings.rate_limit_max_requests,
            window_seconds=settings.rate_limit_window_seconds,
        ),
        ai=ai_service,
        email=EmailService(settings),
        submissions=SubmissionRepository(data_dir / "submissions.jsonl"),
        metrics=metrics_repo,
    )

    app.add_middleware(RequestLoggingMiddleware)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins_list,
        allow_methods=["GET", "POST"],
        allow_headers=["*"],
        expose_headers=["X-Request-ID", "Retry-After"],
    )
    register_error_handlers(app)

    app.include_router(contact.router)
    app.include_router(health.router)
    app.include_router(metrics.router)

    static_dir = BASE_DIR / "static"
    if static_dir.exists():
        app.mount("/static", StaticFiles(directory=static_dir), name="static")

        @app.get("/", include_in_schema=False)
        async def index() -> FileResponse:
            return FileResponse(static_dir / "index.html")

    app_logger().info(
        "Приложение запущено: ai=%s, email=%s",
        ai_service.mode,
        "smtp" if settings.smtp_host else "outbox",
    )
    return app


app = create_app()
