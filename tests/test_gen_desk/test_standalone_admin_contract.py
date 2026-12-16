"""Path: tests/test_gen_desk/test_standalone_admin_contract.py

Standalone package and downstream gen-desk-admin integration contract tests.

Operational Role:
    Verifies that gen_desk operates cleanly as a standalone core domain library
    without legacy system or cli packages present, and exposes every public
    symbol and SQLite provisioning surface required by gen-desk-admin.
"""

from __future__ import annotations

import importlib
from pathlib import Path

import pytest

import gen_desk
from gen_desk.core.config import AppConfig, DatabaseConfig
from gen_desk.core.introspectable import IntrospectableMixin
from gen_desk.db.schema.manager import SchemaManager
from gen_desk.db.schema.migrations import MIGRATION_REGISTRY
from gen_desk.db.session import DatabaseSessionManager
from gen_desk.entity.locations.collection import Locations
from gen_desk.entity.locations.util import import_file as import_locations_file
from gen_desk.entity.locations.util import save_to_db as save_locations_to_db
from gen_desk.entity.sites.collection import Sites
from gen_desk.entity.sites.util import import_file as import_sites_file
from gen_desk.entity.sites.util import save_to_db as save_sites_to_db

__version__ = "1.1.1+build.2"


@pytest.mark.unit
@pytest.mark.smoke
@pytest.mark.integrity
def test_standalone_package_has_no_legacy_system_or_cli() -> None:
    """Confirm legacy system and cli packages are absent from standalone gen-desk."""
    pkg_dir = Path(gen_desk.__file__).resolve().parent
    src_root = pkg_dir.parent

    assert not (src_root / "system").exists()
    assert not (src_root / "cli").exists()

    for retired_pkg in ("system", "cli"):
        with pytest.raises(ModuleNotFoundError):
            importlib.import_module(retired_pkg)


@pytest.mark.unit
@pytest.mark.smoke
@pytest.mark.integrity
def test_gen_desk_admin_public_import_contract() -> None:
    """Verify all public symbols imported by gen-desk-admin resolve cleanly."""
    exported_symbols = (
        AppConfig,
        DatabaseConfig,
        IntrospectableMixin,
        SchemaManager,
        MIGRATION_REGISTRY,
        DatabaseSessionManager,
        Locations,
        import_locations_file,
        save_locations_to_db,
        Sites,
        import_sites_file,
        save_sites_to_db,
    )
    assert all(symbol is not None for symbol in exported_symbols)
    assert len(MIGRATION_REGISTRY) > 0


@pytest.mark.integration
def test_standalone_sqlite_schema_provision_roundtrip(tmp_path: Path) -> None:
    """Verify standalone SchemaManager and DatabaseSessionManager provision SQLite cleanly."""
    db_file = tmp_path / "standalone_dev.db"
    session_mgr = DatabaseSessionManager(db_path=db_file)
    schema_mgr = SchemaManager(session_manager=session_mgr)
    applied = schema_mgr.init_db()

    assert db_file.is_file()
    assert len(applied) == len(MIGRATION_REGISTRY)
    assert schema_mgr.get_current_version() == max(m.version for m in MIGRATION_REGISTRY)
    with session_mgr.get_connection() as conn:
        rows = conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
        ).fetchall()
    table_names = {row[0] for row in rows}
    assert "locations" in table_names
    assert "sites" in table_names
