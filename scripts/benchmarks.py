"""Report baseline performance metrics for OpenAudio.

Run from a checkout with the project environment:

    python scripts/benchmarks.py
    python scripts/benchmarks.py --json

The script reports medians for cold-process startup, importing the package
root, candidate scoring, and a no-change library rescan. It is intended for
tracking regressions against the recorded 1.1.6 baseline, not as a pass/fail
test.
"""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import statistics
import subprocess
import sys
import tempfile
import time
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
SRC_DIR = REPO_ROOT / "src"


def _python_env() -> dict[str, str]:
    env = dict(os.environ)
    current = env.get("PYTHONPATH", "")
    env["PYTHONPATH"] = (
        f"{SRC_DIR}{os.pathsep}{current}" if current else str(SRC_DIR)
    )
    return env


def _subprocess_ms(args: list[str], *, runs: int) -> float:
    samples: list[float] = []
    for _ in range(runs):
        started = time.perf_counter()
        subprocess.run(
            args,
            check=True,
            capture_output=True,
            text=True,
            env=_python_env(),
            cwd=REPO_ROOT,
        )
        samples.append((time.perf_counter() - started) * 1000.0)
    return statistics.median(samples)


def bench_startup_ms(runs: int) -> float:
    """Median time to start Python and execute ``openaudio --version``."""

    return _subprocess_ms(
        [sys.executable, "-m", "openaudio", "--version"], runs=runs
    )


def bench_import_ms(runs: int) -> float:
    """Median time to start Python and ``import openaudio``."""

    return _subprocess_ms(
        [sys.executable, "-c", "import openaudio"], runs=runs
    )


def bench_matcher_scoring_us(iterations: int) -> float:
    from openaudio.core.matcher import AudioMatcher
    from openaudio.core.models import TrackMetadata

    track = TrackMetadata(
        title="Blinding Lights",
        artists=["The Weeknd"],
        album="After Hours",
        duration_seconds=200.0,
    )
    candidate = {
        "id": "official-audio",
        "title": "The Weeknd - Blinding Lights (Official Audio)",
        "uploader": "The Weeknd",
        "duration": 200,
    }
    started = time.perf_counter()
    for _ in range(iterations):
        AudioMatcher._score_candidate(track, candidate)
    elapsed = time.perf_counter() - started
    return elapsed / iterations * 1_000_000.0


def bench_library_rescan_ms(tracks: int, runs: int) -> float:
    from openaudio.core.library import MusicLibrary
    from openaudio.core.models import TrackMetadata

    with tempfile.TemporaryDirectory(prefix="openaudio-bench-") as tmp:
        root = Path(tmp) / "library"
        root.mkdir()
        library = MusicLibrary(root)
        for index in range(tracks):
            path = root / f"{index:05d}.mp3"
            path.write_bytes(b"benchmark")
            library.add_track(
                TrackMetadata(
                    title=f"Track {index}",
                    artists=["Benchmark Artist"],
                    album="Benchmark Album",
                    duration_seconds=180.0,
                ),
                path,
            )
        samples: list[float] = []
        for _ in range(runs):
            started = time.perf_counter()
            result = library.scan()
            elapsed = (time.perf_counter() - started) * 1000.0
            if result.indexed or result.failures:
                raise RuntimeError(
                    "rescan benchmark expected all files to be unchanged"
                )
            samples.append(elapsed)
        return statistics.median(samples)


def collect_metrics(
    *,
    startup_runs: int = 5,
    scoring_iterations: int = 2_000,
    library_tracks: int = 250,
    library_runs: int = 3,
) -> dict[str, Any]:
    return {
        "python": sys.version.split()[0],
        "platform": sys.platform,
        "startup_version_ms": round(bench_startup_ms(startup_runs), 2),
        "import_root_ms": round(bench_import_ms(startup_runs), 2),
        "matcher_score_us": round(
            bench_matcher_scoring_us(scoring_iterations), 3
        ),
        "library_no_change_rescan_ms": round(
            bench_library_rescan_ms(library_tracks, library_runs), 2
        ),
        "library_tracks": library_tracks,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--json",
        action="store_true",
        help="Print metrics as a JSON object instead of a small table",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=None,
        help="Optional path to also write the JSON metrics",
    )
    args = parser.parse_args(argv)

    metrics = collect_metrics()
    if args.output is not None:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(
            json.dumps(metrics, indent=2) + "\n", encoding="utf-8"
        )
    if args.json:
        print(json.dumps(metrics, indent=2))
    else:
        print("OpenAudio benchmark baseline")
        print(f"Python {metrics['python']} on {metrics['platform']}")
        for key, value in metrics.items():
            if key in {"python", "platform", "library_tracks"}:
                continue
            print(f"  {key}: {value}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
