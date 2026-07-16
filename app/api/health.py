import time

from fastapi import APIRouter, Request

from app.schemas.contact import HealthResponse

router = APIRouter(prefix="/api", tags=["Service"])


@router.get("/health", response_model=HealthResponse, summary="Проверка состояния сервиса")
async def health(request: Request) -> HealthResponse:
    state = request.app.state
    return HealthResponse(
        status="ok",
        version=state.settings.app_version,
        uptime_seconds=round(time.monotonic() - state.started_at, 1),
        ai_mode=state.ai_service.mode,
        email_mode="smtp" if state.settings.smtp_host else "outbox",
    )
