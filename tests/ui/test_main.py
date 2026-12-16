import importlib
import sys
from types import SimpleNamespace

import pytest

from openaudio.main import normalize_quality, parse_args

main_module = importlib.import_module("openaudio.main")


def test_normalize_quality_accepts_common_aliases():
    assert normalize_quality(" 256 ") == "256k"
    assert normalize_quality("lossless") == "best"
    assert normalize_quality(None) is None


def test_parse_args_reads_search_format_and_bitrate(monkeypatch):
    monkeypatch.setattr(
        sys,
        "argv",
        ["openaudio", "--search", "Artist Song", "--format", "flac", "--quality", "192k"],
    )

    args = parse_args()

    assert args.search == "Artist Song"
    assert args.format == "flac"
    assert args.bitrate == "192k"


def test_parse_args_reads_stream_mode(monkeypatch):
    monkeypatch.setattr(
        sys,
        "argv",
        ["openaudio", "--stream", "Artist Song"],
    )

    args = parse_args()

    assert args.stream is True
    assert args.url_or_query == "Artist Song"


def test_parse_args_leaves_unspecified_overrides_unset(monkeypatch):
    monkeypatch.setattr(sys, "argv", ["openaudio", "Artist Song"])

    args = parse_args()

    assert args.overwrite is None
    assert args.fetch_lyrics is None
    assert args.save_lrc is None
    assert args.output_dir is None


def test_interactive_flag_opens_full_tui_in_termux(monkeypatch):
    started = []
    monkeypatch.setattr(sys, "argv", ["openaudio", "--interactive"])
    monkeypatch.setattr(sys, "stdin", SimpleNamespace(isatty=lambda: True))
    monkeypatch.setattr(main_module, "is_termux", lambda: True)
    monkeypatch.setattr(main_module, "is_narrow_screen", lambda: True)

    class FakeApp:
        def run(self):
            started.append("full-tui")

    monkeypatch.setattr(main_module, "OpenAudioApp", FakeApp)

    with pytest.raises(SystemExit) as exc:
        main_module.main()

    assert exc.value.code == 0
    assert started == ["full-tui"]


def test_parse_args_rejects_removed_beta_flag(monkeypatch):
    monkeypatch.setattr(sys, "argv", ["openaudio", "--beta"])

    with pytest.raises(SystemExit) as exc:
        parse_args()

    assert exc.value.code == 2
