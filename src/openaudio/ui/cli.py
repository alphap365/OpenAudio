import sys
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

from rich.console import Console
from rich.progress import (
    BarColumn,
    MofNCompleteColumn,
    Progress,
    SpinnerColumn,
    TextColumn,
    TimeRemainingColumn,
)
from rich.prompt import Prompt

from openaudio.core.config import load_config
from openaudio.core.streaming import AudioStreamer
from openaudio.domain.models import DownloadOptions, DownloadProgress, TrackStatus
from openaudio.download.m3u import write_playlist_m3u8
from openaudio.download.pipeline import DownloadPipeline
from openaudio.download.sequencer import FilenameCollisionCoordinator
from openaudio.ui.mobile import MobileUI
from openaudio.ui.progress import DownloadUI
from openaudio.utils.formatting import sanitize_filename
from openaudio.utils.system import (
    check_internet_connection,
    get_default_music_dir,
    get_ffmpeg_install_instructions,
    get_ffmpeg_path,
    get_platform_name,
    is_ffmpeg_available,
)

console = Console()


def execute_stream(
    query_or_url: str,
    search_source: str = "",
    cookie_file: Path | str | None = None,
) -> int:
    ui = DownloadUI()
    cfg = load_config()
    source = search_source or cfg.get("search_source", "auto")
    cookie = cookie_file or cfg.get("cookie_file")

    with console.status("[bold white]Resolving track...[/bold white]", spinner="dots"):
        try:
            resolve_kwargs: dict[str, Any] = {
                "spotify_client_id": cfg.get("spotify_client_id", ""),
                "spotify_client_secret": cfg.get("spotify_client_secret", ""),
                "search_source": source,
            }
            if cookie:
                resolve_kwargs["cookie_file"] = cookie
            playlist = DownloadPipeline.resolve_input(
                query_or_url,
                **resolve_kwargs,
            )
        except Exception as exc:
            ui.display_error_popup(
                title="Track Resolution Failed",
                message=str(exc),
                hint="Check the URL or search query and ensure your network connection is active.",
            )
            return 1

    if len(playlist.tracks) != 1:
        ui.display_error_popup(
            title="Single Track Required",
            message="CLI streaming currently supports one track at a time.",
            hint="Use a track URL or a song search query instead of a playlist or album.",
        )
        return 1

    track = playlist.tracks[0]
    console.print(f"Now playing: {track.artist_str} - {track.title}")
    try:
        if cookie:
            AudioStreamer.play_track(track, cookie_file=cookie)
        else:
            AudioStreamer.play_track(track)
    except Exception as exc:
        ui.display_error_popup(
            title="Stream Playback Failed",
            message=str(exc),
            hint="Check that VLC/LibVLC is installed and that the track is playable.",
        )
        return 1
    return 0


def run_diagnostics():
    console.print("\n[bold white]=== [ OPENAUDIO SYSTEM DIAGNOSTICS ] ===[/bold white]")
    console.print("═" * 45)

    plat = get_platform_name()
    console.print(f"• [bold white]PLATFORM:[/bold white] [white]{plat}[/white]")
    console.print(
        f"• [bold white]PYTHON VERSION:[/bold white] [white]{sys.version.split()[0]}[/white]"
    )

    if is_ffmpeg_available():
        fpath = get_ffmpeg_path()
        console.print(
            f"• [bold white]FFMPEG:[/bold white] [bold white][ OK ][/bold white] ({fpath})"
        )
    else:
        console.print(
            "• [bold white]FFMPEG:[/bold white] [bold white][ NOT FOUND ][/bold white]"
        )
        console.print(
            f"  [dim]Install command: {get_ffmpeg_install_instructions()}[/dim]"
        )

    online = check_internet_connection()
    if online:
        console.print(
            "• [bold white]INTERNET LINK:[/bold white] [bold white][ ONLINE ][/bold white]"
        )
    else:
        console.print(
            "• [bold white]INTERNET LINK:[/bold white] [bold white][ OFFLINE ][/bold white]"
        )

    out_dir = get_default_music_dir()
    console.print(
        f"• [bold white]DEFAULT MUSIC FOLDER:[/bold white] [white]{out_dir}[/white]"
    )
    console.print("═" * 45 + "\n")


def execute_download(
    query_or_url: str,
    options: DownloadOptions,
    is_batch: bool = False,
    mobile: bool = False,
    search_source: str = "",
) -> int:
    ui = DownloadUI(is_mobile=options.mobile_mode or mobile)
    mobile_ui = MobileUI()

    if not is_ffmpeg_available():
        ui.display_error_popup(
            title="FFmpeg Missing",
            message="FFmpeg is required to convert and encode audio files.",
            hint=f"Install FFmpeg using: {get_ffmpeg_install_instructions()}",
        )
        return 1

    cfg = load_config()
    sp_id = cfg.get("spotify_client_id", "")
    sp_secret = cfg.get("spotify_client_secret", "")
    source = search_source or cfg.get("search_source", "auto")

    with console.status(
        "[bold white]Fetching metadata...[/bold white]", spinner="dots"
    ):
        try:
            resolve_kwargs: dict[str, Any] = {
                "spotify_client_id": sp_id,
                "spotify_client_secret": sp_secret,
                "search_source": source,
            }
            if options.cookie_file:
                resolve_kwargs["cookie_file"] = options.cookie_file
            playlist = DownloadPipeline.resolve_input(
                query_or_url,
                **resolve_kwargs,
            )
        except Exception as e:
            ui.display_error_popup(
                title="Metadata Resolution Failed",
                message=str(e),
                hint="Check the URL format or ensure your network connection is active.",
            )
            return 1

    if not playlist.tracks:
        ui.display_error_popup(
            title="No Tracks Found",
            message="The provided link or query did not contain any playable tracks.",
        )
        return 1

    folder_name = playlist.title if playlist.total_tracks > 1 else ""
    target_dir = options.output_dir
    if folder_name:
        target_dir = target_dir / sanitize_filename(folder_name)

    if options.mobile_mode or mobile:
        mobile_ui.print_header(f"{playlist.title} ({playlist.total_tracks} tracks)")
    else:
        ui.display_playlist_header(
            playlist, target_dir, options.format, options.bitrate
        )

    successful = 0
    failed = 0
    output_paths: dict[int, Path] = {}
    output_lock = threading.Lock()

    concurrency = max(1, min(5, getattr(options, "concurrent_downloads", 3)))
    collision_coordinator = FilenameCollisionCoordinator()

    def record_output(index: int, path: Path) -> None:
        with output_lock:
            output_paths[index] = path

    def write_playlist_file() -> None:
        if not options.save_m3u or playlist.total_tracks <= 1:
            return
        with output_lock:
            paths = dict(output_paths)
        written = write_playlist_m3u8(playlist, paths, target_dir)
        if written is not None:
            console.print(
                f"\n[bold white][ PLAYLIST ] Saved {written.name}[/bold white]"
            )

    def prompt_filename_collision(path: Path, allow_replace: bool) -> str:
        console.print(f"Filename conflict: {path}", markup=False)
        choices = ["skip", "duplicate"]
        if allow_replace:
            choices.append("replace")
        prompt = f"Action ({', '.join(choices)})"
        return Prompt.ask(prompt, choices=choices, default="skip")

    if options.mobile_mode or mobile:
        if concurrency <= 1 or playlist.total_tracks <= 1:
            for idx, track in enumerate(playlist.tracks, 1):
                mobile_ui.print_track_start(
                    idx, playlist.total_tracks, track.title, track.primary_artist
                )
                try:
                    out_path = DownloadPipeline.process_track(
                        track,
                        options,
                        folder_name=folder_name,
                        total_tracks=playlist.total_tracks,
                        index=idx,
                        collision_coordinator=collision_coordinator,
                        collision_prompt=prompt_filename_collision,
                    )
                    mobile_ui.print_success(out_path.name)
                    record_output(idx, out_path)
                    successful += 1
                except Exception as e:
                    mobile_ui.print_error(str(e))
                    failed += 1
        else:

            def mobile_worker(item):
                idx, track = item
                mobile_ui.print_track_start(
                    idx, playlist.total_tracks, track.title, track.primary_artist
                )
                try:
                    out_path = DownloadPipeline.process_track(
                        track,
                        options,
                        folder_name=folder_name,
                        total_tracks=playlist.total_tracks,
                        index=idx,
                        collision_coordinator=collision_coordinator,
                        collision_prompt=prompt_filename_collision,
                    )
                    mobile_ui.print_success(out_path.name)
                    record_output(idx, out_path)
                    return True
                except Exception as e:
                    mobile_ui.print_error(
                        f"[{idx}/{playlist.total_tracks}] {track.title}: {e}"
                    )
                    return False

            with ThreadPoolExecutor(max_workers=concurrency) as executor:
                results = list(
                    executor.map(mobile_worker, enumerate(playlist.tracks, 1))
                )
                successful = sum(1 for r in results if r)
                failed = len(results) - successful

        write_playlist_file()
        mobile_ui.print_summary(successful, playlist.total_tracks, target_dir)
        return 0 if failed == 0 else 1

    with Progress(
        SpinnerColumn(),
        TextColumn("[bold white]{task.description}[/bold white]"),
        BarColumn(bar_width=30, complete_style="bold white", finished_style="white"),
        MofNCompleteColumn(),
        TextColumn("[progress.percentage]{task.percentage:>3.0f}%"),
        TimeRemainingColumn(),
        console=console,
    ) as progress:
        overall_task = progress.add_task(
            "Overall Playlist",
            total=playlist.total_tracks,
        )

        if concurrency <= 1 or playlist.total_tracks <= 1:
            current_task = progress.add_task(
                "Current Track",
                total=100,
                visible=True,
            )

            for idx, track in enumerate(playlist.tracks, 1):
                track_label = f"[{idx}/{playlist.total_tracks}] {track.primary_artist} - {track.title}"
                if len(track_label) > 40:
                    track_label = track_label[:37] + "..."

                progress.update(
                    current_task,
                    description=f"Matching: {track_label}",
                    completed=0,
                )

                def progress_callback(p: DownloadProgress, label: str = track_label):
                    if p.status == TrackStatus.MATCHING:
                        progress.update(current_task, description=f"Matching: {label}")
                    elif p.status == TrackStatus.DOWNLOADING:
                        speed = f" | {p.speed_str}" if p.speed_str else ""
                        progress.update(
                            current_task,
                            description=f"Downloading: {label}{speed}",
                            completed=p.download_percent,
                        )
                    elif p.status == TrackStatus.CONVERTING:
                        progress.update(
                            current_task,
                            description=f"Converting: {label}",
                            completed=100,
                        )
                    elif p.status == TrackStatus.TAGGING:
                        progress.update(
                            current_task,
                            description=f"Tagging & Art: {label}",
                            completed=100,
                        )

                try:
                    out_path = DownloadPipeline.process_track(
                        track,
                        options,
                        folder_name=folder_name,
                        total_tracks=playlist.total_tracks,
                        index=idx,
                        progress_callback=progress_callback,
                        collision_coordinator=collision_coordinator,
                        collision_prompt=prompt_filename_collision,
                    )
                    record_output(idx, out_path)
                    successful += 1
                except Exception as e:
                    console.print(
                        f"\n[bold white][ ERROR ] Failed to download {track.title}: {e}[/bold white]"
                    )
                    failed += 1

                progress.update(current_task, completed=100)
                progress.update(overall_task, advance=1)
        else:
            task_lock = threading.Lock()

            def progress_worker(item):
                idx, track = item
                track_label = f"[{idx}/{playlist.total_tracks}] {track.primary_artist} - {track.title}"
                if len(track_label) > 36:
                    track_label = track_label[:33] + "..."

                with task_lock:
                    task_id = progress.add_task(f"Matching: {track_label}", total=100)

                def track_cb(p: DownloadProgress):
                    speed = f" | {p.speed_str}" if p.speed_str else ""
                    desc = (
                        f"Downloading: {track_label}{speed}"
                        if p.status == TrackStatus.DOWNLOADING
                        else f"{p.status.value.capitalize()}: {track_label}"
                    )
                    with task_lock:
                        progress.update(
                            task_id, description=desc, completed=p.download_percent
                        )

                ok = False
                try:
                    out_path = DownloadPipeline.process_track(
                        track,
                        options,
                        folder_name=folder_name,
                        total_tracks=playlist.total_tracks,
                        index=idx,
                        progress_callback=track_cb,
                        collision_coordinator=collision_coordinator,
                        collision_prompt=prompt_filename_collision,
                    )
                    record_output(idx, out_path)
                    ok = True
                except Exception as e:
                    console.print(
                        f"\n[bold white][ ERROR ] Failed to download {track.title}: {e}[/bold white]"
                    )
                    ok = False
                finally:
                    with task_lock:
                        progress.update(task_id, completed=100, visible=False)
                        progress.update(overall_task, advance=1)
                return ok

            with ThreadPoolExecutor(max_workers=concurrency) as executor:
                results = list(
                    executor.map(progress_worker, enumerate(playlist.tracks, 1))
                )
                successful = sum(1 for r in results if r)
                failed = len(results) - successful

    write_playlist_file()
    if not is_batch:
        ui.display_completion_summary(
            successful, failed, playlist.total_tracks, target_dir
        )

    return 0 if failed == 0 else 1
