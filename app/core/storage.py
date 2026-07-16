import json
import os
import tempfile
from pathlib import Path


def read_json(path: Path, default: dict | None = None) -> dict:
    """Читает JSON-файл; при отсутствии или повреждении возвращает default."""
    try:
        with path.open(encoding="utf-8") as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return default if default is not None else {}


def atomic_write_json(path: Path, data: dict) -> None:
    """Атомарная запись: tmp-файл в том же каталоге + os.replace.

    Гарантирует, что читатели никогда не увидят наполовину записанный файл.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_path = tempfile.mkstemp(dir=path.parent, suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        os.replace(tmp_path, path)
    except BaseException:
        os.unlink(tmp_path)
        raise
