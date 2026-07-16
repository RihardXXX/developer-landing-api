import threading
import time
from pathlib import Path

import anyio

from app.core.errors import RateLimitedError
from app.core.storage import atomic_write_json, read_json


class FileRateLimiter:
    """Rate limiting по алгоритму скользящего окна с файловым хранением.

    Состояние — data/rate_limits.json: {ip: [unix_ts, ...]}. Файл переживает
    рестарт процесса; threading.Lock защищает от гонок внутри процесса
    (ограничение подхода для многопроцессного деплоя описано в README).
    """

    def __init__(self, path: Path, max_requests: int, window_seconds: int) -> None:
        self._path = path
        self._max_requests = max_requests
        self._window = window_seconds
        self._lock = threading.Lock()

    def _check_sync(self, ip: str) -> None:
        with self._lock:
            now = time.time()
            cutoff = now - self._window
            data = read_json(self._path)
            # Подчищаем устаревшие отметки по всем IP, чтобы файл не рос бесконечно
            data = {k: [t for t in v if t > cutoff] for k, v in data.items()}
            data = {k: v for k, v in data.items() if v}

            timestamps = data.get(ip, [])
            if len(timestamps) >= self._max_requests:
                retry_after = max(1, int(timestamps[0] + self._window - now) + 1)
                atomic_write_json(self._path, data)
                raise RateLimitedError(retry_after)

            timestamps.append(now)
            data[ip] = timestamps
            atomic_write_json(self._path, data)

    async def acquire(self, ip: str) -> None:
        """Регистрирует запрос или бросает RateLimitedError (HTTP 429)."""
        await anyio.to_thread.run_sync(self._check_sync, ip)
