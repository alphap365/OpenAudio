from openaudio.core.matcher import AudioMatcher
from openaudio.core.models import TrackMetadata
from openaudio.core.ytmusic import YTMusicSong


class FakeResolver:
    def __init__(self, canonical=None, sources=None, error=None):
        self.canonical = canonical
        self.sources = sources or []
        self.error = error

    def resolve_song(self, track):
        if self.error:
            raise self.error
        return self.canonical

    def resolve_sources(self, track):
        if self.error:
            raise self.error
        return self.sources


def test_matcher_prefers_ytmusic_sources(monkeypatch):
    track = TrackMetadata(
        title="Blinding Lights",
        artists=["The Weeknd"],
        duration_seconds=200,
    )
    canonical = TrackMetadata(
        title="Blinding Lights",
        artists=["The Weeknd"],
        album="After Hours",
        duration_seconds=200,
    )

    monkeypatch.setattr(
        "openaudio.core.matcher.YTMusicResolver",
        lambda: FakeResolver(
            canonical=canonical,
            sources=[
                ("https://www.youtube.com/watch?v=official-audio", 98.0),
                ("https://www.youtube.com/watch?v=official-video", 95.0),
            ],
        ),
    )

    class EmptyYDL:
        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, tb):
            return False

        def extract_info(self, query, download=False):
            return {"entries": []}

    monkeypatch.setattr(
        "openaudio.core.matcher.yt_dlp.YoutubeDL",
        lambda *args, **kwargs: EmptyYDL(),
    )

    ranked = AudioMatcher.get_ranked_candidates(track)

    assert ranked[0] == (
        "https://www.youtube.com/watch?v=official-audio",
        98.0,
    )


def test_matcher_forwards_cookie_file_to_fallback_search(monkeypatch, tmp_path):
    track = TrackMetadata(title="Track", artists=["Artist"], duration_seconds=180)
    extractor_options = []

    monkeypatch.setattr(
        "openaudio.core.matcher.YTMusicResolver",
        lambda: FakeResolver(error=RuntimeError("YTMusic unavailable")),
    )

    class FakeYDL:
        def __init__(self, options):
            extractor_options.append(options)

        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, tb):
            return False

        def extract_info(self, query, download=False):
            return {"entries": []}

    monkeypatch.setattr(
        "openaudio.core.matcher.yt_dlp.YoutubeDL",
        lambda options, **kwargs: FakeYDL(options),
    )
    cookie_file = tmp_path / "cookies.txt"

    AudioMatcher.get_ranked_candidates(track, cookie_file=cookie_file)

    assert extractor_options[0]["cookiefile"] == str(cookie_file.expanduser())


def test_matcher_keeps_legacy_fallback_when_ytmusic_fails(monkeypatch):
    track = TrackMetadata(
        title="Track",
        artists=["Artist"],
        duration_seconds=180,
    )
    extractor_options = []

    monkeypatch.setattr(
        "openaudio.core.matcher.YTMusicResolver",
        lambda: FakeResolver(error=RuntimeError("YTMusic unavailable")),
    )

    class FakeYDL:
        def __init__(self, options):
            extractor_options.append(options)

        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, tb):
            return False

        def extract_info(self, query, download=False):
            return {
                "entries": [
                    {
                        "id": "legacy-id",
                        "title": "Artist - Track (Official Audio)",
                        "uploader": "Artist",
                        "duration": 180,
                        "url": "https://www.youtube.com/watch?v=legacy-id",
                    }
                ]
            }

    monkeypatch.setattr(
        "openaudio.core.matcher.yt_dlp.YoutubeDL",
        lambda options, **kwargs: FakeYDL(options),
    )

    ranked = AudioMatcher.get_ranked_candidates(track)

    assert ranked
    assert ranked[0][0] == "https://www.youtube.com/watch?v=legacy-id"
    player_profile = extractor_options[0]["extractor_args"]["youtube"]["player_client"]
    assert player_profile[0] != "web"
    assert player_profile[-1] == "web"


def test_matcher_copies_missing_metadata_from_canonical_song(monkeypatch):
    track = TrackMetadata(title="Blinding Lights", album="")

    canonical = TrackMetadata(
        title="Blinding Lights",
        artists=["The Weeknd"],
        album="After Hours",
        duration_seconds=200,
    )

    monkeypatch.setattr(
        "openaudio.core.matcher.YTMusicResolver",
        lambda: FakeResolver(
            canonical=canonical,
            sources=[("https://www.youtube.com/watch?v=source12345", 90.0)],
        ),
    )

    class EmptyYDL:
        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, tb):
            return False

        def extract_info(self, query, download=False):
            return {"entries": []}

    # The migration deliberately keeps the legacy yt-dlp path as a fallback.
    # YTMusic must enrich the TrackMetadata before that path runs.
    monkeypatch.setattr(
        "openaudio.core.matcher.yt_dlp.YoutubeDL",
        lambda *args, **kwargs: EmptyYDL(),
    )

    ranked = AudioMatcher.get_ranked_candidates(track)

    assert ranked[0] == (
        "https://www.youtube.com/watch?v=source12345",
        90.0,
    )
    assert track.artists == ["The Weeknd"]
    assert track.album == "After Hours"
    assert track.duration_seconds == 200


def test_matcher_uses_canonical_recording_as_source(monkeypatch):
    track = TrackMetadata(
        title="Blinding Lights",
        artists=["The Weeknd"],
        duration_seconds=200,
    )
    canonical = YTMusicSong(
        video_id="canonical-id",
        title="Blinding Lights",
        artists=["The Weeknd"],
        album="After Hours",
        duration_seconds=200,
    )

    monkeypatch.setattr(
        "openaudio.core.matcher.YTMusicResolver",
        lambda: FakeResolver(canonical=canonical, sources=[]),
    )

    class EmptyYDL:
        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, tb):
            return False

        def extract_info(self, query, download=False):
            return {"entries": []}

    monkeypatch.setattr(
        "openaudio.core.matcher.yt_dlp.YoutubeDL",
        lambda *args, **kwargs: EmptyYDL(),
    )

    ranked = AudioMatcher.get_ranked_candidates(track)

    assert ranked[0] == (
        "https://www.youtube.com/watch?v=canonical-id",
        100.0,
    )


def test_matcher_returns_direct_url_without_any_network_lookup(monkeypatch):
    track = TrackMetadata(
        title="Track",
        artists=["Artist"],
        source_provider="ytmusic",
        youtube_url="https://www.youtube.com/watch?v=direct12345",
        youtube_id="direct12345",
    )
    monkeypatch.setattr(
        "openaudio.core.matcher.YTMusicResolver",
        lambda: (_ for _ in ()).throw(AssertionError("catalog must not be queried")),
    )
    monkeypatch.setattr(
        "openaudio.core.matcher.yt_dlp.YoutubeDL",
        lambda *args, **kwargs: (_ for _ in ()).throw(
            AssertionError("yt-dlp must not be queried")
        ),
    )

    ranked = AudioMatcher.get_ranked_candidates(track)

    assert ranked == [("https://www.youtube.com/watch?v=direct12345", 100.0)]


def test_matcher_skips_ytdlp_for_high_confidence_catalog_match(monkeypatch):
    track = TrackMetadata(
        title="Blinding Lights",
        artists=["The Weeknd"],
        duration_seconds=200,
    )
    canonical = YTMusicSong(
        video_id="canonical-id",
        title="Blinding Lights",
        artists=["The Weeknd"],
        album="After Hours",
        duration_seconds=200,
    )
    monkeypatch.setattr(
        "openaudio.core.matcher.YTMusicResolver",
        lambda: FakeResolver(canonical=canonical, sources=[]),
    )
    monkeypatch.setattr(
        "openaudio.core.matcher.yt_dlp.YoutubeDL",
        lambda *args, **kwargs: (_ for _ in ()).throw(
            AssertionError("high-confidence match must skip yt-dlp")
        ),
    )

    ranked = AudioMatcher.get_ranked_candidates(track)

    assert ranked[0] == (
        "https://www.youtube.com/watch?v=canonical-id",
        100.0,
    )


def test_matcher_keeps_ytdlp_for_low_confidence_catalog_match(monkeypatch):
    track = TrackMetadata(
        title="Totally Different Song",
        artists=["Artist"],
        duration_seconds=180,
    )
    canonical = YTMusicSong(
        video_id="weak-match",
        title="Unrelated",
        artists=["Other Artist"],
        album="Other",
        duration_seconds=30,
    )
    monkeypatch.setattr(
        "openaudio.core.matcher.YTMusicResolver",
        lambda: FakeResolver(canonical=canonical, sources=[]),
    )

    class FakeYDL:
        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, tb):
            return False

        def extract_info(self, query, download=False):
            return {
                "entries": [
                    {
                        "id": "fallback-id",
                        "title": "Artist - Totally Different Song (Official Audio)",
                        "uploader": "Artist",
                        "duration": 180,
                        "url": "https://www.youtube.com/watch?v=fallback-id",
                    }
                ]
            }

    monkeypatch.setattr(
        "openaudio.core.matcher.yt_dlp.YoutubeDL",
        lambda *args, **kwargs: FakeYDL(),
    )

    ranked = AudioMatcher.get_ranked_candidates(track)

    assert ranked[0][0] == "https://www.youtube.com/watch?v=fallback-id"


def test_matcher_honors_resolved_ytmusic_url(monkeypatch):
    track = TrackMetadata(
        title="Track",
        artists=["Artist"],
        source_provider="ytmusic",
        youtube_url="https://www.youtube.com/watch?v=direct12345",
        youtube_id="direct12345",
    )
    monkeypatch.setattr(
        "openaudio.core.matcher.YTMusicResolver",
        lambda: (_ for _ in ()).throw(
            AssertionError("discovery must not override an already-resolved track")
        ),
    )

    class FakeYDL:
        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, tb):
            return False

        def extract_info(self, query, download=False):
            return {
                "entries": [
                    {
                        "id": "legacy-id",
                        "title": "Artist - Track (Official Audio)",
                        "uploader": "Artist",
                        "duration": 180,
                        "url": "https://www.youtube.com/watch?v=legacy-id",
                    }
                ]
            }

    monkeypatch.setattr(
        "openaudio.core.matcher.yt_dlp.YoutubeDL",
        lambda *args, **kwargs: FakeYDL(),
    )

    ranked = AudioMatcher.get_ranked_candidates(track)

    assert ranked[0][0] == "https://www.youtube.com/watch?v=direct12345"


def test_fallback_candidates_discover_after_authoritative_url_failure(monkeypatch):
    track = TrackMetadata(
        title="Track",
        artists=["Artist"],
        source_provider="youtube",
        youtube_id="abcdefghijk",
        youtube_url="https://www.youtube.com/watch?v=abcdefghijk",
    )
    calls = []
    fallback = [("https://www.youtube.com/watch?v=fallback123", 75.0)]

    def fake_discover(cls, target, excluded, cookie_file=None):
        calls.append((target, set(excluded), cookie_file))
        return fallback

    monkeypatch.setattr(
        AudioMatcher,
        "_discover_candidates",
        classmethod(fake_discover),
    )
    monkeypatch.setattr(
        "openaudio.core.matcher.yt_dlp.YoutubeDL",
        lambda *args, **kwargs: (_ for _ in ()).throw(
            AssertionError("initial authoritative lookup must stay network-free")
        ),
    )

    ranked = AudioMatcher.get_ranked_candidates(track)
    assert ranked == [(track.youtube_url, 100.0)]
    assert calls == []

    candidates = AudioMatcher.get_fallback_candidates(
        track, exclude_ids={"abcdefghijk"}, cookie_file="cookies.txt"
    )

    assert candidates == fallback
    assert calls == [(track, {"abcdefghijk"}, "cookies.txt")]
