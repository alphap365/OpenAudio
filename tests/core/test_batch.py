import pytest

from openaudio.core.batch import read_batch_inputs


def test_reads_bom_comments_and_preserves_input_order(tmp_path):
    batch_file = tmp_path / "queue.txt"
    batch_file.write_text(
        "\ufeff# queue\n\nhttps://example.test/one\nArtist - Song\n",
        encoding="utf-8",
    )

    assert read_batch_inputs(batch_file) == [
        "https://example.test/one",
        "Artist - Song",
    ]


def test_rejects_empty_and_invalid_utf8_batch_files(tmp_path):
    batch_file = tmp_path / "queue.txt"
    batch_file.write_text("# no items\n", encoding="utf-8")
    with pytest.raises(ValueError, match="contains no"):
        read_batch_inputs(batch_file)

    batch_file.write_bytes(b"\xff")
    with pytest.raises(ValueError, match="Could not read"):
        read_batch_inputs(batch_file)
