"""Local library schema, repository, scanner, and opt-in migrations."""

from openaudio.library.migrations import (
    MigrationResult,
    backup_database,
    backup_path,
    migrate_database,
    migrate_to_v2,
    restore_database_backup,
)
from openaudio.library.repository import (
    AUDIO_EXTENSIONS,
    DATABASE_FILENAME,
    ArtistRecord,
    LibraryError,
    LibraryItem,
    MetadataRepairResult,
    MusicLibrary,
    PlaylistRecord,
    ScanFailure,
    ScanResult,
)
from openaudio.library.scanner import _read_local_metadata
from openaudio.library.schema import LATEST_SCHEMA_VERSION, SCHEMA_VERSION

__all__ = [
    "AUDIO_EXTENSIONS",
    "DATABASE_FILENAME",
    "LATEST_SCHEMA_VERSION",
    "SCHEMA_VERSION",
    "ArtistRecord",
    "LibraryError",
    "LibraryItem",
    "MetadataRepairResult",
    "MigrationResult",
    "MusicLibrary",
    "PlaylistRecord",
    "ScanFailure",
    "ScanResult",
    "_read_local_metadata",
    "backup_database",
    "backup_path",
    "migrate_database",
    "migrate_to_v2",
    "restore_database_backup",
]
