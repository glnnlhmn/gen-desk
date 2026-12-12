"""Path: tests/test_gen_desk/test_db/test_session.py

Behavioral contract and verification test suite for DatabaseSessionManager.

Operational Role:
    Validates AppConfig/DatabaseConfig binding, environment resolution, SQLite
    connection lifecycle, PRAGMA policies (WAL, foreign_keys, busy_timeout),
    atomic transaction boundaries with BEGIN IMMEDIATE, nested savepoint
    isolation, PRAGMA integrity/FK checks, WAL-safe online backups, and driver
    exception translation contracts.
"""

from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Any
from unittest.mock import MagicMock, patch

import pytest

import gen_desk.db.session as session_mod
from gen_desk.core.config import AppConfig, DatabaseConfig
from gen_desk.db.exceptions import (
    ConnectionTimeoutError,
    ConstraintViolationError,
    DatabaseConnectionError,
    DatabaseOperationalError,
    TransactionError,
)
from gen_desk.db.session import DatabaseSessionManager

__version__ = "1.1.1+build.1"


# ==============================================================================
# GROUP 1: Smoke & Primary Entrypoints
# Note: Public __all__, default binding, and PRAGMA smoke check.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.smoke
def test_session_manager_dunder_all_and_initialization_defaults(
    memory_session: DatabaseSessionManager,
) -> None:
    """Verify session manager __all__, default binding, and IntrospectableMixin help()."""
    assert session_mod.__all__ == ["DatabaseSessionManager"]

    manager = DatabaseSessionManager()
    assert manager.db_path == Path("data/archive.db")
    assert manager.is_in_memory is False
    assert manager.connection_string == "sqlite:///data/archive.db"
    assert manager.config.journal_mode == "WAL"
    assert manager.config.busy_timeout == 5000

    assert memory_session.db_path == ":memory:"
    assert memory_session.is_in_memory is True
    assert memory_session.config.is_in_memory is True
    assert memory_session.connection_string == "sqlite:///:memory:"

    help_text = memory_session.help(as_str=True)
    assert help_text is not None
    assert "DatabaseSessionManager Public Directory" in help_text
    assert "get_connection" in help_text
    assert "transaction" in help_text


# ==============================================================================
# GROUP 2: Core Logic & Happy Paths
# Note: Config/env resolution, PRAGMAs, Row factory, transactions, savepoints.
# ==============================================================================


@pytest.mark.unit
def test_session_manager_custom_config_app_config_and_env_resolution(tmp_path: Path) -> None:
    """Verify custom DatabaseConfig, AppConfig, env_name, and db_path override."""
    custom_path = tmp_path / "custom.db"
    cfg = DatabaseConfig(db_path=custom_path, busy_timeout=2500, journal_mode="DELETE")
    manager = DatabaseSessionManager(config=cfg)
    assert manager.db_path == custom_path
    assert manager.config.busy_timeout == 2500
    assert manager.config.journal_mode == "DELETE"

    app_cfg = AppConfig(root_path=tmp_path, database=cfg)
    assert DatabaseSessionManager(config=app_cfg).db_path == custom_path

    override_path = tmp_path / "override.db"
    override_mgr = DatabaseSessionManager(db_path=override_path, config=cfg)
    assert override_mgr.db_path == override_path

    pyproject = tmp_path / "pyproject.toml"
    pyproject.write_text(
        """
[tool.gen_desk.environments.PROD]
db_name = "gda_prod.db"
db_path = "data/db/gda_prod.db"
timeout_seconds = 30.0
""",
        encoding="utf-8",
    )
    env_mgr = DatabaseSessionManager(env_name="PROD", root_path=tmp_path)
    assert env_mgr.db_path == Path("data/db/gda_prod.db")
    assert env_mgr.config.db_name == "gda_prod.db"
    assert env_mgr.config.busy_timeout == 30000


@pytest.mark.unit
def test_session_manager_foreign_keys_off_and_row_factory(
    memory_session: DatabaseSessionManager,
) -> None:
    """Verify foreign_keys=False option and sqlite3.Row dict-like row access."""
    cfg = DatabaseConfig(db_path=":memory:", foreign_keys=False)
    fk_off_mgr = DatabaseSessionManager(config=cfg)
    with fk_off_mgr.get_connection() as conn:
        assert conn.execute("PRAGMA foreign_keys;").fetchone()[0] == 0

    with memory_session.get_connection() as conn:
        row = conn.execute("SELECT 42 AS answer, 'GDA' AS label;").fetchone()
        assert isinstance(row, sqlite3.Row)
        assert row["answer"] == 42
        assert row["label"] == "GDA"


@pytest.mark.integration
def test_session_manager_pragmas_transactions_and_savepoints(tmp_path: Path) -> None:
    """Verify WAL PRAGMAs on disk, root commit/rollback, and nested SAVEPOINT isolation."""
    db_file = tmp_path / "nested" / "dir" / "tx_test.db"
    manager = DatabaseSessionManager(db_path=db_file)

    with manager.get_connection() as conn:
        assert conn.execute("PRAGMA journal_mode;").fetchone()[0].upper() == "WAL"
        assert conn.execute("PRAGMA foreign_keys;").fetchone()[0] == 1
        assert conn.execute("PRAGMA busy_timeout;").fetchone()[0] == 5000
        assert conn.execute("PRAGMA synchronous;").fetchone()[0] in (1, "NORMAL")

    with manager.transaction() as tx:
        tx.execute("CREATE TABLE items (id TEXT PRIMARY KEY, val TEXT);")
        tx.execute("INSERT INTO items VALUES ('1', 'committed');")

    with pytest.raises(RuntimeError, match="abort"):
        with manager.transaction() as tx:
            tx.execute("INSERT INTO items VALUES ('2', 'rolled_back');")
            raise RuntimeError("abort")

    with manager.get_connection() as conn:
        assert [r["id"] for r in conn.execute("SELECT id FROM items;").fetchall()] == ["1"]
        with manager.transaction(conn) as shared_tx:
            shared_tx.execute("INSERT INTO items VALUES ('3', 'shared_conn_commit');")
        assert [r["id"] for r in conn.execute("SELECT id FROM items ORDER BY id;").fetchall()] == [
            "1",
            "3",
        ]

    with manager.transaction() as outer_tx:
        outer_tx.execute("CREATE TABLE logs (id INTEGER PRIMARY KEY, msg TEXT);")
        outer_tx.execute("INSERT INTO logs (msg) VALUES ('outer_start');")
        with manager.transaction(outer_tx) as inner_ok:
            inner_ok.execute("INSERT INTO logs (msg) VALUES ('inner_committed');")
        with pytest.raises(ValueError, match="inner failure"):
            with manager.transaction(outer_tx) as inner_fail:
                inner_fail.execute("INSERT INTO logs (msg) VALUES ('inner_rolled_back');")
                raise ValueError("inner failure")
        outer_tx.execute("INSERT INTO logs (msg) VALUES ('outer_end');")

    with manager.get_connection() as conn:
        msgs = [r["msg"] for r in conn.execute("SELECT msg FROM logs ORDER BY id;").fetchall()]
        assert msgs == ["outer_start", "inner_committed", "outer_end"]


# ==============================================================================
# GROUP 4: Error Handling & Validation Failures
# Note: Integrity, operational, lock contention (RARE-01), and connect/pragma faults.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.regression
def test_session_manager_translates_integrity_operational_and_lock_errors(
    disk_session: DatabaseSessionManager,
    memory_session: DatabaseSessionManager,
) -> None:
    """Verify IntegrityError, OperationalError, locked/busy (RARE-01), and connect faults."""
    with disk_session.transaction() as tx:
        tx.execute("CREATE TABLE uniq_test (code TEXT PRIMARY KEY);")
        tx.execute("INSERT INTO uniq_test VALUES ('A');")

    with pytest.raises(ConstraintViolationError) as exc_int:
        with disk_session.transaction() as tx:
            tx.execute("INSERT INTO uniq_test VALUES ('A');")
    assert exc_int.value.error_code == "ERR_DB_CONSTRAINT"

    with pytest.raises(DatabaseOperationalError) as exc_op:
        with disk_session.get_connection() as conn:
            conn.execute("SELECT * FROM non_existent_table;")
    assert exc_op.value.error_code == "ERR_DB_OPERATIONAL"

    with pytest.raises(DatabaseOperationalError, match="explicit domain error"):
        with disk_session.get_connection():
            raise DatabaseOperationalError("explicit domain error")

    with pytest.raises(DatabaseOperationalError, match="explicit tx error"):
        with disk_session.transaction():
            raise DatabaseOperationalError("explicit tx error")

    with pytest.raises(ConnectionTimeoutError) as exc_lock:
        memory_session._translate_and_raise(
            sqlite3.OperationalError("database is locked"), context="write"
        )
    assert exc_lock.value.error_code == "ERR_DB_TIMEOUT"

    with pytest.raises(DatabaseConnectionError):
        memory_session._translate_and_raise(sqlite3.Error("driver failure"), context="connection")

    with pytest.raises(TransactionError):
        memory_session._translate_and_raise(sqlite3.Error("generic tx error"), context="commit")

    with patch("sqlite3.connect", side_effect=sqlite3.Error("cannot open")):
        with pytest.raises(DatabaseConnectionError, match="Failed to connect"):
            memory_session.connect()

    with patch.object(
        DatabaseSessionManager,
        "_ensure_parent_directory",
        side_effect=OSError("read-only filesystem"),
    ):
        with pytest.raises(DatabaseConnectionError, match="Filesystem error"):
            memory_session.connect()


@pytest.mark.unit
@pytest.mark.regression
def test_session_manager_closes_connection_on_pragma_fault_and_tx_driver_branches(
    tmp_path: Path,
    memory_session: DatabaseSessionManager,
) -> None:
    """Verify connection cleanup on pragma failure (RARE-02) and transaction/savepoint faults."""
    nested_mgr = DatabaseSessionManager(db_path=tmp_path / "deep" / "sub" / "fault.db")
    with patch.object(
        DatabaseSessionManager,
        "_apply_pragmas",
        side_effect=sqlite3.OperationalError("pragma failed"),
    ):
        with pytest.raises(DatabaseOperationalError, match="pragma failed"):
            nested_mgr.connect()

    with patch.object(
        DatabaseSessionManager,
        "_apply_pragmas",
        side_effect=RuntimeError("unexpected pragma error"),
    ):
        with pytest.raises(DatabaseConnectionError, match="unexpected pragma error"):
            nested_mgr.connect()

    # BEGIN IMMEDIATE lock contention (RARE-01)
    mock_conn = MagicMock(spec=sqlite3.Connection)
    mock_conn.in_transaction = False
    mock_conn.execute.side_effect = sqlite3.OperationalError("database is locked")
    with pytest.raises(ConnectionTimeoutError):
        with memory_session._root_transaction(mock_conn):
            pass

    # ROLLBACK fails
    mock_conn_rb = MagicMock(spec=sqlite3.Connection)
    mock_conn_rb.in_transaction = True
    mock_conn_rb.execute.side_effect = lambda sql: (
        (_ for _ in ()).throw(sqlite3.Error("rb fail")) if sql == "ROLLBACK;" else None
    )
    with pytest.raises(TransactionError, match="Failed to roll back transaction"):
        with memory_session._root_transaction(mock_conn_rb):
            raise RuntimeError("trigger rollback")

    # COMMIT fails
    mock_conn_cm = MagicMock(spec=sqlite3.Connection)
    mock_conn_cm.in_transaction = True
    mock_conn_cm.execute.side_effect = lambda sql: (
        (_ for _ in ()).throw(sqlite3.Error("cm fail")) if sql == "COMMIT;" else None
    )
    with pytest.raises(TransactionError, match="cm fail"):
        with memory_session._root_transaction(mock_conn_cm):
            pass

    # Manual commit/rollback (in_transaction False on exit)
    mock_conn_manual = MagicMock(spec=sqlite3.Connection)
    mock_conn_manual.in_transaction = False
    with memory_session._root_transaction(mock_conn_manual):
        pass
    with pytest.raises(RuntimeError):
        with memory_session._root_transaction(mock_conn_manual):
            raise RuntimeError("already rolled back")

    # SAVEPOINT begin, rollback, body error, and release faults
    mock_sp_begin = MagicMock(spec=sqlite3.Connection)
    mock_sp_begin.execute.side_effect = sqlite3.Error("sp begin")
    with pytest.raises(TransactionError):
        with memory_session._nested_savepoint(mock_sp_begin):
            pass

    mock_sp_rb = MagicMock(spec=sqlite3.Connection)
    mock_sp_rb.execute.side_effect = lambda sql: (
        (_ for _ in ()).throw(sqlite3.Error("sp rb"))
        if sql.startswith("ROLLBACK TO SAVEPOINT")
        else None
    )
    with pytest.raises(TransactionError, match="Failed to roll back savepoint"):
        with memory_session._nested_savepoint(mock_sp_rb):
            raise RuntimeError("trigger sp rb")

    mock_sp_err = MagicMock(spec=sqlite3.Connection)
    with pytest.raises(sqlite3.IntegrityError, match="dup in sp"):
        with memory_session._nested_savepoint(mock_sp_err):
            raise sqlite3.IntegrityError("dup in sp")
    with pytest.raises(DatabaseOperationalError):
        with memory_session._nested_savepoint(mock_sp_err):
            raise DatabaseOperationalError("domain err in sp")

    mock_sp_rel = MagicMock(spec=sqlite3.Connection)
    mock_sp_rel.execute.side_effect = lambda sql: (
        (_ for _ in ()).throw(sqlite3.Error("sp rel"))
        if sql.startswith("RELEASE SAVEPOINT")
        else None
    )
    with pytest.raises(TransactionError, match="sp rel"):
        with memory_session._nested_savepoint(mock_sp_rel):
            pass


# ==============================================================================
# GROUP 5: Filesystem, CLI & Integration
# Note: check_integrity() and WAL-safe backup_to() verification.
# ==============================================================================


@pytest.mark.integration
def test_session_manager_check_integrity_and_backup_to(
    disk_session: DatabaseSessionManager,
    tmp_path: Path,
) -> None:
    """Verify check_integrity() reports healthy/FK issues and backup_to() creates WAL-safe copies."""
    with disk_session.transaction() as tx:
        tx.execute("CREATE TABLE parents (id INTEGER PRIMARY KEY);")
        tx.execute(
            "CREATE TABLE children (id INTEGER PRIMARY KEY, pid INTEGER REFERENCES parents(id));"
        )
        tx.execute("INSERT INTO parents VALUES (1);")
        tx.execute("INSERT INTO children VALUES (10, 1);")

    is_ok, issues = disk_session.check_integrity()
    assert is_ok is True
    assert issues == []

    # Backup to a nested directory and verify contents are intact
    backup_path = disk_session.backup_to(tmp_path / "backups" / "snapshot.db")
    assert backup_path.exists()
    backup_mgr = DatabaseSessionManager(db_path=backup_path)
    with backup_mgr.get_connection() as conn:
        assert conn.execute("SELECT COUNT(*) FROM children;").fetchone()[0] == 1

    # Simulate integrity_check anomaly and FK violation reporting
    fk_off_mgr = DatabaseSessionManager(
        config=DatabaseConfig(db_path=disk_session.db_path, foreign_keys=False)
    )
    with fk_off_mgr.transaction() as tx:
        tx.execute("INSERT INTO children VALUES (20, 999);")
    is_ok_fk, fk_issues = disk_session.check_integrity()
    assert is_ok_fk is False
    assert any("FK violation in table 'children'" in msg for msg in fk_issues)

    # Mock integrity_check non-ok row
    mock_conn = MagicMock(spec=sqlite3.Connection)
    mock_conn.execute.side_effect = [
        MagicMock(fetchall=lambda: [("corrupt page 2",)]),
        MagicMock(fetchall=lambda: []),
    ]
    with patch.object(disk_session, "get_connection") as mock_get:
        mock_get.return_value.__enter__.return_value = mock_conn
        ok_corrupt, corrupt_issues = disk_session.check_integrity()
        assert ok_corrupt is False
        assert corrupt_issues == ["Integrity check: corrupt page 2"]

    # Backup error handling: directory prep failure and dst_conn open failure
    with patch(
        "gen_desk.db.session.AtomicWriter.ensure_directory", side_effect=OSError("no perms")
    ):
        with pytest.raises(DatabaseConnectionError, match="Failed to prepare backup directory"):
            disk_session.backup_to(tmp_path / "bad_dir" / "fail.db")

    real_connect = sqlite3.connect
    call_count = 0

    def _fail_on_dst_connect(database: Any, *args: Any, **kwargs: Any) -> sqlite3.Connection:
        nonlocal call_count
        call_count += 1
        if call_count == 2:
            raise sqlite3.OperationalError("disk full")
        dst_conn: sqlite3.Connection = real_connect(database, *args, **kwargs)
        return dst_conn

    with patch("sqlite3.connect", side_effect=_fail_on_dst_connect):
        with pytest.raises(DatabaseOperationalError, match="disk full"):
            disk_session.backup_to(tmp_path / "backups" / "fail.db")


@pytest.mark.unit
def test_session_savepoint_inactive_transaction_and_backup_copy_error(tmp_path: Path) -> None:
    """Cover inactive-transaction savepoint exits and backup_copy sqlite3.Error translation."""
    session = DatabaseSessionManager(tmp_path / "edge_cases.db")

    # _nested_savepoint: normal exit and exception exit when conn.in_transaction is False
    mock_conn = MagicMock(spec=sqlite3.Connection)
    mock_conn.in_transaction = False

    with session._nested_savepoint(mock_conn):
        pass

    with pytest.raises(RuntimeError, match="boom"):
        with session._nested_savepoint(mock_conn):
            raise RuntimeError("boom")

    executed_sql = [call.args[0] for call in mock_conn.execute.call_args_list]
    assert len(executed_sql) == 2
    assert all(sql.startswith("SAVEPOINT ") for sql in executed_sql)

    # backup_to: src_conn.backup(dst_conn) raises sqlite3.OperationalError -> backup_copy
    mock_src = MagicMock(spec=sqlite3.Connection)
    mock_src.backup.side_effect = sqlite3.OperationalError("backup copy failed")
    with patch.object(session, "get_connection") as mock_get:
        mock_get.return_value.__enter__.return_value = mock_src
        with pytest.raises(DatabaseOperationalError, match="backup copy failed"):
            session.backup_to(tmp_path / "backups" / "copy_fail.db")
