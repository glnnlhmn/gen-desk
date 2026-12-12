"""Path: tests/test_gen_desk/test_db/test_schema/test_schema_contract.py

Interface contract verification test suite for gda.db.schema (__init__.py).

Operational Role:
    1:1 verification suite for src/gda/db/schema/__init__.py. Validates __all__
    exports, alphabetical sorting, and re-export identity for SchemaManager,
    Migration, and MIGRATION_REGISTRY.
"""

from __future__ import annotations

import pytest

import gen_desk.db.schema as schema_pkg
from gen_desk.db.schema.manager import SchemaManager
from gen_desk.db.schema.migrations import MIGRATION_REGISTRY, Migration

__version__ = "1.0.1+build.1"


# ==============================================================================
# GROUP 1: Smoke & Primary Entrypoints
# Note: Schema facade __all__ and re-export identity contract.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.smoke
@pytest.mark.integrity
def test_schema_package_facade_contract() -> None:
    """Verify gda.db.schema.__all__ is sorted and re-exports canonical symbols."""
    assert schema_pkg.__all__ == ["MIGRATION_REGISTRY", "Migration", "SchemaManager"]
    assert schema_pkg.__all__ == sorted(schema_pkg.__all__)
    assert schema_pkg.SchemaManager is SchemaManager
    assert schema_pkg.Migration is Migration
    assert schema_pkg.MIGRATION_REGISTRY is MIGRATION_REGISTRY
