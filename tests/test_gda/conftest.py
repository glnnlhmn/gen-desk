"""Path: tests/test_gda/conftest.py

Root pytest configuration and shared fixtures for the GDA test suite.

Operational Role:
    Provides universal, Tier-0-safe fixtures (environment isolation, fixed UTC
    strings/datetimes, canonical UUIDs, shared invalid input vectors, hermetic
    sandboxes, and Windows-safe logger teardown) at the top of the file,
    followed by separate Tier 2, Tier 3, and Tier 5 compatibility sections using
    lazy imports so Tier 0 test collection remains strictly isolated from higher
    tiers.
"""

from __future__ import annotations

import os
from collections.abc import Callable, Generator
from datetime import UTC, datetime
from pathlib import Path
from typing import TYPE_CHECKING, Any
from unittest.mock import MagicMock

import pytest

if TYPE_CHECKING:
    from gda.core.config import LoggingConfig
    from gda.core.logging import GDALogger
    from gda.db.session import DatabaseSessionManager
    from gda.model.atom.date import IsoTimestamp
    from gda.model.base.audit import AuditStamp
    from gda.model.source.cemetery.marker import CemeteryMarkerRecord
    from gda.model.source.vital.birth import BirthRecord

__version__ = "1.0.0+build.8"

__all__ = [
    "INVALID_BOOL_VALUES",
    "INVALID_NON_NUMERIC_VALUES",
    "INVALID_NON_STRING_VALUES",
    "PADDED_WHITESPACE_SAMPLES",
    "clean_gda_env",
    "disk_session",
    "fixed_utc_datetime",
    "fixed_utc_iso_str",
    "fixed_utc_timestamp",
    "gda_sandbox_dir",
    "make_birth_record",
    "make_cemetery_marker_record",
    "managed_gda_logger",
    "migrated_db_session",
    "mock_db_session",
    "sample_uuid_v4",
    "sample_uuid_v4_2",
    "seeded_session",
    "valid_audit",
]

# ==============================================================================
# SECTION 1: TIER 0 GLOBAL ISOLATION, VECTORS & DETERMINISTIC PRIMITIVES
# Note: Pure stdlib / gda.core safe fixtures shared across all GDA tiers.
# ==============================================================================

INVALID_BOOL_VALUES: tuple[bool, bool] = (True, False)
INVALID_NON_STRING_VALUES: tuple[Any, ...] = (None, 123, 45.6, True, False, ["item"], {"k": "v"})
INVALID_NON_NUMERIC_VALUES: tuple[Any, ...] = (None, "123", "45.6", True, False, [], {})
PADDED_WHITESPACE_SAMPLES: tuple[str, ...] = (" M", "M ", " M ", "\tM\n")


@pytest.fixture(autouse=True)
def clean_gda_env(monkeypatch: pytest.MonkeyPatch) -> None:
    """Strip host GDA_* environment variables before each test for hermetic runs."""
    for key in list(os.environ):
        if key.startswith("GDA_"):
            monkeypatch.delenv(key, raising=False)


@pytest.fixture(scope="session")
def fixed_utc_iso_str() -> str:
    """Provide a deterministic UTC ISO-8601 string with zero higher-tier dependencies."""
    return "2026-11-15T12:00:00Z"


@pytest.fixture(scope="session")
def fixed_utc_datetime() -> datetime:
    """Provide a deterministic timezone-aware UTC datetime matching fixed_utc_iso_str."""
    return datetime(2026, 11, 15, 12, 0, 0, tzinfo=UTC)


@pytest.fixture(scope="session")
def sample_uuid_v4() -> str:
    """Provide a canonical lowercase RFC 4122 UUIDv4 string for cross-tier reuse."""
    return "a1b2c3d4-e5f6-4a1b-8c2d-3e4f5a6b7c8d"


@pytest.fixture(scope="session")
def sample_uuid_v4_2() -> str:
    """Provide a secondary canonical lowercase RFC 4122 UUIDv4 string for cross-tier reuse."""
    return "b2c3d4e5-f6a7-4b8c-9d0e-1f2a3b4c5d6e"


@pytest.fixture
def gda_sandbox_dir(tmp_path: Path) -> Path:
    """Provision a standard hermetic GDA directory tree under tmp_path."""
    for rel in ("data", "runtime", "backups", "logs"):
        (tmp_path / rel).mkdir(parents=True, exist_ok=True)
    return tmp_path


@pytest.fixture
def managed_gda_logger(
    gda_sandbox_dir: Path,
) -> Generator[Callable[[str, LoggingConfig | None], GDALogger]]:
    """Yield a GDALogger factory that closes all file handlers on teardown.

    Explicitly closing handlers prevents Windows WinError 32 file-locking
    collisions when pytest cleans up tmp_path directories.
    """
    from gda.core.config import LoggingConfig
    from gda.core.logging import GDALogger

    created: list[GDALogger] = []

    def _make(name: str = "gda.test", config: LoggingConfig | None = None) -> GDALogger:
        cfg = config or LoggingConfig(
            level="DEBUG",
            log_to_console=False,
            log_to_file=False,
        )
        logger = GDALogger(name=name, config=cfg, base_dir=gda_sandbox_dir)
        created.append(logger)
        return logger

    yield _make

    for gda_logger in created:
        close_fn = getattr(gda_logger, "close", None)
        if callable(close_fn):
            close_fn()
            continue
        py_logger = getattr(gda_logger, "logger", None)
        if py_logger is not None:
            for handler in list(py_logger.handlers):
                handler.close()
                py_logger.removeHandler(handler)


# ==============================================================================
# SECTION 2: TIER 2 COMPATIBILITY FIXTURES (MODEL / AUDIT)
# Note: Lazy-imported to preserve Tier 0 collection isolation while keeping all
# downstream model, entity, and repository suites working unchanged.
# ==============================================================================


@pytest.fixture
def fixed_utc_timestamp(fixed_utc_iso_str: str) -> IsoTimestamp:
    """Provide a deterministic UTC IsoTimestamp for model, entity, and db tests."""
    from gda.model.atom.date import IsoTimestamp

    return IsoTimestamp(fixed_utc_iso_str)


@pytest.fixture
def valid_audit(fixed_utc_timestamp: IsoTimestamp) -> AuditStamp:
    """Provide a canonical AuditStamp anchored to fixed_utc_timestamp."""
    from gda.model.base.audit import AuditStamp

    return AuditStamp(created_at=fixed_utc_timestamp, updated_at=fixed_utc_timestamp)


# ==============================================================================
# SECTION 3: TIER 3 COMPATIBILITY SOURCE BUILDERS
# Note: Lazy-imported deterministic SourceRecord factories shared across
# test_model, test_entity, test_db, and test_repository suites.
# ==============================================================================


@pytest.fixture
def make_birth_record(valid_audit: AuditStamp) -> Callable[..., BirthRecord]:
    """Return a factory building deterministic BirthRecord instances across tiers."""
    from gda.core.enums.core import Sex
    from gda.core.enums.sources import SourceRecordType
    from gda.core.enums.vital import BirthPlurality
    from gda.model.source.vital.birth import BirthRecord

    def _factory(
        idx: int = 1,
        *,
        urn_suffix: str | None = None,
        child_name_raw: str = "Samuel H. Abbott",
        date_of_birth: str = "1895-04-12",
        place_of_birth_raw: str = "Concord, Merrimack County, NH",
        child_id: str | None = "IND-000001",
        place_of_birth_id: str | None = "LOC-000001",
        audit: AuditStamp | None = None,
    ) -> BirthRecord:
        suffix = urn_suffix or f"BIR_{idx:03d}"
        return BirthRecord.create(
            source_id=f"00000000-0000-4000-8000-{idx:012d}",
            source_urn=f"URN:VITAL:BIRTH:1895:US_NH_CONCORD:{suffix}",
            description=f"Civil Birth Record {idx}",
            repository_id="REP-000001",
            child_name_raw=child_name_raw,
            date_of_birth=date_of_birth,
            place_of_birth_raw=place_of_birth_raw,
            record_type=SourceRecordType.BIRTH_CERTIFICATE,
            child_id=child_id,
            place_of_birth_id=place_of_birth_id,
            sex=Sex.MALE,
            plurality=BirthPlurality.SINGLE,
            is_stillborn=False,
            audit=audit or valid_audit,
        )

    return _factory


@pytest.fixture
def make_cemetery_marker_record(
    valid_audit: AuditStamp,
) -> Callable[..., CemeteryMarkerRecord]:
    """Return a factory building deterministic CemeteryMarkerRecord instances across tiers."""
    from gda.model.source.cemetery.marker import CemeteryMarkerRecord, MarkerInterment

    def _factory(
        idx: int = 1,
        *,
        urn_suffix: str | None = None,
        cemetery_name_raw: str = "Blossom Hill Cemetery",
        inscribed_name: str = "John H. Abbott",
        cemetery_site_id: str | None = "SID-000001",
        location_id: str | None = "LOC-000001",
        audit: AuditStamp | None = None,
    ) -> CemeteryMarkerRecord:
        suffix = urn_suffix or f"SEC_A_LOT_{idx:03d}"
        interment = MarkerInterment.create(
            inscribed_name=inscribed_name,
            individual_id="IND-000001",
        )
        return CemeteryMarkerRecord.create(
            source_id=f"10000000-0000-4000-8000-{idx:012d}",
            source_urn=f"URN:CEM:BLOSSOM_HILL_NH:{suffix}",
            description=f"Cemetery Marker Record {idx}",
            repository_id="REP-000001",
            cemetery_name_raw=cemetery_name_raw,
            interments=[interment],
            cemetery_site_id=cemetery_site_id,
            location_id=location_id,
            audit=audit or valid_audit,
        )

    return _factory


# ==============================================================================
# SECTION 4: TIER 5 COMPATIBILITY FIXTURES (SQLITE SESSIONS & MOCKS)
# Note: Lazy-imported SQLite session builders shared across test_db,
# test_repository, and CLI/system suites without breaking Tier 0 isolation.
# ==============================================================================


@pytest.fixture
def mock_db_session() -> MagicMock:
    """Provide a MagicMock standing in for a GDA SQLite database session."""
    return MagicMock()


@pytest.fixture
def disk_session(tmp_path: Path) -> DatabaseSessionManager:
    """Provision an unmigrated disk-backed DatabaseSessionManager under tmp_path."""
    from gda.db.session import DatabaseSessionManager

    return DatabaseSessionManager(db_path=tmp_path / "gda_test.db")


@pytest.fixture
def migrated_db_session(disk_session: DatabaseSessionManager) -> DatabaseSessionManager:
    """Provision a disk-backed DatabaseSessionManager initialized to latest schema."""
    from gda.db.schema import SchemaManager

    SchemaManager(session_manager=disk_session).init_db()
    return disk_session


@pytest.fixture
def seeded_session(migrated_db_session: DatabaseSessionManager) -> DatabaseSessionManager:
    """Provision an initialized SQLite DB seeded with core FK reference rows."""
    with migrated_db_session.transaction() as tx:
        tx.execute(
            """
            INSERT INTO locations (
                id, canonical_urn, raw_name, canonical_name, category, created_at, updated_at
            ) VALUES
                ('LOC-000001', 'urn:gda:loc:us:pa:cumberland', 'Cumberland County', 'Cumberland County', 'COUNTY_EQUIVALENT', '2026-01-01T00:00:00Z', '2026-01-01T00:00:00Z'),
                ('LOC-000002', 'urn:gda:loc:us:pa:lancaster', 'Lancaster County', 'Lancaster County', 'COUNTY_EQUIVALENT', '2026-01-01T00:00:00Z', '2026-01-01T00:00:00Z');
            """
        )
        tx.execute(
            """
            INSERT INTO sites (
                id, canonical_urn, raw_name, canonical_name, category,
                location_id, created_at, updated_at
            ) VALUES (
                'SID-000001', 'urn:gda:site:us:pa:cumberland:zion_s000001',
                'Zion Lutheran Cemetery', 'Zion Lutheran Cemetery', 'CEMETERY',
                'LOC-000001', '2026-01-01T00:00:00Z', '2026-01-01T00:00:00Z'
            );
            """
        )
        tx.execute(
            """
            INSERT INTO organizations (
                id, canonical_urn, raw_name, canonical_name, category,
                location_id, meeting_site_id, created_at, updated_at
            ) VALUES (
                'ORG-000001', 'urn:gda:org:pa:zion_lutheran',
                'Zion Lutheran Church', 'Zion Lutheran Church', 'RELIGIOUS',
                'LOC-000001', 'SID-000001',
                '2026-01-01T00:00:00Z', '2026-01-01T00:00:00Z'
            );
            """
        )
        for idx, (given, sur, sex) in enumerate(
            [("John", "Lehman", "MALE"), ("Mary", "Miller", "FEMALE")],
            start=1,
        ):
            tx.execute(
                """
                INSERT INTO individuals (
                    id, canonical_urn, raw_name, canonical_name,
                    given_name, surname, gender, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, '2026-01-01T00:00:00Z', '2026-01-01T00:00:00Z');
                """,
                (
                    f"IND-{idx:06d}",
                    f"urn:gda:ind:{idx:06d}",
                    f"{given} {sur}",
                    f"{given} {sur}",
                    given,
                    sur,
                    sex,
                ),
            )
    return migrated_db_session
