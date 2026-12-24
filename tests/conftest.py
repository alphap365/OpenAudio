import pytest

from openaudio.core import config
from openaudio.core.models import DownloadOptions, TrackMetadata


@pytest.fixture(autouse=True)
def _no_default_music_folder(tmp_path, monkeypatch):
    """Keep tests from creating a ``Music/`` folder in the working directory."""
    original_init = DownloadOptions.__init__

    def patched_init(self, *args, **kwargs):
        if len(args) < 3 and "output_dir" not in kwargs:
            kwargs["output_dir"] = tmp_path / "library"
        original_init(self, *args, **kwargs)

    monkeypatch.setattr(DownloadOptions, "__init__", patched_init)


@pytest.fixture(autouse=True)
def _isolated_provider_cache(tmp_path, monkeypatch):
    """Keep disk-backed provider caches isolated between tests."""

    from openaudio.providers import cache as provider_cache

    monkeypatch.setenv("OPENAUDIO_CACHE_DIR", str(tmp_path / "provider-cache"))
    provider_cache.set_provider_cache(None)
    try:
        yield
    finally:
        provider_cache.reset_provider_cache(clear=True)


@pytest.fixture
def config_file(tmp_path, monkeypatch):
    config_dir = tmp_path / "config"
    config_dir.mkdir()
    config_file = config_dir / "config.json"
    monkeypatch.setattr(config, "CONFIG_DIR", config_dir)
    monkeypatch.setattr(config, "CONFIG_FILE", config_file)
    return config_file


@pytest.fixture
def track_metadata():
    return TrackMetadata(title="Track", artists=["Lead Artist", "Guest"])


@pytest.fixture
def download_options(tmp_path):
    return DownloadOptions(output_dir=tmp_path)
