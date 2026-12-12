"""Path: tests/test_gen_desk/test_core/test_config/test_models.py

Unit, regression, and integrity tests for gda.core.config.models.

Operational Role:
    Verifies DatabaseConfig and LoggingConfig defaults, multi-engine URI
    rendering, legacy timeout_seconds normalization, field validation bounds,
    SecretStr password masking, frozen immutability, and extra='forbid'.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from pydantic import SecretStr, ValidationError

from gen_desk.core.config.models import DatabaseConfig, LoggingConfig

__version__ = "1.0.1+build.1"


# ==============================================================================
# GROUP 2: Core Logic & Happy Paths
# Note: Schema defaults, URI rendering, path normalization, and level coercion.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.parametrize(
    ("attr_name", "expected_val"),
    [
        ("engine", "sqlite"),
        ("db_name", None),
        ("resolved_db_name", "archive.db"),
        ("db_path", Path("data/archive.db")),
        ("host", None),
        ("port", None),
        ("username", None),
        ("password", None),
        ("dsn_override", None),
        ("busy_timeout", 5000),
        ("journal_mode", "WAL"),
        ("foreign_keys", True),
        ("synchronous", "NORMAL"),
        ("is_in_memory", False),
        ("connection_string", "sqlite:///data/archive.db"),
    ],
)
def test_database_config_defaults(attr_name: str, expected_val: Any) -> None:
    """Verify default attributes and derived properties of DatabaseConfig."""
    cfg = DatabaseConfig()
    assert getattr(cfg, attr_name) == expected_val


@pytest.mark.unit
def test_database_config_in_memory_and_db_name_sync() -> None:
    """Verify in-memory path detection, db_name synchronization, and timeout_seconds conversion."""
    cfg_str = DatabaseConfig(db_path=":memory:")
    assert cfg_str.is_in_memory is True
    assert cfg_str.resolved_db_name == ":memory:"
    assert cfg_str.connection_string == "sqlite:///:memory:"

    cfg_uri = DatabaseConfig(db_name="file::memory:")
    assert cfg_uri.is_in_memory is True
    assert cfg_uri.resolved_db_name == "file::memory:"
    assert cfg_uri.connection_string == "sqlite:///:memory:"

    cfg_named = DatabaseConfig.model_validate({"db_name": "gda_prod.db", "timeout_seconds": 25.0})
    assert cfg_named.db_path == Path("data/gda_prod.db")
    assert cfg_named.resolved_db_name == "gda_prod.db"
    assert cfg_named.busy_timeout == 25000


@pytest.mark.unit
def test_database_config_multi_engine_connection_strings() -> None:
    """Verify connection_string rendering for client-server engines and dsn_override."""
    pg_full = DatabaseConfig(
        engine="PostgreSQL+Psycopg",
        host="db.internal",
        port=5432,
        username="gda_admin",
        password=SecretStr("p@ss:word/1"),
        db_name="gda_prod",
    )
    assert pg_full.engine == "postgresql+psycopg"
    assert (
        pg_full.connection_string
        == "postgresql+psycopg://gda_admin:p%40ss%3Aword%2F1@db.internal:5432/gda_prod"
    )

    pg_user_only = DatabaseConfig(
        engine="postgresql",
        username="readonly",
        db_name="gda_staging",
    )
    assert pg_user_only.connection_string == "postgresql://readonly@localhost/gda_staging"

    pg_no_auth = DatabaseConfig(
        engine="postgresql",
        host="127.0.0.1",
        db_name="gda_dev",
    )
    assert pg_no_auth.connection_string == "postgresql://127.0.0.1/gda_dev"

    custom_dsn = DatabaseConfig(dsn_override="postgresql://custom_dsn_host:5432/custom_db")
    assert custom_dsn.connection_string == "postgresql://custom_dsn_host:5432/custom_db"


@pytest.mark.unit
def test_database_config_path_instance_passthrough(tmp_path: Path) -> None:
    """Verify pre-constructed Path instances pass through validator unchanged."""
    custom_path = tmp_path / "custom.db"
    cfg = DatabaseConfig(db_path=custom_path)
    assert cfg.db_path == custom_path


@pytest.mark.unit
@pytest.mark.parametrize(
    ("raw_level", "expected_level"),
    [("debug", "DEBUG"), ("info", "INFO"), ("Warning", "WARNING")],
)
def test_logging_config_normalizes_level_to_uppercase(
    raw_level: str,
    expected_level: str,
) -> None:
    """Verify LoggingConfig normalizes lowercase and mixed-case level strings to uppercase."""
    cfg = LoggingConfig(level=raw_level)  # type: ignore[arg-type]
    assert cfg.level == expected_level


# ==============================================================================
# GROUP 3: Edge Cases & Boundary Conditions
# Note: Password-only auth safety.
# ==============================================================================


@pytest.mark.regression
@pytest.mark.unit
def test_database_config_password_without_username_omits_auth_segment() -> None:
    """Verify password without username does not leak credentials into URI."""
    cfg = DatabaseConfig(
        engine="postgresql",
        host="db.internal",
        password=SecretStr("secret_password"),
        db_name="gda_dev",
    )
    assert cfg.connection_string == "postgresql://db.internal/gda_dev"
    assert "secret_password" not in cfg.connection_string


# ==============================================================================
# GROUP 4: Error Handling & Validation Failures
# Note: Schema bounds, blank paths, and invalid timeout/port/logging values.
# ==============================================================================


@pytest.mark.regression
@pytest.mark.unit
def test_database_config_invalid_fields_raise() -> None:
    """Verify DatabaseConfig rejects invalid db_path, blank engine, and non-mapping input."""
    with pytest.raises(ValidationError, match="Invalid db_path type"):
        DatabaseConfig(db_path=12345)  # type: ignore[arg-type]

    with pytest.raises(ValidationError, match="Invalid engine value"):
        DatabaseConfig(engine=" ")

    with pytest.raises(ValidationError):
        DatabaseConfig.model_validate("not-a-mapping")


@pytest.mark.regression
@pytest.mark.unit
@pytest.mark.parametrize("blank_path", ["", " ", "\t\n"])
def test_database_config_rejects_empty_or_whitespace_db_path(blank_path: str) -> None:
    """Verify DatabaseConfig rejects empty or whitespace-only db_path values."""
    with pytest.raises(ValidationError, match="db_path cannot be empty"):
        DatabaseConfig(db_path=blank_path)


@pytest.mark.regression
@pytest.mark.unit
@pytest.mark.parametrize("bad_timeout", [50, 70000])
def test_database_config_busy_timeout_boundary_validation(bad_timeout: int) -> None:
    """Verify DatabaseConfig rejects busy_timeout outside 100-60000 ms."""
    with pytest.raises(ValidationError):
        DatabaseConfig(busy_timeout=bad_timeout)


@pytest.mark.regression
@pytest.mark.unit
@pytest.mark.parametrize("bad_port", [0, -1, 65536, 70000])
def test_database_config_rejects_out_of_range_ports(bad_port: int) -> None:
    """Verify DatabaseConfig rejects network ports outside 1-65535."""
    with pytest.raises(ValidationError):
        DatabaseConfig(port=bad_port)


@pytest.mark.regression
@pytest.mark.unit
@pytest.mark.parametrize(
    "bad_timeout_sec",
    [True, False, float("nan"), float("inf"), float("-inf")],
)
def test_database_config_rejects_bool_nan_inf_timeout_seconds(
    bad_timeout_sec: Any,
) -> None:
    """Verify timeout_seconds rejects bool, NaN, and Inf."""
    with pytest.raises(ValidationError):
        DatabaseConfig.model_validate({"timeout_seconds": bad_timeout_sec})


@pytest.mark.regression
@pytest.mark.unit
@pytest.mark.parametrize("bad_level", [12345, "VERBOSE"])
def test_logging_config_rejects_invalid_levels(bad_level: Any) -> None:
    """Verify LoggingConfig rejects non-string and unrecognized log level strings."""
    with pytest.raises(ValidationError):
        LoggingConfig(level=bad_level)


@pytest.mark.regression
@pytest.mark.unit
def test_logging_config_rejects_invalid_rotation_bounds() -> None:
    """Verify LoggingConfig rejects max_bytes < 1024 and negative backup_count."""
    with pytest.raises(ValidationError):
        LoggingConfig(max_bytes=512)

    with pytest.raises(ValidationError):
        LoggingConfig(backup_count=-1)


# ==============================================================================
# GROUP 6: Integrity & Invariants
# Note: SecretStr masking, frozen immutability, and extra='forbid'.
# ==============================================================================


@pytest.mark.integrity
@pytest.mark.unit
def test_database_config_password_masks_secret_value() -> None:
    """Verify DatabaseConfig.password masks plaintext in repr/str/model_dump via SecretStr."""
    cfg = DatabaseConfig.model_validate({"password": "top_secret_value"})
    assert isinstance(cfg.password, SecretStr)
    assert cfg.password.get_secret_value() == "top_secret_value"
    assert "top_secret_value" not in repr(cfg)
    assert "top_secret_value" not in str(cfg)
    assert "top_secret_value" not in str(cfg.model_dump())


@pytest.mark.integrity
@pytest.mark.regression
def test_leaf_config_models_enforce_frozen_immutability() -> None:
    """Verify DatabaseConfig and LoggingConfig forbid post-init mutation."""
    db_cfg = DatabaseConfig()
    with pytest.raises(ValidationError):
        db_cfg.busy_timeout = 10000  # type: ignore[misc]

    log_cfg = LoggingConfig()
    with pytest.raises(ValidationError):
        log_cfg.level = "DEBUG"  # type: ignore[misc]


@pytest.mark.integrity
@pytest.mark.regression
def test_leaf_config_models_forbid_undeclared_extra_attributes() -> None:
    """Verify DatabaseConfig and LoggingConfig reject undeclared fields."""
    with pytest.raises(ValidationError):
        DatabaseConfig(extra_param="disallowed")  # type: ignore[call-arg]

    with pytest.raises(ValidationError):
        LoggingConfig(unknown_flag=True)  # type: ignore[call-arg]
