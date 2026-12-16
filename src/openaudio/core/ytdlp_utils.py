"""Shared yt-dlp option helpers."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, Optional


def cookie_options(cookie_file: Optional[Path | str]) -> Dict[str, Any]:
    """Return yt-dlp options for a configured cookies.txt file."""
    if not cookie_file:
        return {}
    text = str(cookie_file).strip()
    if not text:
        return {}
    return {"cookiefile": str(Path(text).expanduser())}
