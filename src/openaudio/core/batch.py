"""Batch input parsing shared by the CLI and interactive download queue."""

from pathlib import Path


def read_batch_inputs(batch_file: Path | str) -> list[str]:
    path = Path(batch_file).expanduser()
    try:
        contents = path.read_text(encoding="utf-8-sig")
    except (OSError, UnicodeError) as exc:
        raise ValueError(f"Could not read batch file {path}: {exc}") from exc

    queries = [
        line.strip()
        for line in contents.splitlines()
        if line.strip() and not line.lstrip().startswith("#")
    ]
    if not queries:
        raise ValueError(f"Batch file contains no URL or search queries: {path}")
    return queries
