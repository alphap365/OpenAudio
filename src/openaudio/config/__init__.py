"""Configuration schema, paths, and JSON/TOML helpers."""

from openaudio.config.migrate import (
    migrate_json_to_toml,
    read_raw_config,
    write_config_file,
    write_toml_config,
)
from openaudio.config.paths import (
    APP_NAME,
    cache_dir,
    config_dir,
    config_json_file,
    config_toml_file,
    data_dir,
    legacy_config_dir,
    legacy_config_file,
    library_database_file,
    log_dir,
)
from openaudio.config.schema import (
    BOOLEAN_CONFIG_KEYS,
    CONFIG_VERSION,
    DEFAULT_CONFIG,
    LEGACY_DEFAULT_NAMING_TEMPLATE,
    SUPPORTED_FORMATS,
    SUPPORTED_SEARCH_SOURCES,
    dumps_toml,
    loads_toml,
    normalize_config,
    validate_config,
)

__all__ = [
    "APP_NAME",
    "BOOLEAN_CONFIG_KEYS",
    "CONFIG_VERSION",
    "DEFAULT_CONFIG",
    "LEGACY_DEFAULT_NAMING_TEMPLATE",
    "SUPPORTED_FORMATS",
    "SUPPORTED_SEARCH_SOURCES",
    "cache_dir",
    "config_dir",
    "config_json_file",
    "config_toml_file",
    "data_dir",
    "dumps_toml",
    "legacy_config_dir",
    "legacy_config_file",
    "library_database_file",
    "loads_toml",
    "log_dir",
    "migrate_json_to_toml",
    "normalize_config",
    "read_raw_config",
    "validate_config",
    "write_config_file",
    "write_toml_config",
]
