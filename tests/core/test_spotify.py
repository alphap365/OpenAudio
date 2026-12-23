from openaudio.core.models import PlaylistInfo
from openaudio.core.spotify import SpotifyCatalog, SpotifyExtractor


def test_parse_embed_track_filters_missing_artist_names():
    playlist = SpotifyExtractor._parse_embed_track(
        {
            "name": "Track",
            "artists": [
                {"name": None},
                None,
                {"name": "Lead Artist"},
            ],
        },
        "https://open.spotify.com/track/example",
    )

    assert playlist.author == "Lead Artist"
    assert playlist.tracks[0].artists == ["Lead Artist"]


def test_parse_embed_track_uses_subtitle_or_unknown_artist_fallback():
    subtitle_playlist = SpotifyExtractor._parse_embed_track(
        {"name": "Track", "artists": [], "subtitle": "Subtitle Artist"},
        "https://open.spotify.com/track/example",
    )
    unknown_playlist = SpotifyExtractor._parse_embed_track(
        {"name": "Track", "artists": []},
        "https://open.spotify.com/track/example",
    )

    assert subtitle_playlist.author == "Subtitle Artist"
    assert unknown_playlist.author == "Unknown Artist"


def test_parse_embed_track_tolerates_missing_album():
    playlist = SpotifyExtractor._parse_embed_track(
        {"name": "Track", "artists": [{"name": "Lead Artist"}], "album": None},
        "https://open.spotify.com/track/example",
    )

    assert playlist.tracks[0].album == "Single"


def test_parse_embed_playlist_skips_null_tracks():
    playlist = SpotifyExtractor._parse_embed_playlist(
        {
            "name": "Playlist",
            "trackList": [None, {"title": "First"}, {}, None],
        },
        "https://open.spotify.com/playlist/example",
    )

    assert [track.title for track in playlist.tracks] == ["First", "Track 2"]
    assert [track.track_number for track in playlist.tracks] == [1, 2]
    assert playlist.tracks[0].total_tracks == 2


def test_parse_embed_playlist_tolerates_non_string_subtitle():
    playlist = SpotifyExtractor._parse_embed_playlist(
        {
            "name": "Playlist",
            "trackList": [
                {
                    "title": "First",
                    "subtitle": {"bad": "shape"},
                    "uri": "spotify:track:abc123",
                }
            ],
        },
        "https://open.spotify.com/playlist/example",
    )

    assert playlist.tracks[0].artists == ["Unknown Artist"]
    assert playlist.tracks[0].source_id == "abc123"
    assert playlist.tracks[0].source_url == "https://open.spotify.com/track/abc123"


def test_parse_embed_playlist_tolerates_missing_track_list():
    playlist = SpotifyExtractor._parse_embed_playlist(
        {"name": "Playlist", "trackList": None},
        "https://open.spotify.com/playlist/example",
    )

    assert playlist.tracks == []


def test_extract_cover_art_tolerates_null_nested_fields():
    entity = {
        "album": None,
        "visualIdentity": {"image": [None, {"url": "large", "maxHeight": 640}]},
    }

    assert SpotifyExtractor.extract_cover_art(entity) == "large"
    assert SpotifyExtractor.extract_cover_art({"album": None}) is None


def test_is_spotify_url_checks_the_host():
    assert SpotifyExtractor.is_spotify_url("https://open.spotify.com/track/example")
    assert SpotifyExtractor.is_spotify_url("open.spotify.com/track/example")
    assert SpotifyExtractor.is_spotify_url("spotify:track:example")
    assert not SpotifyExtractor.is_spotify_url("https://notspotify.com/track/example")
    assert not SpotifyExtractor.is_spotify_url("")


def test_first_image_picks_largest_thumbnail():
    images = [
        {"url": "small", "width": 64, "height": 64},
        {"url": "large", "width": 640, "height": 640},
        {"url": "medium", "width": 300, "height": 300},
    ]
    assert SpotifyExtractor._first_image(images) == "large"
    assert SpotifyExtractor._first_image(None) is None


def test_spotipyfree_track_maps_metadata_and_cover():
    item = {
        "name": "Teardrop",
        "id": "67Hna13dNDkZvBpTXRIaOJ",
        "duration_ms": 330773,
        "track_number": 2,
        "artists": [{"name": "Massive Attack"}, {"name": "Elizabeth Fraser"}],
        "album": {
            "name": "Mezzanine",
            "release_date": "1998-01-01",
            "images": [{"url": "cover.jpg", "width": 640, "height": 640}],
        },
        "external_urls": {"spotify": "https://open.spotify.com/track/67Hna13dNDkZvBpTXRIaOJ"},
    }

    playlist = SpotifyExtractor._spotipyfree_track(
        item, "https://open.spotify.com/track/67Hna13dNDkZvBpTXRIaOJ"
    )

    track = playlist.tracks[0]
    assert playlist.source_type == "spotify_track"
    assert playlist.cover_url == "cover.jpg"
    assert track.title == "Teardrop"
    assert track.artists == ["Massive Attack", "Elizabeth Fraser"]
    assert track.album == "Mezzanine"
    assert track.album_artist == "Massive Attack"
    assert track.duration_seconds == 330.773
    assert track.release_year == "1998"
    assert track.cover_url == "cover.jpg"
    assert track.source_id == "67Hna13dNDkZvBpTXRIaOJ"


def test_spotipyfree_track_tolerates_null_external_urls():
    item = {
        "name": "Teardrop",
        "id": "one",
        "duration_ms": 330773,
        "artists": [{"name": "Massive Attack"}],
        "album": {"name": "Mezzanine", "release_date": "1998-01-01"},
        "external_urls": None,
    }

    playlist = SpotifyExtractor._spotipyfree_track(
        item, "https://open.spotify.com/track/example"
    )

    assert (
        playlist.tracks[0].source_url
        == "https://open.spotify.com/track/example"
    )


def test_spotipyfree_playlist_maps_items_and_falls_back_to_playlist_cover():
    playlist = {
        "name": "Calm",
        "owner": {"display_name": "MePro"},
        "images": [{"url": "playlist.jpg", "width": 300, "height": 300}],
    }
    items = [
        {
            "track": {
                "name": "Teardrop",
                "id": "id1",
                "duration_ms": 330773,
                "artists": [{"name": "Massive Attack"}],
                "album": {},
                "external_urls": {"spotify": "https://open.spotify.com/track/id1"},
            }
        },
        {"track": None},
        {
            "track": {
                "name": "Other",
                "id": "id2",
                "duration_ms": 1000,
                "track_number": 9,
                "artists": [{"name": "Artist"}],
                "album": {},
                "external_urls": {},
            }
        },
    ]

    result = SpotifyExtractor._spotipyfree_playlist(
        playlist, items, "https://open.spotify.com/playlist/example"
    )

    assert result.title == "Calm"
    assert result.author == "MePro"
    assert result.cover_url == "playlist.jpg"
    assert [track.title for track in result.tracks] == ["Teardrop", "Other"]
    assert [track.track_number for track in result.tracks] == [1, 2]
    assert [track.total_tracks for track in result.tracks] == [2, 2]
    assert all(track.cover_url == "playlist.jpg" for track in result.tracks)


def test_spotipyfree_album_uses_album_metadata_for_tracks():
    album = {
        "name": "Random Access Memories",
        "artists": [{"name": "Daft Punk"}],
        "images": [{"url": "album.jpg", "width": 640, "height": 640}],
        "release_date": "2013-05-20",
    }
    items = [
        {
            "name": "Give Life Back to Music",
            "id": "track-id",
            "duration_ms": 275386,
            "track_number": 1,
            "artists": [{"name": "Daft Punk"}],
            "album": [],
            "external_urls": {"spotify": "https://open.spotify.com/track/track-id"},
        }
    ]

    result = SpotifyExtractor._spotipyfree_album(
        album, items, "https://open.spotify.com/album/example"
    )

    track = result.tracks[0]
    assert result.title == "Random Access Memories"
    assert result.author == "Daft Punk"
    assert result.cover_url == "album.jpg"
    assert track.album == "Random Access Memories"
    assert track.album_artist == "Daft Punk"
    assert track.cover_url == "album.jpg"
    assert track.release_year == "2013"
    assert track.total_tracks == 1


def test_spotipyfree_artist_filters_primary_artist_and_deduplicates():
    artist = {"name": "Daft Punk", "images": [{"url": "artist.jpg"}]}
    results = [
        {
            "name": "Get Lucky",
            "id": "a",
            "duration_ms": 1000,
            "artists": [{"name": "Daft Punk"}],
            "album": {"name": "Random Access Memories", "images": []},
            "external_urls": {},
        },
        {
            "name": "Starboy",
            "id": "b",
            "duration_ms": 1000,
            "artists": [{"name": "The Weeknd"}, {"name": "Daft Punk"}],
            "album": {},
            "external_urls": {},
        },
        {
            "name": "Get Lucky",
            "id": "a",
            "duration_ms": 1000,
            "artists": [{"name": "Daft Punk"}],
            "album": {},
            "external_urls": {},
        },
    ]

    result = SpotifyExtractor._spotipyfree_artist(
        artist, results, "https://open.spotify.com/artist/example"
    )

    assert [track.title for track in result.tracks] == ["Get Lucky"]
    assert result.tracks[0].track_number == 1
    assert result.tracks[0].total_tracks == 1
    assert result.cover_url == "artist.jpg"


def test_get_metadata_prefers_spotipyfree(monkeypatch):
    expected = PlaylistInfo(title="spotipyfree")
    monkeypatch.setattr(
        SpotifyExtractor,
        "_fetch_via_spotipyfree",
        staticmethod(lambda *args: expected),
    )

    result = SpotifyExtractor.get_metadata(
        "https://open.spotify.com/track/67Hna13dNDkZvBpTXRIaOJ"
    )

    assert result is expected


def test_get_metadata_falls_back_to_embed_when_spotipyfree_fails(monkeypatch):
    monkeypatch.setattr(
        SpotifyExtractor,
        "_fetch_via_spotipyfree",
        staticmethod(lambda *args: (_ for _ in ()).throw(RuntimeError("unavailable"))),
    )
    expected = PlaylistInfo(title="embed")
    monkeypatch.setattr(
        SpotifyExtractor,
        "_fetch_via_embed",
        staticmethod(lambda *args: expected),
    )

    result = SpotifyExtractor.get_metadata(
        "https://open.spotify.com/track/67Hna13dNDkZvBpTXRIaOJ"
    )

    assert result is expected


class _FakeSpotifyClient:
    def __init__(self):
        self.calls = 0

    def search(self, query):
        self.calls += 1
        return {
            "tracks": {
                "items": [
                    {
                        "name": "Teardrop",
                        "id": "one",
                        "duration_ms": 330773,
                        "artists": [{"name": "Massive Attack"}],
                        "album": {},
                        "external_urls": {},
                    },
                    {
                        "name": "Other",
                        "id": "two",
                        "duration_ms": 1000,
                        "artists": [{"name": "Artist"}],
                        "album": {},
                        "external_urls": {},
                    },
                ]
            }
        }


def test_spotify_catalog_caches_and_limits_search_results(monkeypatch):
    SpotifyCatalog.reset()
    fake = _FakeSpotifyClient()
    monkeypatch.setattr(SpotifyCatalog, "_client", fake)
    monkeypatch.setattr(SpotifyCatalog, "MIN_INTERVAL", 0.0)

    try:
        first = SpotifyCatalog.search_tracks("teardrop", limit=1)
        second = SpotifyCatalog.search_tracks("teardrop", limit=1)

        assert fake.calls == 1
        assert len(first) == 1
        assert first == second
    finally:
        SpotifyCatalog.reset()


def test_spotify_catalog_caches_track_details_and_merges_them(monkeypatch):
    SpotifyCatalog.reset()

    class _FakeTrackClient:
        def __init__(self):
            self.calls = 0

        def track(self, track_id):
            self.calls += 1
            return {
                "id": track_id,
                "name": "Teardrop",
                "album": {
                    "name": "Mezzanine",
                    "release_date": "1998-01-01",
                    "images": [{"url": "cover.jpg", "width": 640, "height": 640}],
                },
                "external_ids": {"isrc": "GBAAA9800456"},
            }

    fake = _FakeTrackClient()
    monkeypatch.setattr(SpotifyCatalog, "_client", fake)
    monkeypatch.setattr(SpotifyCatalog, "MIN_INTERVAL", 0.0)

    try:
        first = SpotifyCatalog.track_details("one")
        second = SpotifyCatalog.track_details("one")
        assert fake.calls == 1
        assert first == second

        merged = SpotifyCatalog.merge_track_details(
            {
                "name": "Teardrop",
                "album": {"name": "Mezzanine", "coverArt": {"sources": []}},
                "external_ids": {"isrc": ""},
            },
            first,
        )
        assert merged["album"]["name"] == "Mezzanine"
        assert merged["album"]["release_date"] == "1998-01-01"
        assert merged["external_ids"]["isrc"] == "GBAAA9800456"
    finally:
        SpotifyCatalog.reset()


def test_search_tracks_maps_items_and_skips_malformed(monkeypatch):
    items = [
        {
            "name": "Teardrop",
            "id": "one",
            "duration_ms": 330773,
            "artists": [{"name": "Massive Attack"}],
            "album": {
                "name": "Mezzanine",
                "release_date": "1998-04-27",
                "images": [{"url": "cover.jpg", "width": 640, "height": 640}],
            },
            "external_urls": {"spotify": "https://open.spotify.com/track/one"},
        },
        {"name": None},
        {
            "name": "Other",
            "id": "two",
            "duration_ms": 1000,
            "artists": [{"name": "Artist"}],
            "album": {},
            "external_urls": {},
        },
    ]
    monkeypatch.setattr(
        SpotifyCatalog, "search_tracks", lambda query, limit=20: items
    )

    result = SpotifyExtractor.search_tracks("massive attack teardrop", limit=2)

    assert result.source_type == "spotify_search"
    assert [track.title for track in result.tracks] == ["Teardrop", "Other"]
    assert result.tracks[0].album == "Mezzanine"
    assert result.tracks[0].release_year == "1998"
    assert result.tracks[0].cover_url == "cover.jpg"
    assert result.tracks[0].track_number == 1
    assert result.tracks[0].total_tracks == 2


def test_search_track_returns_only_the_first_result(monkeypatch):
    items = [
        {
            "name": "Teardrop",
            "id": "one",
            "duration_ms": 330773,
            "artists": [{"name": "Massive Attack"}],
            "album": {},
            "external_urls": {},
        },
        {
            "name": "Other",
            "id": "two",
            "duration_ms": 1000,
            "artists": [{"name": "Artist"}],
            "album": {},
            "external_urls": {},
        },
    ]
    monkeypatch.setattr(
        SpotifyCatalog, "search_tracks", lambda query, limit=20: items
    )

    result = SpotifyExtractor.search_track("teardrop")

    assert len(result.tracks) == 1
    assert result.tracks[0].title == "Teardrop"
