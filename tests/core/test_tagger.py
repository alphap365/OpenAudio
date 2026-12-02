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
