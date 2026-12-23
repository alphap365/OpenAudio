from openaudio.core.models import TrackMetadata
from openaudio.core.tagger import AudioTagger


def test_tag_file_dispatches_ogg_to_ogg_vorbis(monkeypatch, tmp_path):
    path = tmp_path / "song.ogg"
    path.write_bytes(b"not needed by the mocked tagger")
    track = TrackMetadata(title="Song", artists=["Artist"])
    called = []

    monkeypatch.setattr(
        AudioTagger,
        "_fetch_artwork",
        classmethod(lambda cls, url: (None, "image/jpeg")),
    )
    monkeypatch.setattr(
        AudioTagger,
        "_tag_ogg",
        classmethod(
            lambda cls, file_path, metadata, art, mime, lyrics: called.append(
                file_path
            )
        ),
    )

    assert AudioTagger.tag_file(path, track, embed_cover=False) is True
    assert called == [path]


def test_tag_file_rejects_unsupported_extension(monkeypatch, tmp_path):
    path = tmp_path / "song.txt"
    path.write_bytes(b"not audio")
    track = TrackMetadata(title="Song", artists=["Artist"])

    monkeypatch.setattr(
        AudioTagger,
        "_fetch_artwork",
        classmethod(lambda cls, url: (None, "image/jpeg")),
    )

    assert AudioTagger.tag_file(path, track, embed_cover=False) is False


def test_tag_file_returns_false_when_mutagen_tags_raise(monkeypatch, tmp_path):
    path = tmp_path / "song.flac"
    path.write_bytes(b"not a valid flac")
    track = TrackMetadata(title="Song", artists=["Artist"])

    monkeypatch.setattr(
        AudioTagger,
        "_fetch_artwork",
        classmethod(lambda cls, url: (None, "image/jpeg")),
    )
    monkeypatch.setattr(
        AudioTagger,
        "_tag_flac",
        classmethod(
            lambda cls, file_path, metadata, art, mime, lyrics: (_ for _ in ()).throw(
                RuntimeError("bad tags")
            )
        ),
    )

    assert AudioTagger.tag_file(path, track, embed_cover=False) is False


def test_fill_missing_metadata_preserves_existing_tags_and_artwork(monkeypatch, tmp_path):
    path = tmp_path / "song.mp3"
    path.write_bytes(b"audio")
    tags = {
        "title": ["Original title"],
        "album": [],
        "artist": [],
        "picture": [b"existing artwork"],
        "custom": ["keep"],
    }

    class FakeAudio:
        def __init__(self):
            self.tags = tags
            self.saved = False

        def save(self):
            self.saved = True

    audio = FakeAudio()
    monkeypatch.setattr("openaudio.core.tagger.MutagenFile", lambda *_args, **_kwargs: audio)
    track = TrackMetadata(
        title="Enriched title",
        artists=["Artist"],
        album="Album",
        release_year="2024",
    )

    changed = AudioTagger.fill_missing_metadata(path, track)

    assert "title" not in changed
    assert {"artist", "album", "albumartist", "date", "tracknumber"}.issubset(changed)
    assert tags["title"] == ["Original title"]
    assert tags["album"] == ["Album"]
    assert tags["picture"] == [b"existing artwork"]
    assert tags["custom"] == ["keep"]
    assert audio.saved


def test_tag_m4a_freeform_isrc_uses_bytes(monkeypatch, tmp_path):
    path = tmp_path / "song.m4a"
    path.write_bytes(b"audio")
    instances = []

    class FakeMP4(dict):
        def __init__(self, file_path):
            super().__init__()
            instances.append(self)

        def save(self):
            pass

    monkeypatch.setattr("openaudio.core.tagger.MP4", FakeMP4)
    track = TrackMetadata(
        title="Song",
        artists=["Artist"],
        isrc="USABC1234567",
    )

    AudioTagger._tag_m4a(path, track, None, "image/jpeg", None)

    assert instances[0]["----:com.apple.iTunes:ISRC"] == [b"USABC1234567"]
