"""Path: src/gen_desk/core/config/models.py

Immutable Pydantic configuration schemas for GDA Core subsystems.

Operational Role:
    Defines leaf configuration models (`ImmutableBaseModel`, `DatabaseConfig`,
    `LoggingConfig`) and canonical environment alias maps. Isolates schema
    validation, SQLite/RDBMS URI rendering, and legacy field normalization
    from TOML and environment-variable loading mechanics.

Classes:
    ImmutableBaseModel: Base model enforcing frozen immutability and extra='forbid'.
    DatabaseConfig: Multi-engine connection parameters, credentials, and PRAGMAs.
    LoggingConfig: Structured logging levels and file rotation settings.
"""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path
from typing import Any, Literal
from urllib.parse import quote_plus

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    SecretStr,
    field_validator,
    model_validator,
)

from gen_desk.core.types import is_finite_number

__version__ = "1.0.1+build.1"

__all__ = [
    "CANONICAL_TO_ENV_CODE",
    "DatabaseConfig",
    "ENV_ALIAS_TO_CANONICAL",
    "ImmutableBaseModel",
    "LoggingConfig",
]

ENV_ALIAS_TO_CANONICAL: dict[str, Literal["development", "testing", "staging", "production"]] = {
    "dev": "development",
    "development": "development",
    "test": "testing",
    "testing": "testing",
    "stage": "staging",
    "staging": "staging",
    "prod": "production",
    "production": "production",
}

CANONICAL_TO_ENV_CODE: dict[str, Literal["DEV", "TEST", "STAGING", "PROD"]] = {
    "development": "DEV",
    "testing": "TEST",
    "staging": "STAGING",
    "production": "PROD",
}

_IN_MEMORY_TOKENS = (":memory:", "file::memory:")


def _coerce_timeout_seconds(mutable: dict[str, Any]) -> None:
    """Translate legacy timeout_seconds into busy_timeout milliseconds when unset.

    Always pops timeout_seconds so extra='forbid' does not reject legacy keys.

    Raises:
        ValueError: If timeout_seconds is not a finite numeric value.
    """
    if "timeout_seconds" in mutable and "busy_timeout" not in mutable:
        raw_sec = mutable.pop("timeout_seconds")
        if not is_finite_number(raw_sec):
            raise ValueError(f"Invalid timeout_seconds value: {raw_sec!r}")
        mutable["busy_timeout"] = int(float(raw_sec) * 1000)
    else:
        mutable.pop("timeout_seconds", None)


class ImmutableBaseModel(BaseModel):
    """Base model enforcing immutability and forbidding undeclared attributes."""

    model_config = ConfigDict(frozen=True, extra="forbid")


class DatabaseConfig(ImmutableBaseModel):
    """Database connection, authentication, and PRAGMA configuration parameters."""

    engine: str = Field(default="sqlite", min_length=1)
    db_name: str | None = Field(default=None)
    db_path: Path | str = Field(default=Path("data/archive.db"))
    host: str | None = Field(default=None)
    port: int | None = Field(default=None, ge=1, le=65535)
    username: str | None = Field(default=None)
    password: SecretStr | None = Field(default=None)
    dsn_override: str | None = Field(default=None)
    busy_timeout: int = Field(default=5000, ge=100, le=60000)
    journal_mode: str = Field(default="WAL")
    foreign_keys: bool = Field(default=True)
    synchronous: str = Field(default="NORMAL")

    @field_validator("engine", mode="before")
    @classmethod
    def normalize_engine(cls, value: Any) -> str:
        """Normalize database engine/dialect identifier to lowercase."""
        if isinstance(value, str) and value.strip():
            return value.strip().lower()
        raise ValueError(f"Invalid engine value: {value!r}")

    @field_validator("db_path", mode="before")
    @classmethod
    def normalize_db_path(cls, value: Any) -> Path | str:
        """Coerce filesystem strings to Path instances while preserving in-memory tokens."""
        if isinstance(value, str):
            clean = value.strip()
            if not clean:
                raise ValueError("db_path cannot be empty or whitespace-only")
            if clean in _IN_MEMORY_TOKENS:
                return clean
            return Path(clean)
        if isinstance(value, Path):
            return value
        raise ValueError(f"Invalid db_path type: {type(value)}")

    @model_validator(mode="before")
    @classmethod
    def synchronize_db_name_and_path(cls, data: Any) -> Any:
        """Normalize legacy timeout_seconds and derive db_path from db_name when omitted."""
        if not isinstance(data, Mapping):
            return data

        mutable = dict(data)
        _coerce_timeout_seconds(mutable)

        # Derive db_path only when db_name is supplied without an explicit db_path.
        db_name_val = mutable.get("db_name")
        if isinstance(db_name_val, str) and db_name_val.strip() and "db_path" not in mutable:
            clean_name = db_name_val.strip()
            mutable["db_path"] = (
                clean_name if clean_name in _IN_MEMORY_TOKENS else Path("data") / clean_name
            )
        return mutable

    @property
    def is_in_memory(self) -> bool:
        """Return True if the target database is an ephemeral in-memory instance."""
        return str(self.db_path) in _IN_MEMORY_TOKENS

    @property
    def resolved_db_name(self) -> str:
        """Return explicit db_name or derive it from db_path."""
        if self.db_name and self.db_name.strip():
            return self.db_name.strip()
        if self.is_in_memory:
            return ":memory:"
        return Path(self.db_path).name

    @property
    def connection_string(self) -> str:
        """Render a URI connection string for SQLite or client-server database engines.

        Returns dsn_override verbatim (trimmed) when configured.
        """
        if self.dsn_override and self.dsn_override.strip():
            return self.dsn_override.strip()

        if self.engine == "sqlite" or self.engine.startswith("sqlite+"):
            if self.is_in_memory:
                return f"{self.engine}:///:memory:"
            return f"{self.engine}:///{Path(self.db_path).as_posix()}"

        auth_segment = self._format_auth_segment()
        host_str = self.host or "localhost"
        host_segment = f"{host_str}:{self.port}" if self.port is not None else host_str
        return f"{self.engine}://{auth_segment}{host_segment}/{self.resolved_db_name}"

    def _format_auth_segment(self) -> str:
        """Format URL-encoded user[:password]@ segment for client-server URIs."""
        # Omit credentials entirely if username is absent so passwords never leak alone.
        if not self.username:
            return ""
        user_enc = quote_plus(self.username)
        if self.password is not None:
            return f"{user_enc}:{quote_plus(self.password.get_secret_value())}@"
        return f"{user_enc}@"


class LoggingConfig(ImmutableBaseModel):
    """Structured logging configuration parameters."""

    level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = Field(default="INFO")
    log_to_console: bool = Field(default=True)
    log_to_file: bool = Field(default=False)
    log_file_path: str = Field(default="logs/gda.log")
    max_bytes: int = Field(default=10_485_760, ge=1024)
    backup_count: int = Field(default=5, ge=0)

    @field_validator("level", mode="before")
    @classmethod
    def normalize_level(cls, value: Any) -> Any:
        """Coerce logging level strings to uppercase."""
        if isinstance(value, str):
            return value.upper()
        return value
