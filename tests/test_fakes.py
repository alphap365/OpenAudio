from pathlib import Path

import pytest

from openaudio.core.models import DownloadOptions, TrackMetadata
from openaudio.core.streaming import AudioStreamer, VLCStreamSession
from openaudio.domain.errors import DownloadError
from fakes import FakeCatalogProvider, FakeDownloader, FakeVLC


def _track(title: str = "Song") -> TrackMetadata:
    return TrackMetadata(title=title, artists=["Artist"])


def test_fake_catalog_provider_records_queries_and_supports_failures():
    playlist = FakeCatalogProvider(
        {"hello": [_track("Hello"), _track("Hello Again")]},
        failures={"broken": RuntimeError("catalog down")},
    )

    result = playlist.search("hello", limit=1)

    assert playlist.queries == ["hello"]
    assert result.tracks[0].title == "Hello"
    assert len(result.tracks) == 1
    assert playlist.search("other").tracks[0].title == "other"
    with pytest.raises(RuntimeError, match="catalog down"):
        playlist.search("broken")


def test_fake_catalog_provider_resolves_fake_urls():
    url = "fake://catalog/track/123"
    provider = FakeCatalogProvider(
        {url: [_track("Named Track")]}
    )

    assert provider.supports_url(url) is True
    assert provider.supports_url("https://example.test") is False
    assert provider.resolve_url(url).tracks[0].title == "Named Track"
    assert provider.urls == [url]
    provider.close()
    assert provider.closed is True


def test_fake_downloader_writes_file_records_calls_and_reports_progress(tmp_path):
    downloader = FakeDownloader(failures_remaining=1)
    destination = tmp_path / "out" / "song.mp3"
    statuses = []

    with pytest.raises(DownloadError, match="Fake download failed"):
        downloader.download_audio(_track(), destination, DownloadOptions())
    written = downloader.download_audio(
        _track("Song"),
        destination,
        DownloadOptions(format="mp3"),
        stream_url="https://example.test/audio",
        progress_callback=lambda progress: statuses.append(progress.status),
        track_index=2,
        total_tracks=5,
    )

    assert written == destination
    assert destination.read_bytes() == b"fake-audio"
    assert len(downloader.calls) == 2
    assert downloader.calls[-1].stream_url == "https://example.test/audio"
    assert downloader.calls[-1].track_index == 2
    assert downloader.calls[-1].total_tracks == 5
    assert [status.value for status in statuses] == ["downloading", "completed"]


def test_fake_vlc_drives_real_stream_session_lifecycle():
    vlc = FakeVLC(duration_ms=120_000)
    instance = vlc.Instance("--no-video")
    player = instance.media_player_new()
    media = instance.media_new("https://example.test/audio")
    media.add_option(":http-referrer=https://example.test")
    player.set_media(media)
    session = VLCStreamSession(vlc, instance, player, media)

    session.play()
    assert session.state == vlc.State.Playing
    session.pause()
    assert session.state == vlc.State.Paused
    session.resume()
    assert session.state == vlc.State.Playing
    session.seek_to(30)
    assert session.current_time_ms == 30_000
    assert session.duration_ms == 120_000
    session.close()

    assert player.stopped is True
    assert player.released is True
    assert media.released is True
    assert instance.released is True
    assert media.options == [":http-referrer=https://example.test"]


def test_fake_vlc_opens_local_session_through_real_streamer(
    tmp_path, monkeypatch
):
    audio = tmp_path / "local song.flac"
    audio.write_bytes(b"audio")
    vlc = FakeVLC(duration_ms=90_000)
    monkeypatch.setattr(AudioStreamer, "_load_vlc", classmethod(lambda cls: vlc))

    session = AudioStreamer.open_local_session(audio)

    assert vlc.last_media is not None
    assert Path(vlc.last_media.location) == audio.resolve()
    session.play(10)
    assert session.current_time_ms == 10_000
    session.close()
    assert vlc.last_player is not None
    assert vlc.last_player.released is True
