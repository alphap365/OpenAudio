from pathlib import Path

from openaudio.core.ytdlp_utils import cookie_options


def test_cookie_options_returns_empty_for_missing_value():
    assert cookie_options(None) == {}
    assert cookie_options("") == {}
    assert cookie_options("   ") == {}


def test_cookie_options_expands_user_and_converts_to_string(tmp_path):
    cookie_path = Path("~/cookies.txt")

    assert cookie_options(cookie_path) == {
        "cookiefile": str(cookie_path.expanduser())
    }
