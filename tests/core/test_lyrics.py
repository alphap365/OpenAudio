from openaudio.core.lyrics import LyricsFetcher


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
