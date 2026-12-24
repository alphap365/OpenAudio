import pytest

from openaudio.core import youtube
from openaudio.core.youtube import YouTubeExtractor


def test_youtube_metadata_forwards_cookie_file(monkeypatch, tmp_path):
    captured = []

    class FakeYDL:
        def __init__(self, opts):
            captured.append(opts)

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def extract_info(self, url, download=False):
            return {
                "title": "Artist - Track",
                "uploader": "Artist",
                "duration": 180,
            }

    cookie_file = tmp_path / "cookies.txt"
    monkeypatch.setattr(youtube.yt_dlp, "YoutubeDL", FakeYDL)

    playlist = YouTubeExtractor.get_metadata(
        "https://www.youtube.com/watch?v=abcdefghijk",
        cookie_file=cookie_file,
    )

    assert playlist.tracks[0].title == "Track"
    assert captured[0]["cookiefile"] == str(cookie_file.expanduser())


def test_is_youtube_url_checks_the_host():
    assert YouTubeExtractor.is_youtube_url(
        "https://www.youtube.com/watch?v=abcdefghijk"
    )
    assert YouTubeExtractor.is_youtube_url(
        "https://music.youtube.com/playlist?list=PL1"
    )
    assert YouTubeExtractor.is_youtube_url("youtu.be/abcdefghijk")
    assert not YouTubeExtractor.is_youtube_url("https://example.com/?next=youtube.com")
    assert not YouTubeExtractor.is_youtube_url(
        "https://notyoutube.com/watch?v=abcdefghijk"
    )
    assert not YouTubeExtractor.is_youtube_url("")


def test_parse_video_id_supports_common_url_shapes():
    assert (
        YouTubeExtractor.parse_video_id("https://youtu.be/abcdefghijk") == "abcdefghijk"
    )
    assert (
        YouTubeExtractor.parse_video_id("https://www.youtube.com/shorts/abcdefghijk")
        == "abcdefghijk"
    )
    assert (
        YouTubeExtractor.parse_video_id(
            "https://www.youtube.com/watch?v=abcdefghijk&list=PL1"
        )
        == "abcdefghijk"
    )
    assert (
        YouTubeExtractor.parse_video_id("https://www.youtube.com/playlist?list=PL1")
        is None
    )


def test_youtube_playlist_without_playable_entries_is_rejected(monkeypatch):
    class FakeYDL:
        def __init__(self, opts):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def extract_info(self, url, download=False):
            return {
                "title": "Playlist",
                "entries": [{"title": "Deleted"}, None],
            }

    monkeypatch.setattr(youtube.yt_dlp, "YoutubeDL", FakeYDL)

    with pytest.raises(ValueError, match="No playable tracks"):
        YouTubeExtractor.get_metadata("https://www.youtube.com/playlist?list=PL1")


def test_youtube_metadata_falls_back_to_release_and_upload_dates(monkeypatch):
    class SingleYDL:
        def __init__(self, opts):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def extract_info(self, url, download=False):
            return {
                "title": "Artist - Track",
                "uploader": "Artist",
                "release_date": "2019-04-01",
            }

    class PlaylistYDL:
        def __init__(self, opts):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def extract_info(self, url, download=False):
            return {
                "title": "Playlist",
                "entries": [
                    {
                        "id": "abcdefghijk",
                        "title": "Artist - Track",
                        "upload_date": "20200102",
                    }
                ],
            }

    monkeypatch.setattr(youtube.yt_dlp, "YoutubeDL", SingleYDL)
    single = YouTubeExtractor.get_metadata(
        "https://www.youtube.com/watch?v=abcdefghijk"
    )
    assert single.tracks[0].release_year == "2019"

    monkeypatch.setattr(youtube.yt_dlp, "YoutubeDL", PlaylistYDL)
    playlist = YouTubeExtractor.get_metadata(
        "https://www.youtube.com/playlist?list=PL1"
    )
    assert playlist.tracks[0].release_year == "2020"
