from pathlib import Path
from types import SimpleNamespace

import pytest

from openaudio.core import streaming
from openaudio.core.models import PlaylistInfo, TrackMetadata
from openaudio.ui import cli


def test_prepare_windows_vlc_adds_dll_directory(monkeypatch, tmp_path):
    vlc_path = tmp_path / "VLC"
    vlc_path.mkdir()
    (vlc_path / "libvlc.dll").touch()
    (vlc_path / "plugins").mkdir()
    handles = []
    added_paths = []
    handle = object()

    def add_dll_directory(path):
        added_paths.append(path)
        return handle

    monkeypatch.setattr(streaming, "_VLC_DLL_HANDLES", handles)
    monkeypatch.setattr(streaming, "_VLC_DLL_PATHS", set())
    monkeypatch.setattr(
        streaming.os, "add_dll_directory", add_dll_directory, raising=False
    )
    monkeypatch.setenv("VLC_PATH", str(vlc_path))
    monkeypatch.setenv("ProgramFiles", str(tmp_path / "ProgramFiles"))
    monkeypatch.setenv("ProgramFiles(x86)", str(tmp_path / "ProgramFiles (x86)"))
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "LocalAppData"))
    monkeypatch.delenv("VLC_PLUGIN_PATH", raising=False)

    streaming.AudioStreamer._prepare_windows_vlc()

    assert added_paths == [str(vlc_path)]
    assert handles == [handle]
    assert {str(vlc_path.resolve()).casefold()} == streaming._VLC_DLL_PATHS
    assert streaming.os.environ["VLC_PLUGIN_PATH"] == str(vlc_path / "plugins")


def test_prepare_windows_vlc_reports_missing_dll_directory_api(monkeypatch, tmp_path):
    vlc_path = tmp_path / "VLC"
    vlc_path.mkdir()
    (vlc_path / "libvlc.dll").touch()
    monkeypatch.setattr(streaming, "_VLC_DLL_PATHS", set())
    monkeypatch.setattr(streaming.os, "add_dll_directory", None, raising=False)
    monkeypatch.setenv("VLC_PATH", str(vlc_path))
    monkeypatch.setenv("ProgramFiles", str(tmp_path / "ProgramFiles"))
    monkeypatch.setenv("ProgramFiles(x86)", str(tmp_path / "ProgramFiles (x86)"))
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "LocalAppData"))

    with pytest.raises(
        RuntimeError, match="does not support adding DLL search directories"
    ):
        streaming.AudioStreamer._prepare_windows_vlc()


def test_resolve_stream_forwards_cookie_file(monkeypatch, tmp_path):
    track = TrackMetadata(title="Track", artists=["Artist"])
    cookie_file = tmp_path / "cookies.txt"
    matcher_calls = []
    ydl_options = []

    def fake_candidates(cls, target, cookie_file=None):
        matcher_calls.append(cookie_file)
        return [("https://youtube.com/watch?v=abc", 100.0)]

    class FakeYoutubeDL:
        def __init__(self, options):
            ydl_options.append(options)

        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

        def extract_info(self, url, download):
            return {"url": "https://audio.example/stream"}

    monkeypatch.setattr(
        streaming.AudioMatcher,
        "get_ranked_candidates",
        classmethod(fake_candidates),
    )
    monkeypatch.setattr(streaming.yt_dlp, "YoutubeDL", FakeYoutubeDL)

    assert streaming.AudioStreamer.resolve_stream(track, cookie_file=cookie_file) == (
        "https://audio.example/stream",
        {},
    )
    assert matcher_calls == [cookie_file]
    assert ydl_options[0]["cookiefile"] == str(cookie_file.expanduser())


def test_resolve_stream_passes_cookie_file_without_mutating_token_profiles(
    monkeypatch,
):
    track = TrackMetadata(title="Track")
    monkeypatch.setattr(
        streaming.AudioMatcher,
        "get_ranked_candidates",
        lambda _track: [("https://youtube.com/watch?v=abc", 100.0)],
    )

    class FakeYoutubeDL:
        def __init__(self, options):
            assert options["format"] == "bestaudio/best"

        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

        def extract_info(self, url, download):
            return {"url": "https://audio.example/stream"}

    monkeypatch.setattr(streaming.yt_dlp, "YoutubeDL", FakeYoutubeDL)

    # No cookie_file keeps the original one-argument matcher contract.
    assert streaming.AudioStreamer.resolve_stream(track) == (
        "https://audio.example/stream",
        {},
    )


def test_resolve_stream_returns_direct_url_and_http_headers(monkeypatch):
    track = TrackMetadata(title="Track", artists=["Artist"])
    monkeypatch.setattr(
        streaming.AudioMatcher,
        "get_ranked_candidates",
        lambda _track: [("https://youtube.com/watch?v=abc", 100.0)],
    )

    class FakeYoutubeDL:
        def __init__(self, options):
            assert options["format"] == "bestaudio/best"

        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

        def extract_info(self, url, download):
            assert url == "https://youtube.com/watch?v=abc"
            assert download is False
            return {
                "url": "https://audio.example/stream",
                "http_headers": {
                    "User-Agent": "OpenAudio test",
                    "Referer": "https://youtube.com/",
                },
            }

    monkeypatch.setattr(streaming.yt_dlp, "YoutubeDL", FakeYoutubeDL)

    assert streaming.AudioStreamer.resolve_stream(track) == (
        "https://audio.example/stream",
        {
            "user-agent": "OpenAudio test",
            "referer": "https://youtube.com/",
        },
    )


def test_resolve_stream_retries_with_downloader_client_profiles(monkeypatch):
    track = TrackMetadata(title="Track")
    monkeypatch.setattr(
        streaming.AudioMatcher,
        "get_ranked_candidates",
        lambda _track: [("https://youtube.com/watch?v=abc", 100.0)],
    )
    profiles = []

    class FakeYoutubeDL:
        def __init__(self, options):
            profiles.append(options["extractor_args"]["youtube"]["player_client"])

        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

        def extract_info(self, _url, download):
            assert download is False
            if len(profiles) == 1:
                raise RuntimeError("Requested format is not available")
            return {"url": "https://audio.example/stream"}

    monkeypatch.setattr(streaming.yt_dlp, "YoutubeDL", FakeYoutubeDL)

    assert streaming.AudioStreamer.resolve_stream(track)[0] == (
        "https://audio.example/stream"
    )
    assert profiles == streaming.AudioDownloader.CLIENT_PROFILES[:2]


def test_resolve_stream_tries_next_candidate_after_extraction_error(monkeypatch):
    track = TrackMetadata(title="Track")
    monkeypatch.setattr(
        streaming.AudioMatcher,
        "get_ranked_candidates",
        lambda _track: [
            ("https://youtube.com/watch?v=bad", 90.0),
            ("https://youtube.com/watch?v=good", 80.0),
        ],
    )
    visited = []

    class FakeYoutubeDL:
        def __init__(self, _options):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

        def extract_info(self, url, download):
            visited.append(url)
            if url.endswith("bad"):
                raise RuntimeError("unavailable")
            return {"url": "https://audio.example/stream"}

    monkeypatch.setattr(streaming.yt_dlp, "YoutubeDL", FakeYoutubeDL)

    assert streaming.AudioStreamer.resolve_stream(track) == (
        "https://audio.example/stream",
        {},
    )
    assert visited == [
        *["https://youtube.com/watch?v=bad"]
        * len(streaming.AudioDownloader.CLIENT_PROFILES),
        "https://youtube.com/watch?v=good",
    ]


def test_resolve_candidate_caches_by_video_id_and_cookie_mode(monkeypatch):
    calls = []

    class FakeYoutubeDL:
        def __init__(self, _options):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

        def extract_info(self, url, download):
            calls.append((url, download))
            return {
                "url": f"https://audio.example/{len(calls)}",
                "http_headers": {"User-Agent": "OpenAudio test"},
            }

    monkeypatch.setattr(streaming.yt_dlp, "YoutubeDL", FakeYoutubeDL)
    url = "https://www.youtube.com/watch?v=dQw4w9WgXcQ"

    first = streaming.AudioStreamer.resolve_candidate(url)
    second = streaming.AudioStreamer.resolve_candidate(url)
    with_cookie = streaming.AudioStreamer.resolve_candidate(
        url, cookie_file="cookies.txt"
    )

    assert (
        first
        == second
        == (
            "https://audio.example/1",
            {"user-agent": "OpenAudio test"},
        )
    )
    assert with_cookie[0] == "https://audio.example/2"
    assert calls == [(url, False), (url, False)]


def test_resolve_candidate_does_not_cache_failures(monkeypatch):
    attempts = []

    class FakeYoutubeDL:
        def __init__(self, _options):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

        def extract_info(self, _url, download):
            attempts.append(download)
            if len(attempts) <= len(streaming.AudioDownloader.CLIENT_PROFILES):
                raise RuntimeError("unavailable")
            return {"url": "https://audio.example/stream"}

    monkeypatch.setattr(streaming.yt_dlp, "YoutubeDL", FakeYoutubeDL)
    url = "https://www.youtube.com/watch?v=dQw4w9WgXcQ"

    try:
        streaming.AudioStreamer.resolve_candidate(url)
    except Exception as exc:
        assert "unavailable" in str(exc)
    else:  # pragma: no cover - the fake fails all client profiles first
        raise AssertionError("expected stream resolution to fail")

    assert streaming.AudioStreamer.resolve_candidate(url) == (
        "https://audio.example/stream",
        {},
    )


def test_play_track_starts_vlc_with_stream_headers_and_releases_resources(monkeypatch):
    track = TrackMetadata(title="Track", artists=["Artist"])
    monkeypatch.setattr(
        streaming.AudioStreamer,
        "resolve_stream",
        lambda _track: (
            "https://audio.example/stream",
            {"user-agent": "OpenAudio test", "referer": "https://youtube.com/"},
        ),
    )

    calls = []

    class FakeMedia:
        def add_option(self, option):
            calls.append(("option", option))

        def release(self):
            calls.append(("media-release",))

    class FakePlayer:
        def set_media(self, media):
            calls.append(("set-media", media))

        def play(self):
            calls.append(("play",))
            return 0

        def get_state(self):
            return FakeVLC.State.Ended

        def stop(self):
            calls.append(("stop",))

        def release(self):
            calls.append(("player-release",))

    class FakeInstance:
        def media_player_new(self):
            return FakePlayer()

        def media_new(self, url):
            calls.append(("media-new", url))
            return FakeMedia()

        def release(self):
            calls.append(("instance-release",))

    class FakeVLC:
        State = SimpleNamespace(Ended=object(), Error=object(), Stopped=object())

        @staticmethod
        def Instance(*options):
            calls.append(("instance", options))
            return FakeInstance()

    monkeypatch.setattr(streaming.AudioStreamer, "_load_vlc", lambda: FakeVLC)

    streaming.AudioStreamer.play_track(track)

    assert ("instance", ("--no-video",)) in calls
    assert ("media-new", "https://audio.example/stream") in calls
    assert ("option", ":http-user-agent=OpenAudio test") in calls
    assert ("option", ":http-referrer=https://youtube.com/") in calls
    assert ("stop",) in calls
    assert ("media-release",) in calls
    assert ("player-release",) in calls
    assert ("instance-release",) in calls


def test_stream_session_applies_startpoint_after_playback_is_ready():
    from openaudio.core.streaming import VLCStreamSession

    states = SimpleNamespace(
        Playing=object(),
        Paused=object(),
        Error=object(),
        Ended=object(),
    )
    calls = []

    class FakePlayer:
        def play(self):
            calls.append(("play",))
            return 0

        def get_state(self):
            return states.Playing

        def is_seekable(self):
            return True

        def get_length(self):
            return 180_000

        def set_time(self, milliseconds):
            calls.append(("seek", milliseconds))

        def stop(self):
            pass

        def release(self):
            pass

    session = VLCStreamSession(
        SimpleNamespace(State=states),
        SimpleNamespace(release=lambda: None),
        FakePlayer(),
        SimpleNamespace(release=lambda: None),
    )

    session.play(83)

    assert calls == [("play",), ("seek", 83_000)]
    session.close()


def test_stream_session_rejects_seeking_when_stream_is_not_seekable():
    from openaudio.core.streaming import VLCStreamSession

    class FakePlayer:
        def is_seekable(self):
            return False

    session = VLCStreamSession(
        SimpleNamespace(),
        SimpleNamespace(),
        FakePlayer(),
        SimpleNamespace(),
    )

    try:
        session.seek_to(10)
    except RuntimeError as exc:
        assert str(exc) == "This audio stream does not support seeking"
    else:
        raise AssertionError("Expected seek to fail for a non-seekable stream")


def test_execute_stream_rejects_playlists(monkeypatch):
    errors = []
    playlist = PlaylistInfo(
        title="Album",
        tracks=[
            TrackMetadata(title="Track 1"),
            TrackMetadata(title="Track 2"),
        ],
    )

    class FakeUI:
        def display_error_popup(self, **kwargs):
            errors.append(kwargs)

    monkeypatch.setattr(cli, "load_config", lambda: {})
    monkeypatch.setattr(
        cli.DownloadPipeline,
        "resolve_input",
        lambda *_args, **_kwargs: playlist,
    )
    monkeypatch.setattr(cli, "DownloadUI", FakeUI)

    assert cli.execute_stream("Album URL") == 1
    assert errors[0]["title"] == "Single Track Required"


def test_execute_stream_plays_the_resolved_single_track(monkeypatch):
    errors = []
    track = TrackMetadata(title="Track", artists=["Artist"])
    playlist = PlaylistInfo(title="Track", tracks=[track])
    played = []

    class FakeUI:
        def display_error_popup(self, **kwargs):
            errors.append(kwargs)

    monkeypatch.setattr(cli, "load_config", lambda: {})
    monkeypatch.setattr(
        cli.DownloadPipeline,
        "resolve_input",
        lambda *_args, **_kwargs: playlist,
    )
    monkeypatch.setattr(cli, "DownloadUI", FakeUI)
    monkeypatch.setattr(cli.AudioStreamer, "play_track", played.append)

    assert cli.execute_stream("Artist Track") == 0
    assert played == [track]
    assert errors == []


def test_execute_stream_forwards_explicit_cookie_file(monkeypatch, tmp_path):
    track = TrackMetadata(title="Track", artists=["Artist"])
    playlist = PlaylistInfo(title="Track", tracks=[track])
    cookie_file = tmp_path / "cookies.txt"
    resolved = []
    played = []

    class FakeUI:
        def display_error_popup(self, **kwargs):
            raise AssertionError(f"unexpected error: {kwargs}")

    def fake_resolve(query, **kwargs):
        resolved.append(kwargs)
        return playlist

    def fake_play(target, cookie_file=None):
        played.append((target, cookie_file))

    monkeypatch.setattr(cli, "load_config", lambda: {})
    monkeypatch.setattr(cli.DownloadPipeline, "resolve_input", fake_resolve)
    monkeypatch.setattr(cli, "DownloadUI", FakeUI)
    monkeypatch.setattr(cli.AudioStreamer, "play_track", fake_play)

    assert cli.execute_stream("Artist Track", cookie_file=cookie_file) == 0
    assert resolved[0]["cookie_file"] == cookie_file
    assert played == [(track, cookie_file)]


def test_open_local_session_uses_file_uri_for_relative_path(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    relative = Path("Song #1.mp3")
    (tmp_path / relative).write_bytes(b"audio")
    locations = []

    class FakeMedia:
        def release(self):
            pass

    class FakePlayer:
        def set_media(self, media):
            pass

        def stop(self):
            pass

        def release(self):
            pass

    class FakeInstance:
        def media_player_new(self):
            return FakePlayer()

        def media_new_location(self, location):
            locations.append(location)
            return FakeMedia()

        def media_new(self, path):
            locations.append(path)
            return FakeMedia()

        def release(self):
            pass

    class FakeVLC:
        def Instance(self, *args):
            return FakeInstance()

    monkeypatch.setattr(streaming.AudioStreamer, "_load_vlc", lambda: FakeVLC)

    streaming.AudioStreamer.open_local_session(relative)

    assert locations == [relative.resolve().as_uri()]


def test_resolve_stream_discovers_fallback_candidate_after_fatal_failure(
    monkeypatch,
):
    track = TrackMetadata(title="Track", artists=["Artist"])
    bad = "https://youtube.com/watch?v=bad12345678"
    good = "https://youtube.com/watch?v=good1234567"
    fallback_calls = []
    visited = []
    profiles = []

    monkeypatch.setattr(
        streaming.AudioMatcher,
        "get_ranked_candidates",
        lambda _track: [(bad, 100.0)],
    )

    def fake_fallback(cls, target, exclude_ids=None, cookie_file=None):
        fallback_calls.append(set(exclude_ids or set()))
        return [(good, 80.0)]

    monkeypatch.setattr(
        streaming.AudioMatcher,
        "get_fallback_candidates",
        classmethod(fake_fallback),
    )

    class FakeYoutubeDL:
        def __init__(self, options):
            profiles.append(options["extractor_args"]["youtube"]["player_client"])

        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

        def extract_info(self, url, download):
            visited.append(url)
            if url == bad:
                raise RuntimeError("ERROR: Video unavailable")
            return {"url": "https://audio.example/stream"}

    monkeypatch.setattr(streaming.yt_dlp, "YoutubeDL", FakeYoutubeDL)

    assert streaming.AudioStreamer.resolve_stream(track) == (
        "https://audio.example/stream",
        {},
    )
    assert visited == [bad, good]
    assert profiles == [
        streaming.AudioDownloader.CLIENT_PROFILES[0],
        streaming.AudioDownloader.CLIENT_PROFILES[0],
    ]
    assert fallback_calls == [{"bad12345678"}]
