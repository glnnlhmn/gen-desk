"""Path: tests/test_gen_desk/test_model/test_base/test_base_entity.py

Unit, regression, and integrity test suite verifying BaseEntity contracts.

Operational Role:
    Verifies EntityLifecycleMixin, BaseEntity, and BaseEntityGUID: strict
    AtomID and RFC 4122 UUIDv4 identity typing, dirty-state tracking
    (_dirty / mark_clean / mark_dirty), guarded copy-on-write evolve(),
    hoisted update_urn(), audit and tombstone lifecycle delegation, embedded
    Note container operations, and frozen immutability with 100% statement
    and branch coverage.
"""

from __future__ import annotations

import re
from dataclasses import FrozenInstanceError
from typing import ClassVar

import pytest
from pydantic import ConfigDict, Field, ValidationError
from pydantic.dataclasses import dataclass

from gen_desk.core.enums.archival import NoteType
from gen_desk.core.errors import ModelFormatError
from gen_desk.core.types import ENTITY_URN_REGEXES
from gen_desk.model.atom.date import IsoTimestamp
from gen_desk.model.atom.id import FactID, IndividualID, NoteID
from gen_desk.model.base.audit import AuditStamp
from gen_desk.model.base.entity import BaseEntity, BaseEntityGUID
from gen_desk.model.base.note import Note
from gen_desk.model.base.tombstone import Tombstone

__version__ = "1.0.1+build.1"


@dataclass(
    config=ConfigDict(frozen=True, extra="forbid", strict=True),
    kw_only=True,
)
class _UrnCarrierEntity(BaseEntity[IndividualID]):
    """In-memory test subclass exercising hoisted BaseEntity.update_urn()."""

    canonical_urn: str = Field(...)
    _URN_PATTERN: ClassVar[re.Pattern[str]] = ENTITY_URN_REGEXES["IND"]
    _URN_FORMAT_HINT: ClassVar[str] = "urn:gda:ind:<slug>"


# ==============================================================================
# GROUP 1: Smoke & Primary Entrypoints
# Note: Single smoke check verifying default BaseEntity creation and to_dict.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.smoke
def test_base_entity_default_creation(golden_audit: AuditStamp) -> None:
    """Verify BaseEntity instantiates clean with default tombstone and empty notes."""
    eid = IndividualID("IND-000001")
    entity: BaseEntity[IndividualID] = BaseEntity(id=eid, audit=golden_audit)

    assert entity.id == eid
    assert entity.audit == golden_audit
    assert entity.is_dirty is False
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
# Note: Dirty tracking, evolve(), update_urn(), lifecycle mutators, notes, GUIDs.
# ==============================================================================


@pytest.mark.unit
def test_base_entity_dirty_tracking_and_evolve(
    golden_audit: AuditStamp,
    advanced_timestamp: IsoTimestamp,
    sample_note: Note,
) -> None:
    """Verify mark_dirty/mark_clean idempotency and guarded evolve() state cycles."""
    eid = IndividualID("IND-000001")
    entity: BaseEntity[IndividualID] = BaseEntity(id=eid, audit=golden_audit)

    assert entity.mark_clean() is entity
    dirty = entity.mark_dirty()
    assert dirty is not entity and dirty.is_dirty is True
    assert dirty.mark_dirty() is dirty
    assert dirty.mark_clean().is_dirty is False

    # Empty call and identical values return self without allocating a copy.
    assert entity.evolve() is entity
    assert entity.evolve(notes=[]) is entity

    # Evolving notes defensively copies the caller list and marks dirty.
    caller_notes = [sample_note]
    evolved = entity.evolve(notes=caller_notes)
    caller_notes.clear()
    assert evolved.is_dirty is True
    assert evolved.note_count == 1

    # Explicit audit override is respected without overwriting with utc_now_iso.
    custom_audit = golden_audit.touch(advanced_timestamp)
    with_audit = entity.evolve(audit=custom_audit)
    assert with_audit.audit == custom_audit
    assert with_audit.is_dirty is True


@pytest.mark.unit
def test_base_entity_hoisted_update_urn_behavior(golden_audit: AuditStamp) -> None:
    """Verify hoisted update_urn validates URN syntax, skips no-ops, and marks dirty."""
    carrier = _UrnCarrierEntity(
        id=IndividualID("IND-000001"),
        audit=golden_audit,
        canonical_urn="urn:gda:ind:smith_john_1842",
    )
    assert carrier.update_urn("  urn:gda:ind:smith_john_1842  ") is carrier

    updated = carrier.update_urn("  urn:gda:ind:smith_john_1843  ")
    assert updated is not carrier
    assert updated.canonical_urn == "urn:gda:ind:smith_john_1843"
    assert updated.is_dirty is True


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
    """Verify touch, deprecate, and restore copy-on-write cycles set _dirty=True."""
    eid = IndividualID("IND-000001")
    succ_id = IndividualID("IND-000002")
    entity: BaseEntity[IndividualID] = BaseEntity(id=eid, audit=golden_audit)
    assert entity.is_modified is False
    assert entity.is_dirty is False

    touched = entity.touch(advanced_timestamp)
    assert touched is not entity
    assert touched.updated_at == advanced_timestamp
    assert touched.is_modified is True
    assert touched.is_dirty is True
    assert entity.touch() is not entity

    deprecated = entity.deprecate(superseded_by=succ_id, timestamp=advanced_timestamp)
    assert deprecated.is_deprecated is True
    assert deprecated.superseded_by == succ_id
    assert deprecated.is_dirty is True

    restore_ts = IsoTimestamp("2026-10-30T16:00:00Z")
    restored = deprecated.mark_clean().restore(timestamp=restore_ts)
    assert restored.is_deprecated is False
    assert restored.superseded_by is None
    assert restored.updated_at == restore_ts
    assert restored.is_dirty is True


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
    assert entity.is_dirty is True
    note_id = entity.notes[0].note_id
    assert note_id == NoteID("NOT-000001")

    with_second = entity.add_note("Second note.", note_type=NoteType.PROOF)
    assert with_second.notes[1].note_id == NoteID("NOT-000002")

    updated_all = entity.mark_clean().update_note(
        note_id=note_id,
        text="Updated note text.",
        title="Updated Title",
        note_type=NoteType.RESEARCH,
        tags=["verified", "census"],
    )
    assert updated_all.is_dirty is True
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
    entity = sample_entity_with_notes.mark_clean()
    deleted = entity.delete_note("NOT-000004")
    assert deleted.is_dirty is True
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
    assert entity.is_dirty is False
    assert "BaseEntityGUID" in repr(entity)

    with_note = entity.add_note("Digital artifact memo", note_type=NoteType.PROOF)
    assert with_note.note_count == 1
    assert with_note.is_dirty is True
    assert with_note.delete_note("NOT-000001").note_count == 0

    deprecated = entity.deprecate(superseded_by=sample_uuid_v4_2)
    assert deprecated.is_deprecated is True
    assert deprecated.superseded_by == sample_uuid_v4_2
    assert deprecated.restore().is_deprecated is False


# ==============================================================================
# GROUP 4: Error Handling & Validation Failures
# Note: evolve() guards, update_urn() guards, strict mode, UUIDv4 validation.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.regression
def test_base_entity_evolve_and_update_urn_error_guards(golden_audit: AuditStamp) -> None:
    """Verify evolve() blocks read-only/unknown fields and update_urn() rejects invalid URNs."""
    entity: BaseEntity[IndividualID] = BaseEntity(id=IndividualID("IND-000001"), audit=golden_audit)

    with pytest.raises(ModelFormatError, match="Cannot mutate read-only field 'id'"):
        entity.evolve(id=IndividualID("IND-000002"))

    with pytest.raises(ModelFormatError, match="Cannot mutate read-only field '_dirty'"):
        entity.evolve(_dirty=True)

    with pytest.raises(ModelFormatError, match="Unknown field 'nonexistent'"):
        entity.evolve(nonexistent="x")

    with pytest.raises(ModelFormatError, match="does not define a canonical_urn contract"):
        entity.update_urn("urn:gda:ind:smith_john_1842")

    carrier = _UrnCarrierEntity(
        id=IndividualID("IND-000001"),
        audit=golden_audit,
        canonical_urn="urn:gda:ind:smith_john_1842",
    )
    with pytest.raises(ModelFormatError, match="Invalid canonical_urn format"):
        carrier.update_urn("bad-urn")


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
