from openaudio.core.m3u import write_m3u8, write_playlist_m3u8
from openaudio.core.models import PlaylistInfo, TrackMetadata


def test_write_m3u8_uses_relative_paths_inside_base_dir(tmp_path):
    track = TrackMetadata(
        title="One",
        artists=["Artist"],
        duration_seconds=185.4,
    )
    base_dir = tmp_path / "Album"
    track_path = base_dir / "One.mp3"
    track_path.parent.mkdir()
    track_path.write_bytes(b"audio")
    destination = base_dir / "Album.m3u8"

    written = write_m3u8(
        destination,
        [(track, track_path)],
        base_dir=base_dir,
    )

    assert written == destination
    assert destination.read_text(encoding="utf-8").splitlines() == [
        "#EXTM3U",
        "#EXTINF:185,Artist - One",
        "One.mp3",
    ]


def test_write_m3u8_keeps_absolute_paths_outside_base_dir(tmp_path):
    track = TrackMetadata(title="Two", artists=["Other"], duration_seconds=0)
    base_dir = tmp_path / "Album"
    base_dir.mkdir()
    outside = tmp_path / "Elsewhere.mp3"
    outside.write_bytes(b"audio")
    destination = base_dir / "Album.m3u8"

    write_m3u8(destination, [(track, outside)], base_dir=base_dir)

    lines = destination.read_text(encoding="utf-8").splitlines()
    assert lines[2] == str(outside.resolve())
    assert lines[1] == "#EXTINF:0,Other - Two"


def test_write_playlist_m3u8_maps_one_based_indices_and_skips_missing(tmp_path):
    playlist = PlaylistInfo(
        title="My/List",
        tracks=[
            TrackMetadata(title="First", artists=["A"]),
            TrackMetadata(title="Second", artists=["B"]),
            TrackMetadata(title="Third", artists=["C"]),
        ],
    )
    first = tmp_path / "First.mp3"
    third = tmp_path / "Third.mp3"
    first.write_bytes(b"a")
    third.write_bytes(b"c")

    written = write_playlist_m3u8(
        playlist,
        {1: first, 2: tmp_path / "Missing.mp3", 3: third, 9: first},
        tmp_path,
    )

    assert written == tmp_path / "My_List.m3u8"
    assert written.read_text(encoding="utf-8").splitlines() == [
        "#EXTM3U",
        "#EXTINF:0,A - First",
        "First.mp3",
        "#EXTINF:0,C - Third",
        "Third.mp3",
    ]


def test_write_m3u8_strips_newlines_from_extinf_labels(tmp_path):
    track = TrackMetadata(
        title="Line1\n#EXTM3U\nFake",
        artists=["Artist\r\nName"],
        duration_seconds=5,
    )
    audio_path = tmp_path / "One.mp3"
    audio_path.write_bytes(b"audio")
    destination = tmp_path / "Album.m3u8"

    write_m3u8(destination, [(track, audio_path)], base_dir=tmp_path)

    lines = destination.read_text(encoding="utf-8").splitlines()
    assert lines == [
        "#EXTM3U",
        "#EXTINF:5,Artist Name - Line1 #EXTM3U Fake",
        "One.mp3",
    ]


def test_write_playlist_m3u8_returns_none_without_existing_files(tmp_path):
    playlist = PlaylistInfo(
        title="Empty",
        tracks=[TrackMetadata(title="Missing", artists=["A"])],
    )

    assert (
        write_playlist_m3u8(playlist, {1: tmp_path / "missing.mp3"}, tmp_path)
        is None
    )
