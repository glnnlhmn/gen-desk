"""Path: tests/test_gda/test_model/test_atom/conftest.py

Shared pytest fixtures and test vectors for the gda.model.atom test suite.

Operational Role:
    Re-exports promoted Tier-0 invalid input vectors from tests.test_gda.conftest
    and provides canonical valid atom fixtures for in-memory unit, integrity,
    and regression testing across all atom modules.
"""

from __future__ import annotations

from typing import Any

import pytest
from tests.test_gda.conftest import (
    INVALID_BOOL_VALUES,
    INVALID_NON_NUMERIC_VALUES,
    INVALID_NON_STRING_VALUES,
    PADDED_WHITESPACE_SAMPLES,
)

from gda.model.atom import (
    AhnentafelNumber,
    ArchivalURN,
    AtomID,
    BirthYear,
    CemeteryPlotUrn,
    CensusUrn,
    ConfidenceScore,
    DateString,
    DeathYear,
    DraftRecordID,
    FactID,
    FamilyID,
    GenderAtom,
    HistoricalYear,
    IndividualID,
    IsoTimestamp,
    Latitude,
    LocationID,
    Longitude,
    MediaID,
    MilitaryDraftUrn,
    NewsCategoryCode,
    NoteID,
    OrganizationID,
    PubCode,
    QuayScore,
    RepositoryID,
    ServiceRecordID,
    SiteID,
    SourceID,
    SourceURN,
    TranscriptID,
    UUIDv4Str,
    VitalCertificateUrn,
)

__version__ = "1.0.0+build.4"

__all__ = [
    "INVALID_BOOL_VALUES",
    "INVALID_NON_NUMERIC_VALUES",
    "INVALID_NON_STRING_VALUES",
    "PADDED_WHITESPACE_SAMPLES",
    "all_valid_atoms",
    "sample_birth_year",
    "sample_date_string",
    "sample_death_year",
    "sample_fact_id",
    "sample_gender",
    "sample_individual_id",
    "sample_iso_timestamp",
    "sample_latitude",
    "sample_longitude",
    "sample_source_id",
    "sample_source_urn",
    "sample_uuid",
]


@pytest.fixture
def sample_individual_id() -> IndividualID:
    """Return canonical IndividualID fixture."""
    return IndividualID("IND-000001")


@pytest.fixture
def sample_fact_id() -> FactID:
    """Return canonical FactID fixture."""
    return FactID("FID-000001")


@pytest.fixture
def sample_uuid() -> UUIDv4Str:
    """Return canonical RFC 4122 lowercase UUIDv4Str fixture."""
    return UUIDv4Str("c9a646d3-9c61-4a70-8b14-c48c8b417c8d")


@pytest.fixture
def sample_source_id() -> SourceID:
    """Return canonical SourceID fixture."""
    return SourceID("c9a646d3-9c61-4a70-8b14-c48c8b417c8d")


@pytest.fixture
def sample_gender() -> GenderAtom:
    """Return canonical GenderAtom fixture."""
    return GenderAtom("M")


@pytest.fixture
def sample_birth_year() -> BirthYear:
    """Return canonical BirthYear fixture."""
    return BirthYear(1880)


@pytest.fixture
def sample_death_year() -> DeathYear:
    """Return canonical DeathYear fixture."""
    return DeathYear(1950)


@pytest.fixture
def sample_latitude() -> Latitude:
    """Return canonical Concord, NH Latitude fixture."""
    return Latitude(43.208136)


@pytest.fixture
def sample_longitude() -> Longitude:
    """Return canonical Concord, NH Longitude fixture."""
    return Longitude(-71.537572)


@pytest.fixture
def sample_date_string() -> DateString:
    """Return canonical genealogical DateString fixture."""
    return DateString("14 APR 1865")


@pytest.fixture
def sample_iso_timestamp() -> IsoTimestamp:
    """Return canonical UTC IsoTimestamp fixture."""
    return IsoTimestamp("2026-10-16T12:00:00Z")


@pytest.fixture
def sample_source_urn() -> SourceURN:
    """Return canonical SourceURN fixture."""
    return SourceURN("URN:SRC:1917:NH_MERRIMACK:DOC_000101")


@pytest.fixture
def all_valid_atoms() -> list[Any]:
    """Return one valid instantiated object for every concrete atom class in gda.model.atom."""
    valid_uuid = "c9a646d3-9c61-4a70-8b14-c48c8b417c8d"
    return [
        AtomID("ABC-000001"),
        IndividualID("IND-000001"),
        FactID("FID-000001"),
        LocationID("LOC-000001"),
        SiteID("SID-000001"),
        FamilyID("FAM-000001"),
        NoteID("NOT-000001"),
        OrganizationID("ORG-000001"),
        RepositoryID("REP-000001"),
        DraftRecordID("DRF-000001"),
        UUIDv4Str(valid_uuid),
        SourceID(valid_uuid),
        MediaID(valid_uuid),
        ServiceRecordID(valid_uuid),
        TranscriptID(valid_uuid),
        GenderAtom("M"),
        HistoricalYear(1920),
        BirthYear(1865),
        DeathYear(1942),
        DateString("1920-01-01"),
        IsoTimestamp("2026-10-16T12:00:00Z"),
        Latitude(43.208136),
        Longitude(-71.537572),
        QuayScore(3),
        AhnentafelNumber(1),
        ConfidenceScore(0.95),
        PubCode("PUB_01"),
        NewsCategoryCode("OBIT"),
        ArchivalURN("URN:OTHER:1875:NH_BOW:RECEIPT_07"),
        SourceURN("URN:SRC:1917:NH_MERRIMACK:DOC_000101"),
        MilitaryDraftUrn("URN:DRAFT:1917:NH_MERRIMACK:CARD_001"),
        CensusUrn("URN:CENSUS:1880:NH_MERRIMACK:ED178_S12A"),
        VitalCertificateUrn("URN:VITAL:BIRTH:1880:NH_CONCORD:CERT_001"),
        CemeteryPlotUrn("URN:CEM:NH_BLOSSOM_HILL:SEC_A_LOT_12"),
    ]
