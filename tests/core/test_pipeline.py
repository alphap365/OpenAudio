from pathlib import Path

import pytest

from openaudio.core.archive import DownloadArchive, clear_archive_cache
from openaudio.core.downloader import AudioDownloader
from openaudio.core.models import (
    DownloadOptions,
    PlaylistInfo,
    TrackMetadata,
    TrackStatus,
)
from openaudio.core.pipeline import DownloadFailedError, DownloadPipeline
from openaudio.core.sequencer import FilenameCollisionCoordinator


def test_resolve_search_query_prefers_ytmusic(monkeypatch):
    expected = PlaylistInfo(
        title="Blinding Lights",
        author="The Weeknd",
        tracks=[
            TrackMetadata(
                title="Blinding Lights",
                artists=["The Weeknd"],
                source_provider="ytmusic",
            )
        ],
        source_type="ytmusic",
    )

    class FakeResolver:
        def resolve_track(self, query):
            assert query == "The Weeknd Blinding Lights"
            return expected

    monkeypatch.setattr(
        "openaudio.core.pipeline.YTMusicResolver",
        lambda: FakeResolver(),
    )
    monkeypatch.setattr(
        "openaudio.core.pipeline.yt_dlp.YoutubeDL",
        lambda *args, **kwargs: (_ for _ in ()).throw(
            AssertionError("yt-dlp fallback should not be called")
        ),
    )

    result = DownloadPipeline._resolve_search_query("The Weeknd Blinding Lights")

    assert result is expected
    assert result.source_type == "ytmusic"


def test_resolve_search_query_falls_back_to_yt_dlp(monkeypatch):
    extractor_options = []

    class FailingResolver:
        def resolve_track(self, query):
            raise RuntimeError("YTMusic unavailable")

    class FakeYDL:
        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, tb):
            return False

        def extract_info(self, query, download=False):
            assert query == "ytsearch1:Artist Track"
            return {
                "entries": [
                    {
                        "id": "fallback-id",
                        "title": "Artist - Track",
                        "uploader": "Artist",
                        "duration": 180,
                        "thumbnail": "thumb",
                        "url": "https://www.youtube.com/watch?v=fallback-id",
                    }
                ]
            }

    monkeypatch.setattr(
        "openaudio.core.pipeline.YTMusicResolver",
        lambda: FailingResolver(),
    )
    monkeypatch.setattr(
        "openaudio.core.pipeline.SpotifyExtractor.search_track",
        lambda *args, **kwargs: (_ for _ in ()).throw(
            RuntimeError("Spotify unavailable")
        ),
    )

    def fake_youtube_dl(options, **kwargs):
        extractor_options.append(options)
        return FakeYDL()

    monkeypatch.setattr(
        "openaudio.core.pipeline.yt_dlp.YoutubeDL",
        fake_youtube_dl,
    )

    result = DownloadPipeline._resolve_search_query("Artist Track")

    assert result.source_type == "search"
    assert result.tracks[0].title == "Track"
    assert result.tracks[0].artists == ["Artist"]
    assert result.tracks[0].youtube_id == "fallback-id"
    player_profile = extractor_options[0]["extractor_args"]["youtube"]["player_client"]
    assert player_profile[0] != "web"
    assert player_profile[-1] == "web"


def test_resolve_input_keeps_explicit_youtube_path(monkeypatch):
    expected = PlaylistInfo(
        title="Explicit Video",
        author="Artist",
        tracks=[TrackMetadata(title="Explicit Video", artists=["Artist"])],
        source_type="youtube",
    )

    monkeypatch.setattr(
        "openaudio.core.pipeline.YouTubeExtractor.get_metadata",
        lambda query: expected,
    )
    monkeypatch.setattr(
        "openaudio.core.pipeline.YTMusicResolver",
        lambda: (_ for _ in ()).throw(
            AssertionError("YTMusic must not replace explicit URL resolution")
        ),
    )

    result = DownloadPipeline.resolve_input(
        "https://www.youtube.com/watch?v=abcdefghijk"
    )

    assert result is expected


def test_auto_search_falls_back_to_spotify_before_ytdlp(monkeypatch):
    expected = PlaylistInfo(title="spotify", source_type="spotify_search")

    def fail_ytmusic(query, limit=None):
        raise RuntimeError("YTMusic unavailable")

    def fail_ytdlp(query, limit=None):
        raise AssertionError("yt-dlp must not run when Spotify works")

    monkeypatch.setattr(DownloadPipeline, "_search_ytmusic_tracks", fail_ytmusic)
    monkeypatch.setattr(
        DownloadPipeline, "_search_spotify_tracks", lambda q, limit=None: expected
    )
    monkeypatch.setattr(DownloadPipeline, "_search_ytdlp_tracks", fail_ytdlp)

    assert (
        DownloadPipeline._resolve_search_query("query", search_source="auto")
        is expected
    )


def test_spotify_search_mode_skips_ytmusic(monkeypatch):
    expected = PlaylistInfo(title="spotify", source_type="spotify_search")

    def fail_ytmusic(query, limit=None):
        raise AssertionError("Spotify mode must not call YTMusic")

    monkeypatch.setattr(DownloadPipeline, "_search_ytmusic_tracks", fail_ytmusic)
    monkeypatch.setattr(
        DownloadPipeline, "_search_spotify_tracks", lambda q, limit=None: expected
    )

    assert (
        DownloadPipeline._resolve_search_query("query", search_source="spotify")
        is expected
    )


def test_ytmusic_search_mode_skips_spotify(monkeypatch):
    expected = PlaylistInfo(title="ytmusic", source_type="ytmusic")

    def fail_spotify(query, limit=None):
        raise AssertionError("YTMusic mode must not call Spotify")

    monkeypatch.setattr(DownloadPipeline, "_search_spotify_tracks", fail_spotify)
    monkeypatch.setattr(
        DownloadPipeline, "_search_ytmusic_tracks", lambda q, limit=None: expected
    )

    assert (
        DownloadPipeline._resolve_search_query("query", search_source="ytmusic")
        is expected
    )


def test_process_track_normalizes_a_single_pending_search_result(monkeypatch):
    track = TrackMetadata(
        title="Teardrop",
        artists=["Massive Attack"],
        track_number=3,
        total_tracks=10,
        source_provider="ytmusic",
    )

    def fail_enrich(target, **kwargs):
        assert target.track_number == 1
        assert target.total_tracks == 1
        raise RuntimeError("stop after normalization")

    monkeypatch.setattr("openaudio.core.pipeline.MetadataEnricher.enrich", fail_enrich)

    with pytest.raises(RuntimeError, match="stop after normalization"):
        DownloadPipeline.process_track(
            track, DownloadOptions(), total_tracks=1, index=1
        )


def test_resolve_input_forwards_search_source(monkeypatch):
    expected = PlaylistInfo(title="query")
    calls = []

    def fake_resolve(cls, query, search_source="auto"):
        calls.append(search_source)
        return expected

    monkeypatch.setattr(
        DownloadPipeline, "_resolve_search_query", classmethod(fake_resolve)
    )

    result = DownloadPipeline.resolve_input("some song", search_source="spotify")

    assert result is expected
    assert calls == ["spotify"]


def test_process_track_duplicates_same_title_when_user_chooses_duplicate(
    monkeypatch, tmp_path
):
    options = DownloadOptions(
        output_dir=tmp_path,
        fetch_lyrics=False,
        embed_cover=False,
        fill_missing_metadata=False,
    )
    tracks = [
        TrackMetadata(
            title="Track",
            artists=[artist],
            source_provider="youtube",
            youtube_url=f"https://www.youtube.com/watch?v={video_id}",
        )
        for artist, video_id in (
            ("First Artist", "first1234567"),
            ("Second Artist", "second12345"),
        )
    ]

    def fake_download(cls, track, dest_path, options, **kwargs):
        dest_path.write_bytes(b"a" * 100_001)
        return dest_path

    monkeypatch.setattr(
        "openaudio.core.pipeline.AudioDownloader.download_audio",
        classmethod(fake_download),
    )
    monkeypatch.setattr(
        "openaudio.core.pipeline.AudioTagger.tag_file",
        lambda *args, **kwargs: True,
    )
    monkeypatch.setattr(
        "openaudio.core.pipeline.MetadataEnricher.enrich",
        lambda *args, **kwargs: False,
    )
    coordinator = FilenameCollisionCoordinator()
    prompted_replace_options = []

    def ask(path, allow_replace):
        prompted_replace_options.append(allow_replace)
        return "duplicate"

    destinations = [
        DownloadPipeline.process_track(
            track,
            options,
            total_tracks=2,
            index=index,
            collision_coordinator=coordinator,
            collision_prompt=ask,
        )
        for index, track in enumerate(tracks, 1)
    ]

    assert [path.name for path in destinations] == [
        "Track.mp3",
        "Track (2).mp3",
    ]
    assert all(path.exists() for path in destinations)
    assert prompted_replace_options == [False]


def test_process_track_replaces_existing_file_when_user_chooses_replace(
    monkeypatch, tmp_path
):
    options = DownloadOptions(
        output_dir=tmp_path,
        overwrite=True,
        fetch_lyrics=False,
        embed_cover=False,
        fill_missing_metadata=False,
    )
    track = TrackMetadata(
        title="Track",
        artists=["Artist"],
        source_provider="youtube",
        youtube_url="https://www.youtube.com/watch?v=track1234567",
    )
    destination = tmp_path / "Track.mp3"
    destination.write_bytes(b"old audio" * 12_000)

    def fake_download(cls, track, dest_path, options, **kwargs):
        assert dest_path == destination
        dest_path.write_bytes(b"replacement audio" * 8_000)
        return dest_path

    monkeypatch.setattr(
        "openaudio.core.pipeline.AudioDownloader.download_audio",
        classmethod(fake_download),
    )
    monkeypatch.setattr(
        "openaudio.core.pipeline.AudioTagger.tag_file",
        lambda *args, **kwargs: True,
    )
    monkeypatch.setattr(
        "openaudio.core.pipeline.MetadataEnricher.enrich",
        lambda *args, **kwargs: False,
    )
    prompt_calls = []

    result = DownloadPipeline.process_track(
        track,
        options,
        collision_coordinator=FilenameCollisionCoordinator(),
        collision_prompt=lambda path, allow_replace: (
            prompt_calls.append((path, allow_replace)) or "replace"
        ),
    )

    assert result == destination
    assert prompt_calls == [(destination, True)]
    assert destination.read_bytes().startswith(b"replacement audio")


def test_process_track_failed_download_releases_reserved_filename(
    monkeypatch, tmp_path
):
    options = DownloadOptions(
        output_dir=tmp_path,
        fetch_lyrics=False,
        embed_cover=False,
        fill_missing_metadata=False,
    )
    track = TrackMetadata(
        title="Track",
        artists=["Artist"],
        source_provider="youtube",
        youtube_url="https://www.youtube.com/watch?v=track1234567",
    )
    attempts = []

    def fake_download(cls, track, dest_path, options, **kwargs):
        attempts.append(dest_path)
        if len(attempts) == 1:
            raise RuntimeError("network unavailable")
        dest_path.write_bytes(b"a" * 100_001)
        return dest_path

    monkeypatch.setattr(
        "openaudio.core.pipeline.AudioDownloader.download_audio",
        classmethod(fake_download),
    )
    monkeypatch.setattr(
        "openaudio.core.pipeline.AudioTagger.tag_file",
        lambda *args, **kwargs: True,
    )
    monkeypatch.setattr(
        "openaudio.core.pipeline.MetadataEnricher.enrich",
        lambda *args, **kwargs: False,
    )
    monkeypatch.setattr(
        "openaudio.core.pipeline.AudioMatcher.get_fallback_candidates",
        classmethod(lambda cls, track, exclude_ids=None, cookie_file=None: []),
    )
    prompt_calls = []
    coordinator = FilenameCollisionCoordinator()

    with pytest.raises(RuntimeError, match="network unavailable"):
        DownloadPipeline.process_track(
            track,
            options,
            collision_coordinator=coordinator,
            collision_prompt=lambda path, allow_replace: (
                prompt_calls.append(path) or "skip"
            ),
        )

    result = DownloadPipeline.process_track(
        track,
        options,
        collision_coordinator=coordinator,
        collision_prompt=lambda path, allow_replace: (
            prompt_calls.append(path) or "skip"
        ),
    )

    assert result == tmp_path / "Track.mp3"
    # The first attempt released its reservation and the next process_track
    # run claimed the same filename cleanly.
    assert prompt_calls == []
    assert attempts == [result, result]


@pytest.mark.parametrize(
    "first_error",
    ["Video unavailable", "network unavailable"],
)
def test_process_track_discovers_fallback_after_candidate_failure(
    monkeypatch, tmp_path, first_error
):
    options = DownloadOptions(
        output_dir=tmp_path,
        fetch_lyrics=False,
        embed_cover=False,
        fill_missing_metadata=False,
    )
    bad = "https://www.youtube.com/watch?v=bad12345678"
    good = "https://www.youtube.com/watch?v=good1234567"
    track = TrackMetadata(
        title="Track",
        artists=["Artist"],
        source_provider="youtube",
        youtube_url=bad,
        youtube_id="bad12345678",
    )
    fallback_calls = []
    attempts = []

    monkeypatch.setattr(
        "openaudio.core.pipeline.AudioMatcher.get_ranked_candidates",
        classmethod(lambda cls, target, cookie_file=None: [(bad, 100.0)]),
    )

    def fake_fallback(cls, target, exclude_ids=None, cookie_file=None):
        fallback_calls.append(set(exclude_ids or set()))
        return [(good, 90.0)]

    monkeypatch.setattr(
        "openaudio.core.pipeline.AudioMatcher.get_fallback_candidates",
        classmethod(fake_fallback),
    )

    def fake_download(cls, target, dest_path, opts, stream_url=None, **kwargs):
        attempts.append(stream_url)
        if stream_url == bad:
            raise RuntimeError(first_error)
        dest_path.write_bytes(b"a" * (AudioDownloader.MIN_VALID_FILE_SIZE + 1))
        return dest_path

    monkeypatch.setattr(
        "openaudio.core.pipeline.AudioDownloader.download_audio",
        classmethod(fake_download),
    )
    monkeypatch.setattr(
        "openaudio.core.pipeline.MetadataEnricher.enrich",
        lambda *args, **kwargs: False,
    )
    monkeypatch.setattr(
        "openaudio.core.pipeline.AudioTagger.tag_file",
        lambda *args, **kwargs: True,
    )

    result = DownloadPipeline.process_track(track, options)

    assert result.exists()
    assert attempts == [bad, good]
    assert fallback_calls == [{"bad12345678"}]
    assert track.youtube_url == good
    assert track.youtube_id == "good1234567"


def test_process_track_records_all_attempts_when_download_fails(monkeypatch, tmp_path):
    options = DownloadOptions(
        output_dir=tmp_path,
        fetch_lyrics=False,
        embed_cover=False,
        fill_missing_metadata=False,
    )
    bad = "https://www.youtube.com/watch?v=bad12345678"
    also_bad = "https://www.youtube.com/watch?v=bad22345678"
    track = TrackMetadata(title="Track", artists=["Artist"])

    monkeypatch.setattr(
        "openaudio.core.pipeline.AudioMatcher.get_ranked_candidates",
        classmethod(
            lambda cls, target, cookie_file=None: [(bad, 100.0), (also_bad, 90.0)]
        ),
    )
    monkeypatch.setattr(
        "openaudio.core.pipeline.AudioMatcher.get_fallback_candidates",
        classmethod(lambda cls, target, exclude_ids=None, cookie_file=None: []),
    )

    def fail_download(cls, target, dest_path, opts, stream_url=None, **kwargs):
        raise RuntimeError(f"{stream_url} unavailable")

    monkeypatch.setattr(
        "openaudio.core.pipeline.AudioDownloader.download_audio",
        classmethod(fail_download),
    )
    monkeypatch.setattr(
        "openaudio.core.pipeline.MetadataEnricher.enrich",
        lambda *args, **kwargs: False,
    )

    with pytest.raises(DownloadFailedError) as exc_info:
        DownloadPipeline.process_track(track, options)

    assert [url for url, _ in exc_info.value.attempts] == [bad, also_bad]
    assert "unavailable" in str(exc_info.value)


def test_process_track_saves_lrc_when_enabled(monkeypatch, tmp_path):
    options = DownloadOptions(
        output_dir=tmp_path,
        fetch_lyrics=True,
        save_lrc=True,
        embed_cover=False,
        fill_missing_metadata=False,
    )
    track = TrackMetadata(
        title="Track",
        artists=["Artist"],
        source_provider="youtube",
        youtube_url="https://www.youtube.com/watch?v=track1234567",
    )
    synced = "[00:01.00]hello\n[00:03.00]world"

    def fake_download(cls, track, dest_path, options, **kwargs):
        dest_path.write_bytes(b"a" * 100_001)
        return dest_path

    monkeypatch.setattr(
        "openaudio.core.pipeline.AudioDownloader.download_audio",
        classmethod(fake_download),
    )
    monkeypatch.setattr(
        "openaudio.core.pipeline.AudioTagger.tag_file",
        lambda *args, **kwargs: True,
    )
    monkeypatch.setattr(
        "openaudio.core.pipeline.MetadataEnricher.enrich",
        lambda *args, **kwargs: False,
    )
    monkeypatch.setattr(
        "openaudio.core.pipeline.LyricsFetcher.fetch_lyrics",
        classmethod(lambda cls, track: ("hello world", synced)),
    )

    result = DownloadPipeline.process_track(track, options)

    assert result == tmp_path / "Track.mp3"
    lrc_path = tmp_path / "Track.lrc"
    assert lrc_path.exists()
    assert lrc_path.read_text(encoding="utf-8") == synced


def test_process_track_does_not_save_lrc_when_disabled(monkeypatch, tmp_path):
    options = DownloadOptions(
        output_dir=tmp_path,
        fetch_lyrics=True,
        save_lrc=False,
        embed_cover=False,
        fill_missing_metadata=False,
    )
    track = TrackMetadata(
        title="Track",
        artists=["Artist"],
        source_provider="youtube",
        youtube_url="https://www.youtube.com/watch?v=track1234567",
    )

    def fake_download(cls, track, dest_path, options, **kwargs):
        dest_path.write_bytes(b"a" * 100_001)
        return dest_path

    monkeypatch.setattr(
        "openaudio.core.pipeline.AudioDownloader.download_audio",
        classmethod(fake_download),
    )
    monkeypatch.setattr(
        "openaudio.core.pipeline.AudioTagger.tag_file",
        lambda *args, **kwargs: True,
    )
    monkeypatch.setattr(
        "openaudio.core.pipeline.MetadataEnricher.enrich",
        lambda *args, **kwargs: False,
    )
    monkeypatch.setattr(
        "openaudio.core.pipeline.LyricsFetcher.fetch_lyrics",
        classmethod(lambda cls, track: ("hello world", "[00:01.00]hello")),
    )

    DownloadPipeline.process_track(track, options)

    assert not (tmp_path / "Track.lrc").exists()


def test_process_track_skip_collision_does_not_download(monkeypatch, tmp_path):
    options = DownloadOptions(
        output_dir=tmp_path,
        fetch_lyrics=False,
        embed_cover=False,
        fill_missing_metadata=False,
    )
    track = TrackMetadata(title="Track", artists=["Artist"])
    destination = tmp_path / "Track.mp3"
    destination.write_bytes(b"a" * 100_001)
    statuses = []

    def fail_download(*args, **kwargs):
        raise AssertionError("a skipped track must not download")

    monkeypatch.setattr(
        "openaudio.core.pipeline.AudioDownloader.download_audio",
        fail_download,
    )
    result = DownloadPipeline.process_track(
        track,
        options,
        collision_coordinator=FilenameCollisionCoordinator(),
        collision_prompt=lambda path, allow_replace: "skip",
        progress_callback=lambda progress: statuses.append(progress.status),
    )

    assert result == destination
    assert statuses == [TrackStatus.SKIPPED]


def test_process_track_skips_archived_track_without_downloading(monkeypatch, tmp_path):
    clear_archive_cache()
    archive_path = tmp_path / "archive.txt"
    track = TrackMetadata(
        title="Track",
        artists=["Artist"],
        source_provider="spotify",
        source_id="archived-id",
    )
    DownloadArchive(archive_path).add(track)
    options = DownloadOptions(
        output_dir=tmp_path,
        archive_file=archive_path,
        fetch_lyrics=False,
        embed_cover=False,
        fill_missing_metadata=False,
    )
    statuses = []

    monkeypatch.setattr(
        "openaudio.core.pipeline.MetadataEnricher.enrich",
        lambda *args, **kwargs: False,
    )

    def fail_download(*args, **kwargs):
        raise AssertionError("archived track must not download")

    monkeypatch.setattr(
        "openaudio.core.pipeline.AudioDownloader.download_audio",
        fail_download,
    )

    result = DownloadPipeline.process_track(
        track,
        options,
        progress_callback=lambda progress: statuses.append(progress.status),
    )

    assert result == tmp_path / "Track.mp3"
    assert statuses == [TrackStatus.SKIPPED]


def test_process_track_records_success_in_archive(monkeypatch, tmp_path):
    clear_archive_cache()
    archive_path = tmp_path / "nested" / "archive.txt"
    track = TrackMetadata(
        title="Track",
        artists=["Artist"],
        source_provider="spotify",
        source_id="fresh-id",
    )
    options = DownloadOptions(
        output_dir=tmp_path,
        archive_file=archive_path,
        fetch_lyrics=False,
        embed_cover=False,
        fill_missing_metadata=False,
    )

    def fake_download(cls, track, dest_path, options, **kwargs):
        dest_path.write_bytes(b"a" * 100_001)
        return dest_path

    monkeypatch.setattr(
        "openaudio.core.pipeline.AudioDownloader.download_audio",
        classmethod(fake_download),
    )
    monkeypatch.setattr(
        "openaudio.core.pipeline.AudioTagger.tag_file",
        lambda *args, **kwargs: True,
    )
    monkeypatch.setattr(
        "openaudio.core.pipeline.MetadataEnricher.enrich",
        lambda *args, **kwargs: False,
    )

    result = DownloadPipeline.process_track(track, options)

    assert result.exists()
    assert archive_path.read_text(encoding="utf-8").strip() == "spotify:fresh-id"


def test_process_track_forwards_cookie_file_to_matcher(monkeypatch, tmp_path):
    clear_archive_cache()
    track = TrackMetadata(title="Track", artists=["Artist"])
    options = DownloadOptions(
        output_dir=tmp_path,
        cookie_file=tmp_path / "cookies.txt",
        fetch_lyrics=False,
        embed_cover=False,
        fill_missing_metadata=False,
    )
    calls = []

    def fake_candidates(cls, target, cookie_file=None):
        calls.append(cookie_file)
        return [("https://www.youtube.com/watch?v=abc12345678", 100.0)]

    def fake_download(cls, track, dest_path, options, **kwargs):
        dest_path.write_bytes(b"a" * 100_001)
        return dest_path

    monkeypatch.setattr(
        "openaudio.core.pipeline.MetadataEnricher.enrich",
        lambda *args, **kwargs: False,
    )
    monkeypatch.setattr(
        "openaudio.core.pipeline.AudioMatcher.get_ranked_candidates",
        classmethod(fake_candidates),
    )
    monkeypatch.setattr(
        "openaudio.core.pipeline.AudioDownloader.download_audio",
        classmethod(fake_download),
    )
    monkeypatch.setattr(
        "openaudio.core.pipeline.AudioTagger.tag_file",
        lambda *args, **kwargs: True,
    )

    DownloadPipeline.process_track(track, options)

    assert calls == [options.cookie_file]


def test_process_track_prefetches_remaining_candidates_when_enabled(
    monkeypatch, tmp_path
):
    options = DownloadOptions(
        output_dir=tmp_path,
        fetch_lyrics=False,
        embed_cover=False,
        fill_missing_metadata=False,
        prefetch_candidates=True,
        cookie_file=Path("cookies.txt"),
    )
    first = "https://www.youtube.com/watch?v=first123456"
    second = "https://www.youtube.com/watch?v=second12345"
    third = "https://www.youtube.com/watch?v=third1234567"
    track = TrackMetadata(title="Track", artists=["Artist"])
    prefetch_events = []

    class FakePrefetcher:
        def __init__(self, resolver=None, **kwargs):
            prefetch_events.append(("init", kwargs.get("max_pending")))

        def submit(self, url, *, cookie_file=None):
            prefetch_events.append(("submit", url, cookie_file))
            return True

        def close(self, *, wait=True, timeout=None):
            prefetch_events.append(("close", wait))

    monkeypatch.setattr("openaudio.core.pipeline.CandidatePrefetcher", FakePrefetcher)
    monkeypatch.setattr(
        "openaudio.core.pipeline.AudioMatcher.get_ranked_candidates",
        classmethod(
            lambda cls, target, cookie_file=None: [
                (first, 100.0),
                (second, 90.0),
                (third, 80.0),
            ]
        ),
    )

    def fake_download(cls, target, dest_path, opts, **kwargs):
        dest_path.write_bytes(b"a" * (AudioDownloader.MIN_VALID_FILE_SIZE + 1))
        return dest_path

    monkeypatch.setattr(
        "openaudio.core.pipeline.AudioDownloader.download_audio",
        classmethod(fake_download),
    )
    monkeypatch.setattr(
        "openaudio.core.pipeline.MetadataEnricher.enrich",
        lambda *args, **kwargs: False,
    )
    monkeypatch.setattr(
        "openaudio.core.pipeline.AudioTagger.tag_file",
        lambda *args, **kwargs: True,
    )

    DownloadPipeline.process_track(track, options)

    assert prefetch_events == [
        ("init", 2),
        ("submit", second, options.cookie_file),
        ("submit", third, options.cookie_file),
        ("close", False),
    ]


def test_resolve_input_forwards_cookie_to_youtube_and_search(monkeypatch):
    expected = PlaylistInfo(title="Track")
    calls = []

    def fake_get_metadata(url, cookie_file=None):
        calls.append(("youtube", url, cookie_file))
        return expected

    def fake_resolve(cls, query, search_source="auto", cookie_file=None):
        calls.append(("search", query, cookie_file))
        return expected

    monkeypatch.setattr(
        "openaudio.core.pipeline.YouTubeExtractor.get_metadata",
        fake_get_metadata,
    )
    monkeypatch.setattr(
        DownloadPipeline, "_resolve_search_query", classmethod(fake_resolve)
    )

    cookies = Path("cookies.txt")
    assert (
        DownloadPipeline.resolve_input(
            "https://www.youtube.com/watch?v=abcdefghijk", cookie_file=cookies
        )
        is expected
    )
    assert (
        DownloadPipeline.resolve_input("Artist Track", cookie_file=cookies) is expected
    )
    assert calls == [
        ("youtube", "https://www.youtube.com/watch?v=abcdefghijk", cookies),
        ("search", "Artist Track", cookies),
    ]


def test_search_fallback_passes_cookie_file_to_ytdlp(monkeypatch):
    extractor_options = []

    class FakeYDL:
        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, tb):
            return False

        def extract_info(self, query, download=False):
            return {
                "entries": [
                    {
                        "id": "id",
                        "title": "Artist - Track",
                        "uploader": "Artist",
                        "duration": 180,
                        "thumbnail": "thumb",
                        "url": "https://www.youtube.com/watch?v=id",
                    }
                ]
            }

    def fake_youtube_dl(options, **kwargs):
        extractor_options.append(options)
        return FakeYDL()

    monkeypatch.setattr(
        "openaudio.core.pipeline.YTMusicResolver",
        lambda: (_ for _ in ()).throw(RuntimeError("unavailable")),
    )
    monkeypatch.setattr(
        "openaudio.core.pipeline.SpotifyExtractor.search_track",
        lambda *args, **kwargs: (_ for _ in ()).throw(RuntimeError("unavailable")),
    )
    monkeypatch.setattr(
        "openaudio.core.pipeline.yt_dlp.YoutubeDL",
        fake_youtube_dl,
    )

    result = DownloadPipeline._resolve_search_query(
        "Artist Track", cookie_file="cookies.txt"
    )

    assert result.tracks[0].title == "Track"
    assert extractor_options[0]["cookiefile"] == str(Path("cookies.txt").expanduser())
