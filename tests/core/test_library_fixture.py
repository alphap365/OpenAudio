import shutil
from pathlib import Path

from openaudio.core.library import DATABASE_FILENAME, MusicLibrary
from openaudio.core.models import TrackMetadata

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"


def test_116_library_fixture_opens_and_round_trips_without_migration(tmp_path):
    fixture = FIXTURES / "library_1_1_6.sqlite3"
    original_bytes = fixture.read_bytes()
    root = tmp_path / "Music"
    root.mkdir()
    database = root / DATABASE_FILENAME
    shutil.copy2(fixture, database)

    library = MusicLibrary(root)

    assert library.database_path == database.resolve()
    assert library.SCHEMA_VERSION == 1
    tracks = {item.metadata.title: item for item in library.list_tracks(limit=None)}
    assert set(tracks) == {
        "Local Song",
        "Online Song",
        "Playlist One",
        "Playlist Two",
    }
    local = tracks["Local Song"]
    assert local.favorite is True
    assert (
        local.path == root / "Fixture Artist" / "Fixture Album" / "01 - Local Song.flac"
    )
    assert tracks["Online Song"].metadata.source_url == (
        "https://open.spotify.com/track/fixture-online"
    )
    playlists = library.list_playlists()
    assert [(playlist.name, playlist.track_count) for playlist in playlists] == [
        ("Fixture Playlist", 2)
    ]
    assert [
        item.metadata.title for item in library.playlist_tracks(playlists[0].id)
    ] == [
        "Playlist One",
        "Playlist Two",
    ]

    new_id = library.add_track(
        TrackMetadata(
            title="Added After Fixture",
            artists=["New Artist"],
            source_id="after-fixture",
            source_url="https://example.test/after-fixture",
            source_provider="spotify",
        )
    )
    reopened = MusicLibrary(root)
    assert reopened.get_track(new_id).metadata.title == "Added After Fixture"
    assert len(reopened.list_playlists()) == 1
    assert fixture.read_bytes() == original_bytes
