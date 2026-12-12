"""Path: tests/test_gen_desk/test_model/test_base/test_base_source_record.py

Unit and regression test suite verifying gda.model.base.source.record.

Operational Role:
    Verifies SourceRecord initialization, properties, guarded copy-on-write
    evolve() updates, dict/JSON round-trips, subclass reflection helpers,
    strict mode boundaries, and frozen immutability with 100% statement and
    branch coverage.
"""

from __future__ import annotations

from dataclasses import FrozenInstanceError

import pytest
from pydantic import ValidationError

from gen_desk.core.enums.core import AssociatedRole
from gen_desk.core.enums.military import DraftCardTier
from gen_desk.core.enums.sources import SourceRecordCategory
from gen_desk.core.errors import ModelFormatError
from gen_desk.model.atom.date import IsoTimestamp
from gen_desk.model.atom.id import (
    DraftRecordID,
    IndividualID,
    LocationID,
    MediaID,
    RepositoryID,
    SourceID,
)
from gen_desk.model.atom.urn import (
    ArchivalURN,
    CensusUrn,
    MilitaryDraftUrn,
    SourceURN,
    VitalCertificateUrn,
)
from gen_desk.model.atom.year import HistoricalYear
from gen_desk.model.base.association import AssociatedIndividual
from gen_desk.model.base.audit import AuditStamp
from gen_desk.model.base.source.record import (
    SourceRecord,
    _coerce_subclass_field,
    _resolve_archival_urn,
    _resolve_field_type,
    _serialize_subclass_field,
)
from gen_desk.model.base.tombstone import Tombstone
from gen_desk.model.source.military.draft import WwiDraftCardRecord, WwiPhysicalDescription

__version__ = "1.0.1+build.1"


# ==============================================================================
# GROUP 1: Smoke & Primary Entrypoints
# Note: Single smoke check verifying base SourceRecord creation and serialization.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.smoke
def test_source_record_base_creation_and_roundtrip(
    golden_guid: str,
    golden_audit: AuditStamp,
    sample_source_urn: SourceURN,
) -> None:
    """Verify base SourceRecord creation, properties, and dict/JSON serialization."""
    mid = MediaID("f0000000-0000-4000-8000-000000000001")
    person = AssociatedIndividual.create(
        individual_id="IND-000001",
        role=AssociatedRole.INFORMANT,
    )
    tomb = Tombstone[SourceID](
        is_deprecated=True,
        deprecated_at=golden_audit.updated_at,
        superseded_by=SourceID("b2c3d4e5-f6a7-4b8c-9d0e-1f2a3b4c5d6e"),
    )

    rec = SourceRecord.create(
        source_id=golden_guid,
        source_urn=sample_source_urn.value,
        record_category="census",
        description="  1880 Census Household Extract  ",
        repository_id="REP-000001",
        audit=golden_audit,
        media_ids=[mid, mid.value],
        associated_people=[person, person.to_dict()],
        tombstone=tomb,
    )
    assert rec.is_deprecated is True
    assert rec.media_count == 1
    assert rec.participant_count == 2
    assert "SourceRecord [CENSUS]" in str(rec)
    assert "SourceRecord(" in repr(rec)

    d = rec.to_dict()
    assert SourceRecord.from_dict(d) == rec
    assert SourceRecord.from_json(rec.to_json()) == rec

    d_with_audit_obj = dict(d)
    d_with_audit_obj["audit"] = golden_audit
    d_with_audit_obj["tombstone"] = tomb
    assert SourceRecord.from_dict(d_with_audit_obj) == rec

    auto_audit_rec = SourceRecord.create(
        source_id=SourceID(golden_guid),
        source_urn=sample_source_urn,
        record_category=SourceRecordCategory.CENSUS,
        description="Auto audit record",
        repository_id=RepositoryID("REP-000001"),
    )
    assert auto_audit_rec.is_deprecated is False
    d_no_audit = auto_audit_rec.to_dict()
    del d_no_audit["audit"]
    rehydrated_no_audit = SourceRecord.from_dict(d_no_audit)
    assert rehydrated_no_audit.source_id == SourceID(golden_guid)


# ==============================================================================
# GROUP 2: Core Logic & Happy Paths
# Note: Guarded evolve() updates, subclass reflection, and URN helpers.
# ==============================================================================


@pytest.mark.unit
def test_source_record_evolve_coercion_noop_and_audit_touch(
    golden_guid: str,
    golden_audit: AuditStamp,
    advanced_timestamp: IsoTimestamp,
    sample_source_urn: SourceURN,
) -> None:
    """Verify SourceRecord.evolve() coerces base fields, skips no-ops, and refreshes audit."""
    rec = SourceRecord.create(
        source_id=golden_guid,
        source_urn=sample_source_urn,
        record_category=SourceRecordCategory.CENSUS,
        description="Initial Census Extract",
        repository_id="REP-000001",
        audit=golden_audit,
    )

    # Empty call and identical values return self without allocating a new snapshot.
    assert rec.evolve() is rec
    assert rec.evolve(description="Initial Census Extract") is rec

    mid = MediaID("f0000000-0000-4000-8000-000000000001")
    person = AssociatedIndividual.create(individual_id="IND-000001", role=AssociatedRole.WITNESS)
    evolved = rec.evolve(
        source_urn="URN:CENSUS:1880:US_PA:ED1_SH1",
        record_category="vital",
        description="  Updated Extract  ",
        repository_id="REP-000002",
        media_ids=[mid, mid.value],
        associated_people=[person, person.to_dict()],
        tombstone={
            "is_deprecated": True,
            "deprecated_at": advanced_timestamp.value,
            "superseded_by": None,
        },
    )
    assert evolved is not rec
    assert isinstance(evolved.source_urn, CensusUrn)
    assert evolved.record_category is SourceRecordCategory.VITAL
    assert evolved.description == "Updated Extract"
    assert evolved.repository_id == RepositoryID("REP-000002")
    assert evolved.media_ids == [mid]
    assert evolved.participant_count == 2
    assert evolved.is_deprecated is True
    assert evolved.audit.updated_at.value >= golden_audit.updated_at.value

    # Explicit AuditStamp and Tombstone instance / None clear paths.
    custom_audit = golden_audit.touch(advanced_timestamp)
    cleared = evolved.evolve(tombstone=None, audit=custom_audit)
    assert cleared.tombstone is None
    assert cleared.audit == custom_audit

    re_tomb = Tombstone[SourceID](is_deprecated=True, deprecated_at=advanced_timestamp)
    assert cleared.evolve(tombstone=re_tomb).tombstone is re_tomb


@pytest.mark.unit
def test_source_record_subclass_reflection_evolve_and_urn_helpers(
    golden_guid: str,
    golden_audit: AuditStamp,
) -> None:
    """Verify SourceRecord subclass reflection, evolve() passthrough, and helper branches."""
    assert isinstance(_resolve_archival_urn("URN:CENSUS:1880:US_PA:ED1_SH1"), CensusUrn)
    assert isinstance(
        _resolve_archival_urn("URN:VITAL:BIRTH:1900:US_PA:BIR_001"), VitalCertificateUrn
    )
    assert isinstance(_resolve_archival_urn("URN:GENERIC:SEG1:SEG2"), ArchivalURN)

    assert _serialize_subclass_field({1: "one"}) == {1: "one"}
    assert _serialize_subclass_field(golden_audit) == golden_audit.to_dict()
    assert _serialize_subclass_field([DraftCardTier.WWI_FIRST]) == ["WWI_FIRST"]
    assert _resolve_field_type(WwiDraftCardRecord, "NonExistentSymbol") is None
    assert _coerce_subclass_field(WwiDraftCardRecord, "str", None) is None
    assert _coerce_subclass_field(WwiDraftCardRecord, "str", "plain") == "plain"
    assert _coerce_subclass_field(WwiDraftCardRecord, "UnknownType", "val") == "val"
    assert _coerce_subclass_field(WwiDraftCardRecord, "int", "not-an-int") == "not-an-int"
    assert (
        _coerce_subclass_field(
            WwiDraftCardRecord,
            "DraftCardTier",
            DraftCardTier.WWI_FIRST,
        )
        is DraftCardTier.WWI_FIRST
    )

    draft = WwiDraftCardRecord(
        source_id=SourceID(golden_guid),
        source_urn=MilitaryDraftUrn("URN:DRAFT:1917:US_PA:DRF_001"),
        record_category=SourceRecordCategory.MILITARY,
        description="WWI Draft Registration Card",
        repository_id=RepositoryID("REP-000001"),
        audit=golden_audit,
        media_ids=[MediaID("f0000000-0000-4000-8000-000000000001")],
        associated_people=[
            AssociatedIndividual.create(
                individual_id="IND-000002",
                role=AssociatedRole.NEXT_OF_KIN,
            )
        ],
        draft_record_id=DraftRecordID("DRF-000001"),
        registrant_id=IndividualID("IND-000001"),
        registrant_name_raw="John Lehman",
        draft_year=HistoricalYear(1917),
        board_jurisdiction_raw="Cumberland County Board No. 1",
        card_tier=DraftCardTier.WWI_FIRST,
        board_location_id=LocationID("LOC-000001"),
        occupation_verbatim="Blacksmith",
        physical_description=WwiPhysicalDescription(
            height_description="Tall",
            build_description="Medium",
            eye_color="Blue",
            hair_color="Brown",
        ),
    )

    # Subclass fields pass cleanly through SourceRecord.evolve().
    updated_draft = draft.evolve(occupation_verbatim="Master Blacksmith")
    assert updated_draft.occupation_verbatim == "Master Blacksmith"
    assert draft.occupation_verbatim == "Blacksmith"

    payload = draft.to_dict()
    assert payload["draft_record_id"] == "DRF-000001"
    assert payload["physical_description"]["eye_color"] == "Blue"

    rehydrated = SourceRecord.from_dict.__func__(WwiDraftCardRecord, payload)  # type: ignore[attr-defined]
    assert rehydrated == draft


# ==============================================================================
# GROUP 4: Error Handling & Validation Failures
# Note: Description/duplicate media guards, evolve() guards, strict mode, bad JSON.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.regression
def test_source_record_evolve_rejects_readonly_unknown_and_blank_fields(
    golden_guid: str,
    golden_audit: AuditStamp,
    sample_source_urn: SourceURN,
) -> None:
    """Verify SourceRecord.evolve() blocks source_id, unknown keys, and blank description."""
    rec = SourceRecord.create(
        source_id=golden_guid,
        source_urn=sample_source_urn,
        record_category=SourceRecordCategory.CENSUS,
        description="Valid description",
        repository_id="REP-000001",
        audit=golden_audit,
    )

    with pytest.raises(ModelFormatError, match="Cannot mutate read-only field 'source_id'"):
        rec.evolve(source_id="b2c3d4e5-f6a7-4b8c-9d0e-1f2a3b4c5d6e")

    with pytest.raises(ModelFormatError, match="Unknown field 'bogus_field'"):
        rec.evolve(bogus_field="nope")

    with pytest.raises(ModelFormatError, match="description cannot be empty"):
        rec.evolve(description="   ")


@pytest.mark.unit
@pytest.mark.regression
def test_source_record_defensive_errors(
    golden_guid: str,
    golden_audit: AuditStamp,
    sample_source_urn: SourceURN,
) -> None:
    """Verify SourceRecord boundary validations, strict mode, and error branches."""
    sid = SourceID(golden_guid)
    rep = RepositoryID("REP-000001")
    mid = MediaID("f0000000-0000-4000-8000-000000000001")

    with pytest.raises(ModelFormatError, match="description.*cannot be empty"):
        SourceRecord(
            source_id=sid,
            source_urn=sample_source_urn,
            record_category=SourceRecordCategory.CENSUS,
            description="   ",
            repository_id=rep,
            audit=golden_audit,
        )

    with pytest.raises(ModelFormatError, match="Duplicate MediaID in SourceRecord"):
        SourceRecord(
            source_id=sid,
            source_urn=sample_source_urn,
            record_category=SourceRecordCategory.CENSUS,
            description="Valid description",
            repository_id=rep,
            audit=golden_audit,
            media_ids=[mid, mid],
        )

    with pytest.raises(ModelFormatError, match="description.*cannot be empty"):
        SourceRecord.create(
            source_id=sid,
            source_urn=sample_source_urn,
            record_category=SourceRecordCategory.CENSUS,
            description="   ",
            repository_id=rep,
        )

    with pytest.raises(ModelFormatError, match="Invalid SourceRecordCategory value"):
        SourceRecord.create(
            source_id=sid,
            source_urn=sample_source_urn,
            record_category="BAD_CAT",
            description="Valid",
            repository_id=rep,
        )

    with pytest.raises(ModelFormatError, match="Invalid SourceRecordCategory type"):
        SourceRecord.create(
            source_id=sid,
            source_urn=sample_source_urn,
            record_category=123,  # type: ignore[arg-type]
            description="Valid",
            repository_id=rep,
        )

    with pytest.raises(ModelFormatError, match="payload must be a dictionary"):
        SourceRecord.from_dict("bad")  # type: ignore[arg-type]

    with pytest.raises(ModelFormatError, match="requires source_id, source_urn"):
        SourceRecord.from_dict({"source_id": golden_guid})

    with pytest.raises(ModelFormatError, match="SourceRecord audit must be an AuditStamp"):
        SourceRecord.from_dict(
            {
                "source_id": golden_guid,
                "source_urn": sample_source_urn.value,
                "record_category": "CENSUS",
                "description": "Valid",
                "repository_id": "REP-000001",
                "audit": "bad-audit",
            }
        )

    with pytest.raises(ModelFormatError, match="Failed to parse SourceRecord JSON"):
        SourceRecord.from_json("{bad")

    with pytest.raises(ValidationError):
        SourceRecord(
            source_id=golden_guid,  # type: ignore[arg-type]
            source_urn=sample_source_urn,
            record_category=SourceRecordCategory.CENSUS,
            description="Strict rejection",
            repository_id=rep,
            audit=golden_audit,
        )


# ==============================================================================
# GROUP 6: Integrity & Invariants
# Note: Frozen immutability and IntrospectableMixin help discovery.
# ==============================================================================


@pytest.mark.integrity
@pytest.mark.unit
def test_source_record_immutability_and_introspection(
    golden_guid: str,
    golden_audit: AuditStamp,
    sample_source_urn: SourceURN,
) -> None:
    """Verify SourceRecord is frozen and exposes .help()."""
    rec = SourceRecord.create(
        golden_guid,
        sample_source_urn,
        SourceRecordCategory.CENSUS,
        "Desc",
        "REP-000001",
        golden_audit,
    )
    with pytest.raises((FrozenInstanceError, TypeError, AttributeError)):
        rec.description = "Mutated"

    assert "SourceRecord" in (rec.help(as_str=True) or "")
