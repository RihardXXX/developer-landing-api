import copy
import threading
from datetime import datetime, timezone
from pathlib import Path

import anyio

from app.core.storage import atomic_write_json, read_json

_EMPTY: dict = {
    "total_submissions": 0,
    "by_sentiment": {"positive": 0, "neutral": 0, "negative": 0},
    "by_category": {"question": 0, "offer": 0, "complaint": 0, "spam": 0, "other": 0},
    "ai": {"anthropic": 0, "fallback": 0},
    "email": {"smtp": 0, "outbox": 0, "failed": 0},
    "last_submission_at": None,
}


class MetricsRepository:
    """Счётчики обращений в data/metrics.json (атомарная запись под блокировкой)."""

    def __init__(self, path: Path) -> None:
        self._path = path
        self._lock = threading.Lock()

    def _record_sync(
        self, sentiment: str, category: str, used_fallback: bool, email_mode: str
    ) -> None:
        with self._lock:
            data = read_json(self._path, default=None) or copy.deepcopy(_EMPTY)
            data["total_submissions"] += 1
            data["by_sentiment"][sentiment] = data["by_sentiment"].get(sentiment, 0) + 1
            data["by_category"][category] = data["by_category"].get(category, 0) + 1
            data["ai"]["fallback" if used_fallback else "anthropic"] += 1
            data["email"][email_mode] = data["email"].get(email_mode, 0) + 1
            data["last_submission_at"] = datetime.now(timezone.utc).isoformat()
            atomic_write_json(self._path, data)

    async def record(
        self, sentiment: str, category: str, used_fallback: bool, email_mode: str
    ) -> None:
        await anyio.to_thread.run_sync(
            self._record_sync, sentiment, category, used_fallback, email_mode
        )

    def _snapshot_sync(self) -> dict:
        with self._lock:
            return read_json(self._path, default=None) or copy.deepcopy(_EMPTY)

    async def snapshot(self) -> dict:
        return await anyio.to_thread.run_sync(self._snapshot_sync)
