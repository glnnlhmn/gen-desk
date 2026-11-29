"""Path: tests/test_gda/test_model/test_base/test_base_entity.py

Unit, regression, and integrity test suite verifying BaseEntity contracts.

Operational Role:
    Verifies EntityLifecycleMixin, BaseEntity, and BaseEntityGUID: strict
    AtomID and RFC 4122 UUIDv4 identity typing, audit and tombstone lifecycle
    delegation, embedded Note container operations (add, update, delete, get,
    find/sort), copy-on-write mutators, and frozen immutability with 100%
    statement and branch coverage.
"""

from __future__ import annotations

from dataclasses import FrozenInstanceError

import pytest
from pydantic import ValidationError

from gda.core.enums.archival import NoteType
from gda.core.errors import ModelFormatError
from gda.model.atom.date import IsoTimestamp
from gda.model.atom.id import FactID, IndividualID, NoteID
from gda.model.base.audit import AuditStamp
from gda.model.base.entity import BaseEntity, BaseEntityGUID
from gda.model.base.note import Note
from gda.model.base.tombstone import Tombstone

__version__ = "1.0.0+build.3"


# ==============================================================================
# GROUP 1: Smoke & Primary Entrypoints
# Note: Single smoke check verifying default BaseEntity creation and to_dict.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.smoke
def test_base_entity_default_creation(golden_audit: AuditStamp) -> None:
    """Verify BaseEntity instantiates with default tombstone and empty notes."""
    eid = IndividualID("IND-000001")
    entity: BaseEntity[IndividualID] = BaseEntity(id=eid, audit=golden_audit)

    assert entity.id == eid
    assert entity.audit == golden_audit
    assert entity.created_at == golden_audit.created_at
    assert entity.updated_at == golden_audit.updated_at
    assert entity.is_deprecated is False
    assert entity.superseded_by is None
    assert entity.has_notes is False
    assert entity.note_count == 0
    assert entity.notes == []
    assert "notes=[]" in repr(entity)

    base_dict = entity.to_dict()
    assert base_dict["id"] == "IND-000001"
    assert base_dict["tombstone"] == {
        "is_deprecated": False,
        "deprecated_at": None,
        "superseded_by": None,
    }


# ==============================================================================
# GROUP 2: Core Logic & Happy Paths
# Note: Lifecycle mutators (touch, deprecate, restore), embedded notes, GUIDs.
# ==============================================================================


@pytest.mark.unit
def test_base_entity_deprecated_with_notes(golden_audit: AuditStamp, sample_note: Note) -> None:
    """Verify BaseEntity with deprecated tombstone and embedded Note instance."""
    eid = IndividualID("IND-000001")
    tombstone = Tombstone[IndividualID](
        is_deprecated=True,
        deprecated_at=golden_audit.updated_at,
        superseded_by=IndividualID("IND-000002"),
    )

    entity: BaseEntity[IndividualID] = BaseEntity(
        id=eid,
        audit=golden_audit,
        tombstone=tombstone,
        notes=[sample_note],
    )
    assert entity.is_deprecated is True
    assert entity.superseded_by == IndividualID("IND-000002")
    assert entity.has_notes is True
    assert entity.note_count == 1

    dep_dict = entity.to_dict()
    assert dep_dict["tombstone"]["is_deprecated"] is True
    assert dep_dict["tombstone"]["deprecated_at"] == golden_audit.updated_at.value
    assert dep_dict["tombstone"]["superseded_by"] == "IND-000002"
    assert len(dep_dict["notes"]) == 1


@pytest.mark.unit
def test_base_entity_lifecycle_touch_deprecate_and_restore(
    golden_audit: AuditStamp,
    advanced_timestamp: IsoTimestamp,
) -> None:
    """Verify touch, deprecate, and restore copy-on-write state cycles."""
    eid = IndividualID("IND-000001")
    succ_id = IndividualID("IND-000002")
    entity: BaseEntity[IndividualID] = BaseEntity(id=eid, audit=golden_audit)
    assert entity.is_modified is False

    touched = entity.touch(advanced_timestamp)
    assert touched is not entity
    assert touched.updated_at == advanced_timestamp
    assert touched.is_modified is True
    assert entity.touch() is not entity

    deprecated = entity.deprecate(superseded_by=succ_id, timestamp=advanced_timestamp)
    assert deprecated.is_deprecated is True
    assert deprecated.superseded_by == succ_id

    restore_ts = IsoTimestamp("2026-10-30T16:00:00Z")
    restored = deprecated.restore(timestamp=restore_ts)
    assert restored.is_deprecated is False
    assert restored.superseded_by is None
    assert restored.updated_at == restore_ts


@pytest.mark.unit
def test_base_entity_add_and_update_note_operations(golden_audit: AuditStamp) -> None:
    """Verify add_note monotonic IDs and update_note field-level copy-on-write updates."""
    eid = IndividualID("IND-000001")
    entity = BaseEntity(id=eid, audit=golden_audit).add_note(
        text="Initial note.",
        note_type=NoteType.GENERAL,
        title="Initial Title",
        tags=["draft"],
    )
    assert entity.note_count == 1
    note_id = entity.notes[0].note_id
    assert note_id == NoteID("NOT-000001")

    with_second = entity.add_note("Second note.", note_type=NoteType.PROOF)
    assert with_second.notes[1].note_id == NoteID("NOT-000002")

    updated_all = entity.update_note(
        note_id=note_id,
        text="Updated note text.",
        title="Updated Title",
        note_type=NoteType.RESEARCH,
        tags=["verified", "census"],
    )
    target = updated_all.get_note(note_id)
    assert target is not None
    assert target.text == "Updated note text."
    assert target.title == "Updated Title"
    assert target.note_type == NoteType.RESEARCH
    assert target.tags == ["verified", "census"]

    up_text = entity.update_note(note_id=note_id, text="Only text").get_note(note_id)
    assert up_text is not None and up_text.text == "Only text" and up_text.title == "Initial Title"

    up_title = entity.update_note(note_id=note_id, title="Only title").get_note(note_id)
    assert up_title is not None and up_title.title == "Only title"

    up_type = entity.update_note(note_id=note_id, note_type=NoteType.PROOF).get_note(note_id)
    assert up_type is not None and up_type.note_type == NoteType.PROOF

    up_tags = entity.update_note(note_id=note_id, tags=["sole-tag"]).get_note(note_id)
    assert up_tags is not None and up_tags.tags == ["sole-tag"]

    assert entity.update_note(note_id="NOT-999999", text="No-op") is entity


@pytest.mark.unit
def test_base_entity_delete_note_gap_preservation(
    sample_entity_with_notes: BaseEntity[IndividualID],
) -> None:
    """Verify delete_note preserves sibling NoteIDs and avoids index compaction."""
    entity = sample_entity_with_notes
    deleted = entity.delete_note("NOT-000004")
    assert [str(n.note_id) for n in deleted.notes] == [
        "NOT-000001",
        "NOT-000002",
        "NOT-000003",
        "NOT-000005",
        "NOT-000006",
    ]

    added_after = deleted.add_note("Note 7")
    assert str(added_after.notes[-1].note_id) == "NOT-000007"
    assert entity.delete_note("NOT-999999") is entity


@pytest.mark.unit
def test_base_entity_get_and_find_notes_filtering_and_sorting(
    sample_entity_with_notes: BaseEntity[IndividualID],
) -> None:
    """Verify get_note and find_notes filter and sort across all supported fields."""
    entity = sample_entity_with_notes

    found = entity.get_note("NOT-000001")
    assert found is not None and "Census records confirm" in found.text
    assert entity.get_note("NOT-999999") is None

    assert len(entity.find_notes(note_type=NoteType.RESEARCH)) == 3
    assert len(entity.find_notes(note_type=NoteType.DISCREPANCY)) == 2
    assert len(entity.find_notes(note_type="proof")) == 1
    assert len(entity.find_notes(note_type=NoteType.GENERAL)) == 0

    assert len(entity.find_notes(tag="census")) == 2
    assert len(entity.find_notes(tag="bow")) == 1
    assert len(entity.find_notes(text="merrimack")) == 1

    sorted_by_type = entity.find_notes(sort_by="note_type")
    assert [n.note_type.value for n in sorted_by_type] == [
        "DISCREPANCY",
        "DISCREPANCY",
        "PROOF",
        "RESEARCH",
        "RESEARCH",
        "RESEARCH",
    ]
    sorted_by_type_rev = entity.find_notes(sort_by="note_type", reverse=True)
    assert sorted_by_type_rev[0].note_type == NoteType.RESEARCH

    sorted_by_title = entity.find_notes(sort_by="title")
    assert sorted_by_title[0].title == "Birth Year Conflict"
    assert sorted_by_title[-1].title == "Surname Spelling Variance"

    assert len(entity.find_notes(sort_by="updated_at")) == 6
    assert str(entity.find_notes(sort_by="id")[0].note_id) == "NOT-000001"
    assert str(entity.find_notes(sort_by="id", reverse=True)[0].note_id) == "NOT-000006"
    assert len(entity.find_notes(sort_by="unrecognized")) == 6  # type: ignore[arg-type]


@pytest.mark.unit
def test_base_entity_guid_creation_and_lifecycle(
    sample_uuid_v4: str,
    sample_uuid_v4_2: str,
    golden_audit: AuditStamp,
) -> None:
    """Verify BaseEntityGUID accepts valid lowercase UUIDv4 and executes lifecycle methods."""
    entity = BaseEntityGUID(id=sample_uuid_v4, audit=golden_audit)
    assert entity.id == sample_uuid_v4
    assert "BaseEntityGUID" in repr(entity)

    with_note = entity.add_note("Digital artifact memo", note_type=NoteType.PROOF)
    assert with_note.note_count == 1
    assert with_note.delete_note("NOT-000001").note_count == 0

    deprecated = entity.deprecate(superseded_by=sample_uuid_v4_2)
    assert deprecated.is_deprecated is True
    assert deprecated.superseded_by == sample_uuid_v4_2
    assert deprecated.restore().is_deprecated is False


# ==============================================================================
# GROUP 4: Error Handling & Validation Failures
# Note: Strict mode, UUIDv4 validation on BaseEntityGUID, type mismatches, notes.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.regression
def test_base_entity_strict_mode_and_superseded_by_errors(
    sample_uuid_v4: str,
    golden_audit: AuditStamp,
    sample_entity_with_notes: BaseEntity[IndividualID],
) -> None:
    """Verify strict=True rejects uncoerced types and superseded_by rejects ID mismatches."""
    with pytest.raises(ValidationError):
        BaseEntity(id="IND-000001", audit=golden_audit)  # type: ignore[type-var]

    with pytest.raises(ValidationError):
        BaseEntityGUID(id=123, audit=golden_audit)  # type: ignore[arg-type]

    conflicting_tomb = Tombstone(
        is_deprecated=True,
        deprecated_at=golden_audit.created_at,
        superseded_by=FactID("FID-000002"),
    )
    with pytest.raises(TypeError, match="superseded_by type mismatch"):
        BaseEntity[IndividualID](
            id=IndividualID("IND-000001"),
            audit=golden_audit,
            tombstone=conflicting_tomb,  # type: ignore[arg-type]
        )

    guid_tomb = Tombstone(
        is_deprecated=True,
        deprecated_at=golden_audit.created_at,
        superseded_by=IndividualID("IND-000001"),
    )
    with pytest.raises(TypeError, match="superseded_by type mismatch"):
        BaseEntityGUID(id=sample_uuid_v4, audit=golden_audit, tombstone=guid_tomb)

    with pytest.raises(ModelFormatError, match="Invalid NoteType value"):
        sample_entity_with_notes.find_notes(note_type="INVALID_NOTE_TYPE")


@pytest.mark.unit
@pytest.mark.regression
@pytest.mark.parametrize(
    "bad_guid",
    [
        "",
        "   ",
        "not-a-uuid",
        "A1B2C3D4-E5F6-4A1B-8C2D-3E4F5A6B7C8D",
        "a1b2c3d4-e5f6-1a1b-8c2d-3e4f5a6b7c8d",
    ],
)
def test_base_entity_guid_rejects_non_uuid_v4_strings(
    bad_guid: str,
    golden_audit: AuditStamp,
) -> None:
    """Verify BaseEntityGUID enforces strict lowercase RFC 4122 UUIDv4 syntax."""
    with pytest.raises(ModelFormatError, match="BaseEntityGUID 'id' must be a valid"):
        BaseEntityGUID(id=bad_guid, audit=golden_audit)


# ==============================================================================
# GROUP 6: Integrity & Invariants
# Note: Frozen immutability and IntrospectableMixin help discovery.
# ==============================================================================


@pytest.mark.integrity
@pytest.mark.unit
def test_base_entity_immutability_and_introspection(golden_audit: AuditStamp) -> None:
    """Verify BaseEntity is frozen and supports IntrospectableMixin.help()."""
    entity = BaseEntity(id=IndividualID("IND-000001"), audit=golden_audit)
    with pytest.raises((FrozenInstanceError, TypeError, AttributeError)):
        entity.id = IndividualID("IND-000002")

    assert "BaseEntity" in (entity.help(as_str=True) or "")
