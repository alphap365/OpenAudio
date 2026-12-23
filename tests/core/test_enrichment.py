from openaudio.core import enrichment
from openaudio.core.enrichment import MetadataEnricher
from openaudio.core.models import (
    TrackMetadata,
    is_missing_album,
    normalize_release_year,
)
from openaudio.core.spotify import SpotifyCatalog


def _track(**overrides) -> TrackMetadata:
    values = {
        "title": "Teardrop",
        "artists": ["Massive Attack"],
        "album": "Single",
        "duration_seconds": 330.0,
        "cover_url": None,
        "source_provider": "ytmusic",
    }
    values.update(overrides)
    return TrackMetadata(**values)


def _candidate(**overrides) -> dict:
    values = {
        "name": "Teardrop",
        "duration_ms": 330773,
        "artists": [{"name": "Massive Attack"}],
        "album": {
            "name": "Mezzanine",
            "release_date": "1998-04-27",
            "artists": [{"name": "Massive Attack"}],
            "images": [{"url": "cover.jpg", "width": 640, "height": 640}],
        },
        "external_ids": {"isrc": "GBAAA9800456"},
    }
    values.update(overrides)
    return values


def test_is_missing_album_treats_placeholders_as_empty():
    assert is_missing_album(None)
    assert is_missing_album("")
    assert is_missing_album("Single")
    assert is_missing_album("unknown album")
    assert is_missing_album("  N/A ")
    assert not is_missing_album("Mezzanine")


def test_normalize_release_year_handles_spotify_dates():
    assert normalize_release_year("2013-05-20") == "2013"
    assert normalize_release_year("1998") == "1998"
    assert normalize_release_year("0000") is None
    assert normalize_release_year("") is None
    assert normalize_release_year(None) is None


def test_enrich_fills_album_year_cover_and_isrc(monkeypatch):
    track = _track()
    monkeypatch.setattr(
        enrichment.SpotifyCatalog,
        "search_tracks",
        lambda query, limit=20: [_candidate()],
    )

    assert MetadataEnricher.enrich(track) is True
    assert track.album == "Mezzanine"
    assert track.release_year == "1998"
    assert track.cover_url == "cover.jpg"
    assert track.isrc == "GBAAA9800456"
    assert track.artists == ["Massive Attack"]
    assert track.duration_seconds == 330.0


def test_enrich_does_not_overwrite_existing_fields(monkeypatch):
    track = _track(
        album="Existing Album",
        release_year="2001",
        isrc="OLDISRC",
        cover_url=None,
    )
    monkeypatch.setattr(
        enrichment.SpotifyCatalog,
        "search_tracks",
        lambda query, limit=20: [_candidate()],
    )

    assert MetadataEnricher.enrich(track) is True
    assert track.album == "Existing Album"
    assert track.release_year == "2001"
    assert track.isrc == "OLDISRC"
    assert track.cover_url == "cover.jpg"


def test_enrich_rejects_a_different_primary_artist(monkeypatch):
    track = _track()
    candidate = _candidate(artists=[{"name": "Portishead"}])
    monkeypatch.setattr(
        enrichment.SpotifyCatalog,
        "search_tracks",
        lambda query, limit=20: [candidate],
    )

    assert MetadataEnricher.enrich(track) is False
    assert track.album == "Single"


def test_enrich_rejects_a_duration_mismatch(monkeypatch):
    track = _track(duration_seconds=90.0)
    monkeypatch.setattr(
        enrichment.SpotifyCatalog,
        "search_tracks",
        lambda query, limit=20: [_candidate()],
    )

    assert MetadataEnricher.enrich(track) is False
    assert track.album == "Single"


def test_enrich_requires_live_qualifier_in_candidate(monkeypatch):
    track = _track(title="Teardrop (Live)")
    monkeypatch.setattr(
        enrichment.SpotifyCatalog,
        "search_tracks",
        lambda query, limit=20: [_candidate()],
    )

    assert MetadataEnricher.enrich(track) is False
    assert track.album == "Single"


def test_enrich_rejects_live_candidate_for_studio_track(monkeypatch):
    track = _track()
    candidate = _candidate(name="Teardrop (Live)")
    monkeypatch.setattr(
        enrichment.SpotifyCatalog,
        "search_tracks",
        lambda query, limit=20: [candidate],
    )

    assert MetadataEnricher.enrich(track) is False
    assert track.album == "Single"


def test_enrich_skips_tracks_that_already_came_from_spotify(monkeypatch):
    track = _track(source_provider="spotify")

    def fail(*args, **kwargs):
        raise AssertionError("Spotify should not be queried again")

    monkeypatch.setattr(enrichment.SpotifyCatalog, "search_tracks", fail)

    assert MetadataEnricher.enrich(track) is False


def test_enrich_can_be_disabled(monkeypatch):
    track = _track()

    def fail(*args, **kwargs):
        raise AssertionError("disabled enrichment must not query Spotify")

    monkeypatch.setattr(enrichment.SpotifyCatalog, "search_tracks", fail)

    assert MetadataEnricher.enrich(track, enabled=False) is False


def test_enrich_reuses_catalog_caches_for_repeated_queries(monkeypatch):
    SpotifyCatalog.reset()

    class FakeClient:
        def __init__(self):
            self.search_calls = 0
            self.track_calls = 0

        def search(self, query):
            self.search_calls += 1
            return {
                "tracks": {
                    "items": [
                        {
                            "id": "track-one",
                            "name": "Teardrop",
                            "duration_ms": 330773,
                            "artists": [{"name": "Massive Attack"}],
                            "album": {"name": "Mezzanine"},
                            "external_ids": {"isrc": ""},
                        }
                    ]
                }
            }

        def track(self, track_id):
            self.track_calls += 1
            return {
                "id": track_id,
                "name": "Teardrop",
                "album": {
                    "name": "Mezzanine",
                    "release_date": "1998-04-27",
                    "images": [
                        {"url": "cover.jpg", "width": 640, "height": 640}
                    ],
                },
                "external_ids": {"isrc": "GBAAA9800456"},
            }

    fake = FakeClient()
    monkeypatch.setattr(SpotifyCatalog, "_client", fake)
    monkeypatch.setattr(SpotifyCatalog, "MIN_INTERVAL", 0.0)
    try:
        for _ in range(2):
            track = _track()
            assert MetadataEnricher.enrich(track) is True
            assert track.album == "Mezzanine"
            assert track.release_year == "1998"
            assert track.cover_url == "cover.jpg"
            assert track.isrc == "GBAAA9800456"

        assert fake.search_calls == 1
        assert fake.track_calls == 1
    finally:
        SpotifyCatalog.reset()


def test_deep_false_ignores_year_only_gaps(monkeypatch):
    track = _track(
        album="Mezzanine",
        cover_url="cover.jpg",
        release_year=None,
        isrc=None,
    )
    calls = []

    def fake_search(query, limit=20):
        calls.append(query)
        return [_candidate()]

    monkeypatch.setattr(enrichment.SpotifyCatalog, "search_tracks", fake_search)

    assert MetadataEnricher.enrich(track, deep=False) is False
    assert calls == []

    assert MetadataEnricher.enrich(track, deep=True) is True
    assert len(calls) == 1
    assert track.release_year == "1998"


def test_enrich_ignores_placeholder_release_date(monkeypatch):
    track = _track()
    candidate = _candidate()
    candidate["album"]["release_date"] = "0000"
    monkeypatch.setattr(
        enrichment.SpotifyCatalog,
        "search_tracks",
        lambda query, limit=20: [candidate],
    )

    assert MetadataEnricher.enrich(track) is True
    assert track.album == "Mezzanine"
    assert track.release_year is None


def test_enrich_fetches_full_details_when_search_result_is_short(monkeypatch):
    track = _track()
    search_hit = {
        "id": "track-id",
        "name": "Teardrop",
        "duration_ms": 330773,
        "artists": [{"name": "Massive Attack"}],
        "album": {
            "id": "album-id",
            "name": "Mezzanine",
            "coverArt": {"sources": [{"url": "small.jpg"}]},
        },
        "external_ids": {"isrc": ""},
    }
    details = {
        "id": "track-id",
        "name": "Teardrop",
        "track_number": 3,
        "external_ids": {"isrc": "GBAAA9800456"},
        "album": {
            "name": "Mezzanine",
            "release_date": "1998-01-01",
            "images": [{"url": "cover.jpg", "width": 640, "height": 640}],
        },
    }
    monkeypatch.setattr(
        enrichment.SpotifyCatalog,
        "search_tracks",
        lambda query, limit=20: [search_hit],
    )
    monkeypatch.setattr(
        enrichment.SpotifyCatalog,
        "track_details",
        lambda track_id: details if track_id == "track-id" else {},
    )

    assert MetadataEnricher.enrich(track) is True
    assert track.album == "Mezzanine"
    assert track.release_year == "1998"
    assert track.cover_url == "cover.jpg"
    assert track.isrc == "GBAAA9800456"
    assert track.album_artist == "Massive Attack"


def test_enrich_uses_cached_details_for_spotify_search_hits(monkeypatch):
    track = _track(
        source_provider="spotify",
        source_id="track-id",
        album="Mezzanine",
        cover_url="cover.jpg",
        release_year=None,
    )
    details = {
        "name": "Teardrop",
        "album": {
            "name": "Mezzanine",
            "release_date": "1998-01-01",
            "images": [{"url": "cover.jpg", "width": 640, "height": 640}],
        },
    }
    monkeypatch.setattr(
        enrichment.SpotifyCatalog,
        "track_details",
        lambda track_id: details if track_id == "track-id" else {},
    )

    def fail(*args, **kwargs):
        raise AssertionError("an already-known Spotify track must not be searched")

    monkeypatch.setattr(enrichment.SpotifyCatalog, "search_tracks", fail)

    assert MetadataEnricher.enrich(track) is True
    assert track.release_year == "1998"
    assert track.album == "Mezzanine"


def test_enrich_failure_leaves_track_untouched(monkeypatch):
    track = _track()

    def fail(*args, **kwargs):
        raise RuntimeError("Spotify unavailable")

    monkeypatch.setattr(enrichment.SpotifyCatalog, "search_tracks", fail)

    assert MetadataEnricher.enrich(track) is False
    assert track.album == "Single"
    assert track.cover_url is None
