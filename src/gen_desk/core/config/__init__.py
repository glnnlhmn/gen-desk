"""Path: src/gen_desk/core/config/__init__.py

Public configuration interface for GDA Core components.

Operational Role:
    Re-exports the immutable Pydantic configuration models and the root
    AppConfig orchestrator so callers continue importing from
    `gda.core.config` without depending on internal submodule layout.

Classes:
    ImmutableBaseModel: Frozen, extra-forbidding Pydantic base schema.
    DatabaseConfig: Multi-engine connection parameters and SQLite PRAGMAs.
    LoggingConfig: Logging levels, formats, and file rotation settings.
    AppConfig: Root application configuration aggregator and loader.
"""

from __future__ import annotations

from gen_desk.core.config.app import AppConfig
from gen_desk.core.config.models import (
    DatabaseConfig,
    ImmutableBaseModel,
    LoggingConfig,
)

__version__ = "1.0.1+build.1"

__all__ = [
    "AppConfig",
    "DatabaseConfig",
    "ImmutableBaseModel",
    "LoggingConfig",
]
