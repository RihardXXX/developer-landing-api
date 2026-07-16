import json
import time
from datetime import datetime, timezone
from typing import Awaitable, Callable
from uuid import uuid4

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

from app.core.logging import request_logger


def client_ip(request: Request) -> str:
    """IP клиента; при trust_proxy учитывается X-Forwarded-For (Render, ngrok)."""
    if request.app.state.settings.trust_proxy:
        forwarded = request.headers.get("x-forwarded-for")
        if forwarded:
            return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


class RequestLoggingMiddleware(BaseHTTPMiddleware):
    """Присваивает каждому запросу request_id и пишет access-лог
    в logs/requests.log в формате JSON Lines."""

    async def dispatch(
        self, request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        request.state.request_id = uuid4().hex[:12]
        start = time.perf_counter()
        status_code = 500
        try:
            response = await call_next(request)
            status_code = response.status_code
        finally:
            record = {
                "ts": datetime.now(timezone.utc).isoformat(),
                "request_id": request.state.request_id,
                "method": request.method,
                "path": request.url.path,
                "status": status_code,
                "duration_ms": round((time.perf_counter() - start) * 1000, 2),
                "ip": client_ip(request),
                "user_agent": request.headers.get("user-agent", ""),
            }
            request_logger().info(json.dumps(record, ensure_ascii=False))
        response.headers["X-Request-ID"] = request.state.request_id
        return response
