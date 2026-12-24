from openaudio.core.models import DownloadOptions
from openaudio.ui import cli


class StubDownloadUI:
    def __init__(self, is_mobile=False):
        self.error = None

    def display_error_popup(self, title, message, hint=None):
        self.error = (title, message, hint)


def test_execute_download_reports_missing_ffmpeg(monkeypatch):
    ui = StubDownloadUI()
    monkeypatch.setattr(cli, "DownloadUI", lambda is_mobile=False: ui)
    monkeypatch.setattr(cli, "MobileUI", lambda: object())
    monkeypatch.setattr(cli, "is_ffmpeg_available", lambda: False)
    monkeypatch.setattr(
        cli, "get_ffmpeg_install_instructions", lambda: "install ffmpeg"
    )

    result = cli.execute_download("track", DownloadOptions(), mobile=True)

    assert result == 1
    assert ui.error == (
        "FFmpeg Missing",
        "FFmpeg is required to convert and encode audio files.",
        "Install FFmpeg using: install ffmpeg",
    )


def test_execute_download_writes_m3u_for_multi_track_playlist(monkeypatch, tmp_path):
    from openaudio.core.models import PlaylistInfo, TrackMetadata

    class StubUI:
        def display_playlist_header(self, *args, **kwargs):
            pass

        def display_completion_summary(self, *args, **kwargs):
            pass

        def display_error_popup(self, *args, **kwargs):
            raise AssertionError("unexpected error popup")

    playlist = PlaylistInfo(
        title="My Playlist",
        tracks=[
            TrackMetadata(title="One", artists=["Artist A"]),
            TrackMetadata(title="Two", artists=["Artist B"]),
        ],
        source_type="playlist",
    )

    def fake_resolve(*args, **kwargs):
        return playlist

    def fake_process(track, options, **kwargs):
        folder = options.output_dir / kwargs["folder_name"]
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / f"{track.title}.mp3"
        path.write_bytes(b"audio")
        return path

    monkeypatch.setattr(cli, "DownloadUI", lambda is_mobile=False: StubUI())
    monkeypatch.setattr(cli, "is_ffmpeg_available", lambda: True)
    monkeypatch.setattr(cli, "load_config", lambda: {})
    monkeypatch.setattr(cli.DownloadPipeline, "resolve_input", fake_resolve)
    monkeypatch.setattr(cli.DownloadPipeline, "process_track", fake_process)

    options = DownloadOptions(
        output_dir=tmp_path,
        save_m3u=True,
        concurrent_downloads=1,
    )
    result = cli.execute_download("playlist", options, search_source="auto")

    assert result == 0
    m3u_path = tmp_path / "My Playlist" / "My Playlist.m3u8"
    assert m3u_path.exists()
    assert m3u_path.read_text(encoding="utf-8").splitlines() == [
        "#EXTM3U",
        "#EXTINF:0,Artist A - One",
        "One.mp3",
        "#EXTINF:0,Artist B - Two",
        "Two.mp3",
    ]


def test_execute_download_skips_m3u_when_disabled(monkeypatch, tmp_path):
    from openaudio.core.models import PlaylistInfo, TrackMetadata

    class StubUI:
        def display_playlist_header(self, *args, **kwargs):
            pass

        def display_completion_summary(self, *args, **kwargs):
            pass

    playlist = PlaylistInfo(
        title="My Playlist",
        tracks=[
            TrackMetadata(title="One", artists=["Artist A"]),
            TrackMetadata(title="Two", artists=["Artist B"]),
        ],
        source_type="playlist",
    )

    def fake_process(track, options, **kwargs):
        folder = options.output_dir / kwargs["folder_name"]
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / f"{track.title}.mp3"
        path.write_bytes(b"audio")
        return path

    monkeypatch.setattr(cli, "DownloadUI", lambda is_mobile=False: StubUI())
    monkeypatch.setattr(cli, "is_ffmpeg_available", lambda: True)
    monkeypatch.setattr(cli, "load_config", lambda: {})
    monkeypatch.setattr(
        cli.DownloadPipeline, "resolve_input", lambda *args, **kwargs: playlist
    )
    monkeypatch.setattr(cli.DownloadPipeline, "process_track", fake_process)

    options = DownloadOptions(
        output_dir=tmp_path,
        save_m3u=False,
        concurrent_downloads=1,
    )
    result = cli.execute_download("playlist", options, search_source="auto")

    assert result == 0
    assert not (tmp_path / "My Playlist" / "My Playlist.m3u8").exists()
