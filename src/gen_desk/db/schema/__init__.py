"""Path: src/gen_desk/db/schema/__init__.py

Schema management facade for GDA persistence layer.

Operational Role:
    Exports SchemaManager, Migration dataclass, and MIGRATION_REGISTRY for public access.
"""

from __future__ import annotations

from gen_desk.db.schema.manager import SchemaManager
from gen_desk.db.schema.migrations import MIGRATION_REGISTRY, Migration

__version__ = "1.0.1+build.1"

__all__ = [
    "MIGRATION_REGISTRY",
    "Migration",
    "SchemaManager",
]
