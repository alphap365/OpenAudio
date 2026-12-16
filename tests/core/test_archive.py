from openaudio.core.archive import (
    DownloadArchive,
    archive_key,
    clear_archive_cache,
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
