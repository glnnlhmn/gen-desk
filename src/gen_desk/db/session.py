"""Path: src/gen_desk/db/session.py

SQLite connection lifecycle, atomic transaction management, and WAL-safe utilities.

Operational Role:
    Provides DatabaseSessionManager enforcing WAL journal mode, foreign key
    integrity, busy timeouts, atomic transaction / savepoint boundaries,
    PRAGMA integrity/FK health checks, and WAL-safe online backups. Consumes
    DatabaseConfig and AppConfig from gen_desk.core.config as the single source of
    truth and translates low-level sqlite3 exceptions into gda.db.exceptions.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import NoReturn

from gen_desk.core.config import AppConfig, DatabaseConfig
from gen_desk.core.introspectable import IntrospectableMixin
from gen_desk.db.exceptions import (
    ConnectionTimeoutError,
    ConstraintViolationError,
    DatabaseConnectionError,
    DatabaseOperationalError,
    TransactionError,
)
from gen_desk.io.atomic import AtomicWriter

__version__ = "1.0.1+build.1"

__all__ = [
    "DatabaseSessionManager",
]

_LOCK_ERROR_TOKENS: tuple[str, ...] = ("locked", "busy")


class DatabaseSessionManager(IntrospectableMixin):
    """Manages SQLite connections, PRAGMA enforcement, nested transactions, and backups.

    Supports both physical disk databases (with automatic parent directory creation
    and WAL mode) and ephemeral in-memory databases (``:memory:``). All configuration
    and connection URI metadata is sourced from gen_desk.core.config.DatabaseConfig.
    """

    def __init__(
        self,
        db_path: Path | str | None = None,
        config: DatabaseConfig | AppConfig | None = None,
        *,
        env_name: str | None = None,
        root_path: Path | str | None = None,
    ) -> None:
        """Initialize the session manager with path, config, or environment settings.

        Args:
            db_path: Explicit path to SQLite database file or ':memory:'.
                Overrides config.db_path if provided.
            config: DatabaseConfig or AppConfig instance. If omitted and env_name is
                provided, loads environment configuration via AppConfig.for_environment().
            env_name: Optional environment key ('DEV', 'TEST', 'STAGING', 'PROD')
                resolved from pyproject.toml via AppConfig.for_environment().
            root_path: Optional workspace root path when resolving env_name.
        """
        if isinstance(config, AppConfig):
            base_cfg = config.database
        elif isinstance(config, DatabaseConfig):
            base_cfg = config
        elif env_name is not None:
            app_cfg = AppConfig.for_environment(env_name, root_path=root_path)
            base_cfg = app_cfg.database
        else:
            base_cfg = DatabaseConfig()

        if db_path is not None:
            normalized = DatabaseConfig.normalize_db_path(db_path)
            base_cfg = base_cfg.model_copy(update={"db_path": normalized})

        self._config: DatabaseConfig = base_cfg
        self._db_path: Path | str = self._config.db_path
        self._savepoint_counter: int = 0

    @property
    def db_path(self) -> Path | str:
        """Return the resolved database path or ':memory:' identifier."""
        return self._db_path

    @property
    def config(self) -> DatabaseConfig:
        """Return the active DatabaseConfig governing this session manager."""
        return self._config

    @property
    def is_in_memory(self) -> bool:
        """Indicate whether the target database is an in-memory instance."""
        return self._config.is_in_memory

    @property
    def connection_string(self) -> str:
        """Return the canonical connection URI string from DatabaseConfig."""
        return self._config.connection_string

    # ==========================================================================
    # INTERNAL CONNECTION & ERROR TRANSLATION HELPERS
    # ==========================================================================

    def _ensure_parent_directory(self) -> None:
        """Ensure parent directory exists on disk for file-backed databases."""
        if not self.is_in_memory:
            target = Path(self._db_path)
            AtomicWriter.ensure_directory(target.parent)

    def _apply_pragmas(self, conn: sqlite3.Connection) -> None:
        """Apply mandatory GDA concurrency and integrity PRAGMAs to a connection."""
        cursor = conn.cursor()
        try:
            cursor.execute(f"PRAGMA busy_timeout = {self._config.busy_timeout};")
            fk_state = "ON" if self._config.foreign_keys else "OFF"
            cursor.execute(f"PRAGMA foreign_keys = {fk_state};")
            cursor.execute(f"PRAGMA synchronous = {self._config.synchronous};")
            if not self.is_in_memory:
                cursor.execute(f"PRAGMA journal_mode = {self._config.journal_mode};")
        finally:
            cursor.close()

    def _translate_and_raise(self, exc: sqlite3.Error, context: str) -> NoReturn:
        """Translate a raw sqlite3.Error into the canonical gda.db.exceptions hierarchy."""
        msg = str(exc)
        lower_msg = msg.lower()
        details = {"db_path": str(self._db_path), "context": context}

        if isinstance(exc, sqlite3.IntegrityError):
            raise ConstraintViolationError(msg, details=details) from exc

        if isinstance(exc, sqlite3.OperationalError):
            if any(token in lower_msg for token in _LOCK_ERROR_TOKENS):
                raise ConnectionTimeoutError(msg, details=details) from exc
            raise DatabaseOperationalError(msg, details=details) from exc

        if context == "connection":
            raise DatabaseConnectionError(msg, details=details) from exc

        raise TransactionError(msg, details=details) from exc

    # ==========================================================================
    # CONNECTION & TRANSACTION CONTEXT MANAGERS
    # ==========================================================================

    def connect(self) -> sqlite3.Connection:
        """Open and configure a new sqlite3.Connection with GDA PRAGMAs applied."""
        try:
            self._ensure_parent_directory()
        except OSError as err:
            raise DatabaseConnectionError(
                f"Filesystem error preparing directory for '{self._db_path}': {err}",
                details={"db_path": str(self._db_path)},
            ) from err

        try:
            conn = sqlite3.connect(
                str(self._db_path),
                timeout=self._config.busy_timeout / 1000.0,
                isolation_level=None,
            )
            conn.row_factory = sqlite3.Row
        except sqlite3.Error as err:
            raise DatabaseConnectionError(
                f"Failed to connect to SQLite database '{self._db_path}': {err}",
                details={"db_path": str(self._db_path)},
            ) from err

        try:
            self._apply_pragmas(conn)
        except sqlite3.Error as err:
            conn.close()
            self._translate_and_raise(err, context="pragma")
        except Exception as err:
            conn.close()
            raise DatabaseConnectionError(
                f"Unexpected error applying PRAGMAs to '{self._db_path}': {err}",
                details={"db_path": str(self._db_path)},
            ) from err

        return conn

    @contextmanager
    def get_connection(self) -> Iterator[sqlite3.Connection]:
        """Yield a configured sqlite3.Connection and close it deterministically."""
        conn = self.connect()
        try:
            yield conn
        except sqlite3.Error as err:
            self._translate_and_raise(err, context="query")
        finally:
            conn.close()

    @contextmanager
    def _root_transaction(self, conn: sqlite3.Connection) -> Iterator[sqlite3.Connection]:
        """Manage a top-level BEGIN IMMEDIATE transaction on conn."""
        try:
            conn.execute("BEGIN IMMEDIATE;")
        except sqlite3.Error as err:
            self._translate_and_raise(err, context="begin_transaction")

        try:
            yield conn
        except Exception:
            if conn.in_transaction:
                try:
                    conn.execute("ROLLBACK;")
                except sqlite3.Error as rb_err:
                    raise TransactionError(
                        f"Failed to roll back transaction on '{self._db_path}': {rb_err}",
                        details={"db_path": str(self._db_path)},
                    ) from rb_err
            raise
        else:
            if conn.in_transaction:
                try:
                    conn.execute("COMMIT;")
                except sqlite3.Error as cm_err:
                    self._translate_and_raise(cm_err, context="commit_transaction")

    @contextmanager
    def _nested_savepoint(self, conn: sqlite3.Connection) -> Iterator[sqlite3.Connection]:
        """Manage a nested SAVEPOINT inside an already-active transaction on conn."""
        self._savepoint_counter += 1
        sp_name = f"sp_{self._savepoint_counter}"
        try:
            conn.execute(f"SAVEPOINT {sp_name};")
        except sqlite3.Error as err:
            self._translate_and_raise(err, context="savepoint_begin")

        try:
            yield conn
        except Exception:
            if conn.in_transaction:
                try:
                    conn.execute(f"ROLLBACK TO SAVEPOINT {sp_name};")
                    conn.execute(f"RELEASE SAVEPOINT {sp_name};")
                except sqlite3.Error as sp_rb_err:
                    raise TransactionError(
                        f"Failed to roll back savepoint '{sp_name}': {sp_rb_err}",
                        details={"db_path": str(self._db_path), "savepoint": sp_name},
                    ) from sp_rb_err
            raise
        else:
            if conn.in_transaction:
                try:
                    conn.execute(f"RELEASE SAVEPOINT {sp_name};")
                except sqlite3.Error as sp_rel_err:
                    self._translate_and_raise(sp_rel_err, context="savepoint_release")

    @contextmanager
    def transaction(
        self,
        connection: sqlite3.Connection | None = None,
    ) -> Iterator[sqlite3.Connection]:
        """Yield a connection within an atomic transaction or nested savepoint."""
        if connection is not None:
            if connection.in_transaction:
                with self._nested_savepoint(connection) as sp_conn:
                    yield sp_conn
            else:
                with self._root_transaction(connection) as tx_conn:
                    yield tx_conn
            return

        with self.get_connection() as managed_conn:
            with self._root_transaction(managed_conn) as tx_conn:
                yield tx_conn

    # ==========================================================================
    # INTEGRITY CHECKS & WAL-SAFE BACKUP
    # ==========================================================================

    def check_integrity(self) -> tuple[bool, list[str]]:
        """Run PRAGMA integrity_check and PRAGMA foreign_key_check on the database."""
        issues: list[str] = []
        with self.get_connection() as conn:
            integrity_rows = conn.execute("PRAGMA integrity_check;").fetchall()
            for row in integrity_rows:
                msg = str(row[0])
                if msg.lower() != "ok":
                    issues.append(f"Integrity check: {msg}")

            fk_rows = conn.execute("PRAGMA foreign_key_check;").fetchall()
            for fk_row in fk_rows:
                table = fk_row["table"] if "table" in fk_row.keys() else fk_row[0]
                rowid = fk_row["rowid"] if "rowid" in fk_row.keys() else fk_row[1]
                parent = fk_row["parent"] if "parent" in fk_row.keys() else fk_row[2]
                issues.append(
                    f"FK violation in table '{table}' rowid={rowid} referencing '{parent}'"
                )

        return len(issues) == 0, issues

    def backup_to(self, destination_path: Path | str) -> Path:
        """Create a consistent SQLite online backup snapshot at destination_path."""
        dest = Path(destination_path)
        try:
            AtomicWriter.ensure_directory(dest.parent)
        except OSError as err:
            raise DatabaseConnectionError(
                f"Failed to prepare backup directory for '{dest}': {err}",
                details={"destination": str(dest)},
            ) from err

        with self.get_connection() as src_conn:
            try:
                dst_conn = sqlite3.connect(str(dest))
            except sqlite3.Error as err:
                self._translate_and_raise(err, context="backup_connect")
            try:
                src_conn.backup(dst_conn)
            except sqlite3.Error as err:
                self._translate_and_raise(err, context="backup_copy")
            finally:
                dst_conn.close()

        return dest
