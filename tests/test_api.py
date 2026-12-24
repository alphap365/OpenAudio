from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import openaudio.api as api
from openaudio import app, domain, infrastructure, providers

REPO_ROOT = Path(__file__).resolve().parents[1]


def test_api_exports_models_providers_app_primitives_and_infrastructure():
    assert api.TrackMetadata is domain.models.TrackMetadata
    assert api.PlaylistInfo is domain.models.PlaylistInfo
    assert api.DownloadOptions is domain.models.DownloadOptions
    assert api.Candidate is domain.models.Candidate
    assert api.OperationCancelled is domain.errors.OperationCancelled
    assert api.CatalogProvider is providers.CatalogProvider
    assert api.AudioSource is providers.AudioSource
    assert api.RequestContext is providers.RequestContext
    assert api.ProviderRegistry is providers.ProviderRegistry
    assert api.CancellationToken is app.CancellationToken
    assert api.JobQueue is app.JobQueue
    assert api.JobState is app.JobState
    assert api.HttpClient is infrastructure.HttpClient
    assert api.TieredCache is infrastructure.TieredCache
    assert api.MemoryCache is infrastructure.MemoryCache
    assert api.DiskCache is infrastructure.DiskCache

    for name in api.__all__:
        assert hasattr(api, name), name
    assert len(api.__all__) == len(set(api.__all__))


def test_documented_api_import_does_not_load_ui_stack():
    env = dict(**__import__("os").environ)
    src = str(REPO_ROOT / "src")
    current = env.get("PYTHONPATH", "")
    env["PYTHONPATH"] = f"{src}{__import__('os').pathsep}{current}" if current else src
    result = subprocess.run(
        [
            sys.executable,
            "-c",
            (
                "import sys\n"
                "import openaudio.api\n"
                "print('openaudio.ui' in sys.modules)\n"
                "print('textual' in sys.modules)\n"
                "print('vlc' in sys.modules)\n"
                "print('PIL' in sys.modules)\n"
            ),
        ],
        check=True,
        capture_output=True,
        text=True,
        env=env,
        cwd=REPO_ROOT,
    )
    assert result.stdout.splitlines() == ["False"] * 4
