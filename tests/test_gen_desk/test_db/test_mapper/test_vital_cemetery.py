"""Path: tests/test_gen_desk/test_db/test_mapper/test_vital_cemetery.py

Unit, integration, and regression tests for Vital and Cemetery row mappers.

Operational Role:
    1:1 verification suite for src/gda/db/mapper/vital_cemetery.py. Validates
    bidirectional to_row()/from_row() round-trips across all 5 Vital mappers
    and 2 Cemetery mappers, shared date/value helpers, and EntityMappingError
    wrapping on invalid objects or corrupt JSON payloads.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import pytest

import gen_desk.db.mapper.vital_cemetery as vc_mod
from gen_desk.core.enums.core import Sex
from gen_desk.core.enums.site import MarkerCondition, MarkerMaterial, MarkerType
from gen_desk.core.enums.sources import SourceRecordType
from gen_desk.core.enums.vital import (
    BirthPlurality,
    DispositionType,
    DivorceDecreeType,
    MannerOfDeath,
    MaritalStatus,
    UnionType,
)
from gen_desk.db.exceptions import EntityMappingError
from gen_desk.db.mapper.base import BaseRowMapper
from gen_desk.db.mapper.vital_cemetery import (
    BaptismRecordMapper,
    BirthRecordMapper,
    CemeteryMarkerRecordMapper,
    CemeteryRegistryRecordMapper,
    DeathRecordMapper,
    DivorceRecordMapper,
    MarriageRecordMapper,
    _date_sort,
    _date_year,
    _hydrate_from_payload,
    _opt_val,
)
from gen_desk.model.atom.date import IsoTimestamp
from gen_desk.model.atom.id import (
    IndividualID,
    LocationID,
    OrganizationID,
    RepositoryID,
    SiteID,
    SourceID,
)
from gen_desk.model.atom.urn import SourceURN
from gen_desk.model.atom.year import HistoricalYear
from gen_desk.model.base.audit import AuditStamp
from gen_desk.model.base.date import EventDate
from gen_desk.model.base.tombstone import Tombstone
from gen_desk.model.source.cemetery.marker import CemeteryMarkerRecord, MarkerInterment
from gen_desk.model.source.cemetery.registry import (
    CemeteryPlotEntry,
    CemeteryRegistryRecord,
    RegistryInterment,
)
from gen_desk.model.source.vital.baptism import BaptismRecord
from gen_desk.model.source.vital.birth import BirthRecord
from gen_desk.model.source.vital.death import DeathRecord
from gen_desk.model.source.vital.divorce import DivorceRecord
from gen_desk.model.source.vital.marriage import MarriageRecord

__version__ = "1.0.1+build.1"


# ==============================================================================
# GROUP 1: Smoke & Primary Entrypoints
# Note: Public __all__ manifest and date/value helper smoke check.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.smoke
@pytest.mark.integrity
def test_vital_cemetery_dunder_all_and_helpers() -> None:
    """Verify gda.db.mapper.vital_cemetery.__all__ is sorted and helpers behave."""
    assert vc_mod.__all__ == sorted(vc_mod.__all__)
    assert _opt_val(None) is None
    assert _opt_val("plain") == "plain"
    assert _date_year(None) is None
    assert _date_sort(None) is None
    assert _date_sort(EventDate.from_dict("1880")) == "1880"


# ==============================================================================
# GROUP 2: Core Logic & Happy Paths
# Note: Round-trip mapping for Vital (5) and Cemetery (2) mappers.
# ==============================================================================


@pytest.mark.integration
def test_vital_baptism_birth_and_death_mappers_roundtrip(valid_audit: AuditStamp) -> None:
    """Verify Baptism, Birth, and Death mappers round-trip losslessly."""
    bap = BaptismRecord(
        source_id=SourceID("00000000-0000-4000-8000-000000000001"),
        source_urn=SourceURN("URN:SRC:1852:US_PA:BAP001"),
        record_type=SourceRecordType.BAPTISM_CERTIFICATE,
        description="Baptism of John Lehman",
        repository_id=RepositoryID("REP-000001"),
        audit=valid_audit,
        church_name_raw="Zion Lutheran Church",
        baptized_name_raw="Johannes Lehman",
        date_of_baptism=EventDate.from_dict("1852-04-12"),
        date_of_birth=EventDate.from_dict("1852-01-03"),
        individual_id=IndividualID("IND-000001"),
        church_org_id=OrganizationID("ORG-000001"),
        church_site_id=SiteID("SID-000001"),
        location_id=LocationID("LOC-000001"),
        sex=Sex.MALE,
        denomination="Lutheran",
        father_name_raw="Daniel Lehman",
        mother_name_raw="Elizabeth",
        sponsors_or_godparents=["Jacob Lehman"],
        tombstone=Tombstone[SourceID](
            is_deprecated=True,
            deprecated_at=IsoTimestamp("2026-02-01T00:00:00Z"),
            superseded_by=SourceID("00000000-0000-4000-8000-000000000099"),
        ),
    )
    bap_mapper = BaptismRecordMapper()
    assert bap_mapper.from_row(bap_mapper.to_row(bap)) == bap

    birth = BirthRecord(
        source_id=SourceID("00000000-0000-4000-8000-000000000002"),
        source_urn=SourceURN("URN:SRC:1852:US_PA:BIR002"),
        record_type=SourceRecordType.BIRTH_CERTIFICATE,
        description="Birth Certificate of John Lehman",
        repository_id=RepositoryID("REP-000001"),
        audit=valid_audit,
        child_name_raw="John Lehman",
        date_of_birth=EventDate.from_dict("1852-01-03"),
        place_of_birth_raw="Carlisle, Cumberland County, PA",
        child_id=IndividualID("IND-000001"),
        place_of_birth_id=LocationID("LOC-000001"),
        sex=Sex.MALE,
        plurality=BirthPlurality.SINGLE,
        is_stillborn=False,
        certificate_number="BC-1852-001",
    )
    birth_mapper = BirthRecordMapper()
    assert birth_mapper.from_row(birth_mapper.to_row(birth)) == birth

    death = DeathRecord(
        source_id=SourceID("00000000-0000-4000-8000-000000000003"),
        source_urn=SourceURN("URN:SRC:1922:US_PA:DEA003"),
        record_type=SourceRecordType.DEATH_CERTIFICATE,
        description="Death Certificate of John Lehman",
        repository_id=RepositoryID("REP-000001"),
        audit=valid_audit,
        decedent_name_raw="John Lehman",
        date_of_death=EventDate.from_dict("1922-11-08"),
        place_of_death_raw="Carlisle, PA",
        decedent_id=IndividualID("IND-000001"),
        place_of_death_id=LocationID("LOC-000001"),
        disposition_site_id=SiteID("SID-000001"),
        sex=Sex.MALE,
        is_stillborn=False,
        marital_status=MaritalStatus.MARRIED,
        manner_of_death=MannerOfDeath.NATURAL,
        disposition_type=DispositionType.BURIAL,
        certificate_number="DC-1922-404",
    )
    death_mapper = DeathRecordMapper()
    assert death_mapper.from_row(death_mapper.to_row(death)) == death


@pytest.mark.integration
def test_vital_divorce_and_marriage_mappers_roundtrip(valid_audit: AuditStamp) -> None:
    """Verify Divorce and Marriage mappers round-trip losslessly."""
    divorce = DivorceRecord(
        source_id=SourceID("00000000-0000-4000-8000-000000000004"),
        source_urn=SourceURN("URN:SRC:1895:US_PA:DIV004"),
        record_type=SourceRecordType.DIVORCE_DECREE,
        description="Divorce Decree",
        repository_id=RepositoryID("REP-000001"),
        audit=valid_audit,
        court_name="Cumberland County Court of Common Pleas",
        husband_name_raw="John Lehman",
        wife_name_raw="Mary Miller",
        date_decree_granted=EventDate.from_dict("1895-06-15"),
        husband_id=IndividualID("IND-000001"),
        wife_id=IndividualID("IND-000002"),
        jurisdiction_id=LocationID("LOC-000001"),
        docket_number="DKT-1895-77",
        decree_type=DivorceDecreeType.ABSOLUTE,
    )
    divorce_mapper = DivorceRecordMapper()
    assert divorce_mapper.from_row(divorce_mapper.to_row(divorce)) == divorce

    marriage = MarriageRecord(
        source_id=SourceID("00000000-0000-4000-8000-000000000005"),
        source_urn=SourceURN("URN:SRC:1875:US_PA:MAR005"),
        record_type=SourceRecordType.MARRIAGE_CERTIFICATE,
        description="Marriage of John Lehman and Mary Miller",
        repository_id=RepositoryID("REP-000001"),
        audit=valid_audit,
        groom_name_raw="John Lehman",
        bride_name_raw="Mary Miller",
        union_type=UnionType.MARRIED,
        groom_id=IndividualID("IND-000001"),
        bride_id=IndividualID("IND-000002"),
        date_of_marriage=EventDate.from_dict("1875-10-20"),
        place_of_marriage_raw="Carlisle, PA",
        place_of_marriage_id=LocationID("LOC-000001"),
        license_number="ML-1875-09",
        witnesses=["Peter Lehman"],
    )
    marriage_mapper = MarriageRecordMapper()
    assert marriage_mapper.from_row(marriage_mapper.to_row(marriage)) == marriage


@pytest.mark.integration
def test_cemetery_marker_and_registry_mappers_roundtrip(valid_audit: AuditStamp) -> None:
    """Verify CemeteryMarker and CemeteryRegistry mappers round-trip losslessly."""
    marker = CemeteryMarkerRecord(
        source_id=SourceID("00000000-0000-4000-8000-000000000006"),
        source_urn=SourceURN("URN:SRC:2020:US_PA:MRK006"),
        record_type=SourceRecordType.CEMETERY_MARKER,
        description="Headstone of John Lehman",
        repository_id=RepositoryID("REP-000001"),
        audit=valid_audit,
        cemetery_name_raw="Zion Lutheran Cemetery",
        cemetery_site_id=SiteID("SID-000001"),
        location_id=LocationID("LOC-000001"),
        plot_location="Sec A Lot 12",
        findagrave_id="FAG-123456",
        marker_type=MarkerType.UPRIGHT_HEADSTONE,
        material=MarkerMaterial.GRANITE,
        physical_condition=MarkerCondition.SOUND,
        survey_date=EventDate.from_dict("2020"),
        interments=(
            MarkerInterment(
                inscribed_name="John Lehman",
                individual_id=IndividualID("IND-000001"),
            ),
        ),
    )
    marker_mapper = CemeteryMarkerRecordMapper()
    assert marker_mapper.from_row(marker_mapper.to_row(marker)) == marker

    registry = CemeteryRegistryRecord(
        source_id=SourceID("00000000-0000-4000-8000-000000000007"),
        source_urn=SourceURN("URN:SRC:1930:US_PA:REG007"),
        record_type=SourceRecordType.REGISTER_ENTRY,
        description="Zion Lutheran Sexton Plot Ledger",
        repository_id=RepositoryID("REP-000001"),
        audit=valid_audit,
        cemetery_site_id=SiteID("SID-000001"),
        cemetery_name_raw="Zion Lutheran Cemetery",
        location_id=LocationID("LOC-000001"),
        sexton_or_custodian="H. Schmidt",
        survey_date=EventDate.from_dict("1930-05"),
        plots=(
            CemeteryPlotEntry(
                plot_locator="Sec A Lot 12",
                marker_source_id=SourceID("00000000-0000-4000-8000-000000000006"),
                condition=MarkerCondition.SOUND,
                interments=(
                    RegistryInterment(
                        inscribed_name="John Lehman",
                        individual_id=IndividualID("IND-000001"),
                        birth_year=HistoricalYear(1852),
                        death_year=HistoricalYear(1922),
                    ),
                ),
            ),
        ),
    )
    registry_mapper = CemeteryRegistryRecordMapper()
    assert registry_mapper.from_row(registry_mapper.to_row(registry)) == registry


# ==============================================================================
# GROUP 4: Error Handling & Validation Failures
# Note: Parametrized EntityMappingError guards across all 7 mappers (GAP-03).
# ==============================================================================


@pytest.mark.unit
@pytest.mark.regression
@pytest.mark.parametrize(
    "mapper_cls",
    [
        BaptismRecordMapper,
        BirthRecordMapper,
        DeathRecordMapper,
        DivorceRecordMapper,
        MarriageRecordMapper,
        CemeteryMarkerRecordMapper,
        CemeteryRegistryRecordMapper,
    ],
    ids=lambda cls: cls.__name__,
)
def test_vital_cemetery_mappers_error_branches(
    mapper_cls: Callable[[], BaseRowMapper[Any]],
) -> None:
    """Verify invalid entities and missing/corrupt payload_json raise EntityMappingError."""
    mapper = mapper_cls()
    with pytest.raises(EntityMappingError):
        mapper.to_row(object())

    with pytest.raises(EntityMappingError, match="Missing or invalid 'payload_json'"):
        mapper.from_row({"id": "00000000-0000-4000-8000-000000000001", "payload_json": ""})

    with pytest.raises(EntityMappingError, match="Failed to hydrate"):
        mapper.from_row(
            {"id": "00000000-0000-4000-8000-000000000001", "payload_json": "{not-valid-json"}
        )


@pytest.mark.unit
@pytest.mark.regression
def test_vital_cemetery_hydrate_none_payload_raises_error() -> None:
    """Verify _hydrate_from_payload rejects None payload_json."""
    with pytest.raises(EntityMappingError):
        _hydrate_from_payload({"payload_json": None}, BirthRecord)
