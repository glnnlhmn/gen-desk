"""Path: tests/test_gen_desk/test_model/test_base/test_base_note.py

Unit, regression, and integrity test suite verifying the Note value object.

Operational Role:
    Verifies immutable initialization, NoteType coercion, AuditStamp
    synchronization, copy-on-write mutators for all fields (text, type, title,
    sources, tags), introspection discovery, defensive edge boundaries, and
    serialization round-trips with 100% statement and branch coverage.
"""

from __future__ import annotations

from dataclasses import FrozenInstanceError

import pytest
from pydantic import ValidationError

from gen_desk.core.enums.archival import NoteType
from gen_desk.core.errors import ModelFormatError
from gen_desk.model.atom.date import IsoTimestamp
from gen_desk.model.atom.id import NoteID, SourceID
from gen_desk.model.base.audit import AuditStamp
from gen_desk.model.base.note import Note

__version__ = "1.0.1+build.1"


# ==============================================================================
# GROUP 1: Smoke & Primary Entrypoints
# Note: Single smoke check verifying complete Note instantiation and formatting.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.smoke
def test_note_instantiation_complete(
    golden_audit: AuditStamp,
    golden_source_id: SourceID,
) -> None:
    """Verify Note instantiates with all explicit attributes."""
    note = Note(
        note_id=NoteID("NOT-000001"),
        note_type=NoteType.RESEARCH,
        text="Investigate probate records in Merrimack County.",
        audit=golden_audit,
        title="Probate Search",
        sources=[golden_source_id],
        tags=["probate", "nh"],
    )
    assert note.value == "NOT-000001"
    assert (
        str(note) == "[RESEARCH] Probate Search: Investigate probate records in Merrimack County."
    )
    assert "NOT-000001" in repr(note)


# ==============================================================================
# GROUP 2: Core Logic & Happy Paths
# Note: .create() factory, all copy-on-write mutators, and dict/JSON round-trip.
# ==============================================================================


@pytest.mark.unit
def test_note_create_factory_defaults_and_deduplication(
    sample_uuid_v4: str,
    sample_uuid_v4_2: str,
) -> None:
    """Verify Note.create applies default AuditStamp, deduplicates, and normalizes strings."""
    note = Note.create(
        note_id="NOT-000002",
        note_type="proof",
        text="  Proof summary for land transaction.  ",
        sources=[sample_uuid_v4, SourceID(sample_uuid_v4), sample_uuid_v4_2],
        tags=["land", " land ", "deed", ""],
    )
    assert note.note_id == NoteID("NOT-000002")
    assert note.note_type == NoteType.PROOF
    assert note.text == "Proof summary for land transaction."
    assert note.title is None
    assert note.sources == [SourceID(sample_uuid_v4), SourceID(sample_uuid_v4_2)]
    assert note.tags == ["land", "deed"]
    assert str(note) == "[PROOF] Proof summary for land transaction."


@pytest.mark.unit
def test_note_copy_on_write_mutators(
    golden_audit: AuditStamp,
    advanced_timestamp: IsoTimestamp,
    sample_uuid_v4: str,
    sample_uuid_v4_2: str,
) -> None:
    """Verify all Note mutators return copies, touch audit, and handle idempotent no-ops."""
    custom_audit = AuditStamp(created_at=golden_audit.created_at, updated_at=advanced_timestamp)
    note = Note.create(
        note_id="NOT-000004",
        note_type=NoteType.RESEARCH,
        text="First hypothesis.",
        audit=golden_audit,
        title="Hypothesis A",
    )

    up_text = note.update_text("Revised hypothesis.", audit=custom_audit)
    assert up_text.text == "Revised hypothesis." and up_text.audit == custom_audit
    assert note.update_text("Auto touch").audit != golden_audit

    up_type = note.update_type("discrepancy", audit=custom_audit)
    assert up_type.note_type == NoteType.DISCREPANCY

    up_title = note.update_title("  New Title  ", audit=custom_audit)
    assert up_title.title == "New Title"
    assert up_title.update_title("   ").title is None

    up_src = note.update_sources([sample_uuid_v4, sample_uuid_v4])
    assert up_src.sources == [SourceID(sample_uuid_v4)]
    assert up_src.add_source(sample_uuid_v4) is up_src
    added_src = up_src.add_source(sample_uuid_v4_2)
    assert len(added_src.sources) == 2
    assert added_src.remove_source("00000000-0000-4000-8000-000000000000") is added_src
    assert added_src.remove_source(sample_uuid_v4_2).sources == [SourceID(sample_uuid_v4)]

    up_tags = note.update_tags(["census", "census", "nh"])
    assert up_tags.tags == ["census", "nh"]
    assert up_tags.add_tag("census") is up_tags
    added_tag = up_tags.add_tag("1880")
    assert added_tag.tags == ["census", "nh", "1880"]
    assert added_tag.remove_tag("missing") is added_tag
    assert added_tag.remove_tag("1880").tags == ["census", "nh"]


@pytest.mark.unit
def test_note_dict_and_json_roundtrip(
    sample_note: Note,
    golden_audit: AuditStamp,
) -> None:
    """Verify Note to_dict, from_dict, to_json, and from_json round-trip fidelity."""
    payload = sample_note.to_dict()
    assert Note.from_dict(payload) == sample_note
    assert Note.from_json(sample_note.to_json()) == sample_note

    with_audit_obj = dict(payload)
    with_audit_obj["audit"] = golden_audit
    assert Note.from_dict(with_audit_obj) == sample_note


# ==============================================================================
# GROUP 4: Error Handling & Validation Failures
# Note: Blank text/title/tags, duplicates, bad NoteType, and malformed payloads.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.regression
def test_note_validation_and_deserialization_errors(
    golden_audit: AuditStamp,
    golden_source_id: SourceID,
    sample_note: Note,
) -> None:
    """Verify Note enforces all field invariants and rejects malformed payloads."""
    with pytest.raises(ModelFormatError, match="Note text cannot be empty"):
        Note(note_id=NoteID("NOT-000001"), note_type=NoteType.GENERAL, text=" ", audit=golden_audit)

    with pytest.raises(ModelFormatError, match="Note title cannot be blank"):
        Note(
            note_id=NoteID("NOT-000001"),
            note_type=NoteType.GENERAL,
            text="Valid",
            audit=golden_audit,
            title="   ",
        )

    with pytest.raises(ModelFormatError, match="Duplicate SourceID entries"):
        Note(
            note_id=NoteID("NOT-000001"),
            note_type=NoteType.GENERAL,
            text="Valid",
            audit=golden_audit,
            sources=[golden_source_id, golden_source_id],
        )

    with pytest.raises(ModelFormatError, match="Note tags cannot contain empty"):
        Note(
            note_id=NoteID("NOT-000001"),
            note_type=NoteType.GENERAL,
            text="Valid",
            audit=golden_audit,
            tags=["  "],
        )

    with pytest.raises(ModelFormatError, match="Duplicate tag entries"):
        Note(
            note_id=NoteID("NOT-000001"),
            note_type=NoteType.GENERAL,
            text="Valid",
            audit=golden_audit,
            tags=["nh", "nh"],
        )

    with pytest.raises(ModelFormatError, match="Invalid NoteType value"):
        Note.create(note_id="NOT-000002", note_type="UNKNOWN_TYPE", text="Valid")

    with pytest.raises(ModelFormatError, match="Invalid NoteType type"):
        Note.create(note_id="NOT-000002", note_type=123, text="Valid")  # type: ignore[arg-type]

    with pytest.raises(ModelFormatError, match="Note tag cannot be empty"):
        sample_note.add_tag("   ")

    with pytest.raises(ValidationError):
        Note(
            note_id="NOT-000001",  # type: ignore[arg-type]
            note_type=NoteType.GENERAL,
            text="Valid",
            audit=golden_audit,
        )

    with pytest.raises(ModelFormatError, match="Note payload must be a dictionary"):
        Note.from_dict("bad")  # type: ignore[arg-type]

    with pytest.raises(ModelFormatError, match="Missing required fields for Note"):
        Note.from_dict({"note_id": "NOT-000001"})

    with pytest.raises(ModelFormatError, match="Failed to parse Note JSON"):
        Note.from_json("{bad")


# ==============================================================================
# GROUP 6: Integrity & Invariants
# Note: Frozen immutability and IntrospectableMixin help discovery.
# ==============================================================================


@pytest.mark.integrity
@pytest.mark.unit
def test_note_immutability_and_introspection(sample_note: Note) -> None:
    """Verify Note is frozen and supports IntrospectableMixin.help()."""
    with pytest.raises((FrozenInstanceError, TypeError, AttributeError)):
        sample_note.text = "Mutated"

    assert "Note" in (sample_note.help(as_str=True) or "")
