"""Typed error taxonomy shared by core, application, and UI layers."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any


class OpenAudioError(Exception):
    """Base class for errors that can be shown to a user."""

    code = "openaudio_error"
    exit_code = 1
    retryable = False

    def __init__(
        self,
        message: str,
        *,
        hint: str = "",
        retryable: bool | None = None,
        context: Mapping[str, Any] | None = None,
    ) -> None:
        super().__init__(message)
        self.message = str(message)
        self.hint = hint
        if retryable is not None:
            self.retryable = retryable
        self.context = dict(context or {})

    def __str__(self) -> str:
        return self.message

    def format_user(self) -> str:
        if self.hint:
            return f"{self.message}\nHint: {self.hint}"
        return self.message

    def to_dict(self) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "code": self.code,
            "message": self.message,
            "hint": self.hint,
            "retryable": self.retryable,
            "exit_code": self.exit_code,
        }
        if self.context:
            payload["context"] = dict(self.context)
        return payload


class InputError(OpenAudioError):
    """The user supplied a missing or malformed input."""

    code = "input_error"
    exit_code = 2


class ConfigurationError(OpenAudioError):
    """Configuration could not be read, validated, or written."""

    code = "config_error"
    exit_code = 2


class ProviderError(OpenAudioError):
    """A catalog or audio source failed to respond usefully."""

    code = "provider_error"
    retryable = True


class NetworkError(ProviderError):
    """A network request failed before a provider could answer."""

    code = "network_error"


class MatchError(OpenAudioError):
    """No acceptable audio source could be matched to a track."""

    code = "match_error"


class DownloadError(OpenAudioError):
    """Downloading, converting, or tagging audio failed."""

    code = "download_error"
    retryable = True


class PlaybackError(OpenAudioError):
    """Streaming or local playback could not start or continue."""

    code = "playback_error"


class LibraryError(OpenAudioError):
    """The local library database or playlist operation failed."""

    code = "library_error"


class OperationCancelled(OpenAudioError):
    """A cooperative cancellation token requested work to stop."""

    code = "cancelled"
    exit_code = 130
