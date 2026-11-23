from openaudio.core.sequencer import Sequencer


def test_destination_path_sanitizes_folder_and_filename(
    track_metadata, download_options
):
    track_metadata.title = "Live/Track"

    destination = Sequencer.get_destination_path(
        track_metadata,
        download_options,
        folder_name="Album/Live",
        total_tracks=12,
        index=3,
    )

    assert destination == (
        download_options.output_dir
        / "Album_Live"
        / "003 - Live_Track - Lead Artist.mp3"
    )
    assert destination.parent.is_dir()


def test_generate_filename_honors_naming_template(track_metadata, download_options):
    download_options.naming_template = "{track_number:02d}. {title} - {artist} [{year}]"
    track_metadata.track_number = 4
    track_metadata.release_year = "1999"

    filename = Sequencer.generate_filename(
        track_metadata, download_options, total_tracks=10, index=4
    )

    assert filename == "04. Track - Lead Artist [1999].mp3"


def test_generate_filename_drops_index_when_sequential_naming_is_off(
    track_metadata, download_options
):
    download_options.sequential_naming = False

    filename = Sequencer.generate_filename(
        track_metadata, download_options, total_tracks=10, index=4
    )

    assert filename == "Track - Lead Artist.mp3"


def test_generate_filename_falls_back_for_invalid_template(
    track_metadata, download_options
):
    download_options.naming_template = "{not_a_real_field}"

    filename = Sequencer.generate_filename(
        track_metadata, download_options, total_tracks=10, index=4
    )

    assert filename == "004 - Track - Lead Artist.mp3"
