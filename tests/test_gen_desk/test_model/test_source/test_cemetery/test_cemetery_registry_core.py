"""Path: tests/test_gen_desk/test_model/test_source/test_cemetery/test_cemetery_registry_core.py

Atomized core behavior, property-based, and invariant tests for cemetery registries.

Operational Role:
    Exercises RegistryInterment, CemeteryPlotEntry, and CemeteryRegistryRecord
    creation, plot lookup, guarded evolve() updates, flatten_interments()
    tabular projection, dict/JSON round-trip serialization (including Hypothesis
    property tests), and runtime frozen immutability.
"""

from __future__ import annotations

from typing import Any

import pytest
from hypothesis import given
from hypothesis import strategies as st
from tests.test_gen_desk.test_model.conftest import (
    SAMPLE_MEDIA_UUID_1,
    SAMPLE_SOURCE_UUID_1,
    SAMPLE_SOURCE_UUID_2,
    assert_model_frozen_attr,
)

from gen_desk.core.enums.site import MarkerCondition
from gen_desk.model.atom.id import LocationID, MediaID, RepositoryID, SiteID, SourceID
from gen_desk.model.atom.urn import CemeteryPlotUrn, SourceURN
from gen_desk.model.atom.year import HistoricalYear
from gen_desk.model.base.association import AssociatedIndividual
from gen_desk.model.base.audit import AuditStamp
from gen_desk.model.base.date import EventDate
from gen_desk.model.base.tombstone import Tombstone
from gen_desk.model.source.cemetery import (
    CemeteryPlotEntry,
    CemeteryRegistryRecord,
    RegistryInterment,
)

__version__ = "1.0.1+build.1"

_ST_TRIMMED_TEXT = st.text(
    alphabet=st.characters(blacklist_categories=("Cc", "Cs")),
    min_size=1,
    max_size=40,
).filter(lambda s: s == s.strip() and len(s) > 0)


# ==============================================================================
# GROUP 1: Smoke & Primary Entrypoints
# Note: End-to-end creation, lookup, flattening, and round-trip smoke check.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.smoke
def test_cemetery_registry_record_smoke_create_and_roundtrip(
    golden_audit: AuditStamp,
    canonical_cemetery_plot_urn: CemeteryPlotUrn,
    sample_source_tombstone: Tombstone[SourceID],
    sample_source_associated_person: AssociatedIndividual,
) -> None:
    """Verify CemeteryRegistryRecord full metadata, plot lookup, flattening, and round-trip."""
    survey = EventDate.create("1925-06-18")
    i1 = RegistryInterment.create(
        inscribed_name="  John H. Abbott  ",
        individual_id="IND-000001",
        birth_year=1867,
        death_year=1942,
        age_inscribed="75y 9m 9d",
        relationship_text="Lot Owner",
    )
    i2 = RegistryInterment.create(
        inscribed_name="Mary E. Colby",
        birth_year=HistoricalYear(1870),
        death_year=HistoricalYear(1948),
    )
    i3 = RegistryInterment.create(inscribed_name="George W. Abbott")

    plot1 = CemeteryPlotEntry.create(
        plot_locator="  Sec B, Lot 142  ",
        interments=[i1, i2],
        marker_urn=canonical_cemetery_plot_urn,
        marker_source_id=SAMPLE_SOURCE_UUID_2,
        condition="Sound",
    )
    plot2 = CemeteryPlotEntry.create(
        plot_locator="Sec A, Lot 18",
        interments=[i3],
        marker_urn="URN:SRC:1925:US_NH_CONCORD:PLOT_A18",
    )

    reg = CemeteryRegistryRecord.create(
        source_id=SAMPLE_SOURCE_UUID_1,
        source_urn="URN:CEM:BLOSSOM_HILL_NH:SEXTON_LEDGER_VOL_1",
        description="Blossom Hill Cemetery Sexton Plot Ledger Volume 1.",
        repository_id="REP-000001",
        cemetery_site_id="SID-000001",
        cemetery_name_raw="  Blossom Hill Cemetery  ",
        plots=[plot1, plot2],
        record_type="register_entry",
        location_id="LOC-000001",
        sexton_or_custodian="Arthur W. Colby, Superintendent",
        survey_date=survey,
        audit=golden_audit,
        media_ids=[SAMPLE_MEDIA_UUID_1],
        associated_people=[sample_source_associated_person],
        tombstone=sample_source_tombstone,
    )

    assert reg.cemetery_name_raw == "Blossom Hill Cemetery"
    assert reg.cemetery_site_id == SiteID("SID-000001")
    assert reg.location_id == LocationID("LOC-000001")
    assert reg.plot_count == 2
    assert reg.total_interment_count == 3
    assert reg.get_plot("  Sec B, Lot 142  ") == plot1
    assert reg.get_plot("Missing Lot") is None
    assert str(reg) == "CemeteryRegistryRecord [Blossom Hill Cemetery] (2 plots, 3 interments)"

    flat = reg.flatten_interments()
    assert len(flat) == 3
    assert flat[0]["plot_locator"] == "Sec B, Lot 142"
    assert flat[0]["inscribed_name"] == "John H. Abbott"
    assert flat[2]["plot_locator"] == "Sec A, Lot 18"
    assert flat[2]["inscribed_name"] == "George W. Abbott"

    restored = CemeteryRegistryRecord.from_dict(reg.to_dict())
    assert restored == reg
    assert CemeteryRegistryRecord.from_json(reg.to_json()) == reg


# ==============================================================================
# GROUP 2: Core Logic & Happy Paths
# Note: Value object serialization, minimal round-trips, evolve(), Hypothesis.
# ==============================================================================


@pytest.mark.unit
def test_registry_interment_and_plot_entry_serialization() -> None:
    """Verify RegistryInterment and CemeteryPlotEntry minimal and full dict/JSON parity."""
    interment = RegistryInterment.create(inscribed_name="  George W. Abbott  ")
    assert interment.inscribed_name == "George W. Abbott"
    assert str(interment) == "George W. Abbott"

    i_dict = interment.to_dict()
    for opt_key in (
        "individual_id",
        "birth_year",
        "death_year",
        "age_inscribed",
        "relationship_text",
    ):
        assert opt_key not in i_dict
    assert RegistryInterment.from_dict(i_dict) == interment
    assert RegistryInterment.from_json(interment.to_json()) == interment

    plot = CemeteryPlotEntry.create(plot_locator="  Sec A, Lot 18  ", interments=[interment])
    assert plot.plot_locator == "Sec A, Lot 18"
    assert str(plot) == "Plot Sec A, Lot 18 (1 interments)"

    p_dict = plot.to_dict()
    for opt_key in ("marker_urn", "marker_source_id", "condition"):
        assert opt_key not in p_dict
    assert CemeteryPlotEntry.from_dict(p_dict) == plot
    assert CemeteryPlotEntry.from_json(plot.to_json()) == plot


@pytest.mark.unit
def test_cemetery_registry_minimal_roundtrip_and_evolve(
    golden_audit: AuditStamp,
    canonical_source_urn: SourceURN,
) -> None:
    """Verify minimal CemeteryRegistryRecord round-trip, pre-typed objects, and evolve()."""
    minimal = CemeteryRegistryRecord.create(
        source_id=SourceID(SAMPLE_SOURCE_UUID_1),
        source_urn=canonical_source_urn,
        description="Old North Cemetery Gravestone Survey.",
        repository_id=RepositoryID("REP-000001"),
        cemetery_site_id=SiteID("SID-000002"),
        cemetery_name_raw="Old North Cemetery",
        plots=[
            {"plot_locator": "Row 1, Grave 4", "interments": [{"inscribed_name": "Hannah Kimball"}]}
        ],
        audit=golden_audit,
        media_ids=[MediaID(SAMPLE_MEDIA_UUID_1)],
    )
    min_dict = minimal.to_dict()
    for opt_key in ("location_id", "sexton_or_custodian", "survey_date"):
        assert opt_key not in min_dict
    assert CemeteryRegistryRecord.from_dict(min_dict) == minimal

    evolved = minimal.evolve(
        location_id="LOC-000002",
        sexton_or_custodian="Henry A. Kimball, Sexton",
    )
    assert evolved is not minimal
    assert evolved.location_id == LocationID("LOC-000002")
    assert evolved.sexton_or_custodian == "Henry A. Kimball, Sexton"

    # Direct constructor trim and pre-typed AuditStamp / EventDate / CemeteryPlotEntry.
    direct = CemeteryRegistryRecord(
        source_id=SourceID(SAMPLE_SOURCE_UUID_1),
        source_urn=canonical_source_urn,
        description="Direct trim test",
        repository_id=RepositoryID("REP-000001"),
        audit=golden_audit,
        cemetery_site_id=SiteID("SID-000002"),
        cemetery_name_raw="  Trimmed Registry Cemetery  ",
        plots=minimal.plots,
    )
    assert direct.cemetery_name_raw == "Trimmed Registry Cemetery"

    direct_payload: dict[str, Any] = {
        **evolved.to_dict(),
        "audit": golden_audit,
        "survey_date": EventDate.create("1925-06-18"),
        "plots": [
            CemeteryPlotEntry.create(
                plot_locator="Row 1, Grave 4",
                interments=[RegistryInterment.create(inscribed_name="Hannah Kimball")],
                condition=MarkerCondition.WEATHERED,
            )
        ],
    }
    restored_direct = CemeteryRegistryRecord.from_dict(direct_payload)
    assert restored_direct.plots[0].condition is MarkerCondition.WEATHERED


@pytest.mark.unit
@given(
    inscribed_name=_ST_TRIMMED_TEXT,
    birth_year=st.integers(min_value=1650, max_value=1900),
    death_year=st.integers(min_value=1700, max_value=1999),
)
def test_registry_interment_hypothesis_roundtrip_and_whitespace_idempotence(
    inscribed_name: str,
    birth_year: int,
    death_year: int,
) -> None:
    """Verify Hypothesis-generated RegistryInterment instances round-trip losslessly via JSON."""
    interment = RegistryInterment.create(
        inscribed_name=f"  {inscribed_name}  ",
        birth_year=birth_year,
        death_year=death_year,
    )
    assert interment.inscribed_name == inscribed_name
    assert RegistryInterment.from_json(interment.to_json()) == interment


# ==============================================================================
# GROUP 6: Integrity & Invariants
# Note: Runtime frozen immutability checks across registry models.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.integrity
def test_cemetery_registry_runtime_immutability(
    golden_audit: AuditStamp,
    canonical_source_urn: SourceURN,
) -> None:
    """Verify RegistryInterment, CemeteryPlotEntry, and CemeteryRegistryRecord are frozen."""
    interment = RegistryInterment.create(inscribed_name="Hannah Kimball")
    assert_model_frozen_attr(interment, "inscribed_name", "Mutated Name")

    plot = CemeteryPlotEntry.create(plot_locator="Row 1", interments=[interment])
    assert_model_frozen_attr(plot, "plot_locator", "Row 99")

    reg = CemeteryRegistryRecord.create(
        source_id=SAMPLE_SOURCE_UUID_1,
        source_urn=canonical_source_urn,
        description="Immutability check",
        repository_id="REP-000001",
        cemetery_site_id="SID-000002",
        cemetery_name_raw="Old North Cemetery",
        plots=[plot],
        audit=golden_audit,
    )
    assert_model_frozen_attr(reg, "cemetery_name_raw", "Mutated Cemetery")
    assert_model_frozen_attr(reg, "source_id", SourceID(SAMPLE_SOURCE_UUID_1))
