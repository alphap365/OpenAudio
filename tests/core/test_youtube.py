from openaudio.core.youtube import YouTubeExtractor


def test_is_youtube_url_checks_the_host():
    assert YouTubeExtractor.is_youtube_url("https://www.youtube.com/watch?v=abcdefghijk")
    assert YouTubeExtractor.is_youtube_url("https://music.youtube.com/playlist?list=PL1")
    assert YouTubeExtractor.is_youtube_url("youtu.be/abcdefghijk")
    assert not YouTubeExtractor.is_youtube_url("https://example.com/?next=youtube.com")
    assert not YouTubeExtractor.is_youtube_url("https://notyoutube.com/watch?v=abcdefghijk")
    assert not YouTubeExtractor.is_youtube_url("")


def test_parse_video_id_supports_common_url_shapes():
    assert YouTubeExtractor.parse_video_id("https://youtu.be/abcdefghijk") == "abcdefghijk"
    assert (
        YouTubeExtractor.parse_video_id("https://www.youtube.com/shorts/abcdefghijk")
        == "abcdefghijk"
    )
    assert (
        YouTubeExtractor.parse_video_id(
            "https://www.youtube.com/watch?v=abcdefghijk&list=PL1"
        )
        == "abcdefghijk"
    )
    assert YouTubeExtractor.parse_video_id("https://www.youtube.com/playlist?list=PL1") is None
