import threading

import pytest

from openaudio.core.sequencer import FilenameCollisionCoordinator, Sequencer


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
        / "Live_Track.mp3"
    )
    assert destination.parent.is_dir()


def test_generate_filename_honors_naming_template(track_metadata, download_options):
    download_options.naming_template = "{track_number:02d}. {title} - {artist} [{year}]"
    track_metadata.track_number = 4
    track_metadata.release_year = "1999"

    filename = Sequencer.generate_filename(
        track_metadata, download_options, total_tracks=10, index=4
    )

    assert filename == "04. Track - Lead Artist, Guest [1999].mp3"


def test_generate_filename_supports_extended_metadata_variables(
    track_metadata, download_options
):
    download_options.naming_template = (
        "{track_number_padded}. {title} [{genre}] {duration}s "
        "{disc_number}-{total_tracks} {isrc}"
    )
    track_metadata.track_number = 4
    track_metadata.total_tracks = 12
    track_metadata.disc_number = 2
    track_metadata.genre = "Synth/Pop"
    track_metadata.duration_seconds = 185.6
    track_metadata.isrc = "USABC1234567"

    filename = Sequencer.generate_filename(
        track_metadata, download_options, total_tracks=12, index=4
    )

    assert filename == (
        "04. Track [Synth_Pop] 186s 2-12 USABC1234567.mp3"
    )


def test_generate_filename_drops_index_when_sequential_naming_is_off(
    track_metadata, download_options
):
    download_options.sequential_naming = False

    filename = Sequencer.generate_filename(
        track_metadata, download_options, total_tracks=10, index=4
    )

    assert filename == "Track.mp3"


def test_generate_filename_falls_back_for_invalid_template(
    track_metadata, download_options
):
    download_options.naming_template = "{not_a_real_field}"

    filename = Sequencer.generate_filename(
        track_metadata, download_options, total_tracks=10, index=4
    )

    assert filename == "Track.mp3"


@pytest.mark.parametrize("audio_format", ("mp3", "flac", "wav", "opus", "m4a"))
def test_generate_filename_uses_title_only_and_requested_format(
    track_metadata, download_options, audio_format
):
    download_options.format = audio_format

    filename = Sequencer.generate_filename(
        track_metadata, download_options
    )

    assert filename == f"Track.{audio_format}"


def test_filename_collision_duplicate_adds_suffix_only_for_collision(tmp_path):
    existing = tmp_path / "Track.mp3"
    existing.touch()
    coordinator = FilenameCollisionCoordinator()

    duplicate = coordinator.reserve(
        existing,
        overwrite=False,
        ask=lambda path, allow_replace: "duplicate",
    )

    assert duplicate == tmp_path / "Track (2).mp3"
    coordinator.release(duplicate)


def test_filename_collision_skip_and_replace_require_user_choice(tmp_path):
    existing = tmp_path / "Track.mp3"
    existing.touch()
    coordinator = FilenameCollisionCoordinator()

    assert (
        coordinator.reserve(existing, False, lambda path, allow_replace: "skip")
        is None
    )
    assert coordinator.reserve(
        existing, True, lambda path, allow_replace: "replace"
    ) == existing


def test_filename_collision_coordinator_serializes_concurrent_duplicates(tmp_path):
    path = tmp_path / "Track.mp3"
    coordinator = FilenameCollisionCoordinator()
    first = coordinator.reserve(
        path, False, lambda path, allow_replace: "skip"
    )
    assert first is not None
    prompt_called = threading.Event()
    result = []

    def resolve_second():
        def choose_duplicate(collision_path, allow_replace):
            prompt_called.set()
            return "duplicate"

        result.append(coordinator.reserve(path, False, choose_duplicate))

    worker = threading.Thread(target=resolve_second)
    worker.start()
    assert not prompt_called.wait(timeout=0.05)

    coordinator.release(first)
    assert prompt_called.wait(timeout=2)
    worker.join(timeout=2)

    assert not worker.is_alive()
    assert result == [tmp_path / "Track (2).mp3"]
    assert result[0] is not None
    coordinator.release(result[0])


def test_filename_collision_coordinator_discards_failed_reservation(tmp_path):
    path = tmp_path / "Track.mp3"
    coordinator = FilenameCollisionCoordinator()
    first = coordinator.reserve(path, False, lambda path, allow_replace: "skip")

    coordinator.release(first, discard_reservation=True)

    assert (
        coordinator.reserve(path, False, lambda path, allow_replace: "skip")
        == path
    )
