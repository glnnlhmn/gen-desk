"""Path: src/gen_desk/db/schema/manager.py

Schema migration engine and DDL execution coordinator for GDA DB.

Operational Role:
    Inspects applied and pending migration versions against schema_migrations
    and applies multi-statement DDL scripts atomically inside
    DatabaseSessionManager transactions without sqlite3 executescript()
    implicit commits.

Classes:
    SchemaManager: Governs DDL provisioning, version inspection, and migrations.
"""

from __future__ import annotations

import sqlite3

from gen_desk.core.dates import utc_now_iso
from gen_desk.core.introspectable import IntrospectableMixin
from gen_desk.db.exceptions import DatabaseError, SchemaMigrationError
from gen_desk.db.schema.migrations import MIGRATION_REGISTRY, Migration
from gen_desk.db.session import DatabaseSessionManager

__version__ = "1.0.1+build.1"

__all__ = [
    "SCHEMA_MIGRATIONS_TABLE",
    "SchemaManager",
]

SCHEMA_MIGRATIONS_TABLE: str = "schema_migrations"


def _split_sql_statements(sql: str) -> list[str]:
    """Split a multi-statement SQL script into executable statements.

    Uses ``sqlite3.complete_statement()`` so semicolons inside string literals
    or trigger bodies are preserved while avoiding ``executescript()``'s
    implicit pre-execution COMMIT.
    """
    statements: list[str] = []
    buffer: list[str] = []

    for line in sql.splitlines():
        stripped = line.strip()
        if not buffer and (not stripped or stripped.startswith("--")):
            continue
        buffer.append(line)
        candidate = "\n".join(buffer)
        if sqlite3.complete_statement(candidate):
            statements.append(candidate.strip())
            buffer.clear()

    remainder = "\n".join(buffer).strip()
    if remainder:
        statements.append(remainder)
    return statements


class SchemaManager(IntrospectableMixin):
    """Manage SQLite DDL schema provisioning, migration execution, and inspection."""

    def __init__(self, session_manager: DatabaseSessionManager | None = None) -> None:
        """Initialize SchemaManager.

        Args:
            session_manager: Optional configured DatabaseSessionManager instance.
                Defaults to a new DatabaseSessionManager() if omitted.
        """
        self._session = session_manager or DatabaseSessionManager()

    @property
    def session_manager(self) -> DatabaseSessionManager:
        """Return the bound DatabaseSessionManager."""
        return self._session

    @staticmethod
    def ensure_migration_table(conn: sqlite3.Connection) -> None:
        """Ensure the schema_migrations tracking table exists.

        Args:
            conn: Active sqlite3.Connection.
        """
        conn.execute(
            f"""
            CREATE TABLE IF NOT EXISTS {SCHEMA_MIGRATIONS_TABLE} (
                version INTEGER PRIMARY KEY,
                name TEXT NOT NULL,
                applied_at TEXT NOT NULL
            );
            """
        )

    def get_applied_versions(self, conn: sqlite3.Connection) -> set[int]:
        """Query set of all migration versions previously applied.

        Args:
            conn: Active sqlite3.Connection.

        Returns:
            Set of applied integer migration versions.
        """
        self.ensure_migration_table(conn)
        cursor = conn.cursor()
        try:
            rows = cursor.execute(f"SELECT version FROM {SCHEMA_MIGRATIONS_TABLE};").fetchall()
            return {int(row[0]) for row in rows}
        finally:
            cursor.close()

    def get_current_version(self) -> int:
        """Get the highest migration version currently applied to the database.

        Returns:
            Highest integer version applied, or 0 if uninitialized.
        """
        with self._session.get_connection() as conn:
            applied = self.get_applied_versions(conn)
            return max(applied) if applied else 0

    def get_pending_migrations(self) -> list[Migration]:
        """Return all unapplied Migration descriptors in ascending version order.

        Returns:
            Ordered list of Migration objects not yet recorded in schema_migrations.
        """
        with self._session.get_connection() as conn:
            already_applied = self.get_applied_versions(conn)
            return [
                mig
                for mig in sorted(MIGRATION_REGISTRY, key=lambda m: m.version)
                if mig.version not in already_applied
            ]

    def migrate(self) -> list[int]:
        """Apply all outstanding schema migrations idempotently and atomically.

        Each migration executes all of its DDL statements via ``tx_conn.execute()``
        inside a single ``BEGIN IMMEDIATE`` transaction so any mid-script failure
        rolls back the entire migration cleanly.

        Returns:
            List of newly applied migration versions.

        Raises:
            SchemaMigrationError: On SQL migration execution failure.
        """
        applied_versions: list[int] = []

        with self._session.get_connection() as conn:
            already_applied = self.get_applied_versions(conn)

            for mig in sorted(MIGRATION_REGISTRY, key=lambda m: m.version):
                if mig.version in already_applied:
                    continue

                try:
                    with self._session.transaction(connection=conn) as tx_conn:
                        for statement in _split_sql_statements(mig.up_sql):
                            tx_conn.execute(statement)
                        now_iso = utc_now_iso()
                        tx_conn.execute(
                            f"""
                            INSERT INTO {SCHEMA_MIGRATIONS_TABLE} (version, name, applied_at)
                            VALUES (?, ?, ?);
                            """,
                            (mig.version, mig.name, now_iso),
                        )
                    applied_versions.append(mig.version)
                except (sqlite3.Error, DatabaseError) as err:
                    err_msg = err.message if isinstance(err, DatabaseError) else str(err)
                    raise SchemaMigrationError(
                        f"Migration {mig.version} ('{mig.name}') failed: {err_msg}",
                        details={"version": mig.version, "name": mig.name},
                    ) from err

        return applied_versions

    def init_db(self) -> list[int]:
        """Initialize and bootstrap database tables to latest schema version.

        Returns:
            List of applied migration versions.
        """
        return self.migrate()
