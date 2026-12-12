"""Path: tests/test_gen_desk/test_entity/test_entity_io.py

Unit, regression, and integration tests for src/gda/entity/_io.py.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from tests.test_gen_desk.test_entity.conftest import DummyEntity, DummyEntityCollection

from gen_desk.core.enums.archival import NoteType
from gen_desk.entity._io import (
    deserialize_entity_notes,
    export_entity_collection_file,
    extract_audit_and_tombstone,
    import_entity_collection_file,
    parse_optional_event_date,
    parse_optional_time_period,
)
from gen_desk.model.atom.date import IsoTimestamp
from gen_desk.model.atom.id import LocationID
from gen_desk.model.base.audit import AuditStamp
from gen_desk.model.base.date import EventDate, TimePeriod
from gen_desk.model.base.note import Note
from gen_desk.model.base.tombstone import Tombstone

__version__ = "1.0.1+build.1"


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
