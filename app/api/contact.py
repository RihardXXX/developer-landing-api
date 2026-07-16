from fastapi import APIRouter, Request, status

from app.middleware import client_ip
from app.schemas.contact import ContactRequest, ContactResponse, ErrorResponse

router = APIRouter(prefix="/api", tags=["Contact"])


@router.post(
    "/contact",
    status_code=status.HTTP_201_CREATED,
    response_model=ContactResponse,
    summary="Отправить заявку с формы обратной связи",
    responses={
        422: {"model": ErrorResponse, "description": "Ошибка валидации входных данных"},
        429: {"model": ErrorResponse, "description": "Превышен лимит запросов (см. заголовок Retry-After)"},
        500: {"model": ErrorResponse, "description": "Внутренняя ошибка сервиса"},
    },
)
async def create_contact(payload: ContactRequest, request: Request) -> ContactResponse:
    """Полный цикл обработки: валидация -> rate limit -> AI-анализ ->
    email-уведомления (владельцу и отправителю) -> сохранение -> ответ."""
    return await request.app.state.contact_service.handle(
        payload,
        ip=client_ip(request),
        request_id=request.state.request_id,
    )
