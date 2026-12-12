from openaudio.core.lyrics import LyricsFetcher
from openaudio.core.models import TrackMetadata


class FakeResponse:
    def __init__(self, status_code, payload):
        self.status_code = status_code
        self._payload = payload

    def json(self):
        return self._payload


def test_fetch_lyrics_returns_exact_match_without_search(monkeypatch):
    urls = []

    def fake_get(url, params=None, headers=None, timeout=None):
        urls.append(url)
        return FakeResponse(
            200, {"plainLyrics": "exact", "syncedLyrics": "[00:01.00]exact"}
        )

    monkeypatch.setattr("openaudio.core.lyrics.requests.get", fake_get)

    track = TrackMetadata(title="Ashke", artists=["Karan Aujla"], duration_seconds=218)
    assert LyricsFetcher.fetch_lyrics(track) == (
        "exact",
        "[00:01.00]exact",
    )
    assert urls == [LyricsFetcher.API_URL]


def test_fetch_lyrics_falls_back_to_search_and_prefers_matching_version(monkeypatch):
    urls = []

    def fake_get(url, params=None, headers=None, timeout=None):
        urls.append(url)
        if url == LyricsFetcher.API_URL:
            return FakeResponse(404, {})
        return FakeResponse(
            200,
            [
                {
                    "trackName": "Ashke",
                    "artistName": "Some Other Artist",
                    "duration": 218.0,
                    "plainLyrics": "wrong artist",
                    "syncedLyrics": "[00:01.00]wrong artist",
                },
                {
                    "trackName": "Ashke",
                    "artistName": "Karan Aujla & MXRCI",
                    "duration": 171.0,
                    "plainLyrics": "short version",
                    "syncedLyrics": "[00:01.00]short version",
                },
                {
                    "trackName": "Ashke",
                    "artistName": "Karan Aujla & MXRCI",
                    "duration": 218.0,
                    "plainLyrics": "right version",
                    "syncedLyrics": "[00:01.00]right version",
                },
            ],
        )

    monkeypatch.setattr("openaudio.core.lyrics.requests.get", fake_get)

    track = TrackMetadata(
        title="Ashke",
        artists=["Karan Aujla", "Mxrci"],
        album="AUJLA SZN 1",
        duration_seconds=218,
    )
    assert LyricsFetcher.fetch_lyrics(track) == (
        "right version",
        "[00:01.00]right version",
    )
    assert urls[0] == LyricsFetcher.API_URL
    assert urls[-1] == LyricsFetcher.SEARCH_URL


def test_fetch_lyrics_cleans_video_title_before_searching(monkeypatch):
    search_params = []

    def fake_get(url, params=None, headers=None, timeout=None):
        if url == LyricsFetcher.API_URL:
            return FakeResponse(404, {})
        search_params.append(dict(params or {}))
        return FakeResponse(
            200,
            [
                {
                    "trackName": "Ashke",
                    "artistName": "Karan Aujla & MXRCI",
                    "duration": 218.0,
                    "plainLyrics": "plain",
                    "syncedLyrics": "[00:01.00]synced",
                }
            ],
        )

    monkeypatch.setattr("openaudio.core.lyrics.requests.get", fake_get)

    track = TrackMetadata(
        title="Ashke (Official Video) Karan Aujla  | Mxrci",
        artists=["Karan Aujla"],
        duration_seconds=218,
    )
    assert LyricsFetcher.fetch_lyrics(track)[1] == "[00:01.00]synced"
    assert search_params[0]["track_name"] == "Ashke"


def test_fetch_lyrics_returns_none_when_requests_fail(monkeypatch):
    def fake_get(*args, **kwargs):
        raise RuntimeError("offline")

    monkeypatch.setattr("openaudio.core.lyrics.requests.get", fake_get)

    track = TrackMetadata(title="Ashke", artists=["Karan Aujla"])
    assert LyricsFetcher.fetch_lyrics(track) == (None, None)


def test_parse_lrc_returns_sorted_timed_lines():
    content = "[00:12.50]second\n[00:01.00]first\n[00:20.00]"

    assert LyricsFetcher.parse_lrc(content) == [
        (1.0, "first"),
        (12.5, "second"),
    ]


def test_parse_lrc_supports_multiple_tags_and_offset():
    content = "[offset:500]\n[00:01.00][00:03.00]repeat"

    assert LyricsFetcher.parse_lrc(content) == [
        (1.5, "repeat"),
        (3.5, "repeat"),
    ]


def test_parse_lrc_ignores_metadata_and_empty_content():
    assert LyricsFetcher.parse_lrc(None) == []
    assert LyricsFetcher.parse_lrc("") == []
    assert LyricsFetcher.parse_lrc("[ar:Artist]\n[ti:Title]") == []


def test_parse_lrc_accepts_centisecond_and_millisecond_fractions():
    content = "[00:01.25]centis\n[00:02.125]millis"

    assert LyricsFetcher.parse_lrc(content) == [
        (1.25, "centis"),
        (2.125, "millis"),
    ]


def test_parse_lrc_applies_offset_declared_after_timed_lines():
    content = "[00:01.00]line\n[offset:-250]"

    assert LyricsFetcher.parse_lrc(content) == [(0.75, "line")]


def test_save_lrc_file_writes_synced_content_next_to_audio(tmp_path):
    audio = tmp_path / "Song.mp3"
    content = "[00:01.00]first line\n[00:05.50]second line"

    result = LyricsFetcher.save_lrc_file(content, audio)

    expected = tmp_path / "Song.lrc"
    assert result == expected
    assert expected.exists()
    assert expected.read_text(encoding="utf-8") == content


def test_save_lrc_file_replaces_extension_not_appends(tmp_path):
    audio = tmp_path / "Song.m4a"

    result = LyricsFetcher.save_lrc_file("[00:01.00]line", audio)

    assert result == tmp_path / "Song.lrc"
    assert not (tmp_path / "Song.m4a.lrc").exists()


def test_save_lrc_file_returns_none_without_content(tmp_path):
    assert LyricsFetcher.save_lrc_file("", tmp_path / "Song.mp3") is None
    assert LyricsFetcher.save_lrc_file(None, tmp_path / "Song.mp3") is None


def test_save_lrc_file_returns_none_when_write_fails(tmp_path, monkeypatch):
    audio = tmp_path / "Song.mp3"

    def fail_open(*args, **kwargs):
        raise OSError("disk full")

    monkeypatch.setattr("builtins.open", fail_open)

    assert LyricsFetcher.save_lrc_file("[00:01.00]line", audio) is None
