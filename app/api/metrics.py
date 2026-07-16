from fastapi import APIRouter, Request

from app.schemas.contact import MetricsResponse

router = APIRouter(prefix="/api", tags=["Service"])


@router.get("/metrics", response_model=MetricsResponse, summary="Статистика обращений")
async def metrics(request: Request) -> MetricsResponse:
    data = await request.app.state.metrics_repo.snapshot()
    return MetricsResponse(**data)
