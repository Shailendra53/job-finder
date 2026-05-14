import logging
from pathlib import Path

LOGS_DIR = Path(__file__).parent.parent / "logs"
LOGS_DIR.mkdir(exist_ok=True)

_FMT = "[PID:%(process)d] %(asctime)s %(levelname)-8s %(message)s"
_DATEFMT = "%Y-%m-%d %H:%M:%S"


def _make_logger(name: str, filename: str) -> logging.Logger:
    logger = logging.getLogger(name)
    if logger.handlers:
        return logger
    logger.setLevel(logging.DEBUG)

    formatter = logging.Formatter(_FMT, _DATEFMT)

    fh = logging.FileHandler(LOGS_DIR / filename, encoding="utf-8")
    fh.setFormatter(formatter)

    ch = logging.StreamHandler()
    ch.setFormatter(formatter)

    logger.addHandler(fh)
    logger.addHandler(ch)
    logger.propagate = False
    return logger


def get_server_logger() -> logging.Logger:
    return _make_logger("job_finder.server", "server.log")


def get_pipeline_logger() -> logging.Logger:
    return _make_logger("job_finder.pipeline", "pipeline.log")


def attach_uvicorn_file_logger():
    """Route uvicorn logs to server.log with consistent timestamps."""
    formatter = logging.Formatter(_FMT, _DATEFMT)
    fh = logging.FileHandler(LOGS_DIR / "server.log", encoding="utf-8")
    fh.setFormatter(formatter)
    for name in ("uvicorn", "uvicorn.access", "uvicorn.error"):
        log = logging.getLogger(name)
        # Apply our formatter to existing handlers (fixes stdout format)
        for h in log.handlers:
            h.setFormatter(formatter)
        # Add file handler if not already present
        if not any(isinstance(h, logging.FileHandler) for h in log.handlers):
            log.addHandler(fh)
