"""Path: src/gen_desk/core/config/loader.py

Stateless TOML, environment-variable, and override loaders for GDA Core config.

Operational Role:
 Encapsulates file discovery, TOML parsing, environment-specific database
 overlay extraction, prefixed environment variable coercion, and runtime
 dictionary overrides. Keeps loading mechanics decoupled from Pydantic
 model definitions so each layer can be tested in isolation.

Functions:
 resolve_config_file: Locate active TOML file via explicit path, env var, or root.
 read_toml_file: Parse TOML from disk and extract the GDA configuration table.
 apply_toml_section: Merge [tool.gen_desk] fields and return any environments table.
 extract_env_db_settings: Extract target-environment DB settings from environments.
 apply_environment_db_overlay: Overlay matching environment DB settings onto payload.
 coerce_env_val: Coerce explicit boolean words while preserving raw string tokens.
 apply_env_vars: Overlay prefixed environment variables onto the merged payload.
 apply_overrides: Apply explicit runtime dictionary overrides onto the payload.
"""

from __future__ import annotations

import tomllib
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from gen_desk.core.config.models import (
    CANONICAL_TO_ENV_CODE,
    ENV_ALIAS_TO_CANONICAL,
    DatabaseConfig,
)
from gen_desk.core.errors import ConfigParseError

__version__ = "1.1.1+build.1"

__all__ = [
    "apply_env_vars",
    "apply_environment_db_overlay",
    "apply_overrides",
    "apply_toml_section",
    "coerce_env_val",
    "extract_env_db_settings",
    "read_toml_file",
    "resolve_config_file",
]

_TOP_LEVEL_SCALAR_KEYS = ("app_name", "environment", "debug", "root_path")
_NESTED_SECTION_KEYS = ("database", "logging")
_DEFAULT_CONFIG_FILENAMES = ("gen_desk_config.toml", "pyproject.toml")


def _find_env_entry(
    environments_table: Mapping[str, Any],
    target_env: str,
) -> Mapping[str, Any] | None:
    """Look up an environment sub-table by env code, lowercase code, or canonical name."""
    canonical = ENV_ALIAS_TO_CANONICAL.get(target_env.strip().lower())
    env_code = CANONICAL_TO_ENV_CODE.get(canonical or "", target_env.strip().upper())

    for candidate in (env_code, env_code.lower(), canonical):
        if candidate and candidate in environments_table:
            raw_entry = environments_table[candidate]
            if isinstance(raw_entry, Mapping):
                return raw_entry
    return None


def extract_env_db_settings(
    environments_table: Mapping[str, Any],
    target_env: str,
) -> dict[str, Any]:
    """Extract database settings for target_env from [tool.gen_desk.environments].

    Supports both nested `[environments.<ENV>.database]` tables and flat
    database keys placed directly under `[environments.<ENV>]`.
    """
    env_entry = _find_env_entry(environments_table, target_env)
    if env_entry is None:
        return {}

    if isinstance(env_entry.get("database"), Mapping):
        return dict(env_entry["database"])

    db_fields = set(DatabaseConfig.model_fields.keys()) | {"timeout_seconds"}
    return {k: v for k, v in env_entry.items() if k in db_fields}


def resolve_config_file(
    config_path: str | Path | None,
    resolved_root: Path,
    env_source: Mapping[str, str],
    env_prefix: str,
) -> Path | None:
    """Locate the active TOML configuration file.

    Precedence: explicit config_path, then `<env_prefix>CONFIG_PATH`, then
    default filenames (`gen_desk_config.toml`, `pyproject.toml`) under resolved_root.

    Raises:
        ConfigParseError: If an explicit or env-specified path does not exist.
    """
    explicit_target = config_path or env_source.get(f"{env_prefix}CONFIG_PATH")
    if explicit_target is not None:
        candidate = Path(explicit_target)
        if not candidate.exists():
            raise ConfigParseError(
                f"Configuration file not found: {candidate}",
                error_code="ERR_CONFIG_FILE_NOT_FOUND",
                details={"config_path": str(candidate)},
            )
        return candidate

    for default_name in _DEFAULT_CONFIG_FILENAMES:
        candidate = resolved_root / default_name
        if candidate.exists():
            return candidate
    return None


def read_toml_file(file_to_load: Path) -> dict[str, Any]:
    """Read and parse a TOML configuration file into a raw GDA section dictionary.

    For `pyproject.toml`, reads strictly from `[tool.gen_desk]`. For standalone TOML
    files, prefers `[tool.gen_desk]` when present and falls back to the root table.

    Raises:
        ConfigParseError: On filesystem read errors or invalid TOML syntax.
    """
    try:
        with file_to_load.open("rb") as f:
            raw_toml = tomllib.load(f)
    except (OSError, tomllib.TOMLDecodeError) as exc:
        raise ConfigParseError(
            f"Failed to read or parse TOML in {file_to_load}: {exc}",
            error_code="ERR_CONFIG_TOML_PARSE",
            details={"path": str(file_to_load)},
        ) from exc

    if file_to_load.name == "pyproject.toml":
        return dict(raw_toml.get("tool", {}).get("gen_desk", {}))
    return dict(raw_toml.get("tool", {}).get("gen_desk", raw_toml))


def apply_toml_section(
    merged: dict[str, Any],
    gda_section: Mapping[str, Any],
) -> dict[str, Any]:
    """Merge [tool.gen_desk] scalar, database, and logging settings into merged.

    Returns:
        A shallow copy of the `environments` mapping if present, else `{}`.
    """
    for key in _TOP_LEVEL_SCALAR_KEYS:
        if key in gda_section:
            merged[key] = gda_section[key]

    for section in _NESTED_SECTION_KEYS:
        if isinstance(gda_section.get(section), Mapping):
            merged[section].update(gda_section[section])

    environments_table = gda_section.get("environments")
    if isinstance(environments_table, Mapping):
        return dict(environments_table)
    return {}


def coerce_env_val(val: str) -> bool | str:
    """Coerce explicit boolean words; preserve numeric/string tokens for Pydantic."""
    lower = val.strip().lower()
    if lower in ("true", "yes"):
        return True
    if lower in ("false", "no"):
        return False
    return val


def apply_env_vars(
    merged: dict[str, Any],
    env_source: Mapping[str, str],
    env_prefix: str,
) -> None:
    """Overlay prefixed environment variables onto the merged configuration dict.

    Skips `<env_prefix>CONFIG_PATH` (handled during file discovery) and ignores
    nested keys targeting scalar top-level attributes.
    """
    config_path_key = f"{env_prefix}CONFIG_PATH"
    for key, raw_val in env_source.items():
        if not key.startswith(env_prefix) or key == config_path_key:
            continue
        parts = key[len(env_prefix) :].lower().split("__")
        coerced = coerce_env_val(raw_val)
        if len(parts) == 1 and parts[0] in _TOP_LEVEL_SCALAR_KEYS:
            merged[parts[0]] = coerced
        elif parts[0] in _NESTED_SECTION_KEYS and len(parts) == 2:
            merged[parts[0]][parts[1]] = coerced


def apply_overrides(merged: dict[str, Any], overrides: Mapping[str, Any]) -> None:
    """Apply explicit dictionary overrides onto the merged configuration payload."""
    for key, value in overrides.items():
        if key in _NESTED_SECTION_KEYS and isinstance(value, Mapping):
            merged[key].update(value)
        else:
            merged[key] = value


def apply_environment_db_overlay(
    merged: dict[str, Any],
    environments_table: Mapping[str, Any],
    env_name: str | None,
    env_source: Mapping[str, str],
    env_prefix: str,
) -> None:
    """Apply matching [tool.gen_desk.environments.<ENV>] database settings when active."""
    if env_name is not None:
        merged["environment"] = env_name

    env_var_key = f"{env_prefix}ENVIRONMENT"
    has_env_selector = env_name is not None or "environment" in merged or env_var_key in env_source
    if environments_table and has_env_selector:
        target_env_key = str(env_source.get(env_var_key) or merged["environment"])
        merged["database"].update(extract_env_db_settings(environments_table, target_env_key))
