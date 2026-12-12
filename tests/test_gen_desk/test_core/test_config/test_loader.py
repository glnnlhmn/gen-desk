"""Path: tests/test_gen_desk/test_core/test_config/test_loader.py

Direct unit, regression, and integration tests for gda.core.config.loader.

Operational Role:
    Verifies stateless TOML discovery, parsing, environment-overlay extraction,
    env-var coercion, and dictionary merge helpers in `gda.core.config.loader`
    without requiring full `AppConfig` instantiation.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from gen_desk.core.config.loader import (
    apply_env_vars,
    apply_environment_db_overlay,
    apply_overrides,
    apply_toml_section,
    coerce_env_val,
    extract_env_db_settings,
    read_toml_file,
    resolve_config_file,
)
from gen_desk.core.errors import ConfigParseError

__version__ = "1.1.1+build.1"


# ==============================================================================
# GROUP 2: Core Logic & Happy Paths
# Note: Pure in-memory coercion, section merging, and env-table extraction.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.parametrize(
    ("raw_val", "expected"),
    [
        ("true", True),
        ("YES", True),
        ("  True ", True),
        ("false", False),
        ("No", False),
        ("1", "1"),
        ("0", "0"),
        ("archive", "archive"),
    ],
)
def test_coerce_env_val_handles_bool_words_and_preserves_tokens(
    raw_val: str,
    expected: bool | str,
) -> None:
    """Verify coerce_env_val converts explicit boolean words and preserves other tokens."""
    assert coerce_env_val(raw_val) == expected


@pytest.mark.unit
def test_extract_env_db_settings_supports_nested_and_flat_tables() -> None:
    """Verify extract_env_db_settings handles nested database tables and flat DB keys."""
    nested_table: dict[str, Any] = {
        "STAGING": {"database": {"db_name": "stage.db", "busy_timeout": 9000}},
    }
    assert extract_env_db_settings(nested_table, "staging") == {
        "db_name": "stage.db",
        "busy_timeout": 9000,
    }

    flat_table: dict[str, Any] = {
        "dev": {
            "db_name": "dev.db",
            "timeout_seconds": 15.0,
            "unrelated_key": "ignored",
        },
    }
    assert extract_env_db_settings(flat_table, "development") == {
        "db_name": "dev.db",
        "timeout_seconds": 15.0,
    }


@pytest.mark.unit
def test_apply_toml_section_merges_scalars_nested_tables_and_returns_envs() -> None:
    """Verify apply_toml_section populates merged dict and extracts environments table."""
    merged: dict[str, Any] = {"database": {}, "logging": {}}
    gda_section: dict[str, Any] = {
        "app_name": "Archive",
        "debug": True,
        "database": {"db_name": "main.db"},
        "logging": {"level": "DEBUG"},
        "environments": {"DEV": {"db_name": "dev.db"}},
    }

    envs = apply_toml_section(merged, gda_section)

    assert merged["app_name"] == "Archive"
    assert merged["debug"] is True
    assert merged["database"] == {"db_name": "main.db"}
    assert merged["logging"] == {"level": "DEBUG"}
    assert envs == {"DEV": {"db_name": "dev.db"}}


@pytest.mark.unit
def test_apply_overrides_merges_nested_mappings_and_replaces_scalars() -> None:
    """Verify apply_overrides updates nested database/logging dicts without clobbering siblings."""
    merged: dict[str, Any] = {
        "app_name": "Old",
        "database": {"db_name": "keep.db", "busy_timeout": 5000},
        "logging": {"level": "INFO"},
    }

    apply_overrides(
        merged,
        {
            "app_name": "New",
            "database": {"busy_timeout": 9000},
            "logging": {"log_to_file": True},
        },
    )

    assert merged["app_name"] == "New"
    assert merged["database"] == {"db_name": "keep.db", "busy_timeout": 9000}
    assert merged["logging"] == {"level": "INFO", "log_to_file": True}


# ==============================================================================
# GROUP 3: Edge Cases & Boundary Conditions
# Note: Non-mapping environment entries, missing overlays, and ignored env keys.
# ==============================================================================


@pytest.mark.regression
@pytest.mark.unit
def test_extract_env_db_settings_returns_empty_for_missing_or_non_mapping_entry() -> None:
    """Verify non-mapping or absent environment entries safely yield an empty dict."""
    assert extract_env_db_settings({"DEV": "not-a-dict"}, "DEV") == {}
    assert extract_env_db_settings({"DEV": {"db_name": "dev.db"}}, "PROD") == {}


@pytest.mark.regression
@pytest.mark.unit
def test_apply_env_vars_skips_config_path_and_deeply_nested_keys() -> None:
    """Verify apply_env_vars skips CONFIG_PATH, unprefixed keys, and 3-part keys."""
    merged: dict[str, Any] = {"database": {}, "logging": {}}
    env_source = {
        "GEN_DESK_CONFIG_PATH": "/tmp/custom.toml",
        "GEN_DESK_DATABASE__HOST": "db.local",
        "GEN_DESK_DATABASE__EXTRA__TOO_DEEP": "ignored",
        "OTHER_APP_NAME": "ignored",
    }

    apply_env_vars(merged, env_source, "GEN_DESK_")

    assert merged == {"database": {"host": "db.local"}, "logging": {}}


@pytest.mark.regression
@pytest.mark.unit
def test_apply_environment_db_overlay_noop_without_selector() -> None:
    """Verify overlay does not mutate database settings when no environment is selected."""
    merged: dict[str, Any] = {"database": {}, "logging": {}}
    envs: dict[str, Any] = {"DEV": {"db_name": "dev.db"}}

    apply_environment_db_overlay(merged, envs, None, {}, "GEN_DESK_")

    assert merged["database"] == {}


# ==============================================================================
# GROUP 4 & 5: Error Handling & Filesystem Discovery
# Note: Missing explicit paths, default discovery order, and pyproject fallback.
# ==============================================================================


@pytest.mark.regression
def test_resolve_config_file_raises_when_explicit_path_missing(tmp_path: Path) -> None:
    """Verify resolve_config_file raises ConfigParseError for nonexistent explicit path."""
    missing = tmp_path / "nope.toml"
    with pytest.raises(ConfigParseError) as exc_info:
        resolve_config_file(missing, tmp_path, {}, "GEN_DESK_")
    assert exc_info.value.error_code == "ERR_CONFIG_FILE_NOT_FOUND"


@pytest.mark.integration
def test_resolve_config_file_returns_none_when_no_files_present(tmp_path: Path) -> None:
    """Verify resolve_config_file returns None when root has neither default TOML file."""
    assert resolve_config_file(None, tmp_path, {}, "GEN_DESK_") is None


@pytest.mark.integration
def test_read_toml_file_extracts_tool_gda_from_pyproject(tmp_path: Path) -> None:
    """Verify read_toml_file reads strictly [tool.gen_desk] from pyproject.toml."""
    pyproject = tmp_path / "pyproject.toml"
    pyproject.write_text(
        '[project]\nname = "ignored"\n\n[tool.gen_desk]\napp_name = "From PyProject"\n',
        encoding="utf-8",
    )
    assert read_toml_file(pyproject) == {"app_name": "From PyProject"}
