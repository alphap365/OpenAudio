import pytest

from openaudio.core import library
from openaudio.core.library import LibraryError, MusicLibrary
from openaudio.core.models import PlaylistInfo, TrackMetadata


def _track(title: str, *, source_id: str | None = None) -> TrackMetadata:
    return TrackMetadata(
        title=title,
        artists=["Artist"],
        album="Album",
        source_id=source_id,
        source_url=f"https://example.test/{source_id}" if source_id else None,
        source_provider="spotify" if source_id else "local",
    )


def test_persists_online_playlist_and_local_favorites(tmp_path):
    root = tmp_path / "library"
    root.mkdir()
    music = MusicLibrary(root)
    playlist_id = music.save_online_playlist(
        PlaylistInfo(
            title="Road Trip",
            author="Artist",
            source_url="https://open.spotify.com/playlist/playlist-id",
            source_type="spotify",
            tracks=[_track("One", source_id="one"), _track("Two", source_id="two")],
        )
    )
    audio_path = root / "One.mp3"
    audio_path.write_bytes(b"audio")
    local_id = music.add_track(_track("Local song"), audio_path)
    music.set_favorite(local_id, True)

    reopened = MusicLibrary(root)

    assert reopened.database_path == root / library.DATABASE_FILENAME
    assert reopened.database_path.is_file()
    assert reopened.list_playlists()[0].track_count == 2
    assert [item.metadata.title for item in reopened.playlist_tracks(playlist_id)] == [
        "One",
        "Two",
    ]
    assert reopened.list_tracks(favorites_only=True)[0].path == audio_path


def test_playlists_can_be_renamed_and_deleted(tmp_path):
    music = MusicLibrary(tmp_path)
    track_id = music.add_track(_track("One", source_id="one"))
    playlist_id = music.create_playlist("Road Trip")
    music.add_to_playlist(playlist_id, track_id)

    music.rename_playlist(playlist_id, "Night Drive")

    assert music.list_playlists()[0].name == "Night Drive"
    assert [item.id for item in music.playlist_tracks(playlist_id)] == [track_id]
    with pytest.raises(LibraryError, match="already exists"):
        other_id = music.create_playlist("Other")
        music.rename_playlist(other_id, "Night Drive")
    with pytest.raises(ValueError, match="cannot be empty"):
        music.rename_playlist(playlist_id, "  ")

    music.delete_playlist(playlist_id)

    assert [playlist.name for playlist in music.list_playlists()] == ["Other"]
    assert music.playlist_tracks(playlist_id) == []
    with pytest.raises(LibraryError, match="not in this library"):
        music.delete_playlist(playlist_id)


def test_library_lists_unlimited_tracks_and_aggregates_artists(tmp_path):
    music = MusicLibrary(tmp_path)
    music.add_track(
        TrackMetadata(
            title="One",
            artists=["Alice", "Bob"],
            album="Album A",
            source_id="one",
            source_provider="spotify",
        )
    )
    music.add_track(
        TrackMetadata(
            title="Two",
            artists=["Alice"],
            album="Album B",
            source_id="two",
            source_provider="spotify",
        )
    )
    music.add_track(
        TrackMetadata(
            title="Three",
            artists=["Alice", "Alice"],
            album="Album B",
            source_id="three",
            source_provider="spotify",
        )
    )
    music.add_track(
        TrackMetadata(
            title="Four",
            artists=[],
            album="Album C",
            album_artist="Carol",
            source_id="four",
            source_provider="spotify",
        )
    )

    assert len(music.list_tracks(limit=None)) == 4
    assert len(music.list_tracks(limit=2)) == 2

    artists = {artist.name: artist for artist in music.list_artists()}
    assert artists["Alice"].track_count == 3
    assert artists["Alice"].album_count == 2
    assert artists["Bob"].track_count == 1
    assert artists["Carol"].album_count == 1
    assert [item.metadata.title for item in music.tracks_for_artist("alice")] == [
        "One",
        "Three",
        "Two",
    ]
    assert music.tracks_for_artist("nobody") == []


def test_scan_is_incremental_and_keeps_missing_files_in_database(tmp_path, monkeypatch):
    root = tmp_path / "library"
    root.mkdir()
    first = root / "first.mp3"
    second = root / "second.flac"
    first.write_bytes(b"first")
    second.write_bytes(b"second")
    monkeypatch.setattr(
        library,
        "_read_local_metadata",
        lambda path: (_track(path.stem), path.stat().st_size, path.stat().st_mtime_ns),
    )
    music = MusicLibrary(root)

    initial = music.scan()
    repeated = music.scan()
    second.unlink()
    after_delete = music.scan()

    assert initial.indexed == 2
    assert repeated.unchanged == 2
    assert after_delete.unchanged == 1
    assert [item.path for item in music.list_tracks()] == [first]
    missing = music.list_tracks(include_missing=True)
    assert len(missing) == 2
    assert sum(item.missing for item in missing) == 1


def test_scan_updates_missing_state_for_external_files(tmp_path):
    root = tmp_path / "library"
    root.mkdir()
    outside = tmp_path / "outside.mp3"
    outside.write_bytes(b"audio")
    music = MusicLibrary(root)
    track_id = music.add_track(_track("External"), outside)

    assert music.get_track(track_id).missing is False

    outside.unlink()
    music.scan()
    assert music.get_track(track_id).missing is True

    outside.write_bytes(b"audio")
    music.scan()
    assert music.get_track(track_id).missing is False


def test_playlist_membership_is_idempotent_and_removal_preserves_order(tmp_path):
    music = MusicLibrary(tmp_path)
    first_id = music.add_track(_track("First", source_id="first"))
    second_id = music.add_track(_track("Second", source_id="second"))
    playlist_id = music.create_playlist("Favorites")

    assert music.add_to_playlist(playlist_id, first_id)
    assert not music.add_to_playlist(playlist_id, first_id)
    assert music.add_to_playlist(playlist_id, second_id)
    assert music.remove_from_playlist(playlist_id, first_id)

    assert [item.metadata.title for item in music.playlist_tracks(playlist_id)] == [
        "Second"
    ]
    with pytest.raises(LibraryError, match="Track 999"):
        music.add_to_playlist(playlist_id, 999)


def test_downloaded_local_file_reuses_its_online_record(tmp_path):
    root = tmp_path / "library"
    root.mkdir()
    music = MusicLibrary(root)
    online = _track("Track", source_id="track-id")
    online_id = music.add_track(online)
    file_path = root / "track.mp3"
    file_path.write_bytes(b"audio")

    local_id = music.add_track(online, file_path)

    assert local_id == online_id
    assert music.track_count() == 1
    assert music.get_track(online_id).path == file_path


def test_metadata_repair_can_preview_or_safely_apply(tmp_path, monkeypatch):
    path = tmp_path / "track.mp3"
    path.write_bytes(b"audio")

    def read_metadata(file_path):
        return (
            TrackMetadata(
                title="Track",
                artists=["Artist"],
                album="Unknown Album",
                source_provider="local",
            ),
            file_path.stat().st_size,
            file_path.stat().st_mtime_ns,
        )

    monkeypatch.setattr(library, "_read_local_metadata", read_metadata)

    def enrich(metadata, **_kwargs):
        metadata.album = "Found Album"
        metadata.release_year = "2024"
        metadata.cover_url = "https://example.test/cover.jpg"
        return True

    monkeypatch.setattr("openaudio.core.enrichment.MetadataEnricher.enrich", enrich)
    written = []

    def fill_tags(file_path, metadata):
        written.append((file_path, metadata.album))
        return ["album", "date"]

    monkeypatch.setattr(
        "openaudio.core.tagger.AudioTagger.fill_missing_metadata",
        fill_tags,
    )
    music = MusicLibrary(tmp_path)

    preview = music.repair_metadata(path, apply_to_file=False)
    applied = music.repair_metadata(path, apply_to_file=True)

    assert preview.fields == ("album", "release_year", "cover_url")
    assert not preview.applied
    assert applied.applied
    assert written == [(path.resolve(), "Found Album")]
    assert music.get_track(1).metadata.album == "Found Album"


def test_scan_reports_bad_files_without_aborting(tmp_path, monkeypatch):
    root = tmp_path / "library"
    root.mkdir()
    broken = root / "broken.mp3"
    broken.write_bytes(b"not audio")
    monkeypatch.setattr(
        library,
        "_read_local_metadata",
        lambda _path: (_ for _ in ()).throw(LibraryError("invalid tags")),
    )

    result = MusicLibrary(root).scan()

    assert result.indexed == 0
    assert len(result.failures) == 1
    assert result.failures[0].path == broken
    assert "invalid tags" in result.failures[0].error
