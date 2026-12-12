"""Path: src/gen_desk/core/config/app.py

Root application configuration container and layered loader entry points.

Operational Role:
    Defines `AppConfig`, which aggregates `DatabaseConfig` and `LoggingConfig`,
    derives canonical workspace directories, and orchestrates multi-tiered
    configuration resolution across TOML files, environment overlays,
    prefixed environment variables, and runtime overrides.

Classes:
    AppConfig: Master application configuration container and factory.
"""

from __future__ import annotations

import os
from collections.abc import Mapping
from pathlib import Path
from typing import Any, Literal, Self

from pydantic import Field, ValidationError, field_validator

from gen_desk.core.config.loader import (
    apply_env_vars,
    apply_environment_db_overlay,
    apply_overrides,
    apply_toml_section,
    read_toml_file,
    resolve_config_file,
)
from gen_desk.core.config.models import (
    CANONICAL_TO_ENV_CODE,
    ENV_ALIAS_TO_CANONICAL,
    DatabaseConfig,
    ImmutableBaseModel,
    LoggingConfig,
)
from gen_desk.core.errors import ConfigValidationError

__version__ = "1.1.1+build.1"

__all__ = ["AppConfig"]


class AppConfig(ImmutableBaseModel):
    """Master application configuration container aggregating subsystem settings."""

    app_name: str = Field(default="Genealogy Digital Archive", min_length=1)
    environment: Literal["development", "testing", "staging", "production"] = Field(
        default="development"
    )
    debug: bool = Field(default=False)
    root_path: Path = Field(default_factory=Path.cwd)
    database: DatabaseConfig = Field(default_factory=DatabaseConfig)
    logging: LoggingConfig = Field(default_factory=LoggingConfig)

    @field_validator("environment", mode="before")
    @classmethod
    def normalize_environment(cls, value: Any) -> Any:
        """Normalize short environment codes (DEV, TEST, STAGING, PROD) to canonical literals."""
        if isinstance(value, str):
            mapped = ENV_ALIAS_TO_CANONICAL.get(value.strip().lower())
            if mapped is not None:
                return mapped
        return value

    @field_validator("root_path", mode="before")
    @classmethod
    def validate_root_path(cls, value: Any) -> Path:
        """Validate that root_path exists on disk and is a directory."""
        if not isinstance(value, (str, Path)):
            raise ValueError(f"Invalid path type: {type(value)}")
        path = Path(value)
        if not path.exists():
            raise ValueError(f"Root path does not exist: {path}")
        if not path.is_dir():
            raise ValueError(f"Root path must be a directory: {path}")
        return path

    @property
    def env_code(self) -> Literal["DEV", "TEST", "STAGING", "PROD"]:
        """Return the canonical uppercase environment key (DEV, TEST, STAGING, PROD)."""
        return CANONICAL_TO_ENV_CODE[self.environment]

    @property
    def data_path(self) -> Path:
        """Derived canonical path to data directory."""
        return self.root_path / "data"

    @property
    def logs_path(self) -> Path:
        """Derived canonical path to logs directory."""
        return self.root_path / "logs"

    @property
    def backups_path(self) -> Path:
        """Derived canonical path to backups directory."""
        return self.root_path / "backups"

    def ensure_directories(self) -> None:
        """Ensure all canonical root subdirectories exist on disk."""
        self.data_path.mkdir(parents=True, exist_ok=True)
        self.logs_path.mkdir(parents=True, exist_ok=True)
        self.backups_path.mkdir(parents=True, exist_ok=True)

    @classmethod
    def for_environment(
        cls,
        env_name: str,
        root_path: str | Path | None = None,
        *,
        config_path: str | Path | None = None,
    ) -> Self:
        """Load AppConfig and resolve [tool.gen_desk.environments.<ENV>] database settings."""
        return cls.load(
            config_path=config_path,
            root_path=root_path,
            env_name=env_name,
        )

    @classmethod
    def load(
        cls,
        config_path: str | Path | None = None,
        *,
        root_path: str | Path | None = None,
        env_name: str | None = None,
        env_prefix: str = "GEN_DESK_",
        env_vars: Mapping[str, str] | None = None,
        overrides: dict[str, Any] | None = None,
    ) -> Self:
        """Load and validate configuration across TOML, environment variables, and overrides.

        Precedence (lowest to highest):
            1. Built-in Pydantic defaults
            2. Discovered or explicit TOML file (`[tool.gen_desk]`)
            3. Matching `[tool.gen_desk.environments.<ENV>]` database block
            4. Prefixed environment variables (`GEN_DESK_*`)
            5. Explicit runtime `overrides`

        Raises:
            ConfigParseError: If the TOML file is missing or malformed.
            ConfigValidationError: If the merged payload fails schema validation.
        """
        merged: dict[str, Any] = {"database": {}, "logging": {}}
        if root_path is not None:
            merged["root_path"] = root_path

        resolved_root = Path(root_path) if root_path is not None else Path.cwd()
        env_source = env_vars if env_vars is not None else os.environ

        # --- Layer 1: Discover and parse TOML configuration ---
        file_to_load = resolve_config_file(config_path, resolved_root, env_source, env_prefix)
        environments_table: dict[str, Any] = {}
        if file_to_load is not None:
            gda_section = read_toml_file(file_to_load)
            environments_table = apply_toml_section(merged, gda_section)

        # --- Layer 2: Apply target environment DB block and prefixed env vars ---
        apply_environment_db_overlay(merged, environments_table, env_name, env_source, env_prefix)
        apply_env_vars(merged, env_source, env_prefix)

        # --- Layer 3: Apply explicit runtime overrides and validate schema ---
        if overrides:
            apply_overrides(merged, overrides)

        try:
            return cls(**merged)
        except ValidationError as exc:
            raise ConfigValidationError(
                f"Configuration validation failed: {exc}",
                details={"errors": exc.errors()},
            ) from exc
