"""Path: tests/test_gen_desk/test_repository/test_base.py

Unit, integration, and regression tests for BaseSQLiteRepository.

Operational Role:
    1:1 verification suite for src/gen_desk/repository/base.py. Validates CRUD
    operations, colon-delimited URN lookup and boundary inputs, count/pagination/
    year-range queries, mid-batch upsert_many rollback atomicity, and
    DatabaseError / EntityMappingError translation to RepositoryError.
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pytest

import gen_desk.repository.base as base_mod
from gen_desk.db.exceptions import EntityMappingError
from gen_desk.db.mapper.base import BaseRowMapper
from gen_desk.db.session import DatabaseSessionManager
from gen_desk.model.atom.id import SiteID
from gen_desk.repository.base import BaseSQLiteRepository
from gen_desk.repository.errors import (
    DuplicateRecordError,
    RecordNotFoundError,
    RepositoryError,
)
from gen_desk.repository.query import SortOrder

__version__ = "1.1.1+build.2"


@dataclass(frozen=True)
class DummySourceRecord:
    """Lightweight domain record for testing BaseSQLiteRepository."""

    id: SiteID
    canonical_urn: str
    title: str
    year: int


class DummyRecordMapper(BaseRowMapper[DummySourceRecord]):
    """Row mapper for DummySourceRecord."""

    def __init__(self) -> None:
        """Initialize DummyRecordMapper."""
        super().__init__(DummySourceRecord)

    def to_row(self, entity: DummySourceRecord) -> dict[str, Any]:
        """Serialize DummySourceRecord to SQLite row dict."""
        if entity.title.startswith("FAIL_TO_ROW"):
            raise EntityMappingError("Simulated serialization failure")
        return {
            "id": entity.id.value,
            "canonical_urn": entity.canonical_urn,
            "title": entity.title,
            "year": entity.year,
        }

    def from_row(self, row: sqlite3.Row | dict[str, Any]) -> DummySourceRecord:
        """Hydrate DummySourceRecord from SQLite row."""
        data = dict(row)
        if str(data.get("title", "")).startswith("FAIL_FROM_ROW"):
            raise EntityMappingError("Simulated hydration failure")
        return DummySourceRecord(
            id=SiteID(data["id"]),
            canonical_urn=str(data["canonical_urn"]),
            title=str(data["title"]),
            year=int(data["year"]),
        )


class DummyRecordRepository(BaseSQLiteRepository[DummySourceRecord, SiteID]):
    """Concrete repository implementation for DummySourceRecord."""

    @property
    def table_name(self) -> str:
        """Return test table name."""
        return "dummy_records"


@pytest.fixture
def repo(tmp_path: Path) -> DummyRecordRepository:
    """Provision an initialized SQLite database and DummyRecordRepository."""
    db_file = tmp_path / "test_repo.db"
    session = DatabaseSessionManager(db_path=db_file)
    with session.transaction() as conn:
        conn.execute(
            """
            CREATE TABLE dummy_records (
                id TEXT PRIMARY KEY,
                canonical_urn TEXT NOT NULL UNIQUE,
                title TEXT NOT NULL,
                year INTEGER NOT NULL
            );
            """
        )
    return DummyRecordRepository(mapper=DummyRecordMapper(), session_manager=session)


def _make_record(idx: int, title: str = "Record", year: int = 1900) -> DummySourceRecord:
    """Create a DummySourceRecord test fixture."""
    return DummySourceRecord(
        id=SiteID(f"SID-{idx:06d}"),
        canonical_urn=f"urn:gda:dummy:{idx:03d}",
        title=f"{title} {idx}",
        year=year,
    )


# ==============================================================================
# GROUP 1: Smoke & Primary Entrypoints
# Note: Public __all__ manifest and default session binding smoke check.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.smoke
@pytest.mark.integrity
def test_base_repository_dunder_all_and_properties(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Verify gda.repository.base.__all__ and repository default session properties."""
    assert base_mod.__all__ == sorted(base_mod.__all__)

    default_db = tmp_path / "default.db"
    monkeypatch.setenv("GEN_DESK_DB_PATH", str(default_db))
    mapper = DummyRecordMapper()
    default_repo = DummyRecordRepository(mapper=mapper)
    assert default_repo.table_name == "dummy_records"
    assert default_repo.primary_key == "id"
    assert default_repo.mapper is mapper
    assert isinstance(default_repo.session_manager, DatabaseSessionManager)


# ==============================================================================
# GROUP 2: Core Logic & Happy Paths
# Note: Insert, get, upsert, delete, count, list_all, find_by, and year ranges.
# ==============================================================================


@pytest.mark.integration
def test_insert_get_get_or_raise_and_duplicate_detection(
    repo: DummyRecordRepository,
) -> None:
    """Verify insert, get, get_or_raise, get_by_urn, exists, and DuplicateRecordError."""
    rec = _make_record(1, title="Parish Register", year=1885)
    assert repo.exists(rec.id) is False
    assert repo.get(rec.id) is None

    with pytest.raises(RecordNotFoundError) as exc_info:
        repo.get_or_raise(rec.id)
    assert exc_info.value.table_name == "dummy_records"

    persisted = repo.insert(rec)
    assert persisted == rec
    assert repo.exists(rec.id) is True
    assert repo.exists(rec.id.value) is True

    loaded = repo.get(rec.id)
    assert loaded == rec
    assert repo.get_or_raise(rec.id.value) == rec
    assert repo.get_by_urn(rec.canonical_urn) == rec
    assert repo.get_by_urn("urn:gda:dummy:missing") is None

    with pytest.raises(DuplicateRecordError):
        repo.insert(rec)


@pytest.mark.integration
def test_upsert_upsert_many_and_delete(repo: DummyRecordRepository) -> None:
    """Verify upsert, upsert_many (including empty batch), delete, and delete_where."""
    assert repo.upsert_many([]) == 0

    r1 = _make_record(1, title="Original", year=1870)
    r2 = _make_record(2, title="Second", year=1880)
    r3 = _make_record(3, title="Third", year=1890)

    assert repo.upsert_many([r1, r2, r3]) == 3
    assert repo.count() == 3

    r1_updated = DummySourceRecord(
        id=r1.id,
        canonical_urn=r1.canonical_urn,
        title="Updated Title",
        year=1875,
    )
    repo.upsert(r1_updated)
    assert repo.get_or_raise(r1.id).title == "Updated Title"
    assert repo.get_or_raise(r1.id).year == 1875

    assert repo.delete(r2.id) is True
    assert repo.delete(r2.id) is False
    assert repo.count() == 2

    deleted_count = repo.delete_where(repo.query().where("year", 1890))
    assert deleted_count == 1
    assert repo.count() == 1


@pytest.mark.integration
def test_count_list_all_find_by_and_year_range_bounds(
    repo: DummyRecordRepository,
) -> None:
    """Verify count, list_all pagination, find_by, and bounded/open-ended _find_by_year_range."""
    repo.upsert_many(
        [
            _make_record(1, title="Alpha", year=1910),
            _make_record(2, title="Beta", year=1900),
            _make_record(3, title="Gamma", year=1920),
        ]
    )

    assert repo.count() == 3
    assert repo.count({"year": 1910}) == 1
    assert repo.count(repo.query().where("year", 1900)) == 1

    all_asc = repo.list_all()
    assert [r.id.value for r in all_asc] == ["SID-000001", "SID-000002", "SID-000003"]

    paged = repo.list_all(
        limit=1,
        offset=1,
        order_by="year",
        sort_order=SortOrder.DESC,
    )
    assert len(paged) == 1
    assert paged[0].year == 1910

    matched = repo.find_by(year=1910)
    assert [m.id.value for m in matched] == ["SID-000001"]

    # Bounded and open-ended (start_year=None / end_year=None) year range queries
    assert [r.year for r in repo._find_by_year_range("year", "year")] == [1900, 1910, 1920]
    assert [r.year for r in repo._find_by_year_range("year", "year", start_year=1910)] == [
        1910,
        1920,
    ]
    assert [r.year for r in repo._find_by_year_range("year", "year", end_year=1910)] == [
        1900,
        1910,
    ]
    assert [
        r.year for r in repo._find_by_year_range("year", "year", start_year=1905, end_year=1915)
    ] == [1910]


# ==============================================================================
# GROUP 3: Edge Cases & Boundary Conditions
# Note: Colon-delimited URN trimming/short-circuiting (#50) and empty fetchone fallback.
# ==============================================================================


@pytest.mark.integration
@pytest.mark.regression
@pytest.mark.parametrize(
    ("lookup_urn", "expected_match"),
    [
        pytest.param("urn:gda:ind-record_01:000001", True, id="exact-colon-hyphen-underscore"),
        pytest.param("  urn:gda:ind-record_01:000001\n", True, id="outer-whitespace-trimmed"),
        pytest.param("", False, id="empty-string-short-circuit"),
        pytest.param("   \t\n ", False, id="whitespace-only-short-circuit"),
        pytest.param(":::", False, id="colons-only-short-circuit"),
        pytest.param(" : - _ : ", False, id="mixed-delimiters-only-short-circuit"),
    ],
)
def test_get_by_urn_preserves_delimiters_and_short_circuits_blank_tokens(
    repo: DummyRecordRepository,
    lookup_urn: str,
    expected_match: bool,
) -> None:
    """Verify get_by_urn preserves internal delimiters, trims outer whitespace, and short-circuits blanks."""
    # Arrange: persist a record whose URN contains ':', '-', and '_' delimiters
    stored = DummySourceRecord(
        id=SiteID("SID-000050"),
        canonical_urn="urn:gda:ind-record_01:000001",
        title="Colon Delimited Record",
        year=1895,
    )
    repo.insert(stored)

    # Act
    result = repo.get_by_urn(lookup_urn)

    # Assert
    if expected_match:
        assert result == stored
    else:
        assert result is None


@pytest.mark.unit
@pytest.mark.regression
def test_count_handles_empty_fetchone_gracefully(
    repo: DummyRecordRepository,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Verify count() returns 0 if cursor.fetchone() returns None."""

    class _FakeCursor:
        def fetchone(self) -> None:
            return None

    class _FakeConn:
        def __enter__(self) -> _FakeConn:
            return self

        def __exit__(self, *args: object) -> None:
            pass

        def execute(self, sql: str, params: object = None) -> _FakeCursor:
            return _FakeCursor()

    monkeypatch.setattr(repo.session_manager, "get_connection", lambda: _FakeConn())
    assert repo.count() == 0


# ==============================================================================
# GROUP 4: Error Handling & Validation Failures
# Note: Rollback atomicity (GAP-04) and DatabaseError / EntityMappingError translation.
# ==============================================================================


@pytest.mark.integration
@pytest.mark.regression
def test_upsert_many_rolls_back_atomically_on_mid_batch_constraint_error(
    repo: DummyRecordRepository,
) -> None:
    """Verify upsert_many rolls back the entire batch when a later row violates UNIQUE (GAP-04)."""
    existing = _make_record(1, title="Existing", year=1900)
    repo.insert(existing)

    # Row 2 is valid, Row 3 collides on canonical_urn with Row 1 -> 0 changes committed
    r2 = _make_record(2, title="New Valid", year=1905)
    r3_dup_urn = DummySourceRecord(
        id=SiteID("SID-000003"),
        canonical_urn=existing.canonical_urn,
        title="Duplicate URN",
        year=1910,
    )
    with pytest.raises(RepositoryError, match="Batch upsert failed"):
        repo.upsert_many([r2, r3_dup_urn])

    assert repo.count() == 1
    assert repo.get(r2.id) is None


@pytest.mark.integration
@pytest.mark.regression
def test_repository_error_translation(
    repo: DummyRecordRepository,
    tmp_path: Path,
) -> None:
    """Verify DatabaseError and EntityMappingError translate into RepositoryError."""
    bad_entity = _make_record(99, title="FAIL_TO_ROW")
    with pytest.raises(RepositoryError, match="Failed to insert record"):
        repo.insert(bad_entity)

    with pytest.raises(RepositoryError, match="Batch upsert failed"):
        repo.upsert_many([bad_entity])

    poison_row = _make_record(98, title="FAIL_FROM_ROW")
    repo.upsert(poison_row)
    with pytest.raises(RepositoryError, match="Query execution failed"):
        repo.get(poison_row.id)

    uninitialized_session = DatabaseSessionManager(db_path=tmp_path / "missing_schema.db")
    broken_repo = DummyRecordRepository(
        mapper=DummyRecordMapper(),
        session_manager=uninitialized_session,
    )

    with pytest.raises(RepositoryError, match="Failed to count records"):
        broken_repo.count()

    with pytest.raises(RepositoryError, match="Failed to delete record"):
        broken_repo.delete("SID-000001")

    with pytest.raises(RepositoryError, match="Failed to delete records"):
        broken_repo.delete_where(broken_repo.query().where("year", 1900))


# ==============================================================================
# GROUP 5: Filesystem, CLI & Integration
# Note: Placeholder group for integration parity.
# ==============================================================================


# ==============================================================================
# GROUP 6: Integrity & Invariants
# Note: Placeholder group for invariant parity.
# ==============================================================================
