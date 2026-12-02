import pytest

from openaudio.core.models import DownloadOptions, PlaylistInfo, TrackMetadata
from openaudio.core.pipeline import DownloadPipeline


def test_resolve_search_query_prefers_ytmusic(monkeypatch):
    expected = PlaylistInfo(
        title="Blinding Lights",
        author="The Weeknd",
        tracks=[
            TrackMetadata(
                title="Blinding Lights",
                artists=["The Weeknd"],
                source_provider="ytmusic",
            )
        ],
        source_type="ytmusic",
    )

    class FakeResolver:
        def resolve_track(self, query):
            assert query == "The Weeknd Blinding Lights"
            return expected

    monkeypatch.setattr(
        "openaudio.core.pipeline.YTMusicResolver",
        lambda: FakeResolver(),
    )
    monkeypatch.setattr(
        "openaudio.core.pipeline.yt_dlp.YoutubeDL",
        lambda *args, **kwargs: (_ for _ in ()).throw(
            AssertionError("yt-dlp fallback should not be called")
        ),
    )

    result = DownloadPipeline._resolve_search_query("The Weeknd Blinding Lights")

    assert result is expected
    assert result.source_type == "ytmusic"


def test_resolve_search_query_falls_back_to_yt_dlp(monkeypatch):
    class FailingResolver:
        def resolve_track(self, query):
            raise RuntimeError("YTMusic unavailable")

    class FakeYDL:
        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, tb):
            return False

        def extract_info(self, query, download=False):
            assert query == "ytsearch1:Artist Track"
            return {
                "entries": [
                    {
                        "id": "fallback-id",
                        "title": "Artist - Track",
                        "uploader": "Artist",
                        "duration": 180,
                        "thumbnail": "thumb",
                        "url": "https://www.youtube.com/watch?v=fallback-id",
                    }
                ]
            }

    monkeypatch.setattr(
        "openaudio.core.pipeline.YTMusicResolver",
        lambda: FailingResolver(),
    )
    monkeypatch.setattr(
        "openaudio.core.pipeline.SpotifyExtractor.search_track",
        lambda *args, **kwargs: (_ for _ in ()).throw(
            RuntimeError("Spotify unavailable")
        ),
    )
    monkeypatch.setattr(
        "openaudio.core.pipeline.yt_dlp.YoutubeDL",
        lambda *args, **kwargs: FakeYDL(),
    )

    result = DownloadPipeline._resolve_search_query("Artist Track")

    assert result.source_type == "search"
    assert result.tracks[0].title == "Track"
    assert result.tracks[0].artists == ["Artist"]
    assert result.tracks[0].youtube_id == "fallback-id"


def test_resolve_input_keeps_explicit_youtube_path(monkeypatch):
    expected = PlaylistInfo(
        title="Explicit Video",
        author="Artist",
        tracks=[TrackMetadata(title="Explicit Video", artists=["Artist"])],
        source_type="youtube",
    )

    monkeypatch.setattr(
        "openaudio.core.pipeline.YouTubeExtractor.get_metadata",
        lambda query: expected,
    )
    monkeypatch.setattr(
        "openaudio.core.pipeline.YTMusicResolver",
        lambda: (_ for _ in ()).throw(
            AssertionError("YTMusic must not replace explicit URL resolution")
        ),
    )

    result = DownloadPipeline.resolve_input("https://www.youtube.com/watch?v=abcdefghijk")

    assert result is expected


def test_auto_search_falls_back_to_spotify_before_ytdlp(monkeypatch):
    expected = PlaylistInfo(title="spotify", source_type="spotify_search")

    def fail_ytmusic(query, limit=None):
        raise RuntimeError("YTMusic unavailable")

    def fail_ytdlp(query, limit=None):
        raise AssertionError("yt-dlp must not run when Spotify works")

    monkeypatch.setattr(DownloadPipeline, "_search_ytmusic_tracks", fail_ytmusic)
    monkeypatch.setattr(
        DownloadPipeline, "_search_spotify_tracks", lambda q, limit=None: expected
    )
    monkeypatch.setattr(DownloadPipeline, "_search_ytdlp_tracks", fail_ytdlp)

    assert (
        DownloadPipeline._resolve_search_query("query", search_source="auto")
        is expected
    )


def test_spotify_search_mode_skips_ytmusic(monkeypatch):
    expected = PlaylistInfo(title="spotify", source_type="spotify_search")

    def fail_ytmusic(query, limit=None):
        raise AssertionError("Spotify mode must not call YTMusic")

    monkeypatch.setattr(DownloadPipeline, "_search_ytmusic_tracks", fail_ytmusic)
    monkeypatch.setattr(
        DownloadPipeline, "_search_spotify_tracks", lambda q, limit=None: expected
    )

    assert (
        DownloadPipeline._resolve_search_query("query", search_source="spotify")
        is expected
    )


def test_ytmusic_search_mode_skips_spotify(monkeypatch):
    expected = PlaylistInfo(title="ytmusic", source_type="ytmusic")

    def fail_spotify(query, limit=None):
        raise AssertionError("YTMusic mode must not call Spotify")

    monkeypatch.setattr(DownloadPipeline, "_search_spotify_tracks", fail_spotify)
    monkeypatch.setattr(
        DownloadPipeline, "_search_ytmusic_tracks", lambda q, limit=None: expected
    )

    assert (
        DownloadPipeline._resolve_search_query("query", search_source="ytmusic")
        is expected
    )


def test_process_track_normalizes_a_single_pending_search_result(monkeypatch):
    track = TrackMetadata(
        title="Teardrop",
        artists=["Massive Attack"],
        track_number=3,
        total_tracks=10,
        source_provider="ytmusic",
    )

    def fail_enrich(target, **kwargs):
        assert target.track_number == 1
        assert target.total_tracks == 1
        raise RuntimeError("stop after normalization")

    monkeypatch.setattr(
        "openaudio.core.pipeline.MetadataEnricher.enrich", fail_enrich
    )

    with pytest.raises(RuntimeError, match="stop after normalization"):
        DownloadPipeline.process_track(
            track, DownloadOptions(), total_tracks=1, index=1
        )


def test_resolve_input_forwards_search_source(monkeypatch):
    expected = PlaylistInfo(title="query")
    calls = []

    def fake_resolve(cls, query, search_source="auto"):
        calls.append(search_source)
        return expected

    monkeypatch.setattr(
        DownloadPipeline, "_resolve_search_query", classmethod(fake_resolve)
    )

    result = DownloadPipeline.resolve_input("some song", search_source="spotify")

    assert result is expected
    assert calls == ["spotify"]
