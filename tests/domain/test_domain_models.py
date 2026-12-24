import subprocess
import warnings


def test_domain_models_are_reexported_from_legacy_core_module():
    from openaudio import core, domain

    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        from openaudio.core.models import (
            DownloadOptions,
            PlaylistInfo,
            TrackMetadata,
        )

    assert caught == []
    assert core.models.TrackMetadata is domain.models.TrackMetadata
    assert core.models.PlaylistInfo is domain.models.PlaylistInfo
    assert core.models.DownloadOptions is domain.models.DownloadOptions
    assert TrackMetadata is domain.models.TrackMetadata
    assert PlaylistInfo is domain.models.PlaylistInfo
    assert DownloadOptions is domain.models.DownloadOptions


def test_importing_core_shims_emits_no_deprecation_warning_in_fresh_process():
    import sys
    from pathlib import Path

    root = Path(__file__).resolve().parents[2]
    env = dict(**__import__("os").environ)
    src = str(root / "src")
    current = env.get("PYTHONPATH", "")
    env["PYTHONPATH"] = f"{src}{__import__('os').pathsep}{current}" if current else src
    result = subprocess.run(
        [
            sys.executable,
            "-W",
            "error::DeprecationWarning",
            "-c",
            (
                "from openaudio.core.models import TrackMetadata\n"
                "from openaudio.core.config import DEFAULT_CONFIG\n"
                "from openaudio.core.library import LibraryError\n"
                "from openaudio.domain.errors import "
                "LibraryError as DomainLibraryError\n"
                "assert issubclass(LibraryError, DomainLibraryError)\n"
                "assert TrackMetadata(title='x').title == 'x'\n"
                "assert DEFAULT_CONFIG['format'] == 'mp3'\n"
            ),
        ],
        check=True,
        capture_output=True,
        text=True,
        env=env,
        cwd=root,
    )
    assert result.returncode == 0
