import pytest

from openaudio.core.sources import ExternalSourceResolver


def test_recognizes_supported_source_hosts_only():
    assert (
        ExternalSourceResolver.provider_for_url(
            "https://soundcloud.com/artist/track"
        )
        == "soundcloud"
    )
    assert (
        ExternalSourceResolver.provider_for_url(
            "https://artist.bandcamp.com/track/song"
        )
        == "bandcamp"
    )
    assert ExternalSourceResolver.provider_for_url("https://example.com/song") is None


def test_resolves_bandcamp_playlist_entries(monkeypatch):
    class FakeYDL:
        def __init__(self, options):
            assert options["skip_download"] is True

        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

        def extract_info(self, url, download):
            assert download is False
            return {
                "title": "Collection",
                "uploader": "Artist",
                "entries": [
                    {
                        "id": "one",
                        "title": "Track One",
                        "webpage_url": "https://artist.bandcamp.com/track/one",
                        "duration": 120,
                    },
                    {
                        "id": "two",
                        "title": "Track Two",
                        "webpage_url": "https://artist.bandcamp.com/track/two",
                        "duration": 180,
                    },
                ],
            }

    monkeypatch.setattr("openaudio.core.sources.yt_dlp.YoutubeDL", FakeYDL)

    playlist = ExternalSourceResolver.resolve(
        "https://artist.bandcamp.com/album/collection"
    )

    assert playlist.source_type == "bandcamp_playlist"
    assert [track.track_number for track in playlist.tracks] == [1, 2]
    assert playlist.tracks[0].source_provider == "bandcamp"
    assert playlist.tracks[1].source_url.endswith("/two")


def test_rejects_unsupported_source_without_network_access():
    with pytest.raises(ValueError, match="Unsupported audio source"):
        ExternalSourceResolver.resolve("https://example.com/audio")
