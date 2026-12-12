"""Path: tests/test_gen_desk/test_db/test_schema/test_manager.py

Unit, integration, and regression verification suite for SchemaManager.

Operational Role:
    1:1 verification suite for src/gda/db/schema/manager.py. Validates
    SchemaManager initialization, migration table bootstrap, pending/current
    version tracking, idempotent migration execution, and atomic multi-statement
    DDL rollback raising SchemaMigrationError on failure.
"""

from __future__ import annotations

from unittest.mock import patch

import pytest

import gen_desk.db.schema.manager as manager_mod
from gen_desk.db.exceptions import SchemaMigrationError
from gen_desk.db.schema.manager import SCHEMA_MIGRATIONS_TABLE, SchemaManager, _split_sql_statements
from gen_desk.db.schema.migrations import MIGRATION_REGISTRY, Migration
from gen_desk.db.session import DatabaseSessionManager

__version__ = "1.0.1+build.1"


# ==============================================================================
# GROUP 1: Smoke & Primary Entrypoints
# Note: Public __all__, default session binding, and init_db/idempotency smoke.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.smoke
def test_schema_manager_dunder_all_and_initialization(
    memory_session: DatabaseSessionManager,
) -> None:
    """Verify SchemaManager __all__, default session creation, and help() introspection."""
    assert manager_mod.__all__ == ["SCHEMA_MIGRATIONS_TABLE", "SchemaManager"]
    assert SCHEMA_MIGRATIONS_TABLE == "schema_migrations"

    default_mgr = SchemaManager()
    assert isinstance(default_mgr.session_manager, DatabaseSessionManager)

    manager = SchemaManager(session_manager=memory_session)
    assert manager.session_manager is memory_session
    assert manager.get_current_version() == 0

    help_text = manager.help(as_str=True)
    assert help_text is not None
    assert "SchemaManager Public Directory" in help_text
    assert "migrate" in help_text
    assert "init_db" in help_text


# ==============================================================================
# GROUP 2: Core Logic & Happy Paths
# Note: Pending migration inspection, idempotent migrate(), and SQL splitting.
# ==============================================================================


@pytest.mark.integration
def test_schema_manager_pending_migrate_and_idempotency(
    disk_session: DatabaseSessionManager,
) -> None:
    """Verify get_pending_migrations, init_db, and idempotent re-runs."""
    manager = SchemaManager(session_manager=disk_session)
    expected_versions = [m.version for m in MIGRATION_REGISTRY]
    latest_version = expected_versions[-1]

    pending_before = manager.get_pending_migrations()
    assert [m.version for m in pending_before] == expected_versions

    applied_first = manager.init_db()
    assert applied_first == expected_versions
    assert manager.get_current_version() == latest_version
    assert manager.get_pending_migrations() == []

    applied_second = manager.migrate()
    assert applied_second == []
    assert manager.get_current_version() == latest_version


@pytest.mark.unit
def test_split_sql_statements_handles_comments_and_trailing_fragment() -> None:
    """Verify _split_sql_statements skips comments/blanks and preserves trailing SQL."""
    sql = """
    -- Leading comment
    CREATE TABLE a (id INTEGER PRIMARY KEY);

    INSERT INTO a VALUES (1);
    SELECT 1
    """
    stmts = _split_sql_statements(sql)
    assert len(stmts) == 3
    assert stmts[0].startswith("CREATE TABLE a")
    assert stmts[2] == "SELECT 1"


# ==============================================================================
# GROUP 4: Error Handling & Validation Failures
# Note: Single-statement and multi-statement DDL rollback (GAP-01 / DEC-B6-002).
# ==============================================================================


@pytest.mark.integration
@pytest.mark.regression
def test_schema_manager_multi_statement_failure_rolls_back_atomically(
    disk_session: DatabaseSessionManager,
) -> None:
    """Verify mid-script DDL failure raises SchemaMigrationError and rolls back earlier DDL."""
    manager = SchemaManager(session_manager=disk_session)

    bad_migration = Migration(
        version=99,
        name="bad_multi_stmt_migration",
        up_sql=(
            "CREATE TABLE temp_should_rollback (id INTEGER PRIMARY KEY);\nINVALID SQL SYNTAX HERE;"
        ),
    )

    with patch("gen_desk.db.schema.manager.MIGRATION_REGISTRY", [bad_migration]):
        with pytest.raises(SchemaMigrationError) as exc_info:
            manager.migrate()

    assert exc_info.value.error_code == "ERR_DB_MIGRATION"
    assert "Migration 99 ('bad_multi_stmt_migration') failed" in exc_info.value.message
    assert exc_info.value.details["version"] == 99
    assert manager.get_current_version() == 0

    with disk_session.get_connection() as conn:
        tables = {
            row["name"]
            for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table';").fetchall()
        }
        assert "temp_should_rollback" not in tables
