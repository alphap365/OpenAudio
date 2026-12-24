import pytest

from openaudio.domain import errors


def test_error_base_formats_message_hint_and_metadata():
    error = errors.OpenAudioError(
        "something failed",
        hint="try again",
        retryable=True,
        context={"field": "format"},
    )

    assert str(error) == "something failed"
    assert error.code == "openaudio_error"
    assert error.exit_code == 1
    assert error.retryable is True
    assert error.format_user() == "something failed\nHint: try again"
    assert error.to_dict() == {
        "code": "openaudio_error",
        "message": "something failed",
        "hint": "try again",
        "retryable": True,
        "exit_code": 1,
        "context": {"field": "format"},
    }


def test_error_without_hint_formats_as_message():
    error = errors.InputError("missing value")
    assert error.format_user() == "missing value"
    assert "context" not in error.to_dict()


@pytest.mark.parametrize(
    ("error_type", "code", "exit_code"),
    [
        (errors.InputError, "input_error", 2),
        (errors.ConfigurationError, "config_error", 2),
        (errors.ProviderError, "provider_error", 1),
        (errors.NetworkError, "network_error", 1),
        (errors.MatchError, "match_error", 1),
        (errors.DownloadError, "download_error", 1),
        (errors.PlaybackError, "playback_error", 1),
        (errors.LibraryError, "library_error", 1),
    ],
)
def test_error_subclasses_expose_stable_codes(error_type, code, exit_code):
    error = error_type("boom")
    assert isinstance(error, errors.OpenAudioError)
    assert error.code == code
    assert error.exit_code == exit_code
    assert error.message == "boom"


def test_network_error_is_a_retryable_provider_error():
    error = errors.NetworkError("timeout")
    assert isinstance(error, errors.ProviderError)
    assert error.retryable is True
    assert errors.PlaybackError("closed").retryable is False
