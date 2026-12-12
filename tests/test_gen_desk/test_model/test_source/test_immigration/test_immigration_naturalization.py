"""Path: tests/test_gen_desk/test_model/test_source/test_immigration/test_immigration_naturalization.py

Atomized unit, regression, property-based, and invariant tests for
NaturalizationWitness and NaturalizationRecord.

Operational Role:
    Exercises NaturalizationWitness and NaturalizationRecord creation,
    URN:NATURALIZATION and URN:SRC resolution, NaturalizationStage parsing,
    guarded evolve() coercion, Hypothesis JSON round-trip invariants, runtime
    frozen immutability, and defensive deserialization boundaries.
"""

from __future__ import annotations

from typing import Any

import pytest
from hypothesis import given
from hypothesis import strategies as st
from tests.test_gen_desk.test_model.conftest import (
    SAMPLE_MEDIA_UUID_1,
    SAMPLE_SOURCE_UUID_1,
    assert_model_frozen_attr,
)

from gen_desk.core.enums.immigration import NaturalizationStage
from gen_desk.core.enums.sources import SourceRecordCategory, SourceRecordType
from gen_desk.core.errors import ModelFormatError
from gen_desk.model.atom.id import IndividualID, MediaID, RepositoryID, SourceID
from gen_desk.model.atom.urn import ArchivalURN
from gen_desk.model.base.association import AssociatedIndividual
from gen_desk.model.base.audit import AuditStamp
from gen_desk.model.base.date import EventDate
from gen_desk.model.base.tombstone import Tombstone
from gen_desk.model.source.immigration import NaturalizationRecord, NaturalizationWitness

__version__ = "1.0.1+build.1"

_URN_NAT = "URN:NATURALIZATION:1898:US_NH_MERRIMACK:PET_V4_P112"
_URN_SRC = "URN:SRC:1895:US_NH_MERRIMACK:DECL_1895_44"

_ST_TRIMMED_TEXT = st.text(
    alphabet=st.characters(blacklist_categories=("Cc", "Cs")),
    min_size=1,
    max_size=40,
).filter(lambda s: s == s.strip() and len(s) > 0)


# ==============================================================================
# GROUP 1: Smoke & Primary Entrypoints
# Note: End-to-end NaturalizationWitness and NaturalizationRecord smoke check.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.smoke
def test_naturalization_witness_and_record_smoke_roundtrip(
    golden_audit: AuditStamp,
    sample_source_tombstone: Tombstone[SourceID],
    sample_source_associated_person: AssociatedIndividual,
) -> None:
    """Verify NaturalizationWitness and NaturalizationRecord full metadata and serialization."""
    w1 = NaturalizationWitness.create(
        name="  Michael Murphy  ",
        individual_id="IND-000011",
        occupation="Machinist",
        residence="42 Main St, Concord, NH",
    )
    w2 = NaturalizationWitness.create(name="John Abbott")

    assert w1.name == "Michael Murphy"
    assert w1.individual_id == IndividualID("IND-000011")
    assert str(w1) == "Michael Murphy"
    assert NaturalizationWitness.from_json(w1.to_json()) == w1
    assert NaturalizationWitness.from_dict(w2.to_dict()) == w2

    rec = NaturalizationRecord.create(
        source_id=SAMPLE_SOURCE_UUID_1,
        source_urn=_URN_NAT,
        description="Petition for Naturalization of Patrick Murphy.",
        repository_id="REP-000001",
        court_name="  U.S. District Court, District of New Hampshire  ",
        docket_locator="  Vol. 4, Petition 112  ",
        applicant_name_raw="  Patrick Murphy  ",
        event_date="1898-10-14",
        record_category="citizenship",
        record_type="petition_for_naturalization",
        court_location_id="LOC-000001",
        presiding_judge_or_clerk="Edgar Aldrich, Judge",
        volume_page="Vol. 4, p. 112",
        certificate_stub_number="CERT-1898-112",
        stage="petition",
        applicant_id="IND-000010",
        current_residence_raw="Concord, NH",
        current_residence_id="LOC-000001",
        date_of_birth="1865-03-17",
        place_of_birth_raw="Cork, Ireland",
        place_of_birth_id="LOC-000020",
        country_of_prior_allegiance="Great Britain and Ireland",
        port_of_entry_raw="New York, NY",
        arrival_date="1892-09-18",
        vessel_name="S.S. Teutonic",
        witnesses=[w1, w2],
        audit=golden_audit,
        media_ids=[SAMPLE_MEDIA_UUID_1],
        associated_people=[sample_source_associated_person],
        tombstone=sample_source_tombstone,
    )

    assert rec.court_name == "U.S. District Court, District of New Hampshire"
    assert rec.docket_locator == "Vol. 4, Petition 112"
    assert rec.applicant_name_raw == "Patrick Murphy"
    assert rec.stage is NaturalizationStage.PETITION
    assert rec.witness_count == 2
    assert (
        str(rec)
        == "NaturalizationRecord [PETITION_FOR_NATURALIZATION] Patrick Murphy (Vol. 4, Petition 112)"
    )

    assert NaturalizationRecord.from_dict(rec.to_dict()) == rec
    assert NaturalizationRecord.from_json(rec.to_json()) == rec


# ==============================================================================
# GROUP 2: Core Logic & Happy Paths
# Note: Minimal round-trip, guarded evolve(), pre-typed payloads, and Hypothesis.
# ==============================================================================


@pytest.mark.unit
def test_naturalization_minimal_evolve_and_direct_objects(
    golden_audit: AuditStamp,
) -> None:
    """Verify minimal round-trip, guarded evolve() coercion, and direct object pass-through."""
    minimal = NaturalizationRecord.create(
        source_id=SourceID(SAMPLE_SOURCE_UUID_1),
        source_urn=_URN_SRC,
        description="Declaration of Intention.",
        repository_id=RepositoryID("REP-000001"),
        court_name="Merrimack County Superior Court",
        docket_locator="Decl. 44",
        applicant_name_raw="Patrick Murphy",
        event_date="1895-05-01",
        audit=golden_audit,
        media_ids=[MediaID(SAMPLE_MEDIA_UUID_1)],
    )
    assert minimal.witness_count == 0
    assert NaturalizationRecord.from_dict(minimal.to_dict()) == minimal

    evolved = minimal.evolve(
        stage="declaration_of_intention",
        applicant_id="IND-000010",
        vessel_name="S.S. Majestic",
        witnesses=[{"name": "John Abbott"}],
    )
    assert evolved is not minimal
    assert evolved.stage is NaturalizationStage.DECLARATION_OF_INTENTION
    assert evolved.applicant_id == IndividualID("IND-000010")
    assert evolved.vessel_name == "S.S. Majestic"
    assert evolved.witness_count == 1

    direct_urn_rec = NaturalizationRecord.create(
        source_id=SAMPLE_SOURCE_UUID_1,
        source_urn=ArchivalURN(_URN_NAT),
        description="Direct ArchivalURN check.",
        repository_id="REP-000001",
        court_name="District Court",
        docket_locator="Pet. 112",
        applicant_name_raw="Patrick Murphy",
        event_date=EventDate.create("1898-10-14"),
        audit=golden_audit,
    )
    direct_payload: dict[str, Any] = {
        **direct_urn_rec.to_dict(),
        "audit": golden_audit,
        "event_date": direct_urn_rec.event_date,
    }
    assert NaturalizationRecord.from_dict(direct_payload) == direct_urn_rec


@pytest.mark.unit
@given(name=_ST_TRIMMED_TEXT)
def test_naturalization_witness_hypothesis_roundtrip_and_whitespace_idempotence(
    name: str,
) -> None:
    """Verify Hypothesis-generated witness names normalize and round-trip via JSON."""
    w = NaturalizationWitness.create(name=f"  {name}  ")
    assert w.name == name
    assert NaturalizationWitness.from_json(w.to_json()) == w


# ==============================================================================
# GROUP 4: Error Handling & Validation Failures
# Note: Parametrized witness and record validation and serde error branches.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.regression
def test_naturalization_witness_validation_and_serde_errors() -> None:
    """Verify NaturalizationWitness rejects blank names and malformed payloads."""
    with pytest.raises(ModelFormatError, match="name"):
        NaturalizationWitness.create(name="   ")

    with pytest.raises(ModelFormatError, match="payload must be a dictionary"):
        NaturalizationWitness.from_dict("bad")  # type: ignore[arg-type]

    with pytest.raises(ModelFormatError, match="requires 'name'"):
        NaturalizationWitness.from_dict({})

    with pytest.raises(ModelFormatError, match="Failed to parse NaturalizationWitness JSON"):
        NaturalizationWitness.from_json("{bad")


@pytest.mark.unit
@pytest.mark.regression
@pytest.mark.parametrize(
    ("overrides", "match_pattern"),
    [
        ({"source_urn": "URN:NATURALIZATION:BAD"}, "Invalid Naturalization URN syntax"),
        ({"record_category": SourceRecordCategory.VITAL}, "requires record_category in"),
        ({"record_type": SourceRecordType.DEATH_CERTIFICATE}, "requires record_type in"),
        ({"stage": "NOT_A_STAGE"}, "Invalid NaturalizationStage"),
        ({"court_name": "   "}, "court_name"),
        ({"docket_locator": "   "}, "docket_locator"),
        ({"applicant_name_raw": "   "}, "applicant_name_raw"),
        ({"event_date": 18981014}, "Invalid 'event_date' payload"),
    ],
    ids=[
        "invalid-nat-urn",
        "invalid-category",
        "invalid-record-type",
        "invalid-stage",
        "blank-court",
        "blank-locator",
        "blank-applicant",
        "int-event-date",
    ],
)
def test_naturalization_record_create_validation_errors(
    overrides: dict[str, Any],
    match_pattern: str,
) -> None:
    """Verify NaturalizationRecord.create rejects invalid URNs, enums, strings, and dates."""
    base_args: dict[str, Any] = {
        "source_id": SAMPLE_SOURCE_UUID_1,
        "source_urn": _URN_SRC,
        "description": "Validation check",
        "repository_id": "REP-000001",
        "court_name": "District Court",
        "docket_locator": "Decl. 44",
        "applicant_name_raw": "Patrick Murphy",
        "event_date": "1895-05-01",
    }
    base_args.update(overrides)
    with pytest.raises(ModelFormatError, match=match_pattern):
        NaturalizationRecord.create(**base_args)


@pytest.mark.unit
@pytest.mark.regression
def test_naturalization_record_from_dict_error_branches(
    golden_audit: AuditStamp,
) -> None:
    """Verify NaturalizationRecord.from_dict rejects non-dicts, missing keys, and bad fields."""
    minimal = NaturalizationRecord.create(
        source_id=SAMPLE_SOURCE_UUID_1,
        source_urn=_URN_SRC,
        description="Baseline payload",
        repository_id="REP-000001",
        court_name="District Court",
        docket_locator="Decl. 44",
        applicant_name_raw="Patrick Murphy",
        event_date="1895-05-01",
        audit=golden_audit,
    )
    base_dict = minimal.to_dict()

    with pytest.raises(ModelFormatError, match="must be a dictionary"):
        NaturalizationRecord.from_dict("bad")  # type: ignore[arg-type]

    with pytest.raises(ModelFormatError, match="requires source_id"):
        NaturalizationRecord.from_dict({"source_id": SAMPLE_SOURCE_UUID_1})

    with pytest.raises(ModelFormatError, match="'witnesses' must be a list or tuple"):
        NaturalizationRecord.from_dict({**base_dict, "witnesses": "bad"})

    with pytest.raises(ModelFormatError, match="audit must be an AuditStamp or dictionary"):
        NaturalizationRecord.from_dict({**base_dict, "audit": "bad"})


# ==============================================================================
# GROUP 6: Integrity & Invariants
# Note: Runtime frozen immutability checks on NaturalizationWitness/Record.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.integrity
def test_naturalization_runtime_immutability(
    golden_audit: AuditStamp,
) -> None:
    """Verify NaturalizationWitness and NaturalizationRecord reject runtime mutation."""
    w = NaturalizationWitness.create(name="John Abbott")
    assert_model_frozen_attr(w, "name", "Mutated Witness")

    rec = NaturalizationRecord.create(
        source_id=SAMPLE_SOURCE_UUID_1,
        source_urn=_URN_SRC,
        description="Immutability check",
        repository_id="REP-000001",
        court_name="District Court",
        docket_locator="Decl. 44",
        applicant_name_raw="Patrick Murphy",
        event_date="1895-05-01",
        audit=golden_audit,
    )
    assert_model_frozen_attr(rec, "applicant_name_raw", "Mutated Applicant")
    assert_model_frozen_attr(rec, "source_id", SourceID(SAMPLE_SOURCE_UUID_1))
