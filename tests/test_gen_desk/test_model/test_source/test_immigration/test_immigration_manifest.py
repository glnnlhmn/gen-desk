"""Path: tests/test_gen_desk/test_model/test_source/test_immigration/test_immigration_manifest.py

Atomized unit, regression, property-based, and invariant tests for
ImmigrationManifestRecord and ManifestPassenger.

Operational Role:
    Exercises ManifestPassenger and ImmigrationManifestRecord creation,
    URN:IMMIGRATION and URN:SRC resolution, ArrivalPassageClass/Sex/MaritalStatus
    parsing, flatten_passengers() projection, guarded evolve() coercion,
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

from gen_desk.core.enums.core import Sex
from gen_desk.core.enums.immigration import ArrivalPassageClass
from gen_desk.core.enums.sources import SourceRecordCategory, SourceRecordType
from gen_desk.core.enums.vital import MaritalStatus
from gen_desk.core.errors import ModelFormatError
from gen_desk.model.atom.id import LocationID, MediaID, RepositoryID, SourceID
from gen_desk.model.atom.urn import ArchivalURN
from gen_desk.model.base.association import AssociatedIndividual
from gen_desk.model.base.audit import AuditStamp
from gen_desk.model.base.date import EventDate
from gen_desk.model.base.tombstone import Tombstone
from gen_desk.model.source.immigration import ImmigrationManifestRecord, ManifestPassenger

__version__ = "1.0.1+build.1"

_URN_IMM = "URN:IMMIGRATION:1892:US_NY_ELLIS:M237_R598_L14"
_URN_SRC = "URN:SRC:1911:US_VT_STALBANS:BORDER_CARD_402"

_ST_TRIMMED_TEXT = st.text(
    alphabet=st.characters(blacklist_categories=("Cc", "Cs")),
    min_size=1,
    max_size=40,
).filter(lambda s: s == s.strip() and len(s) > 0)


# ==============================================================================
# GROUP 1: Smoke & Primary Entrypoints
# Note: End-to-end ManifestPassenger and ImmigrationManifestRecord smoke check.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.smoke
def test_manifest_passenger_and_record_smoke_roundtrip(
    golden_audit: AuditStamp,
    sample_source_tombstone: Tombstone[SourceID],
    sample_source_associated_person: AssociatedIndividual,
) -> None:
    """Verify ManifestPassenger and ImmigrationManifestRecord full metadata and serialization."""
    arr_dt = EventDate.create("1892-09-18")

    p1 = ManifestPassenger.create(
        full_name="  Patrick Murphy  ",
        line_number=14,
        individual_id="IND-000010",
        age_raw="27",
        sex="Male",
        marital_status="Single",
        occupation="Laborer",
        passage_class=" steerage ",
        nationality_or_race_raw="Irish",
        last_permanent_residence_raw="Queenstown, Ireland",
        last_permanent_residence_id="LOC-000020",
        final_destination_raw="Concord, NH",
        final_destination_id="LOC-000001",
        relative_joined_name="Michael Murphy",
        relative_joined_relationship="Brother",
        relative_joined_address="42 Main St, Concord, NH",
    )
    p2 = ManifestPassenger.create(
        full_name="Bridget Murphy",
        sex=Sex.FEMALE,
        marital_status=MaritalStatus.SINGLE,
        passage_class=ArrivalPassageClass.STEERAGE,
    )

    assert p1.full_name == "Patrick Murphy"
    assert p1.sex is Sex.MALE
    assert p1.marital_status is MaritalStatus.SINGLE
    assert p1.passage_class is ArrivalPassageClass.STEERAGE
    assert str(p1) == "Line 14: Patrick Murphy"
    assert str(p2) == "Bridget Murphy"
    assert ManifestPassenger.from_json(p1.to_json()) == p1
    assert ManifestPassenger.from_dict(p2.to_dict()) == p2

    rec = ImmigrationManifestRecord.create(
        source_id=SAMPLE_SOURCE_UUID_1,
        source_urn=_URN_IMM,
        description="Passenger Arrival Manifest for S.S. Teutonic at New York.",
        repository_id="REP-000001",
        port_of_arrival_raw="  New York, NY  ",
        arrival_date=arr_dt,
        manifest_locator="  NARA M237 Roll 598, List 14  ",
        passengers=[p1, p2],
        record_category="immigration",
        record_type="passenger_manifest",
        port_of_arrival_id="LOC-000030",
        ship_name="S.S. Teutonic",
        master_or_captain="Capt. J. G. Cameron",
        shipping_line="White Star Line",
        port_of_departure_raw="Liverpool & Queenstown",
        port_of_departure_id="LOC-000031",
        list_number="List 14",
        audit=golden_audit,
        media_ids=[SAMPLE_MEDIA_UUID_1],
        associated_people=[sample_source_associated_person],
        tombstone=sample_source_tombstone,
    )

    assert rec.port_of_arrival_raw == "New York, NY"
    assert rec.manifest_locator == "NARA M237 Roll 598, List 14"
    assert rec.port_of_arrival_id == LocationID("LOC-000030")
    assert rec.port_of_departure_id == LocationID("LOC-000031")
    assert rec.passenger_count == 2
    assert (
        str(rec)
        == "ImmigrationManifestRecord [PASSENGER_MANIFEST] New York, NY on S.S. Teutonic (NARA M237 Roll 598, List 14)"
    )

    flat = rec.flatten_passengers()
    assert len(flat) == 2
    assert flat[0]["ship_name"] == "S.S. Teutonic"
    assert flat[0]["full_name"] == "Patrick Murphy"

    assert ImmigrationManifestRecord.from_dict(rec.to_dict()) == rec
    assert ImmigrationManifestRecord.from_json(rec.to_json()) == rec


# ==============================================================================
# GROUP 2: Core Logic & Happy Paths
# Note: Minimal round-trip, guarded evolve(), pre-typed payloads, and Hypothesis.
# ==============================================================================


@pytest.mark.unit
def test_manifest_minimal_evolve_and_direct_objects(
    golden_audit: AuditStamp,
) -> None:
    """Verify minimal round-trip, guarded evolve() coercion, and direct object pass-through."""
    minimal = ImmigrationManifestRecord.create(
        source_id=SourceID(SAMPLE_SOURCE_UUID_1),
        source_urn=_URN_SRC,
        description="St. Albans Border Crossing Card.",
        repository_id=RepositoryID("REP-000001"),
        port_of_arrival_raw="St. Albans, VT",
        arrival_date="1911-04-02",
        manifest_locator="Card 402",
        passengers=[{"full_name": "Jean Baptiste"}],
        record_type=SourceRecordType.BORDER_CROSSING_CARD,
        audit=golden_audit,
        media_ids=[MediaID(SAMPLE_MEDIA_UUID_1)],
    )
    assert " on " not in str(minimal)
    assert ImmigrationManifestRecord.from_dict(minimal.to_dict()) == minimal

    evolved = minimal.evolve(
        port_of_arrival_id="LOC-000040",
        ship_name="Grand Trunk Railway",
        passengers=[{"full_name": "Marie Baptiste", "sex": "Female"}],
    )
    assert evolved is not minimal
    assert evolved.port_of_arrival_id == LocationID("LOC-000040")
    assert evolved.ship_name == "Grand Trunk Railway"
    assert evolved.passengers[0].full_name == "Marie Baptiste"
    assert evolved.passengers[0].sex is Sex.FEMALE

    direct_urn_rec = ImmigrationManifestRecord.create(
        source_id=SAMPLE_SOURCE_UUID_1,
        source_urn=ArchivalURN(_URN_IMM),
        description="Direct ArchivalURN check.",
        repository_id="REP-000001",
        port_of_arrival_raw="New York, NY",
        arrival_date=EventDate.create("1892-09-18"),
        manifest_locator="Roll 598",
        passengers=[ManifestPassenger.create(full_name="Patrick Murphy")],
        audit=golden_audit,
    )
    direct_payload: dict[str, Any] = {
        **direct_urn_rec.to_dict(),
        "audit": golden_audit,
        "arrival_date": direct_urn_rec.arrival_date,
    }
    assert ImmigrationManifestRecord.from_dict(direct_payload) == direct_urn_rec


@pytest.mark.unit
@given(full_name=_ST_TRIMMED_TEXT)
def test_manifest_passenger_hypothesis_roundtrip_and_whitespace_idempotence(
    full_name: str,
) -> None:
    """Verify Hypothesis-generated passenger names normalize and round-trip via JSON."""
    p = ManifestPassenger.create(full_name=f"  {full_name}  ")
    assert p.full_name == full_name
    assert ManifestPassenger.from_json(p.to_json()) == p


# ==============================================================================
# GROUP 4: Error Handling & Validation Failures
# Note: Parametrized passenger and manifest validation and serde errors.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.regression
def test_manifest_passenger_validation_and_serde_errors() -> None:
    """Verify ManifestPassenger rejects blank names, bad enums, and malformed payloads."""
    with pytest.raises(ModelFormatError, match="full_name"):
        ManifestPassenger.create(full_name="   ")

    with pytest.raises(ModelFormatError, match="Invalid Sex"):
        ManifestPassenger.create(full_name="Patrick Murphy", sex="BAD_SEX")

    with pytest.raises(ModelFormatError, match="payload must be a dictionary"):
        ManifestPassenger.from_dict("bad")  # type: ignore[arg-type]

    with pytest.raises(ModelFormatError, match="requires 'full_name'"):
        ManifestPassenger.from_dict({})

    with pytest.raises(ModelFormatError, match="Failed to parse ManifestPassenger JSON"):
        ManifestPassenger.from_json("{bad")


@pytest.mark.unit
@pytest.mark.regression
@pytest.mark.parametrize(
    ("overrides", "match_pattern"),
    [
        ({"source_urn": "URN:IMMIGRATION:BAD"}, "Invalid Immigration URN syntax"),
        ({"record_category": SourceRecordCategory.VITAL}, "requires record_category in"),
        ({"record_type": SourceRecordType.DEATH_CERTIFICATE}, "requires record_type in"),
        ({"port_of_arrival_raw": "   "}, "port_of_arrival_raw"),
        ({"manifest_locator": "   "}, "manifest_locator"),
        ({"passengers": []}, "at least one ManifestPassenger"),
        ({"arrival_date": 18920918}, "Invalid 'arrival_date' payload"),
    ],
    ids=[
        "invalid-immigration-urn",
        "invalid-category",
        "invalid-record-type",
        "blank-port",
        "blank-locator",
        "empty-passengers",
        "int-arrival-date",
    ],
)
def test_manifest_record_create_validation_errors(
    overrides: dict[str, Any],
    match_pattern: str,
) -> None:
    """Verify ImmigrationManifestRecord.create rejects invalid URNs, enums, strings, and dates."""
    base_args: dict[str, Any] = {
        "source_id": SAMPLE_SOURCE_UUID_1,
        "source_urn": _URN_SRC,
        "description": "Validation check",
        "repository_id": "REP-000001",
        "port_of_arrival_raw": "New York, NY",
        "arrival_date": "1892-09-18",
        "manifest_locator": "Roll 598",
        "passengers": [{"full_name": "Patrick Murphy"}],
    }
    base_args.update(overrides)
    with pytest.raises(ModelFormatError, match=match_pattern):
        ImmigrationManifestRecord.create(**base_args)


@pytest.mark.unit
@pytest.mark.regression
def test_manifest_record_from_dict_error_branches(
    golden_audit: AuditStamp,
) -> None:
    """Verify ImmigrationManifestRecord.from_dict rejects non-dicts, missing keys, and bad fields."""
    minimal = ImmigrationManifestRecord.create(
        source_id=SAMPLE_SOURCE_UUID_1,
        source_urn=_URN_SRC,
        description="Baseline payload",
        repository_id="REP-000001",
        port_of_arrival_raw="New York, NY",
        arrival_date="1892-09-18",
        manifest_locator="Roll 598",
        passengers=[{"full_name": "Patrick Murphy"}],
        audit=golden_audit,
    )
    base_dict = minimal.to_dict()

    with pytest.raises(ModelFormatError, match="must be a dictionary"):
        ImmigrationManifestRecord.from_dict("bad")  # type: ignore[arg-type]

    with pytest.raises(ModelFormatError, match="requires source_id"):
        ImmigrationManifestRecord.from_dict({"source_id": SAMPLE_SOURCE_UUID_1})

    with pytest.raises(ModelFormatError, match="'passengers' must be a list or tuple"):
        ImmigrationManifestRecord.from_dict({**base_dict, "passengers": "not-a-list"})

    with pytest.raises(ModelFormatError, match="audit must be an AuditStamp or dictionary"):
        ImmigrationManifestRecord.from_dict({**base_dict, "audit": "bad"})


# ==============================================================================
# GROUP 6: Integrity & Invariants
# Note: Runtime frozen immutability checks on ManifestPassenger and Record.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.integrity
def test_manifest_runtime_immutability(
    golden_audit: AuditStamp,
) -> None:
    """Verify ManifestPassenger and ImmigrationManifestRecord reject runtime mutation."""
    p = ManifestPassenger.create(full_name="Patrick Murphy")
    assert_model_frozen_attr(p, "full_name", "Mutated Passenger")

    rec = ImmigrationManifestRecord.create(
        source_id=SAMPLE_SOURCE_UUID_1,
        source_urn=_URN_SRC,
        description="Immutability check",
        repository_id="REP-000001",
        port_of_arrival_raw="New York, NY",
        arrival_date="1892-09-18",
        manifest_locator="Roll 598",
        passengers=[p],
        audit=golden_audit,
    )
    assert_model_frozen_attr(rec, "port_of_arrival_raw", "Boston, MA")
    assert_model_frozen_attr(rec, "source_id", SourceID(SAMPLE_SOURCE_UUID_1))
