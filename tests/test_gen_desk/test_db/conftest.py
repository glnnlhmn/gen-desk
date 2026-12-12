"""Path: tests/test_gen_desk/test_db/conftest.py

Shared pytest fixtures scoped to tests/test_gda/test_db/.

Operational Role:
    Provides ephemeral in-memory DatabaseSessionManager fixtures while
    inheriting disk_session, migrated_db_session, seeded_session, valid_audit,
    and fixed_utc_timestamp from tests/test_gda/conftest.py.
"""

from __future__ import annotations

import pytest

from gen_desk.db.session import DatabaseSessionManager

__version__ = "1.0.1+build.1"

__all__ = [
    "memory_session",
]


@pytest.fixture
def memory_session() -> DatabaseSessionManager:
    """Provide a fresh ephemeral in-memory DatabaseSessionManager."""
    return DatabaseSessionManager(db_path=":memory:")
