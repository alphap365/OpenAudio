import base64
import logging
import subprocess
import tempfile
from pathlib import Path

import requests
from mutagen import File as MutagenFile
from mutagen.flac import FLAC, Picture
from mutagen.id3 import (
    APIC,
    ID3,
    TALB,
    TCON,
    TDRC,
    TIT2,
    TPE1,
    TPE2,
    TPOS,
    TRCK,
    TSRC,
    USLT,
)
from mutagen.mp4 import MP4, MP4Cover
from mutagen.oggopus import OggOpus
from mutagen.oggvorbis import OggVorbis

from openaudio.domain.models import TrackMetadata

logger = logging.getLogger(__name__)


class AudioTagger:
    USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"

    @classmethod
    def fill_missing_metadata(cls, file_path: Path, track: TrackMetadata) -> list[str]:
        """Fill empty standard tags without replacing existing tags or artwork."""
        try:
            audio = MutagenFile(file_path, easy=True)
        except Exception as exc:
            raise RuntimeError(f"Could not read tags from {file_path}: {exc}") from exc
        if audio is None:
            raise RuntimeError(f"Unsupported audio file: {file_path}")
        if audio.tags is None:
            audio.add_tags()
        tags = audio.tags
        if tags is None:
            raise RuntimeError(f"Could not create tags for {file_path}")

        candidates = {
            "title": [track.title],
            "artist": track.artists or [track.primary_artist],
            "album": [track.album],
            "albumartist": [track.album_artist or track.primary_artist],
            "date": [track.release_year] if track.release_year else [],
            "isrc": [track.isrc] if track.isrc else [],
            "genre": [track.genre] if track.genre else [],
            "tracknumber": [
                f"{track.track_number}/{track.total_tracks}"
                if track.total_tracks > 1
                else str(track.track_number)
            ],
            "discnumber": [str(track.disc_number)] if track.disc_number > 1 else [],
        }
        changed: list[str] = []
        for key, values in candidates.items():
            if not values:
                continue
            current = tags.get(key)
            if current and any(str(value).strip() for value in current):
                continue
            tags[key] = [str(value) for value in values if value is not None]
            changed.append(key)

        if changed:
            audio.save()
        return changed

    @classmethod
    def tag_file(
        cls,
        file_path: Path,
        track: TrackMetadata,
        lyrics: str | None = None,
        embed_cover: bool = True,
    ) -> bool:
        if not file_path.exists():
            return False

        ext = file_path.suffix.lower()
        if embed_cover:
            art_bytes, mime_type = cls._fetch_artwork(track.cover_url)
        else:
            art_bytes, mime_type = None, "image/jpeg"

        try:
            if ext == ".mp3":
                cls._tag_mp3(file_path, track, art_bytes, mime_type, lyrics)
            elif ext == ".flac":
                cls._tag_flac(file_path, track, art_bytes, mime_type, lyrics)
            elif ext == ".opus":
                cls._tag_opus(file_path, track, art_bytes, mime_type, lyrics)
            elif ext == ".ogg":
                cls._tag_ogg(file_path, track, art_bytes, mime_type, lyrics)
            elif ext == ".aac":
                cls._tag_mp3(file_path, track, art_bytes, mime_type, lyrics)
            elif ext == ".m4a":
                cls._tag_m4a(file_path, track, art_bytes, mime_type, lyrics)
            elif ext == ".wav":
                cls._tag_wav(file_path, track, art_bytes, mime_type, lyrics)
            else:
                logger.warning("Unsupported audio format: %s", ext or "<none>")
                return False
            return True
        except Exception as exc:
            logger.error("Failed to tag %s: %s", file_path, exc, exc_info=True)
            return False

    @staticmethod
    def _detect_image_mime(raw_bytes: bytes) -> str:
        if raw_bytes.startswith(b"\x89PNG\r\n\x1a\n"):
            return "image/png"
        if raw_bytes[:4] == b"RIFF" and raw_bytes[8:12] == b"WEBP":
            return "image/webp"
        if raw_bytes.startswith((b"GIF87a", b"GIF89a")):
            return "image/gif"
        return "image/jpeg"

    @classmethod
    def _fetch_artwork(cls, url: str | None) -> tuple[bytes | None, str]:
        if not url:
            return None, "image/jpeg"
        try:
            headers = {"User-Agent": cls.USER_AGENT}
            resp = requests.get(url, headers=headers, timeout=8)
            if resp.status_code == 200:
                raw_bytes = resp.content
                if not raw_bytes:
                    return None, "image/jpeg"

                opt_bytes, mime = cls._optimize_artwork(raw_bytes)
                return opt_bytes, mime
        except Exception:
            pass
        return None, "image/jpeg"

    @classmethod
    def _optimize_artwork(cls, raw_bytes: bytes) -> tuple[bytes, str]:
        f_in_path: str | None = None
        f_out_path: str | None = None
        try:
            with tempfile.NamedTemporaryFile(suffix=".img", delete=False) as f_in:
                f_in.write(raw_bytes)
                f_in_path = f_in.name

            f_out_path = f_in_path + ".jpg"
            subprocess.run(
                [
                    "ffmpeg",
                    "-y",
                    "-i",
                    f_in_path,
                    "-vf",
                    "scale='min(1000,iw)':-2",
                    "-q:v",
                    "2",
                    "-pix_fmt",
                    "yuvj420p",
                    f_out_path,
                ],
                check=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            with Path(f_out_path).open("rb") as f_out:
                jpg_bytes = f_out.read()
            return jpg_bytes, "image/jpeg"
        except Exception:
            return raw_bytes, cls._detect_image_mime(raw_bytes)
        finally:
            for temp_path in (f_in_path, f_out_path):
                if temp_path:
                    Path(temp_path).unlink(missing_ok=True)

    @classmethod
    def _tag_mp3(
        cls,
        path: Path,
        track: TrackMetadata,
        art: bytes | None,
        mime: str,
        lyrics: str | None,
    ):
        try:
            old_tags = ID3(path)
            old_tags.delete()
        except Exception:
            pass

        tags = ID3()

        artist_text = track.artist_str
        album_artist_text = track.album_artist or track.primary_artist

        tags.setall("TIT2", [TIT2(encoding=1, text=track.title)])
        tags.setall("TPE1", [TPE1(encoding=1, text=artist_text)])
        tags.setall("TALB", [TALB(encoding=1, text=track.album)])
        tags.setall("TPE2", [TPE2(encoding=1, text=album_artist_text)])

        if track.total_tracks > 1:
            tags.setall(
                "TRCK",
                [TRCK(encoding=1, text=f"{track.track_number}/{track.total_tracks}")],
            )
        else:
            tags.setall("TRCK", [TRCK(encoding=1, text=str(track.track_number))])

        if track.disc_number:
            tags.setall("TPOS", [TPOS(encoding=1, text=str(track.disc_number))])

        if track.release_year:
            tags.setall("TDRC", [TDRC(encoding=1, text=str(track.release_year))])

        if track.genre:
            tags.setall("TCON", [TCON(encoding=1, text=track.genre)])

        # Hidden recording identifier: preserves the exact online identity
        # of the recording for later cover/lyrics resolution.
        if track.isrc:
            tags.setall("TSRC", [TSRC(encoding=1, text=str(track.isrc))])

        song_lyrics = lyrics or track.lyrics
        if song_lyrics:
            tags.setall(
                "USLT", [USLT(encoding=1, lang="eng", desc="", text=song_lyrics)]
            )

        if art:
            tags.setall(
                "APIC", [APIC(encoding=1, mime=mime, type=3, desc="Cover", data=art)]
            )

        tags.save(path, v2_version=3, v1=2)

    @classmethod
    def _tag_flac(
        cls,
        path: Path,
        track: TrackMetadata,
        art: bytes | None,
        mime: str,
        lyrics: str | None,
    ):
        audio = FLAC(path)
        audio["title"] = [track.title]
        audio["artist"] = track.artists if track.artists else [track.primary_artist]
        audio["album"] = [track.album]
        audio["albumartist"] = [track.album_artist or track.primary_artist]
        audio["tracknumber"] = [str(track.track_number)]
        if track.total_tracks:
            audio["tracktotal"] = [str(track.total_tracks)]
        if track.disc_number:
            audio["discnumber"] = [str(track.disc_number)]
        if track.release_year:
            audio["date"] = [str(track.release_year)]
        else:
            audio.pop("date", None)
        if track.genre:
            audio["genre"] = [track.genre]
        else:
            audio.pop("genre", None)
        if track.isrc:
            audio["isrc"] = [str(track.isrc)]
        else:
            audio.pop("isrc", None)

        song_lyrics = lyrics or track.lyrics
        if song_lyrics:
            audio["lyrics"] = [song_lyrics]
        else:
            audio.pop("lyrics", None)

        if art:
            pic = Picture()
            pic.data = art
            pic.type = 3
            pic.mime = mime
            pic.desc = "Cover"
            audio.clear_pictures()
            audio.add_picture(pic)
        else:
            audio.clear_pictures()

        audio.save()

    @classmethod
    def _tag_opus(
        cls,
        path: Path,
        track: TrackMetadata,
        art: bytes | None,
        mime: str,
        lyrics: str | None,
    ):
        audio = OggOpus(path)
        audio["title"] = [track.title]
        audio["artist"] = track.artists if track.artists else [track.primary_artist]
        audio["album"] = [track.album]
        audio["albumartist"] = [track.album_artist or track.primary_artist]
        audio["tracknumber"] = [str(track.track_number)]
        if track.total_tracks:
            audio["tracktotal"] = [str(track.total_tracks)]
        if track.disc_number:
            audio["discnumber"] = [str(track.disc_number)]
        if track.release_year:
            audio["date"] = [str(track.release_year)]
        else:
            audio.pop("date", None)
        if track.genre:
            audio["genre"] = [track.genre]
        else:
            audio.pop("genre", None)
        if track.isrc:
            audio["isrc"] = [str(track.isrc)]
        else:
            audio.pop("isrc", None)

        song_lyrics = lyrics or track.lyrics
        if song_lyrics:
            audio["lyrics"] = [song_lyrics]
        else:
            audio.pop("lyrics", None)

        if art:
            pic = Picture()
            pic.data = art
            pic.type = 3
            pic.mime = mime
            pic.desc = "Cover"
            encoded_pic = base64.b64encode(pic.write()).decode("ascii")
            audio["metadata_block_picture"] = [encoded_pic]
        else:
            audio.pop("metadata_block_picture", None)

        audio.save()

    @classmethod
    def _tag_ogg(
        cls,
        path: Path,
        track: TrackMetadata,
        art: bytes | None,
        mime: str,
        lyrics: str | None,
    ):
        audio = OggVorbis(path)
        audio["title"] = [track.title]
        audio["artist"] = track.artists if track.artists else [track.primary_artist]
        audio["album"] = [track.album]
        audio["albumartist"] = [track.album_artist or track.primary_artist]
        audio["tracknumber"] = [str(track.track_number)]
        if track.total_tracks:
            audio["tracktotal"] = [str(track.total_tracks)]
        if track.disc_number:
            audio["discnumber"] = [str(track.disc_number)]
        if track.release_year:
            audio["date"] = [str(track.release_year)]
        else:
            audio.pop("date", None)
        if track.genre:
            audio["genre"] = [track.genre]
        else:
            audio.pop("genre", None)
        if track.isrc:
            audio["isrc"] = [str(track.isrc)]
        else:
            audio.pop("isrc", None)

        song_lyrics = lyrics or track.lyrics
        if song_lyrics:
            audio["lyrics"] = [song_lyrics]
        else:
            audio.pop("lyrics", None)

        if art:
            pic = Picture()
            pic.data = art
            pic.type = 3
            pic.mime = mime
            pic.desc = "Cover"
            encoded_pic = base64.b64encode(pic.write()).decode("ascii")
            audio["metadata_block_picture"] = [encoded_pic]
        else:
            audio.pop("metadata_block_picture", None)

        audio.save()

    @classmethod
    def _tag_m4a(
        cls,
        path: Path,
        track: TrackMetadata,
        art: bytes | None,
        mime: str,
        lyrics: str | None,
    ):
        audio = MP4(path)
        audio["\xa9nam"] = [track.title]
        audio["\xa9ART"] = [track.artist_str]
        audio["\xa9alb"] = [track.album]
        audio["aART"] = [track.album_artist or track.primary_artist]
        audio["trkn"] = [(track.track_number, track.total_tracks or 1)]
        if track.disc_number:
            audio["disk"] = [(track.disc_number, 1)]

        if track.release_year:
            audio["\xa9day"] = [str(track.release_year)]
        else:
            audio.pop("\xa9day", None)
        if track.genre:
            audio["\xa9gen"] = [track.genre]
        else:
            audio.pop("\xa9gen", None)
        isrc_key = "----:com.apple.iTunes:ISRC"
        if track.isrc:
            # MP4 freeform atoms (``----``) store raw bytes, not text.
            audio[isrc_key] = [str(track.isrc).encode("utf-8")]
        else:
            audio.pop(isrc_key, None)

        song_lyrics = lyrics or track.lyrics
        if song_lyrics:
            audio["\xa9lyr"] = [song_lyrics]
        else:
            audio.pop("\xa9lyr", None)

        if art:
            image_format = (
                MP4Cover.FORMAT_PNG if mime == "image/png" else MP4Cover.FORMAT_JPEG
            )
            audio["covr"] = [MP4Cover(art, imageformat=image_format)]
        else:
            audio.pop("covr", None)

        audio.save()

    @classmethod
    def _tag_wav(
        cls,
        path: Path,
        track: TrackMetadata,
        art: bytes | None,
        mime: str,
        lyrics: str | None,
    ):
        from mutagen.wave import WAVE

        audio = WAVE(path)
        if audio.tags is None:
            audio.add_tags()
        tags = audio.tags
        assert tags is not None
        tags.setall("TIT2", [TIT2(encoding=1, text=track.title)])
        tags.setall("TPE1", [TPE1(encoding=1, text=track.artist_str)])
        tags.setall(
            "TPE2", [TPE2(encoding=1, text=track.album_artist or track.primary_artist)]
        )
        tags.setall("TALB", [TALB(encoding=1, text=track.album)])

        if track.total_tracks > 1:
            tags.setall(
                "TRCK",
                [TRCK(encoding=1, text=f"{track.track_number}/{track.total_tracks}")],
            )
        else:
            tags.setall("TRCK", [TRCK(encoding=1, text=str(track.track_number))])

        if track.release_year:
            tags.setall("TDRC", [TDRC(encoding=1, text=str(track.release_year))])
        else:
            tags.delall("TDRC")
        if track.genre:
            tags.setall("TCON", [TCON(encoding=1, text=track.genre)])
        else:
            tags.delall("TCON")
        if track.isrc:
            tags.setall("TSRC", [TSRC(encoding=1, text=str(track.isrc))])
        else:
            tags.delall("TSRC")
        if track.disc_number:
            tags.setall("TPOS", [TPOS(encoding=1, text=str(track.disc_number))])
        else:
            tags.delall("TPOS")

        song_lyrics = lyrics or track.lyrics
        if song_lyrics:
            tags.setall(
                "USLT", [USLT(encoding=1, lang="eng", desc="", text=song_lyrics)]
            )
        else:
            tags.delall("USLT")

        if art:
            tags.setall(
                "APIC", [APIC(encoding=1, mime=mime, type=3, desc="Cover", data=art)]
            )
        else:
            tags.delall("APIC")
        audio.save()
