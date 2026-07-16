import logging
import sys
from pathlib import Path

APP_LOGGER = "app"
REQUEST_LOGGER = "requests"


def _configure(name: str, level: int, handlers: list[logging.Handler]) -> None:
    logger = logging.getLogger(name)
    logger.setLevel(level)
    logger.handlers.clear()
    logger.propagate = False
    for handler in handlers:
        logger.addHandler(handler)


def setup_logging(logs_dir: Path, debug: bool) -> None:
    """Два независимых лога:

    - logs/app.log — события приложения (+ дублирование в stdout);
    - logs/requests.log — access-лог всех HTTP-запросов в формате JSON Lines.
    """
    logs_dir.mkdir(parents=True, exist_ok=True)

    fmt = logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s")
    app_file = logging.FileHandler(logs_dir / "app.log", encoding="utf-8")
    app_file.setFormatter(fmt)
    console = logging.StreamHandler(sys.stdout)
    console.setFormatter(fmt)
    _configure(APP_LOGGER, logging.DEBUG if debug else logging.INFO, [app_file, console])

    request_file = logging.FileHandler(logs_dir / "requests.log", encoding="utf-8")
    request_file.setFormatter(logging.Formatter("%(message)s"))
    _configure(REQUEST_LOGGER, logging.INFO, [request_file])


def app_logger() -> logging.Logger:
    return logging.getLogger(APP_LOGGER)


def request_logger() -> logging.Logger:
    return logging.getLogger(REQUEST_LOGGER)
