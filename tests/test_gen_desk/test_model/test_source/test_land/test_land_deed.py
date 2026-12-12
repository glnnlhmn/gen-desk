"""Path: tests/test_gen_desk/test_model/test_source/test_land/test_land_deed.py

Atomized unit, regression, property-based, and invariant tests for DeedParty,
LandParcel, and LandDeedRecord.

Operational Role:
    Exercises DeedParty, LandParcel, and LandDeedRecord creation, URN:LAND and
    URN:SRC resolution, flatten_parties() projection, guarded evolve() coercion,
    Hypothesis JSON round-trip invariants, runtime frozen immutability, and
    defensive deserialization boundaries.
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

from gen_desk.core.enums.land import DeedPartyRole
from gen_desk.core.enums.sources import SourceRecordCategory, SourceRecordType
from gen_desk.core.errors import ModelFormatError
from gen_desk.model.atom.id import LocationID, MediaID, RepositoryID, SourceID
from gen_desk.model.atom.urn import ArchivalURN
from gen_desk.model.base.association import AssociatedIndividual
from gen_desk.model.base.audit import AuditStamp
from gen_desk.model.base.date import EventDate
from gen_desk.model.base.tombstone import Tombstone
from gen_desk.model.source.land import DeedParty, LandDeedRecord, LandParcel

__version__ = "1.0.1+build.1"

_URN_LAND = "URN:LAND:1842:US_PA_CUMBERLAND:BOOK_QQ_P214"
_URN_SRC = "URN:SRC:1845:US_NH_MERRIMACK:DEED_V80_P12"

_ST_TRIMMED_TEXT = st.text(
    alphabet=st.characters(blacklist_categories=("Cc", "Cs")),
    min_size=1,
    max_size=40,
).filter(lambda s: s == s.strip() and len(s) > 0)


# ==============================================================================
# GROUP 1: Smoke & Primary Entrypoints
# Note: End-to-end DeedParty, LandParcel, and LandDeedRecord smoke check.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.smoke
def test_land_deed_party_parcel_and_record_smoke_roundtrip(
    golden_audit: AuditStamp,
    sample_source_tombstone: Tombstone[SourceID],
    sample_source_associated_person: AssociatedIndividual,
) -> None:
    """Verify DeedParty, LandParcel, and LandDeedRecord full metadata and serialization."""
    grantor = DeedParty.create(
        full_name="  Samuel Lehman  ",
        party_role="grantor",
        individual_id="IND-000001",
        residence_raw="Hopewell Twp, PA",
        residence_location_id="LOC-000001",
        relationship_to_grantee="Father",
    )
    grantee = DeedParty.create(
        full_name="John Lehman",
        party_role=DeedPartyRole.GRANTEE,
    )
    assert grantor.full_name == "Samuel Lehman"
    assert str(grantor) == "Samuel Lehman (GRANTOR)"
    assert DeedParty.from_json(grantor.to_json()) == grantor
    assert DeedParty.from_dict(grantee.to_dict()) == grantee

    parcel = LandParcel.create(
        location_raw="  Hopewell Township, Cumberland County, PA  ",
        location_id="LOC-000001",
        tract_name="Lehman Mill Tract",
        acreage_raw="120 acres, 40 perches",
        acreage_numeric=120.25,
        metes_and_bounds_summary="Beginning at a white oak on Conodoguinet Creek",
        neighboring_landowners=["Jacob Miller", "Henry Snyder"],
        prior_deed_recital="Patent Book P-14, p. 88",
    )
    extra_parcel = LandParcel.create(location_raw="Woodlot, Hopewell Twp, PA")
    assert parcel.location_raw == "Hopewell Township, Cumberland County, PA"
    assert str(parcel) == "Lehman Mill Tract (Hopewell Township, Cumberland County, PA)"
    assert str(extra_parcel) == "Woodlot, Hopewell Twp, PA"
    assert LandParcel.from_json(parcel.to_json()) == parcel

    rec = LandDeedRecord.create(
        source_id=SAMPLE_SOURCE_UUID_1,
        source_urn=_URN_LAND,
        description="Indenture conveying Lehman Mill Tract from Samuel Lehman to John Lehman.",
        repository_id="REP-000001",
        office_title="  Cumberland County Recorder of Deeds  ",
        recording_locator="  Deed Book QQ, p. 214  ",
        date_written="1842-04-01",
        grantors=[grantor],
        grantees=[grantee],
        parcel=parcel,
        record_category="land",
        record_type="deed_indenture",
        office_location_id="LOC-000001",
        recorder_or_deputy="William Line, Recorder",
        deed_book="QQ",
        page_number="214",
        instrument_number="1842-0214",
        date_acknowledged="1842-04-02",
        date_recorded="1842-04-10",
        consideration_amount="$1,200.00",
        dower_relinquished=True,
        additional_parcels=[extra_parcel],
        audit=golden_audit,
        media_ids=[SAMPLE_MEDIA_UUID_1],
        associated_people=[sample_source_associated_person],
        tombstone=sample_source_tombstone,
    )

    assert rec.office_title == "Cumberland County Recorder of Deeds"
    assert rec.recording_locator == "Deed Book QQ, p. 214"
    assert rec.grantor_count == 1
    assert rec.grantee_count == 1
    assert len(rec.all_parcels) == 2
    assert (
        str(rec)
        == "LandDeedRecord [DEED_INDENTURE] Samuel Lehman -> John Lehman (Deed Book QQ, p. 214)"
    )

    flat = rec.flatten_parties()
    assert len(flat) == 2
    assert flat[0]["full_name"] == "Samuel Lehman"
    assert flat[1]["full_name"] == "John Lehman"

    assert LandDeedRecord.from_dict(rec.to_dict()) == rec
    assert LandDeedRecord.from_json(rec.to_json()) == rec


# ==============================================================================
# GROUP 2: Core Logic & Happy Paths
# Note: Minimal round-trip, guarded evolve(), pre-typed payloads, and Hypothesis.
# ==============================================================================


@pytest.mark.unit
def test_land_deed_minimal_evolve_and_direct_objects(
    golden_audit: AuditStamp,
) -> None:
    """Verify minimal round-trip, guarded evolve() coercion, and direct object pass-through."""
    minimal = LandDeedRecord.create(
        source_id=SourceID(SAMPLE_SOURCE_UUID_1),
        source_urn=_URN_SRC,
        description="Quitclaim deed.",
        repository_id=RepositoryID("REP-000001"),
        office_title="Merrimack County Registry of Deeds",
        recording_locator="Vol. 80, p. 12",
        date_written="1845-06-01",
        grantors=[{"full_name": "George Abbott"}],
        grantees=[{"full_name": "John Abbott"}],
        parcel={"location_raw": "Concord, NH"},
        record_type=SourceRecordType.QUITCLAIM_DEED,
        audit=golden_audit,
        media_ids=[MediaID(SAMPLE_MEDIA_UUID_1)],
    )
    assert LandDeedRecord.from_dict(minimal.to_dict()) == minimal

    evolved = minimal.evolve(
        office_location_id="LOC-000001",
        date_recorded="1845-06-15",
        deed_book="RR",
        additional_parcels=[{"location_raw": "Bow, NH"}],
    )
    assert evolved is not minimal
    assert evolved.office_location_id == LocationID("LOC-000001")
    assert str(evolved.date_recorded) == "1845-06-15"
    assert evolved.deed_book == "RR"
    assert len(evolved.all_parcels) == 2

    direct_urn_rec = LandDeedRecord.create(
        source_id=SAMPLE_SOURCE_UUID_1,
        source_urn=ArchivalURN(_URN_LAND),
        description="Direct ArchivalURN check.",
        repository_id="REP-000001",
        office_title="Recorder of Deeds",
        recording_locator="Book QQ, p. 214",
        date_written=EventDate.create("1842-04-01"),
        grantors=[DeedParty.create(full_name="Samuel Lehman")],
        grantees=[DeedParty.create(full_name="John Lehman", party_role=DeedPartyRole.GRANTEE)],
        parcel=LandParcel.create(location_raw="Hopewell Twp, PA"),
        audit=golden_audit,
    )
    direct_payload: dict[str, Any] = {
        **direct_urn_rec.to_dict(),
        "audit": golden_audit,
        "date_written": direct_urn_rec.date_written,
    }
    assert LandDeedRecord.from_dict(direct_payload) == direct_urn_rec


@pytest.mark.unit
@given(name=_ST_TRIMMED_TEXT)
def test_deed_party_hypothesis_roundtrip_and_whitespace_idempotence(
    name: str,
) -> None:
    """Verify Hypothesis-generated party names normalize and round-trip via JSON."""
    party = DeedParty.create(full_name=f"  {name}  ")
    assert party.full_name == name
    assert DeedParty.from_json(party.to_json()) == party


# ==============================================================================
# GROUP 4: Error Handling & Validation Failures
# Note: Parametrized party, parcel, and deed validation and serde errors.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.regression
def test_deed_party_and_parcel_validation_and_serde_errors() -> None:
    """Verify DeedParty and LandParcel reject blank strings, bad enums, and malformed payloads."""
    with pytest.raises(ModelFormatError, match="full_name"):
        DeedParty.create(full_name="   ")

    with pytest.raises(ModelFormatError, match="Invalid DeedPartyRole"):
        DeedParty.create(full_name="Samuel Lehman", party_role="BAD_ROLE")

    with pytest.raises(ModelFormatError, match="payload must be a dictionary"):
        DeedParty.from_dict("bad")  # type: ignore[arg-type]

    with pytest.raises(ModelFormatError, match="requires 'full_name'"):
        DeedParty.from_dict({})

    with pytest.raises(ModelFormatError, match="Failed to parse DeedParty JSON"):
        DeedParty.from_json("{bad")

    with pytest.raises(ModelFormatError, match="location_raw"):
        LandParcel.create(location_raw="   ")

    with pytest.raises(ModelFormatError, match="payload must be a dictionary"):
        LandParcel.from_dict("bad")  # type: ignore[arg-type]

    with pytest.raises(ModelFormatError, match="requires 'location_raw'"):
        LandParcel.from_dict({})

    with pytest.raises(ModelFormatError, match="'neighboring_landowners' must be a list or tuple"):
        LandParcel.from_dict({"location_raw": "Concord, NH", "neighboring_landowners": "bad"})

    with pytest.raises(ModelFormatError, match="Failed to parse LandParcel JSON"):
        LandParcel.from_json("{bad")


@pytest.mark.unit
@pytest.mark.regression
@pytest.mark.parametrize(
    ("overrides", "match_pattern"),
    [
        ({"source_urn": "URN:LAND:BAD"}, "Invalid Land URN syntax"),
        ({"record_category": SourceRecordCategory.VITAL}, "requires record_category in"),
        ({"record_type": SourceRecordType.DEATH_CERTIFICATE}, "requires record_type in"),
        ({"office_title": "   "}, "office_title"),
        ({"recording_locator": "   "}, "recording_locator"),
        ({"grantors": []}, "at least one grantor"),
        ({"grantees": []}, "at least one grantee"),
        ({"date_written": 18420401}, "Invalid 'date_written' payload"),
    ],
    ids=[
        "invalid-land-urn",
        "invalid-category",
        "invalid-record-type",
        "blank-office",
        "blank-locator",
        "empty-grantors",
        "empty-grantees",
        "int-date-written",
    ],
)
def test_land_deed_create_validation_errors(
    overrides: dict[str, Any],
    match_pattern: str,
) -> None:
    """Verify LandDeedRecord.create rejects invalid URNs, enums, strings, parties, and dates."""
    base_args: dict[str, Any] = {
        "source_id": SAMPLE_SOURCE_UUID_1,
        "source_urn": _URN_SRC,
        "description": "Validation check",
        "repository_id": "REP-000001",
        "office_title": "Registry of Deeds",
        "recording_locator": "Vol. 80, p. 12",
        "date_written": "1845-06-01",
        "grantors": [{"full_name": "George Abbott"}],
        "grantees": [{"full_name": "John Abbott"}],
        "parcel": {"location_raw": "Concord, NH"},
    }
    base_args.update(overrides)
    with pytest.raises(ModelFormatError, match=match_pattern):
        LandDeedRecord.create(**base_args)


@pytest.mark.unit
@pytest.mark.regression
def test_land_deed_from_dict_error_branches(
    golden_audit: AuditStamp,
) -> None:
    """Verify LandDeedRecord.from_dict rejects non-dicts, missing keys, and bad fields."""
    minimal = LandDeedRecord.create(
        source_id=SAMPLE_SOURCE_UUID_1,
        source_urn=_URN_SRC,
        description="Baseline payload",
        repository_id="REP-000001",
        office_title="Registry of Deeds",
        recording_locator="Vol. 80, p. 12",
        date_written="1845-06-01",
        grantors=[{"full_name": "George Abbott"}],
        grantees=[{"full_name": "John Abbott"}],
        parcel={"location_raw": "Concord, NH"},
        audit=golden_audit,
    )
    base_dict = minimal.to_dict()

    with pytest.raises(ModelFormatError, match="must be a dictionary"):
        LandDeedRecord.from_dict("bad")  # type: ignore[arg-type]

    with pytest.raises(ModelFormatError, match="requires source_id"):
        LandDeedRecord.from_dict({"source_id": SAMPLE_SOURCE_UUID_1})

    with pytest.raises(ModelFormatError, match="'grantors' must be a list or tuple"):
        LandDeedRecord.from_dict({**base_dict, "grantors": "bad"})

    with pytest.raises(ModelFormatError, match="'grantees' must be a list or tuple"):
        LandDeedRecord.from_dict({**base_dict, "grantees": "bad"})

    with pytest.raises(ModelFormatError, match="'additional_parcels' must be a list or tuple"):
        LandDeedRecord.from_dict({**base_dict, "additional_parcels": "bad"})

    with pytest.raises(ModelFormatError, match="audit must be an AuditStamp or dictionary"):
        LandDeedRecord.from_dict({**base_dict, "audit": "bad"})


# ==============================================================================
# GROUP 6: Integrity & Invariants
# Note: Runtime frozen immutability checks on DeedParty, LandParcel, LandDeedRecord.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.integrity
def test_land_deed_runtime_immutability(
    golden_audit: AuditStamp,
) -> None:
    """Verify DeedParty, LandParcel, and LandDeedRecord reject runtime mutation."""
    party = DeedParty.create(full_name="George Abbott")
    assert_model_frozen_attr(party, "full_name", "Mutated Party")

    parcel = LandParcel.create(location_raw="Concord, NH")
    assert_model_frozen_attr(parcel, "location_raw", "Mutated Place")

    rec = LandDeedRecord.create(
        source_id=SAMPLE_SOURCE_UUID_1,
        source_urn=_URN_SRC,
        description="Immutability check",
        repository_id="REP-000001",
        office_title="Registry of Deeds",
        recording_locator="Vol. 80, p. 12",
        date_written="1845-06-01",
        grantors=[party],
        grantees=[DeedParty.create(full_name="John Abbott", party_role=DeedPartyRole.GRANTEE)],
        parcel=parcel,
        audit=golden_audit,
    )
    assert_model_frozen_attr(rec, "office_title", "Mutated Office")
    assert_model_frozen_attr(rec, "source_id", SourceID(SAMPLE_SOURCE_UUID_1))
