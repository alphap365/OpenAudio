from openaudio.core.archive import (
    DownloadArchive,
    SqliteDownloadArchive,
    archive_key,
    clear_archive_cache,
    migrate_text_archive_to_sqlite,
    open_archive,
)
from openaudio.core.models import TrackMetadata


def test_archive_key_prefers_provider_source_id():
    track = TrackMetadata(
        title="Song",
        artists=["Artist"],
        source_provider="spotify",
        source_id="spotify-id",
        youtube_id="youtube-id",
    )

    assert archive_key(track) == "spotify:spotify-id"


def test_archive_key_falls_back_through_available_identifiers():
    assert (
        archive_key(
            TrackMetadata(
                title="Song",
                artists=["Artist"],
                source_provider="unknown",
                source_id="ignored",
                youtube_id="yt-id",
            )
        )
        == "youtube:yt-id"
    )
    assert (
        archive_key(
            TrackMetadata(
                title="Song",
                artists=["Artist"],
                isrc=" usabc1234567 ",
            )
        )
        == "isrc:USABC1234567"
    )
    assert (
        archive_key(
            TrackMetadata(
                title="Song",
                artists=["Artist"],
                source_url="https://example.com/track",
            )
        )
        == "url:https://example.com/track"
    )
    assert (
        archive_key(
            TrackMetadata(
                title="  My  Song ",
                artists=["The Artist"],
                source_provider="search",
            )
        )
        == "track:the artist:my song"
    )
    assert archive_key(TrackMetadata(title="", artists=[])) == ""


def test_download_archive_adds_and_skips_existing_tracks(tmp_path):
    clear_archive_cache()
    archive_path = tmp_path / "tracks.txt"
    archive = DownloadArchive(archive_path)
    track = TrackMetadata(
        title="Song",
        artists=["Artist"],
        source_provider="spotify",
        source_id="abc",
    )

    assert not archive.contains(track)
    assert archive.add(track) is True
    assert archive.add(track) is False
    assert archive.contains(track)
    assert archive_path.read_text(encoding="utf-8").splitlines() == ["spotify:abc"]

    reopened = DownloadArchive(archive_path)
    assert reopened.contains(track)


def test_download_archive_ignores_comments_and_blank_lines(tmp_path):
    clear_archive_cache()
    archive_path = tmp_path / "tracks.txt"
    archive_path.write_text("# comment\n\nspotify:existing\n", encoding="utf-8")
    archive = DownloadArchive(archive_path)

    assert archive.contains(
        TrackMetadata(
            title="Song",
            artists=["Artist"],
            source_provider="spotify",
            source_id="existing",
        )
    )
    assert not archive.contains(
        TrackMetadata(
            title="Song",
            artists=["Artist"],
            source_provider="spotify",
            source_id="missing",
        )
    )


def test_download_archive_picks_up_external_edits(tmp_path):
    clear_archive_cache()
    archive_path = tmp_path / "tracks.txt"
    archive = DownloadArchive(archive_path)
    track = TrackMetadata(
        title="Song",
        artists=["Artist"],
        source_provider="spotify",
        source_id="new",
    )

    assert not archive.contains(track)
    archive_path.write_text("spotify:new\n", encoding="utf-8")
    assert archive.contains(track)


def test_sqlite_archive_persists_dedupes_and_removes(tmp_path):
    archive_path = tmp_path / "tracks.sqlite3"
    archive = open_archive(archive_path)
    track = TrackMetadata(
        title="Song",
        artists=["Artist"],
        source_provider="spotify",
        source_id="abc",
    )

    assert isinstance(archive, SqliteDownloadArchive)
    assert not archive.contains(track)
    assert archive.add(track) is True
    assert archive.add(track) is False
    assert archive.contains(track)
    assert archive.list_keys() == ["spotify:abc"]
    assert len(archive) == 1

    reopened = SqliteDownloadArchive(archive_path)
    assert reopened.contains(track)
    assert reopened.remove(track) is True
    assert reopened.remove(track) is False
    assert reopened.list_keys() == []


def test_sqlite_archive_imports_legacy_text_without_modifying_it(tmp_path):
    text_path = tmp_path / "tracks.txt"
    text_path.write_text(
        "# comment\n\nspotify:one\nspotify:two\nspotify:one\n", encoding="utf-8"
    )
    sqlite_path = tmp_path / "tracks.db"

    archive = SqliteDownloadArchive(sqlite_path, legacy_text_path=text_path)
    added_again = archive.import_text(text_path)

    assert archive.list_keys() == ["spotify:one", "spotify:two"]
    assert added_again == 0
    assert text_path.read_text(encoding="utf-8") == (
        "# comment\n\nspotify:one\nspotify:two\nspotify:one\n"
    )


def test_migrate_text_archive_to_sqlite_keeps_text_canonical(tmp_path):
    text_path = tmp_path / "tracks.txt"
    text_path.write_text("youtube:yt-id\n", encoding="utf-8")
    destination = migrate_text_archive_to_sqlite(text_path)

    assert destination == tmp_path / "tracks.sqlite3"
    assert isinstance(open_archive(text_path), DownloadArchive)
    reopened = open_archive(destination)
    assert isinstance(reopened, SqliteDownloadArchive)
    assert reopened.list_keys() == ["youtube:yt-id"]
    assert text_path.read_text(encoding="utf-8") == "youtube:yt-id\n"
    assert text_path.with_name(text_path.name + ".bak").is_file()
