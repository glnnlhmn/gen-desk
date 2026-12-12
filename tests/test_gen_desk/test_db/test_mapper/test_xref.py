"""Path: tests/test_gen_desk/test_db/test_mapper/test_xref.py

Unit, integration, and regression tests for all 9 Cross-Reference row mappers.

Operational Role:
    1:1 verification suite for src/gda/db/mapper/xref.py. Validates
    bidirectional to_row()/from_row() round-trips across all 9 XRef mappers
    and EntityMappingError wrapping on invalid objects or corrupt payloads.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import pytest

import gen_desk.db.mapper.xref as xref_mod
from gen_desk.core.enums.core import AssociatedRole, FactType
from gen_desk.core.enums.orgs import (
    AffiliationType,
    MembershipStatus,
    OrganizationCategory,
)
from gen_desk.core.enums.sources import SourceRecordCategory, SourceRecordType
from gen_desk.core.enums.vital import HistoricNameType, PedigreeType
from gen_desk.db.exceptions import EntityMappingError
from gen_desk.db.mapper.base import BaseRowMapper
from gen_desk.db.mapper.xref import (
    FactParticipantXRefMapper,
    IndividualFamilyXRefMapper,
    IndividualOrganizationXRefMapper,
    IndividualSourceXRefMapper,
    IndividualSurnameXRefMapper,
    LocationXRefMapper,
    MediaXRefMapper,
    SiteXRefMapper,
    SurnameXRefMapper,
    _hydrate_xref,
)
from gen_desk.model.atom.id import (
    FactID,
    FamilyID,
    IndividualID,
    LocationID,
    MediaID,
    OrganizationID,
    SiteID,
    SourceID,
)
from gen_desk.model.atom.year import BirthYear, DeathYear, HistoricalYear
from gen_desk.model.xref import (
    FactParticipantXRef,
    IndividualFamilyXRef,
    IndividualOrganizationXRef,
    IndividualSourceXRef,
    IndividualSurnameXRef,
    LocationXRef,
    MediaXRef,
    SiteXRef,
    SurnameXRef,
)

__version__ = "1.0.1+build.1"


# ==============================================================================
# GROUP 1: Smoke & Primary Entrypoints
# Note: Public __all__ manifest smoke check.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.smoke
@pytest.mark.integrity
def test_xref_mapper_dunder_all() -> None:
    """Verify gda.db.mapper.xref.__all__ is sorted."""
    assert xref_mod.__all__ == sorted(xref_mod.__all__)


# ==============================================================================
# GROUP 2: Core Logic & Happy Paths
# Note: Round-trip mapping across all 9 XRef mappers.
# ==============================================================================


@pytest.mark.integration
def test_individual_and_fact_xref_mappers_roundtrip() -> None:
    """Verify FactParticipant, IndividualFamily, IndividualOrganization, IndividualSource, and IndividualSurname XRef mappers."""
    fp = FactParticipantXRef(
        fact_id=FactID("FID-000001"),
        individual_id=IndividualID("IND-000001"),
        role=AssociatedRole.PRIMARY,
        fact_type=FactType.BIRTH,
        is_primary_subject=True,
        temporal_year=HistoricalYear(1852),
        location_id=LocationID("LOC-000001"),
        site_id=SiteID("SID-000001"),
    )
    fp_mapper = FactParticipantXRefMapper()
    assert fp_mapper.from_row(fp_mapper.to_row(fp)) == fp

    ifam = IndividualFamilyXRef(
        family_id=FamilyID("FAM-000001"),
        individual_id=IndividualID("IND-000001"),
        is_partner=False,
        pedigree=PedigreeType.BIRTH,
        child_order=1,
    )
    if_mapper = IndividualFamilyXRefMapper()
    assert if_mapper.from_row(if_mapper.to_row(ifam)) == ifam

    iorg = IndividualOrganizationXRef(
        organization_id=OrganizationID("ORG-000001"),
        individual_id=IndividualID("IND-000001"),
        org_category=OrganizationCategory.RELIGIOUS,
        affiliation_type=AffiliationType.MEMBER,
        membership_status=MembershipStatus.ACTIVE,
        start_year=HistoricalYear(1880),
        end_year=HistoricalYear(1920),
    )
    io_mapper = IndividualOrganizationXRefMapper()
    assert io_mapper.from_row(io_mapper.to_row(iorg)) == iorg

    isrc = IndividualSourceXRef(
        source_id=SourceID("00000000-0000-4000-8000-000000000001"),
        individual_id=IndividualID("IND-000001"),
        role=AssociatedRole.WITNESS,
        record_category=SourceRecordCategory.CHURCH,
        record_type=SourceRecordType.BAPTISM_REGISTER,
        is_primary_subject=False,
        temporal_year=HistoricalYear(1852),
        location_id=LocationID("LOC-000001"),
        site_id=SiteID("SID-000001"),
    )
    is_mapper = IndividualSourceXRefMapper()
    assert is_mapper.from_row(is_mapper.to_row(isrc)) == isrc

    isur = IndividualSurnameXRef(
        surname="LEHMAN",
        individual_id=IndividualID("IND-000001"),
        is_birth_surname=True,
        birth_year=BirthYear(1852),
        death_year=DeathYear(1922),
    )
    isur_mapper = IndividualSurnameXRefMapper()
    assert isur_mapper.from_row(isur_mapper.to_row(isur)) == isur


@pytest.mark.integration
def test_place_media_and_surname_xref_mappers_roundtrip() -> None:
    """Verify Location, Media, Site, and Surname XRef mappers round-trip losslessly."""
    loc_x = LocationXRef(
        location_id=LocationID("LOC-000001"),
        target_id=IndividualID("IND-000001"),
    )
    loc_mapper = LocationXRefMapper()
    assert loc_mapper.from_row(loc_mapper.to_row(loc_x)) == loc_x

    med_x = MediaXRef(
        media_id=MediaID("00000000-0000-4000-8000-000000000801"),
        target_id=SourceID("00000000-0000-4000-8000-000000000001"),
    )
    med_mapper = MediaXRefMapper()
    assert med_mapper.from_row(med_mapper.to_row(med_x)) == med_x

    site_x = SiteXRef(
        site_id=SiteID("SID-000001"),
        location_id=LocationID("LOC-000001"),
        target_id=IndividualID("IND-000001"),
    )
    site_mapper = SiteXRefMapper()
    assert site_mapper.from_row(site_mapper.to_row(site_x)) == site_x

    sur_x = SurnameXRef(
        canonical_surname="LEHMAN",
        variant_surname="LEHMANN",
        variant_name_type=HistoricNameType.HISTORICAL,
        variant_phonetic_code="L550",
    )
    sur_mapper = SurnameXRefMapper()
    assert sur_mapper.from_row(sur_mapper.to_row(sur_x)) == sur_x


# ==============================================================================
# GROUP 4: Error Handling & Validation Failures
# Note: Parametrized EntityMappingError guards across all 9 XRef mappers (GAP-03).
# ==============================================================================


@pytest.mark.unit
@pytest.mark.regression
@pytest.mark.parametrize(
    "mapper_cls",
    [
        FactParticipantXRefMapper,
        IndividualFamilyXRefMapper,
        IndividualOrganizationXRefMapper,
        IndividualSourceXRefMapper,
        IndividualSurnameXRefMapper,
        LocationXRefMapper,
        MediaXRefMapper,
        SiteXRefMapper,
        SurnameXRefMapper,
    ],
    ids=lambda cls: cls.__name__,
)
def test_xref_mappers_error_branches(
    mapper_cls: Callable[[], BaseRowMapper[Any]],
) -> None:
    """Verify invalid objects and missing/corrupt payload_json raise EntityMappingError."""
    mapper = mapper_cls()
    with pytest.raises(EntityMappingError):
        mapper.to_row(object())

    with pytest.raises(EntityMappingError, match="Missing or invalid 'payload_json'"):
        mapper.from_row({"payload_json": ""})

    with pytest.raises(EntityMappingError, match="Failed to hydrate"):
        mapper.from_row({"payload_json": "{bad-json"})


@pytest.mark.unit
@pytest.mark.regression
def test_hydrate_xref_none_payload_raises_error() -> None:
    """Verify _hydrate_xref rejects None payload_json."""
    with pytest.raises(EntityMappingError):
        _hydrate_xref({"payload_json": None}, LocationXRef)
