"""Path: tests/test_gen_desk/test_model/test_source/test_cemetery/test_cemetery_marker_core.py

Atomized core behavior, property-based, and invariant tests for cemetery markers.

Operational Role:
    Exercises MarkerInterment and CemeteryMarkerRecord creation, URN/enum
    normalization, guarded evolve() updates, flatten_interments() projection,
    dict/JSON round-trip serialization (including Hypothesis property tests),
    and runtime frozen immutability.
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

from gen_desk.core.enums.site import MarkerCondition, MarkerMaterial, MarkerType
from gen_desk.model.atom.id import LocationID, MediaID, RepositoryID, SiteID, SourceID
from gen_desk.model.atom.urn import CemeteryPlotUrn, SourceURN
from gen_desk.model.base.age import Age
from gen_desk.model.base.association import AssociatedIndividual
from gen_desk.model.base.audit import AuditStamp
from gen_desk.model.base.date import EventDate
from gen_desk.model.base.tombstone import Tombstone
from gen_desk.model.source.cemetery import CemeteryMarkerRecord, MarkerInterment

__version__ = "1.0.1+build.1"

_ST_TRIMMED_TEXT = st.text(
    alphabet=st.characters(blacklist_categories=("Cc", "Cs")),
    min_size=1,
    max_size=40,
).filter(lambda s: s == s.strip() and len(s) > 0)


# ==============================================================================
# GROUP 1: Smoke & Primary Entrypoints
# Note: End-to-end creation and serialization smoke check for CemeteryMarkerRecord.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.smoke
def test_cemetery_marker_record_smoke_create_and_roundtrip(
    golden_audit: AuditStamp,
    canonical_cemetery_plot_urn: CemeteryPlotUrn,
    sample_source_tombstone: Tombstone[SourceID],
    sample_source_associated_person: AssociatedIndividual,
) -> None:
    """Verify CemeteryMarkerRecord.create populates full metadata and round-trips losslessly."""
    dob = EventDate.create("1867-02-10")
    dod = EventDate.create("1942-11-19")
    survey = EventDate.create("2025-09-14")
    m1 = MarkerInterment.create(
        inscribed_name="  John H. Abbott  ",
        individual_id="IND-000001",
        birth_date=dob,
        death_date=dod,
        age_at_death=Age(raw_text="75 yrs 9 mos", years=75, months=9, days=9),
        relationship_inscribed="Husband of Mary E. Colby",
    )
    m2 = MarkerInterment.create(inscribed_name="Mary E. Colby", age_at_death=78)

    rec = CemeteryMarkerRecord.create(
        source_id=SAMPLE_SOURCE_UUID_1,
        source_urn=canonical_cemetery_plot_urn,
        description="Abbott Family Granite Obelisk at Blossom Hill Cemetery.",
        repository_id="REP-000001",
        cemetery_name_raw="  Blossom Hill Cemetery  ",
        interments=[m1, m2],
        record_type="family_monument",
        cemetery_site_id="SID-000001",
        location_id="LOC-000001",
        plot_location="Section B, Lot 142",
        findagrave_id="10482910",
        billiongraves_id="4491021",
        cemetery_grave_id="BH-B-142",
        marker_type="Obelisk",
        material="GRANITE",
        carver="Cummings Bros., Concord, NH",
        physical_condition="BROKEN_REPAIRED",
        inscription_verbatim="ABBOTT / John H. Abbott 1867-1942 / Mary E. Colby His Wife",
        survey_date=survey,
        audit=golden_audit,
        media_ids=[SAMPLE_MEDIA_UUID_1],
        associated_people=[sample_source_associated_person],
        tombstone=sample_source_tombstone,
    )

    assert rec.cemetery_name_raw == "Blossom Hill Cemetery"
    assert rec.cemetery_site_id == SiteID("SID-000001")
    assert rec.location_id == LocationID("LOC-000001")
    assert rec.marker_type is MarkerType.OBELISK
    assert rec.material is MarkerMaterial.GRANITE
    assert rec.physical_condition is MarkerCondition.BROKEN_REPAIRED
    assert rec.interment_count == 2
    assert str(rec) == "CemeteryMarkerRecord [John H. Abbott (+1)] @ Blossom Hill Cemetery"

    restored = CemeteryMarkerRecord.from_dict(rec.to_dict())
    assert restored == rec
    assert CemeteryMarkerRecord.from_json(rec.to_json()) == rec


# ==============================================================================
# GROUP 2: Core Logic & Happy Paths
# Note: MarkerInterment serialization, evolve(), flattening, and Hypothesis properties.
# ==============================================================================


@pytest.mark.unit
def test_marker_interment_age_variants_and_roundtrip() -> None:
    """Verify MarkerInterment handles Age, integer years, and text age serialization."""
    m_int = MarkerInterment.create(inscribed_name="Mary E. Colby", age_at_death=78)
    m_str = MarkerInterment.create(inscribed_name="Infant Abbott", age_at_death="2 days")
    m_min = MarkerInterment.create(inscribed_name="  George W. Abbott  ")

    assert m_min.inscribed_name == "George W. Abbott"
    assert str(m_min) == "George W. Abbott"
    assert m_int.to_dict()["age_at_death"] == {"years": 78}
    assert m_str.to_dict()["age_at_death"] == {"raw_text": "2 days"}
    assert MarkerInterment.from_json(m_int.to_json()) == m_int

    min_dict = m_min.to_dict()
    for opt_key in (
        "individual_id",
        "birth_date",
        "death_date",
        "age_at_death",
        "relationship_inscribed",
    ):
        assert opt_key not in min_dict
    assert MarkerInterment.from_dict(min_dict) == m_min


@pytest.mark.unit
def test_cemetery_marker_minimal_roundtrip_flattening_and_evolve(
    golden_audit: AuditStamp,
    canonical_source_urn: SourceURN,
) -> None:
    """Verify minimal round-trip, flatten_interments(), pre-typed payloads, and evolve()."""
    minimal = CemeteryMarkerRecord.create(
        source_id=SourceID(SAMPLE_SOURCE_UUID_1),
        source_urn=canonical_source_urn,
        description="Single headstone in Old North Cemetery.",
        repository_id=RepositoryID("REP-000001"),
        cemetery_name_raw="Old North Cemetery",
        interments=[{"inscribed_name": "George W. Abbott"}],
        audit=golden_audit,
        media_ids=[MediaID(SAMPLE_MEDIA_UUID_1)],
    )
    assert str(minimal) == "CemeteryMarkerRecord [George W. Abbott] @ Old North Cemetery"
    assert minimal.flatten_interments()[0]["marker_type"] is None

    min_dict = minimal.to_dict()
    for opt_key in (
        "cemetery_site_id",
        "location_id",
        "plot_location",
        "findagrave_id",
        "billiongraves_id",
        "cemetery_grave_id",
        "marker_type",
        "material",
        "carver",
        "physical_condition",
        "inscription_verbatim",
        "survey_date",
    ):
        assert opt_key not in min_dict
    assert CemeteryMarkerRecord.from_dict(min_dict) == minimal

    # Guarded evolve() coerces domain enums/IDs and preserves uncoerced scalars.
    evolved = minimal.evolve(
        marker_type="upright_headstone",
        location_id="LOC-000005",
        plot_location="Section C, Lot 1",
    )
    assert evolved is not minimal
    assert evolved.marker_type is MarkerType.UPRIGHT_HEADSTONE
    assert evolved.location_id == LocationID("LOC-000005")
    assert evolved.plot_location == "Section C, Lot 1"

    rows = evolved.flatten_interments()
    assert len(rows) == 1
    assert rows[0]["marker_type"] == "UPRIGHT_HEADSTONE"
    assert rows[0]["location_id"] == "LOC-000005"

    # Direct constructor whitespace normalization and pre-typed from_dict pass-through.
    direct = CemeteryMarkerRecord(
        source_id=SourceID(SAMPLE_SOURCE_UUID_1),
        source_urn=canonical_source_urn,
        description="Direct trim test",
        repository_id=RepositoryID("REP-000001"),
        audit=golden_audit,
        cemetery_name_raw="  Trimmed Cemetery  ",
        interments=(MarkerInterment.create(inscribed_name="Hannah Kimball"),),
    )
    assert direct.cemetery_name_raw == "Trimmed Cemetery"

    direct_payload: dict[str, Any] = {
        **evolved.to_dict(),
        "audit": golden_audit,
        "survey_date": EventDate.create("2025-09-14"),
        "marker_type": MarkerType.OBELISK,
        "material": MarkerMaterial.GRANITE,
        "physical_condition": MarkerCondition.SOUND,
        "interments": list(evolved.interments),
    }
    restored_direct = CemeteryMarkerRecord.from_dict(direct_payload)
    assert restored_direct.physical_condition is MarkerCondition.SOUND


@pytest.mark.unit
@given(
    inscribed_name=_ST_TRIMMED_TEXT,
    age_years=st.integers(min_value=0, max_value=120),
    relationship=st.one_of(st.none(), _ST_TRIMMED_TEXT),
)
def test_marker_interment_hypothesis_roundtrip_and_whitespace_idempotence(
    inscribed_name: str,
    age_years: int,
    relationship: str | None,
) -> None:
    """Verify Hypothesis-generated MarkerInterment instances round-trip losslessly via JSON."""
    interment = MarkerInterment.create(
        inscribed_name=f"  {inscribed_name}  ",
        age_at_death=age_years,
        relationship_inscribed=relationship,
    )
    assert interment.inscribed_name == inscribed_name
    assert MarkerInterment.from_json(interment.to_json()) == interment


# ==============================================================================
# GROUP 6: Integrity & Invariants
# Note: Runtime frozen immutability checks on MarkerInterment and CemeteryMarkerRecord.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.integrity
def test_cemetery_marker_runtime_immutability(
    golden_audit: AuditStamp,
    canonical_cemetery_plot_urn: CemeteryPlotUrn,
) -> None:
    """Verify MarkerInterment and CemeteryMarkerRecord reject runtime attribute mutation."""
    interment = MarkerInterment.create(inscribed_name="John H. Abbott")
    assert_model_frozen_attr(interment, "inscribed_name", "Mutated Name")

    rec = CemeteryMarkerRecord.create(
        source_id=SAMPLE_SOURCE_UUID_1,
        source_urn=canonical_cemetery_plot_urn,
        description="Immutability check",
        repository_id="REP-000001",
        cemetery_name_raw="Blossom Hill Cemetery",
        interments=[interment],
        audit=golden_audit,
    )
    assert_model_frozen_attr(rec, "cemetery_name_raw", "Mutated Cemetery")
    assert_model_frozen_attr(rec, "source_id", SourceID(SAMPLE_SOURCE_UUID_1))
