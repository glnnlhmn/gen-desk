"""Path: tests/test_gen_desk/test_entity/test_entity_io.py

Unit, regression, and integration tests for src/gen_desk/entity/_io.py.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from tests.test_gen_desk.test_entity.conftest import DummyEntity, DummyEntityCollection

from gen_desk.core.config import AppConfig, DatabaseConfig
from gen_desk.core.enums.archival import NoteType
from gen_desk.db import session as session_mod
from gen_desk.db.session import DatabaseSessionManager
from gen_desk.entity._io import (
    deserialize_entity_notes,
    export_entity_collection_file,
    extract_audit_and_tombstone,
    import_entity_collection_file,
    load_collection_from_db,
    parse_optional_event_date,
    parse_optional_time_period,
    save_collection_to_db,
)
from gen_desk.model.atom.date import IsoTimestamp
from gen_desk.model.atom.id import LocationID
from gen_desk.model.base.audit import AuditStamp
from gen_desk.model.base.date import EventDate, TimePeriod
from gen_desk.model.base.note import Note
from gen_desk.model.base.tombstone import Tombstone

__version__ = "1.1.1+build.3"


class _DummyRowMapper:
    """Minimal RowMapperProtocol double persisting DummyEntity rows in SQLite."""

    def __init__(self, make_entity: Callable[..., DummyEntity]) -> None:
        self._make_entity = make_entity

    def from_row(self, row: Any) -> DummyEntity:
        """Hydrate DummyEntity from a SQLite row."""
        return self._make_entity(
            entity_id=str(row["id"]),
            canonical_urn=str(row["canonical_urn"]),
            tag=str(row["tag"]),
        )

    def to_row(self, entity: DummyEntity) -> dict[str, Any]:
        """Serialize DummyEntity into a SQLite column mapping."""
        return {
            "id": str(entity.id),
            "canonical_urn": entity.canonical_urn,
            "tag": entity.tag,
        }


def _create_dummy_table(session: DatabaseSessionManager) -> None:
    """Create the lightweight dummy_entities table used by persistence tests."""
    with session.transaction() as tx:
        tx.execute(
            """
            CREATE TABLE IF NOT EXISTS dummy_entities (
                id TEXT PRIMARY KEY,
                canonical_urn TEXT NOT NULL,
                tag TEXT NOT NULL
            )
            """
        )


# ==============================================================================
# GROUP 1: Smoke & Primary Entrypoints
# Note: End-to-end JSON export and import round-trip for DummyEntityCollection.
# ==============================================================================


@pytest.mark.integration
@pytest.mark.smoke
def test_export_and_import_entity_collection_file_smoke(
    tmp_path: Path,
    dummy_collection: DummyEntityCollection,
    make_dummy_entity: Callable[..., DummyEntity],
) -> None:
    """Verify export_entity_collection_file and import_entity_collection_file round-trip."""
    e1 = make_dummy_entity("LOC-000001", tag="active")
    e2 = make_dummy_entity("LOC-000002", tag="retired", is_deprecated=True)
    dummy_collection.add(e1)
    dummy_collection.add(e2)

    target_file = tmp_path / "nested" / "dummies.json"
    exported_count = export_entity_collection_file(
        dummy_collection,
        target_file,
        record_type="dummy_export",
        collection_key="dummies",
        serialize_entity=lambda item: {"id": str(item.id), "tag": item.tag},
        include_graveyard=False,
    )
    assert exported_count == 1

    restored = DummyEntityCollection()
    imported_count = import_entity_collection_file(
        restored,
        target_file,
        collection_key="dummies",
        build_entity=lambda row, _audit, _audit_dict: make_dummy_entity(row["id"], tag=row["tag"]),
    )
    assert imported_count == 1
    assert restored[e1.id].tag == "active"


# ==============================================================================
# GROUP 2: Core Logic & Happy Paths
# Note: EventDate/TimePeriod parsers, note hydration, and audit/tombstone extraction.
# ==============================================================================


@pytest.mark.unit
def test_parse_optional_event_date_and_time_period_variants() -> None:
    """Verify EventDate and TimePeriod parsers handle None, instances, dicts, and strings."""
    exact_date = EventDate.create("1850-05-01")
    assert parse_optional_event_date(None) is None
    assert parse_optional_event_date(exact_date) is exact_date
    assert parse_optional_event_date(exact_date.to_dict()) == exact_date
    assert parse_optional_event_date("1865") == EventDate.create("1865")

    period = TimePeriod(start_date=exact_date, end_date=None)
    assert parse_optional_time_period(period) is period
    assert parse_optional_time_period({"start_date": "1850-05-01", "end_date": None}) == period


@pytest.mark.unit
def test_deserialize_entity_notes_handles_note_instances_and_dicts(
    valid_audit: AuditStamp,
) -> None:
    """Verify deserialize_entity_notes preserves Note instances and injects default audit."""
    existing_note = Note.create(
        note_id="NOT-000001",
        text="Existing note",
        note_type=NoteType.GENERAL,
        audit=valid_audit,
    )
    raw_dict: dict[str, Any] = {
        "note_id": "NOT-000002",
        "note_type": "RESEARCH",
        "text": "Imported note without audit",
    }

    hydrated = deserialize_entity_notes(
        [existing_note, raw_dict, "ignored-scalar"],
        valid_audit.to_dict(),
    )
    assert len(hydrated) == 2
    assert hydrated[0] is existing_note
    assert hydrated[1].audit == valid_audit


@pytest.mark.unit
def test_extract_audit_and_tombstone_supports_explicit_and_default_payloads(
    valid_audit: AuditStamp,
) -> None:
    """Verify extract_audit_and_tombstone parses explicit dicts and falls back cleanly."""
    custom_ts = IsoTimestamp("2026-10-01T00:00:00Z")
    custom_audit = AuditStamp(created_at=custom_ts, updated_at=custom_ts)
    retired_tomb = Tombstone[LocationID]().retire(timestamp=custom_ts)

    audit_out, tomb_out = extract_audit_and_tombstone(
        {"audit": custom_audit.to_dict(), "tombstone": retired_tomb.to_dict()},
        valid_audit,
        id_cls=LocationID,
    )
    assert audit_out == custom_audit
    assert tomb_out.is_deprecated is True

    fallback_audit, fallback_tomb = extract_audit_and_tombstone({}, valid_audit, id_cls=LocationID)
    assert fallback_audit == valid_audit
    assert fallback_tomb.is_deprecated is False


# ==============================================================================
# GROUP 3: Edge Cases & Boundary Conditions
# Note: Non-existent import file guard and empty/non-dict TimePeriod inputs.
# ==============================================================================


@pytest.mark.regression
def test_import_missing_file_and_empty_time_period_return_safe_defaults(
    tmp_path: Path,
    dummy_collection: DummyEntityCollection,
    make_dummy_entity: Callable[..., DummyEntity],
) -> None:
    """Verify missing import files return 0 and non-dict/empty TimePeriods return None."""
    missing = tmp_path / "does_not_exist.json"
    count = import_entity_collection_file(
        dummy_collection,
        missing,
        collection_key="dummies",
        build_entity=lambda row, _a, _ad: make_dummy_entity(row["id"]),
    )
    assert count == 0
    assert parse_optional_time_period("not-a-dict") is None
    assert parse_optional_time_period({}) is None


# ==============================================================================
# GROUP 4: Error Handling & Validation Failures
# Note: Unconfigured CWD default DatabaseSessionManager guard (#51).
# ==============================================================================


@pytest.mark.unit
@pytest.mark.regression
def test_db_persistence_helpers_reject_unconfigured_default_session(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    dummy_collection: DummyEntityCollection,
    make_dummy_entity: Callable[..., DummyEntity],
) -> None:
    """Verify session_manager=None raises ValueError without creating ./data/gda.db in CWD."""
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("GEN_DESK_DB_PATH", raising=False)
    monkeypatch.delenv("GEN_DESK_CONFIG_PATH", raising=False)
    monkeypatch.setattr(AppConfig, "load", classmethod(lambda cls: AppConfig()))

    mapper = _DummyRowMapper(make_dummy_entity)

    with pytest.raises(ValueError, match="No explicit session_manager or configured database path"):
        load_collection_from_db(
            dummy_collection,
            table_name="dummy_entities",
            mapper=mapper,
            session_manager=None,
        )

    with pytest.raises(ValueError, match="No explicit session_manager or configured database path"):
        save_collection_to_db(
            dummy_collection,
            table_name="dummy_entities",
            mapper=mapper,
            session_manager=None,
        )

    assert not (tmp_path / "data").exists()


# ==============================================================================
# GROUP 5: Filesystem, CLI & Integration
# Note: Explicit, config-file, and env-configured SQLite persistence round-trips.
# ==============================================================================


@pytest.mark.integration
def test_save_and_load_collection_from_db_with_explicit_and_configured_sessions(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    dummy_collection: DummyEntityCollection,
    make_dummy_entity: Callable[..., DummyEntity],
) -> None:
    """Verify save_collection_to_db and load_collection_from_db honor explicit and AppConfig DBs."""
    # Arrange: explicit DatabaseSessionManager in tmp_path
    explicit_db = tmp_path / "explicit.db"
    explicit_session = DatabaseSessionManager(db_path=explicit_db)
    mapper = _DummyRowMapper(make_dummy_entity)

    e1 = make_dummy_entity("LOC-000001", tag="origin")
    dummy_collection.add(e1)
    assert dummy_collection.is_dirty is True

    # Act: save with explicit session_manager after SchemaManager.init_db() runs inside helper
    _create_dummy_table(explicit_session)
    written = save_collection_to_db(
        dummy_collection,
        table_name="dummy_entities",
        mapper=mapper,
        session_manager=explicit_session,
    )
    assert written == 1
    assert dummy_collection.is_dirty is False

    # Arrange: resolve session_manager=None via local gen_desk_config.toml in CWD
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("GEN_DESK_DB_PATH", raising=False)
    monkeypatch.delenv("GEN_DESK_CONFIG_PATH", raising=False)
    toml_db = tmp_path / "toml_configured.db"
    toml_session = DatabaseSessionManager(db_path=toml_db)
    _create_dummy_table(toml_session)
    (tmp_path / "gen_desk_config.toml").write_text(
        f'[tool.gen_desk.database]\ndb_path = "{toml_db.as_posix()}"\n',
        encoding="utf-8",
    )

    dummy_collection.add(make_dummy_entity("LOC-000002", tag="configured"))
    assert (
        save_collection_to_db(
            dummy_collection,
            table_name="dummy_entities",
            mapper=mapper,
            session_manager=None,
        )
        == 2
    )

    # Exercise env-var branch in _has_configured_database_target() when db_path stays default
    env_db = tmp_path / "env_default.db"
    env_session = DatabaseSessionManager(db_path=env_db)
    _create_dummy_table(env_session)
    with pytest.MonkeyPatch.context() as mp:
        mp.setenv("GEN_DESK_DB_PATH", str(env_db))
        mp.setattr(
            AppConfig,
            "load",
            classmethod(lambda cls: AppConfig(database=DatabaseConfig())),
        )
        mp.setattr(
            session_mod,
            "DatabaseSessionManager",
            lambda config=None: env_session,
        )
        reloaded_env = DummyEntityCollection()
        loaded_env = load_collection_from_db(
            reloaded_env,
            table_name="dummy_entities",
            mapper=mapper,
            session_manager=None,
        )
        assert loaded_env == 0
        assert reloaded_env.is_dirty is False

    # Reload persisted rows from the TOML-configured database
    reloaded = DummyEntityCollection()
    loaded = load_collection_from_db(
        reloaded,
        table_name="dummy_entities",
        mapper=mapper,
        session_manager=None,
    )
    assert loaded == 2
    assert reloaded.is_dirty is False
    assert {entity.id for entity in reloaded} == {
        LocationID("LOC-000001"),
        LocationID("LOC-000002"),
    }
    assert not (tmp_path / "data" / "gda.db").exists()
