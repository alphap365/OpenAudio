from openaudio.core.spotify import SpotifyExtractor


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
