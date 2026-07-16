import json
import threading
from pathlib import Path

import anyio


class SubmissionRepository:
    """Журнал заявок: data/submissions.jsonl, одна JSON-запись на строку (append-only)."""

    def __init__(self, path: Path) -> None:
        self._path = path
        self._lock = threading.Lock()

    def _append_sync(self, record: dict) -> None:
        with self._lock:
            self._path.parent.mkdir(parents=True, exist_ok=True)
            with self._path.open("a", encoding="utf-8") as f:
                f.write(json.dumps(record, ensure_ascii=False) + "\n")

    async def add(self, record: dict) -> None:
        await anyio.to_thread.run_sync(self._append_sync, record)
