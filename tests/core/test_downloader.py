from pathlib import Path
from threading import Event

import pytest

from openaudio.core import downloader
from openaudio.core.downloader import DownloadCancelled
from openaudio.core.models import DownloadOptions, TrackMetadata


class FakeYoutubeDL:
    """Stand-in for yt_dlp.YoutubeDL that writes a file into the temp folder."""

    extension = "mp3"
    size = 200_000
    captured_opts = None

    def __init__(self, opts):
        FakeYoutubeDL.captured_opts = opts
        self.opts = opts

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def download(self, urls):
        template = self.opts["outtmpl"]
        path = Path(
            template.replace("%(id)s", "video").replace("%(ext)s", self.extension)
        )
        path.write_bytes(b"0" * self.size)


@pytest.fixture
def fake_youtube(monkeypatch):
    monkeypatch.setattr(downloader.yt_dlp, "YoutubeDL", FakeYoutubeDL)
    monkeypatch.setattr(downloader.time, "sleep", lambda seconds: None)
    FakeYoutubeDL.extension = "mp3"
    FakeYoutubeDL.size = 200_000
    FakeYoutubeDL.captured_opts = None
    return FakeYoutubeDL


@pytest.fixture
def track():
    return TrackMetadata(
        title="Song",
        artists=["Artist"],
        youtube_url="https://www.youtube.com/watch?v=abcdefghijk",
    )


def test_download_does_not_accept_leftover_source_files(tmp_path, fake_youtube, track):
    fake_youtube.extension = "webm"

    with pytest.raises(RuntimeError):
        downloader.AudioDownloader.download_audio(
            track, tmp_path / "Song.mp3", DownloadOptions()
        )

    assert not (tmp_path / "Song.mp3").exists()


def test_download_moves_converted_audio_to_destination(tmp_path, fake_youtube, track):
    destination = tmp_path / "Song.mp3"

    result = downloader.AudioDownloader.download_audio(
        track, destination, DownloadOptions()
    )

    assert result == destination
    assert destination.stat().st_size == 200_000


def test_web_client_is_not_first_in_fallback_profile(
    tmp_path, fake_youtube, track, monkeypatch
):
    profiles = []

    class FallbackYoutubeDL:
        def __init__(self, options):
            self.options = options
            profiles.append(options["extractor_args"]["youtube"]["player_client"])

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def download(self, _urls):
            if len(profiles) < 3:
                raise RuntimeError("client unavailable")
            template = self.options["outtmpl"]
            path = Path(template.replace("%(id)s", "video").replace("%(ext)s", "mp3"))
            path.write_bytes(b"0" * 200_000)

    monkeypatch.setattr(downloader.yt_dlp, "YoutubeDL", FallbackYoutubeDL)
    result = downloader.AudioDownloader.download_audio(
        track, tmp_path / "Song.mp3", DownloadOptions()
    )

    assert result.exists()
    assert profiles == downloader.AudioDownloader.CLIENT_PROFILES[:3]
    assert all(
        profile[0] not in ("web", "web_safari")
        for profile in downloader.AudioDownloader.CLIENT_PROFILES
    )


@pytest.mark.parametrize("audio_format", ("mp3", "flac", "wav", "opus", "m4a"))
def test_download_uses_requested_format_and_extension(
    tmp_path, fake_youtube, track, audio_format
):
    fake_youtube.extension = audio_format
    options = DownloadOptions(format=audio_format)
    destination = tmp_path / f"001 - Song - Artist.{audio_format}"

    result = downloader.AudioDownloader.download_audio(
        track, destination, options
    )

    assert result == destination
    assert destination.exists()
    assert fake_youtube.captured_opts["postprocessors"][0]["preferredcodec"] == audio_format


def test_download_uses_maximum_bitrate_for_best_alias(tmp_path, fake_youtube, track):
    options = DownloadOptions(format="mp3", bitrate="best")

    downloader.AudioDownloader.download_audio(track, tmp_path / "Song.mp3", options)

    assert fake_youtube.captured_opts is not None
    assert (
        fake_youtube.captured_opts["postprocessors"][0]["preferredquality"] == "320"
    )


def test_download_forwards_cookie_file_to_ytdlp(tmp_path, fake_youtube, track):
    cookie_file = tmp_path / "cookies.txt"
    destination = tmp_path / "Song.mp3"

    result = downloader.AudioDownloader.download_audio(
        track,
        destination,
        DownloadOptions(cookie_file=cookie_file),
    )

    assert result == destination
    assert fake_youtube.captured_opts["cookiefile"] == str(
        cookie_file.expanduser()
    )


def test_cancelled_download_stops_before_starting_ytdlp(tmp_path, fake_youtube, track):
    cancel_event = Event()
    cancel_event.set()
    options = DownloadOptions(cancel_event=cancel_event)

    with pytest.raises(DownloadCancelled, match="cancelled"):
        downloader.AudioDownloader.download_audio(
            track, tmp_path / "Song.mp3", options
        )

    assert fake_youtube.captured_opts is None
    assert not (tmp_path / "Song.mp3").exists()
