from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]


def _run_python(code: str) -> subprocess.CompletedProcess[str]:
    env = dict(os.environ)
    src = str(REPO_ROOT / "src")
    current = env.get("PYTHONPATH", "")
    env["PYTHONPATH"] = f"{src}{os.pathsep}{current}" if current else src
    return subprocess.run(
        [sys.executable, "-W", "error::DeprecationWarning", "-c", code],
        check=True,
        capture_output=True,
        text=True,
        env=env,
        cwd=REPO_ROOT,
    )


def test_pure_layers_do_not_import_ui_or_network_stacks():
    result = _run_python(
        "\n".join(
            [
                "import sys",
                "import openaudio.domain",
                "import openaudio.domain.models",
                "import openaudio.config.schema",
                "import openaudio.providers.base",
                "import openaudio.app.events",
                "for forbidden in (",
                "    'textual', 'rich', 'vlc', 'yt_dlp', 'requests', 'httpx',",
                "    'PIL', 'openaudio.ui',",
                "):",
                "    print(forbidden, forbidden in sys.modules)",
            ]
        )
    )
    assert all(line.endswith(" False") for line in result.stdout.splitlines()), (
        result.stdout
    )


def test_public_api_import_is_silent_and_ui_free():
    result = _run_python(
        "\n".join(
            [
                "import sys",
                "import openaudio.api as api",
                "print(api.TrackMetadata.__name__)",
                "for forbidden in ('textual', 'rich', 'vlc', 'PIL', 'openaudio.ui'):",
                "    print(forbidden, forbidden in sys.modules)",
            ]
        )
    )
    lines = result.stdout.splitlines()
    assert lines[0] == "TrackMetadata"
    assert lines[1:] == [
        "textual False",
        "rich False",
        "vlc False",
        "PIL False",
        "openaudio.ui False",
    ]
