"""Path: tests/test_gen_desk/test_core/test_config/test_app.py

Smoke, unit, regression, integration, and integrity tests for gda.core.config.app.

Operational Role:
 Verifies the public `gda.core.config` export surface, `AppConfig` path
 derivation, multi-tier precedence (TOML -> env overlay -> env vars ->
 overrides), directory provisioning, error wrapping, and immutability.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from pydantic import ValidationError

import gen_desk.core.config as cfg_mod
from gen_desk.core.config import AppConfig
from gen_desk.core.errors import ConfigParseError, ConfigValidationError

__version__ = "1.1.1+build.1"


# ==============================================================================
# GROUP 1: Smoke & Primary Entrypoints
# Note: Verifies gda.core.config exports and default AppConfig.load() contract.
# ==============================================================================


@pytest.mark.smoke
@pytest.mark.unit
def test_config_exposes_public_interface_and_loads_defaults(tmp_path: Path) -> None:
    """Verify gda.core.config exports all 4 classes and AppConfig.load() yields defaults."""
    expected_exports = {
        "AppConfig",
        "DatabaseConfig",
        "ImmutableBaseModel",
        "LoggingConfig",
    }
    assert set(cfg_mod.__all__) == expected_exports

    cfg = AppConfig.load(root_path=tmp_path)
    assert cfg.app_name == "Genealogy Digital Archive"
    assert cfg.environment == "development"
    assert cfg.env_code == "DEV"
    assert cfg.database.db_path == Path("data/archive.db")
    assert cfg.logging.level == "INFO"
    assert cfg.debug is False


# ==============================================================================
# GROUP 2: Core Logic & Happy Paths
# Note: Derived paths, environment code normalization, and precedence rules.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.parametrize(
    ("raw_env", "expected_env", "expected_code"),
    [
        ("DEV", "development", "DEV"),
        ("TEST", "testing", "TEST"),
        ("stage", "staging", "STAGING"),
        ("PROD", "production", "PROD"),
    ],
)
def test_app_config_derived_paths_and_env_codes(
    tmp_path: Path,
    raw_env: str,
    expected_env: str,
    expected_code: str,
) -> None:
    """Verify AppConfig derives canonical subdirectories and normalizes environment codes."""
    cfg = AppConfig(root_path=tmp_path, environment=raw_env)  # type: ignore[arg-type]
    assert cfg.environment == expected_env
    assert cfg.env_code == expected_code
    assert cfg.data_path == tmp_path / "data"
    assert cfg.logs_path == tmp_path / "logs"
    assert cfg.backups_path == tmp_path / "backups"


@pytest.mark.unit
def test_app_config_environment_variables_and_overrides_precedence(
    tmp_path: Path,
) -> None:
    """Verify environment variables and runtime overrides supersede TOML settings."""
    toml_file = tmp_path / "base.toml"
    toml_file.write_text(
        'app_name = "TOML Name"\ndebug = false\n\n'
        "[database]\nbusy_timeout = 3000\n\n"
        '[logging]\nlevel = "INFO"\nlog_to_file = false\n',
        encoding="utf-8",
    )

    env_map = {
        "GEN_DESK_APP_NAME": "Env Name",
        "GEN_DESK_DEBUG": "true",
        "GEN_DESK_DATABASE__BUSY_TIMEOUT": "12000",
        "GEN_DESK_DATABASE__USERNAME": "db_user",
        "GEN_DESK_LOGGING__LOG_TO_FILE": "no",
        "UNRELATED_VAR": "ignored",
    }
    overrides = {
        "app_name": "Override Name",
        "database": {"journal_mode": "TRUNCATE"},
    }

    cfg = AppConfig.load(
        config_path=toml_file,
        root_path=tmp_path,
        env_vars=env_map,
        overrides=overrides,
    )
    assert cfg.app_name == "Override Name"
    assert cfg.debug is True
    assert cfg.database.busy_timeout == 12000
    assert cfg.database.username == "db_user"
    assert cfg.database.journal_mode == "TRUNCATE"
    assert cfg.logging.log_to_file is False


# ==============================================================================
# GROUP 3: Edge Cases & Boundary Conditions
# Note: Scalar env keys, GEN_DESK_ENVIRONMENT overlay, host isolation, and coercion.
# ==============================================================================


@pytest.mark.regression
def test_app_config_env_nested_on_non_dict_section_ignored(tmp_path: Path) -> None:
    """Verify nested env var targeting a scalar top-level field does not crash."""
    cfg = AppConfig.load(
        root_path=tmp_path,
        env_vars={
            "GEN_DESK_APP_NAME": "ScalarApp",
            "GEN_DESK_APP_NAME__SUBKEY": "IgnoredSubkey",
        },
    )
    assert cfg.app_name == "ScalarApp"


@pytest.mark.regression
@pytest.mark.integration
def test_app_config_load_applies_env_overlay_from_gda_environment_var_alone(
    tmp_path: Path,
) -> None:
    """Verify setting only GEN_DESK_ENVIRONMENT activates the matching TOML environment overlay."""
    pyproject = tmp_path / "pyproject.toml"
    pyproject.write_text(
        '[tool.gen_desk]\napp_name = "Env Overlay Test"\n\n'
        '[tool.gen_desk.environments.PROD]\ndb_name = "gda_prod.db"\n'
        'db_path = "data/db/gda_prod.db"\ntimeout_seconds = 40.0\n',
        encoding="utf-8",
    )

    cfg = AppConfig.load(
        config_path=pyproject,
        root_path=tmp_path,
        env_vars={"GEN_DESK_ENVIRONMENT": "PROD"},
    )
    assert cfg.environment == "production"
    assert cfg.database.db_name == "gda_prod.db"
    assert cfg.database.db_path == Path("data/db/gda_prod.db")
    assert cfg.database.busy_timeout == 40000


@pytest.mark.regression
def test_app_config_host_env_vars_isolated_by_explicit_env_map(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Verify host GEN_DESK_* env vars apply by default and are isolated by env_vars={}."""
    monkeypatch.setenv("GEN_DESK_APP_NAME", "HostLeakedArchive")

    cfg_from_host = AppConfig.load(root_path=tmp_path)
    assert cfg_from_host.app_name == "HostLeakedArchive"

    cfg_isolated = AppConfig.load(root_path=tmp_path, env_vars={})
    assert cfg_isolated.app_name == "Genealogy Digital Archive"


@pytest.mark.regression
@pytest.mark.unit
@pytest.mark.parametrize(
    ("env_map", "expected_app_name", "expected_debug", "expected_log_to_file"),
    [
        (
            {"GEN_DESK_APP_NAME": "1", "GEN_DESK_DEBUG": "1", "GEN_DESK_LOGGING__LOG_TO_FILE": "0"},
            "1",
            True,
            False,
        ),
        (
            {"GEN_DESK_APP_NAME": "0", "GEN_DESK_DEBUG": "0", "GEN_DESK_LOGGING__LOG_TO_FILE": "1"},
            "0",
            False,
            True,
        ),
        (
            {
                "GEN_DESK_APP_NAME": "²",
                "GEN_DESK_DEBUG": "false",
                "GEN_DESK_LOGGING__LOG_TO_FILE": "true",
            },
            "²",
            False,
            True,
        ),
    ],
)
def test_app_config_env_coercion_preserves_binary_strings_and_unicode_digits(
    tmp_path: Path,
    env_map: dict[str, str],
    expected_app_name: str,
    expected_debug: bool,
    expected_log_to_file: bool,
) -> None:
    """Verify '0'/'1' stay strings on str fields, coerce on bool fields, and '²' never crashes."""
    cfg = AppConfig.load(
        root_path=tmp_path,
        env_vars={**env_map, "GEN_DESK_DATABASE__PASSWORD": "0"},
    )
    assert cfg.app_name == expected_app_name
    assert cfg.debug is expected_debug
    assert cfg.logging.log_to_file is expected_log_to_file
    assert cfg.database.password is not None
    assert cfg.database.password.get_secret_value() == "0"


# ==============================================================================
# GROUP 4: Error Handling & Validation Failures
# Note: Root path validation, missing/malformed TOML, and ConfigValidationError.
# ==============================================================================


@pytest.mark.regression
def test_app_config_root_path_and_environment_validation_errors(tmp_path: Path) -> None:
    """Verify AppConfig rejects invalid environment, bad root_path types, missing dirs, and files."""
    with pytest.raises(ValidationError):
        AppConfig(root_path=tmp_path, environment=12345)  # type: ignore[arg-type]

    with pytest.raises(ValidationError, match="Invalid path type"):
        AppConfig(root_path=12345)  # type: ignore[arg-type]

    with pytest.raises(ValidationError, match="Root path does not exist"):
        AppConfig(root_path=tmp_path / "does_not_exist")

    file_target = tmp_path / "regular_file.txt"
    file_target.write_text("content", encoding="utf-8")
    with pytest.raises(ValidationError, match="Root path must be a directory"):
        AppConfig(root_path=file_target)


@pytest.mark.regression
def test_app_config_missing_explicit_or_env_config_path_raises(tmp_path: Path) -> None:
    """Verify missing explicit config_path or GEN_DESK_CONFIG_PATH raises ConfigParseError."""
    missing = tmp_path / "missing.toml"
    with pytest.raises(ConfigParseError) as exc_direct:
        AppConfig.load(config_path=missing)
    assert exc_direct.value.error_code == "ERR_CONFIG_FILE_NOT_FOUND"

    with pytest.raises(ConfigParseError) as exc_env:
        AppConfig.load(env_vars={"GEN_DESK_CONFIG_PATH": str(missing)})
    assert exc_env.value.error_code == "ERR_CONFIG_FILE_NOT_FOUND"


@pytest.mark.regression
def test_app_config_malformed_toml_raises_config_parse_error(tmp_path: Path) -> None:
    """Verify malformed TOML syntax raises ConfigParseError with ERR_CONFIG_TOML_PARSE."""
    bad_toml = tmp_path / "broken.toml"
    bad_toml.write_text("app_name = [unclosed_list\n", encoding="utf-8")

    with pytest.raises(ConfigParseError) as exc_info:
        AppConfig.load(config_path=bad_toml, root_path=tmp_path)
    assert exc_info.value.error_code == "ERR_CONFIG_TOML_PARSE"


@pytest.mark.regression
def test_app_config_invalid_merged_values_raise_config_validation_error(
    tmp_path: Path,
) -> None:
    """Verify invalid schema values in AppConfig.load raise ConfigValidationError."""
    with pytest.raises(ConfigValidationError) as exc_info:
        AppConfig.load(root_path=tmp_path, overrides={"environment": "invalid_env"})
    assert exc_info.value.error_code == "ERR_CONFIG_VALIDATION"


# ==============================================================================
# GROUP 5: Filesystem, CLI & Integration
# Note: Directory creation, TOML/pyproject discovery, symlinks, and OSError wrapping.
# ==============================================================================


@pytest.mark.integration
def test_app_config_ensure_directories(tmp_path: Path) -> None:
    """Verify ensure_directories creates data, logs, and backups directories on disk."""
    cfg = AppConfig(root_path=tmp_path)
    cfg.ensure_directories()
    assert cfg.data_path.is_dir()
    assert cfg.logs_path.is_dir()
    assert cfg.backups_path.is_dir()


@pytest.mark.integration
def test_app_config_load_from_custom_toml_and_environments(tmp_path: Path) -> None:
    """Verify AppConfig.load(config_path) parses custom TOML files and environment tables."""
    toml_path = tmp_path / "custom_config.toml"
    toml_path.write_text(
        'app_name = "Custom Archive"\nenvironment = "staging"\ndebug = true\n\n'
        '[database]\ndb_path = "data/custom.db"\nbusy_timeout = 8000\n\n'
        '[environments.STAGING.database]\ndb_name = "gda_staging.db"\n'
        'db_path = "data/db/gda_staging.db"\n\n[logging]\nlevel = "WARNING"\n',
        encoding="utf-8",
    )

    cfg = AppConfig.load(config_path=toml_path, root_path=tmp_path, env_name="STAGING")
    assert cfg.app_name == "Custom Archive"
    assert cfg.environment == "staging"
    assert cfg.debug is True
    assert cfg.database.db_name == "gda_staging.db"
    assert cfg.database.db_path == Path("data/db/gda_staging.db")
    assert cfg.database.busy_timeout == 8000
    assert cfg.logging.level == "WARNING"

    cfg_unmapped = AppConfig.load(config_path=toml_path, root_path=tmp_path, env_name="PROD")
    assert cfg_unmapped.environment == "production"
    assert cfg_unmapped.database.db_path == Path("data/custom.db")


@pytest.mark.integration
def test_app_config_for_environment_from_pyproject(tmp_path: Path) -> None:
    """Verify AppConfig.for_environment resolves DEV and PROD from pyproject.toml."""
    pyproject = tmp_path / "pyproject.toml"
    pyproject.write_text(
        '[tool.gen_desk]\napp_name = "GDA Environment Suite"\n\n'
        '[tool.gen_desk.environments.DEV]\ndb_name = "gda_dev.db"\n'
        'db_path = "data/db/gda_dev.db"\ntimeout_seconds = 30.0\n\n'
        '[tool.gen_desk.environments.PROD]\ndb_name = "gda_prod.db"\n'
        'db_path = "data/db/gda_prod.db"\ntimeout_seconds = 45.0\n',
        encoding="utf-8",
    )

    dev_cfg = AppConfig.for_environment("DEV", root_path=tmp_path)
    assert dev_cfg.environment == "development"
    assert dev_cfg.database.db_name == "gda_dev.db"
    assert dev_cfg.database.busy_timeout == 30000

    prod_cfg = AppConfig.for_environment("PROD", root_path=tmp_path, config_path=pyproject)
    assert prod_cfg.environment == "production"
    assert prod_cfg.database.db_name == "gda_prod.db"
    assert prod_cfg.database.busy_timeout == 45000


@pytest.mark.integration
def test_app_config_discovers_gen_desk_config_pyproject_and_env_path(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Verify automatic discovery of gen_desk_config.toml, pyproject.toml, and GEN_DESK_CONFIG_PATH."""
    dedicated = tmp_path / "gen_desk_config.toml"
    dedicated.write_text('app_name = "Dedicated TOML"\n', encoding="utf-8")
    assert AppConfig.load(root_path=tmp_path).app_name == "Dedicated TOML"
    dedicated.unlink()

    monkeypatch.chdir(tmp_path)
    pyproject = tmp_path / "pyproject.toml"
    pyproject.write_text(
        '[tool.gen_desk]\napp_name = "PyProject GDA"\n[tool.gen_desk.logging]\nlevel = "ERROR"\n',
        encoding="utf-8",
    )
    cfg_py = AppConfig.load(root_path=tmp_path)
    assert cfg_py.app_name == "PyProject GDA"
    assert cfg_py.logging.level == "ERROR"

    custom_env = tmp_path / "custom_env.toml"
    custom_env.write_text('app_name = "Custom Env Directed"\n', encoding="utf-8")
    cfg_env = AppConfig.load(
        root_path=tmp_path,
        env_vars={"GEN_DESK_CONFIG_PATH": str(custom_env)},
    )
    assert cfg_env.app_name == "Custom Env Directed"


@pytest.mark.integration
@pytest.mark.regression
def test_app_config_load_follows_symlinked_toml_file(tmp_path: Path) -> None:
    """Verify AppConfig.load reads configuration through a symlinked TOML file."""
    target = tmp_path / "real_config.toml"
    link = tmp_path / "linked_config.toml"
    target.write_text('app_name = "Symlinked Archive"\n', encoding="utf-8")
    try:
        link.symlink_to(target)
    except OSError as exc:
        pytest.skip(f"Symlink creation not permitted in environment: {exc}")

    cfg = AppConfig.load(config_path=link, root_path=tmp_path)
    assert cfg.app_name == "Symlinked Archive"


@pytest.mark.integration
@pytest.mark.regression
def test_app_config_load_wraps_os_error_on_locked_or_directory_toml(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Verify AppConfig.load wraps PermissionError and directory config_path in ConfigParseError."""
    # Directory passed as config_path triggers OSError / IsADirectoryError on open.
    dir_path = tmp_path / "config_dir"
    dir_path.mkdir()
    with pytest.raises(ConfigParseError) as exc_dir:
        AppConfig.load(config_path=dir_path, root_path=tmp_path)
    assert exc_dir.value.error_code == "ERR_CONFIG_TOML_PARSE"

    # Simulated Windows file lock triggers PermissionError on open.
    locked_toml = tmp_path / "locked.toml"
    locked_toml.write_text('app_name = "Locked"\n', encoding="utf-8")

    def _deny_open(self: Path, *args: Any, **kwargs: Any) -> Any:
        raise PermissionError(f"Access denied: {self}")

    monkeypatch.setattr(Path, "open", _deny_open)
    with pytest.raises(ConfigParseError, match="Access denied") as exc_perm:
        AppConfig.load(config_path=locked_toml, root_path=tmp_path)
    assert exc_perm.value.error_code == "ERR_CONFIG_TOML_PARSE"


# ==============================================================================
# GROUP 6: Integrity & Invariants
# Note: Frozen immutability and extra='forbid' on AppConfig.
# ==============================================================================


@pytest.mark.integrity
@pytest.mark.regression
def test_app_config_enforces_frozen_immutability(tmp_path: Path) -> None:
    """Verify AppConfig forbids post-init mutation."""
    app_cfg = AppConfig(root_path=tmp_path)
    with pytest.raises(ValidationError):
        app_cfg.debug = True  # type: ignore[misc]


@pytest.mark.integrity
@pytest.mark.regression
def test_app_config_forbids_undeclared_extra_attributes() -> None:
    """Verify AppConfig configured with extra='forbid' rejects undeclared fields."""
    with pytest.raises(ValidationError):
        AppConfig(unrecognized_setting=123)  # type: ignore[call-arg]
