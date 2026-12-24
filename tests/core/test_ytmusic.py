from openaudio.core import ytmusic as ytmusic_module
from openaudio.core.models import TrackMetadata
from openaudio.core.ytmusic import YTMusicResolver, YTMusicSong, YTMusicSource


class FakeYTMusic:
    def __init__(self, songs=None, videos=None):
        self.songs = songs or []
        self.videos = videos or []
        self.calls = []

    def search(self, query, filter=None, limit=20):
        self.calls.append((query, filter, limit))
        if filter == "songs":
            return self.songs
        if filter == "videos":
            return self.videos
        return []


def test_duration_seconds_parses_common_formats():
    assert YTMusicResolver._duration_seconds("3:22") == 202.0
    assert YTMusicResolver._duration_seconds("1:02:03") == 3723.0
    assert YTMusicResolver._duration_seconds("3:22.5") == 202.5
    assert YTMusicResolver._duration_seconds(204) == 204.0
    assert YTMusicResolver._duration_seconds("not-a-duration") == 0.0
    assert YTMusicResolver._duration_seconds(None) == 0.0


def test_views_parses_human_readable_values():
    # ytmusicapi returns view counts as strings like "3.7B", not ints.
    assert YTMusicResolver._views("3.7B") == 3_700_000_000
    assert YTMusicResolver._views("51M") == 51_000_000
    assert YTMusicResolver._views("127K") == 127_000
    assert YTMusicResolver._views("1,234") == 1_234
    assert YTMusicResolver._views(3_700_000_000) == 3_700_000_000
    assert YTMusicResolver._views(None) == 0
    assert YTMusicResolver._views("unknown") == 0


def test_song_from_item_normalizes_ytmusic_metadata():
    song = YTMusicResolver._song_from_item(
        {
            "videoId": "J7p4bzqLvCw",
            "title": "Blinding Lights",
            "artists": [{"name": "The Weeknd"}],
            "album": {"name": "Blinding Lights", "id": "album-id"},
            "duration": "3:22",
            "videoType": "MUSIC_VIDEO_TYPE_ATV",
            "views": "3.7B",
            "thumbnails": [
                {"url": "small.jpg", "width": 60, "height": 60},
                {"url": "large.jpg", "width": 544, "height": 544},
            ],
        }
    )

    assert song == YTMusicSong(
        video_id="J7p4bzqLvCw",
        title="Blinding Lights",
        artists=["The Weeknd"],
        album="Blinding Lights",
        duration_seconds=202.0,
        album_id="album-id",
        video_type="MUSIC_VIDEO_TYPE_ATV",
        views=3700000000,
        thumbnail="large.jpg",
    )


def test_song_from_item_falls_back_to_video_thumbnail():
    song = YTMusicResolver._song_from_item(
        {
            "videoId": "abc123def45",
            "title": "Track",
            "artists": [{"name": "Artist"}],
            "duration": "3:00",
        }
    )

    assert song is not None
    assert song.thumbnail == "https://i.ytimg.com/vi/abc123def45/hqdefault.jpg"


def test_resolve_song_prefers_title_artist_and_duration_match():
    client = FakeYTMusic(
        songs=[
            {
                "videoId": "wrong",
                "title": "Blinding Lights",
                "artists": [{"name": "Other Artist"}],
                "duration": "3:22",
            },
            {
                "videoId": "correct",
                "title": "Blinding Lights",
                "artists": [{"name": "The Weeknd"}],
                "duration": "3:20",
            },
            {
                "videoId": "remix",
                "title": "Blinding Lights (Kygo Remix)",
                "artists": [{"name": "The Weeknd"}],
                "duration": "3:45",
            },
        ]
    )
    resolver = YTMusicResolver(client=client)
    track = TrackMetadata(
        title="Blinding Lights",
        artists=["The Weeknd"],
        duration_seconds=200,
    )

    result = resolver.resolve_song(track)

    assert result.video_id == "correct"
    assert client.calls == [("The Weeknd Blinding Lights", "songs", 20)]


def test_resolve_track_builds_ytmusic_track_metadata():
    client = FakeYTMusic(
        songs=[
            {
                "videoId": "J7p4bzqLvCw",
                "title": "Blinding Lights",
                "artists": [{"name": "The Weeknd"}],
                "album": {"name": "After Hours", "id": "after-hours"},
                "duration": "3:22",
                "thumbnails": [
                    {"url": "cover.jpg", "width": 544, "height": 544},
                ],
            }
        ]
    )
    playlist = YTMusicResolver(client=client).resolve_track(
        "The Weeknd Blinding Lights"
    )

    track = playlist.tracks[0]
    assert playlist.source_type == "ytmusic"
    assert playlist.cover_url == "cover.jpg"
    assert track.title == "Blinding Lights"
    assert track.artists == ["The Weeknd"]
    assert track.album == "After Hours"
    assert track.duration_seconds == 202.0
    assert track.cover_url == "cover.jpg"
    assert track.source_provider == "ytmusic"
    assert track.youtube_id == "J7p4bzqLvCw"


def test_source_score_prefers_matching_duration_and_music_video():
    resolver = YTMusicResolver(client=FakeYTMusic())
    track = TrackMetadata(
        title="Blinding Lights",
        artists=["The Weeknd"],
        duration_seconds=204,
    )

    official_audio = YTMusicSource(
        video_id="audio",
        title="Blinding Lights (Official Audio)",
        artists=["The Weeknd"],
        duration_seconds=204,
        video_type="MUSIC_VIDEO_TYPE_OMV",
    )
    wrong_duration = YTMusicSource(
        video_id="wrong",
        title="Blinding Lights",
        artists=["The Weeknd"],
        duration_seconds=400,
        video_type="MUSIC_VIDEO_TYPE_OMV",
    )

    assert resolver.source_score(track, official_audio) > resolver.source_score(
        track, wrong_duration
    )


def test_resolve_sources_returns_ranked_youtube_urls():
    client = FakeYTMusic(
        videos=[
            {
                "videoId": "wrong",
                "title": "Blinding Lights",
                "artists": [{"name": "Other Artist"}],
                "duration": "3:22",
                "videoType": "MUSIC_VIDEO_TYPE_OMV",
            },
            {
                "videoId": "best",
                "title": "Blinding Lights (Official Audio)",
                "artists": [{"name": "The Weeknd"}],
                "duration": "3:24",
                "videoType": "MUSIC_VIDEO_TYPE_OMV",
            },
        ]
    )
    resolver = YTMusicResolver(client=client)
    track = TrackMetadata(
        title="Blinding Lights",
        artists=["The Weeknd"],
        duration_seconds=204,
    )

    ranked = resolver.resolve_sources(track)

    assert ranked[0][0] == "https://www.youtube.com/watch?v=best"
    assert ranked[0][1] > ranked[1][1]
    assert client.calls == [("The Weeknd Blinding Lights", "videos", 20)]


def test_resolver_caches_repeated_searches_per_client():
    client = FakeYTMusic(
        songs=[
            {
                "videoId": "song1",
                "title": "Blinding Lights",
                "artists": [{"name": "The Weeknd"}],
                "duration": "3:20",
            }
        ],
        videos=[
            {
                "videoId": "video1",
                "title": "Blinding Lights",
                "artists": [{"name": "The Weeknd"}],
                "duration": "3:20",
            }
        ],
    )
    resolver = YTMusicResolver(client=client)
    track = TrackMetadata(
        title="Blinding Lights",
        artists=["The Weeknd"],
        duration_seconds=200,
    )

    first_songs = resolver.search_songs("The Weeknd Blinding Lights")
    second_songs = resolver.search_songs("  the weeknd   blinding lights ")
    resolver.search_sources(track)
    resolver.search_sources(track)

    assert client.calls == [
        ("The Weeknd Blinding Lights", "songs", 20),
        ("The Weeknd Blinding Lights", "videos", 20),
    ]
    assert [song.video_id for song in first_songs] == ["song1"]
    assert first_songs == second_songs


def test_default_resolvers_share_cached_search_results(monkeypatch):
    class FactoryClient(FakeYTMusic):
        def __init__(self):
            super().__init__(
                songs=[
                    {
                        "videoId": "song1",
                        "title": "Song",
                        "artists": [{"name": "Artist"}],
                        "duration": "3:00",
                    }
                ]
            )

    created = []

    def factory():
        client = FactoryClient()
        created.append(client)
        return client

    YTMusicResolver.reset()
    monkeypatch.setattr(ytmusic_module, "YTMusic", factory)
    try:
        first = YTMusicResolver()
        second = YTMusicResolver()

        assert first.search_songs("Artist Song")
        assert second.search_songs("Artist Song")
        assert len(created) == 1
        assert len(created[0].calls) == 1
    finally:
        YTMusicResolver.reset()
