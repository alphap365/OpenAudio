"""Infrastructure helpers: logging configuration and secret redaction."""

from __future__ import annotations

import logging
import os
from collections.abc import Iterable, Mapping
from logging.handlers import RotatingFileHandler
from pathlib import Path
from typing import Any, TextIO

DEFAULT_LOG_FORMAT = "%(asctime)s %(levelname)s %(name)s: %(message)s"
DEFAULT_DATE_FORMAT = "%Y-%m-%d %H:%M:%S"
REDACTED = "***"
_SECRET_KEY_HINTS = (
    "secret",
    "token",
    "password",
    "credential",
    "cookie",
    "api_key",
    "apikey",
)
_LEVEL_NAMES = {
    "CRITICAL": logging.CRITICAL,
    "FATAL": logging.CRITICAL,
    "ERROR": logging.ERROR,
    "WARN": logging.WARNING,
    "WARNING": logging.WARNING,
    "INFO": logging.INFO,
    "DEBUG": logging.DEBUG,
    "NOTSET": logging.NOTSET,
}


def collect_secret_values(
    config: Mapping[str, Any] | None = None,
) -> tuple[str, ...]:
    """Collect values that should never be printed from a config mapping."""

    if not config:
        return ()
    secrets: list[str] = []
    for key, value in config.items():
        lowered = str(key).lower()
        if not any(hint in lowered for hint in _SECRET_KEY_HINTS):
            continue
        if value is None:
            continue
        text = str(value).strip()
        if text and text not in secrets:
            secrets.append(text)
    return tuple(secrets)


def collect_env_secrets(
    environ: Mapping[str, str] | None = None,
) -> tuple[str, ...]:
    """Collect secret values from the environment for log redaction."""

    env = os.environ if environ is None else environ
    return collect_secret_values(env)


def redact(text: str, secrets: Iterable[str]) -> str:
    result = str(text)
    for secret in sorted((s for s in secrets if s), key=len, reverse=True):
        result = result.replace(secret, REDACTED)
    return result


class RedactingFilter(logging.Filter):
    """Replace configured secret values in formatted log records."""

    def __init__(self, secrets: Iterable[str]) -> None:
        super().__init__()
        self.secrets = tuple(secret for secret in secrets if secret)

    def filter(self, record: logging.LogRecord) -> bool:
        if not self.secrets:
            return True
        try:
            message = record.getMessage()
        except Exception:
            return True
        cleaned = redact(message, self.secrets)
        if cleaned != message:
            record.msg = cleaned
            record.args = None
        return True


def resolve_level(level: int | str | None = None, *, verbose: int = 0) -> int:
    if isinstance(level, int):
        return level
    if isinstance(level, str) and level.strip():
        text = level.strip()
        resolved = _LEVEL_NAMES.get(text.upper())
        if resolved is not None:
            return resolved
        if text.isdigit():
            return int(text)
    if verbose >= 2:
        return logging.DEBUG
    if verbose == 1:
        return logging.INFO
    return logging.WARNING


def configure_logging(
    level: int | str | None = None,
    *,
    verbose: int = 0,
    log_file: Path | str | None = None,
    secrets: Iterable[str] = (),
    stream: TextIO | None = None,
    force: bool = False,
) -> logging.Logger:
    """Configure the ``openaudio`` logger hierarchy with optional redaction."""

    logger = logging.getLogger("openaudio")
    if logger.handlers and not force:
        logger.setLevel(resolve_level(level, verbose=verbose))
        return logger

    if force:
        for handler in list(logger.handlers):
            logger.removeHandler(handler)
            try:
                handler.close()
            except Exception:
                pass

    resolved_level = resolve_level(level, verbose=verbose)
    logger.setLevel(resolved_level)
    logger.propagate = False
    secret_values = tuple(secret for secret in secrets if secret)
    formatter = logging.Formatter(DEFAULT_LOG_FORMAT, datefmt=DEFAULT_DATE_FORMAT)

    console_handler = logging.StreamHandler(stream)
    console_handler.setLevel(resolved_level)
    console_handler.setFormatter(formatter)
    if secret_values:
        console_handler.addFilter(RedactingFilter(secret_values))
    logger.addHandler(console_handler)

    if log_file:
        path = Path(log_file).expanduser()
        path.parent.mkdir(parents=True, exist_ok=True)
        file_handler = RotatingFileHandler(
            path, maxBytes=1_000_000, backupCount=3, encoding="utf-8"
        )
        file_handler.setLevel(resolved_level)
        file_handler.setFormatter(formatter)
        if secret_values:
            file_handler.addFilter(RedactingFilter(secret_values))
        logger.addHandler(file_handler)

    return logger


def configure_from_env(
    environ: Mapping[str, str] | None = None,
    *,
    secrets: Iterable[str] = (),
    force: bool = False,
) -> logging.Logger | None:
    """Configure logging only when ``OPENAUDIO_LOG_*`` variables are set.

    Leaving the environment unset preserves 1.1.6's default logging behavior.
    ``secrets`` adds extra values (for example config credentials) to redact.
    """

    env = os.environ if environ is None else environ
    level = env.get("OPENAUDIO_LOG_LEVEL", "").strip() or None
    log_file = env.get("OPENAUDIO_LOG_FILE", "").strip() or None
    if level is None and log_file is None and not force:
        return None
    all_secrets = tuple(
        dict.fromkeys(
            (*collect_env_secrets(env), *(s for s in secrets if s))
        )
    )
    return configure_logging(
        level,
        log_file=log_file,
        secrets=all_secrets,
        force=force,
    )


def reset_logging() -> None:
    """Remove handlers from the ``openaudio`` logger (primarily for tests)."""

    logger = logging.getLogger("openaudio")
    for handler in list(logger.handlers):
        logger.removeHandler(handler)
        try:
            handler.close()
        except Exception:
            pass
    logger.propagate = True
