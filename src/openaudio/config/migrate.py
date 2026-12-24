"""Read, write, and migrate configuration files (legacy JSON and opt-in TOML)."""

from __future__ import annotations

import os
import shutil
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from openaudio.config import paths, schema
from openaudio.domain.errors import ConfigurationError


def _format_for(path: Path) -> str:
    lowered = path.name.lower()
    if path.suffix.lower() == ".toml" or lowered.endswith(".toml.bak"):
        return "toml"
    return "json"


def backup_path(path: Path | str) -> Path:
    """Return the backup path for a config file.

    Legacy JSON keeps ``config.bak`` alongside ``config.json`` for compatibility
    with 1.1.6 recovery. TOML uses ``config.toml.bak`` so migrating between the
    two formats in one directory never clobbers the JSON backup.
    """

    file_path = Path(path)
    if file_path.suffix.lower() == ".toml":
        return file_path.with_name(file_path.name + ".bak")
    return file_path.with_suffix(".bak")


def read_raw_config(path: Path | str) -> dict[str, Any] | None:
    """Read JSON or TOML by suffix; return None when missing or unreadable."""

    file_path = Path(path)
    try:
        text = file_path.read_text(encoding="utf-8")
    except (OSError, UnicodeError):
        return None
    try:
        if _format_for(file_path) == "toml":
            return schema.loads_toml(text)
        return schema.loads_json(text)
    except ConfigurationError:
        return None


def write_config_file(
    path: Path | str,
    config: Mapping[str, Any],
    *,
    backup: bool = True,
    normalize: bool = True,
) -> Path:
    """Atomically write a config file, backing up the previous parseable copy.

    Serialization errors raise ``ConfigurationError``; filesystem errors raise
    ``OSError`` so callers can apply their own fallback policy.
    """

    destination = Path(path)
    fmt = _format_for(destination)
    payload_data = schema.normalize_config(config) if normalize else dict(config)
    if fmt == "toml":
        payload = schema.dumps_toml(payload_data)
    else:
        payload = schema.dumps_json(payload_data)

    destination.parent.mkdir(parents=True, exist_ok=True)
    if backup and read_raw_config(destination) is not None:
        try:
            shutil.copy2(destination, backup_path(destination))
        except OSError:
            pass
    tmp_path = destination.with_name(destination.name + ".tmp")
    try:
        tmp_path.write_text(payload, encoding="utf-8", newline="\n")
        os.replace(tmp_path, destination)
    except OSError:
        try:
            tmp_path.unlink(missing_ok=True)
        except OSError:
            pass
        raise
    return destination


def write_toml_config(
    config: Mapping[str, Any],
    path: Path | str | None = None,
    *,
    backup: bool = True,
) -> Path:
    """Write TOML to an explicit path or the opt-in legacy config location."""

    destination = (
        Path(path) if path is not None else paths.legacy_config_toml_file()
    )
    return write_config_file(destination, config, backup=backup, normalize=True)


def migrate_json_to_toml(
    source: Path | str | None = None,
    destination: Path | str | None = None,
    *,
    backup_source: bool = True,
) -> Path:
    """Convert a legacy JSON config to TOML, keeping backups."""

    source_path = (
        Path(source) if source is not None else paths.legacy_config_file()
    )
    if not source_path.is_file():
        raise ConfigurationError(
            f"Legacy JSON configuration not found: {source_path}"
        )
    raw = read_raw_config(source_path)
    if raw is None:
        raise ConfigurationError(
            f"Legacy JSON configuration is not readable: {source_path}"
        )
    normalized = schema.normalize_config(raw)
    dest_path = (
        Path(destination)
        if destination is not None
        else paths.legacy_config_toml_file()
    )
    written = write_config_file(
        dest_path, normalized, backup=True, normalize=False
    )
    if backup_source:
        try:
            shutil.copy2(source_path, backup_path(source_path))
        except OSError:
            pass
    return written
