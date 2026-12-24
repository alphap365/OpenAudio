import io
import logging

import pytest

from openaudio.infrastructure import logging as oa_logging


@pytest.fixture(autouse=True)
def _clean_logger():
    oa_logging.reset_logging()
    yield
    oa_logging.reset_logging()


def test_collect_secret_values_selects_sensitive_keys():
    config = {
        "spotify_client_secret": "secret-value",
        "cookie_file": "~/cookies.txt",
        "api_key": "key-value",
        "format": "flac",
        "token": " ",
    }

    assert oa_logging.collect_secret_values(config) == (
        "secret-value",
        "~/cookies.txt",
        "key-value",
    )
    assert oa_logging.collect_secret_values(None) == ()


def test_collect_env_secrets_and_redact_longest_first():
    env = {
        "OPENAUDIO_SPOTIFY_CLIENT_SECRET": "abc",
        "OPENAUDIO_API_TOKEN": "abcdef",
        "OPENAUDIO_FORMAT": "flac",
    }

    secrets = oa_logging.collect_env_secrets(env)
    assert set(secrets) == {"abc", "abcdef"}
    assert oa_logging.redact("leaked abcdef and abc", secrets) == "leaked *** and ***"


def test_redacting_filter_rewrites_formatted_record():
    record = logging.LogRecord(
        "openaudio.test",
        logging.INFO,
        __file__,
        1,
        "token=%s",
        ("super-secret",),
        None,
    )
    redacting = oa_logging.RedactingFilter(["super-secret"])

    assert redacting.filter(record) is True
    assert record.getMessage() == "token=***"


def test_resolve_level_accepts_names_numbers_and_verbose_counts():
    assert oa_logging.resolve_level("debug") == logging.DEBUG
    assert oa_logging.resolve_level("WARN") == logging.WARNING
    assert oa_logging.resolve_level("40") == logging.ERROR
    assert oa_logging.resolve_level(15) == 15
    assert oa_logging.resolve_level(None, verbose=2) == logging.DEBUG
    assert oa_logging.resolve_level(None, verbose=1) == logging.INFO
    assert oa_logging.resolve_level("unknown") == logging.WARNING


def test_configure_logging_redacts_console_and_file_output(tmp_path):
    stream = io.StringIO()
    log_file = tmp_path / "logs" / "openaudio.log"
    oa_logging.configure_logging(
        "DEBUG",
        stream=stream,
        log_file=log_file,
        secrets=["top-secret"],
        force=True,
    )

    logging.getLogger("openaudio.test").debug("value=%s", "top-secret")

    console = stream.getvalue()
    file_text = log_file.read_text(encoding="utf-8")
    for output in (console, file_text):
        assert "value=***" in output
        assert "top-secret" not in output


def test_configure_logging_is_idempotent_without_force():
    first = oa_logging.configure_logging("INFO", stream=io.StringIO(), force=True)
    handler_count = len(first.handlers)

    second = oa_logging.configure_logging("DEBUG", stream=io.StringIO())
    third = oa_logging.configure_logging("WARN", stream=io.StringIO())

    assert second is first
    assert third is first
    assert len(first.handlers) == handler_count
    assert first.level == logging.WARNING


def test_configure_from_env_is_noop_until_requested(tmp_path):
    assert oa_logging.configure_from_env({}) is None

    log_file = tmp_path / "from-env.log"
    logger = oa_logging.configure_from_env(
        {
            "OPENAUDIO_LOG_LEVEL": "DEBUG",
            "OPENAUDIO_LOG_FILE": str(log_file),
            "OPENAUDIO_SPOTIFY_CLIENT_SECRET": "env-secret",
        },
        force=True,
    )

    assert logger is not None
    logging.getLogger("openaudio.env").info("secret=%s", "env-secret")
    content = log_file.read_text(encoding="utf-8")
    assert "secret=***" in content
    assert "env-secret" not in content
