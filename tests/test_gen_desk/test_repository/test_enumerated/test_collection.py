"""Path: tests/test_gen_desk/test_repository/test_enumerated/test_collection.py

Unit, integration, and regression tests for Enumerated domain collections.

Operational Role:
    1:1 verification suite for src/gda/repository/enumerated/collection.py.
    Validates secondary index buckets, in-memory edit re-indexing, polymorphic
    1790-1950 schedule & tax deserialization (RARE-03), and GDAJsonIO
    export/import round-trips across all 4 Enumerated collections.
"""

from __future__ import annotations

import dataclasses
import json
from pathlib import Path
from typing import Any

import pytest

import gen_desk.repository.enumerated.collection as enum_coll_mod
from gen_desk.core.enums.fiscal import ResidentialStatus, TaxpayerClassification
from gen_desk.core.enums.sources import SourceRecordCategory, SourceRecordType
from gen_desk.db.session import DatabaseSessionManager
from gen_desk.model.atom.date import IsoTimestamp
from gen_desk.model.atom.id import IndividualID, LocationID, RepositoryID, SourceID
from gen_desk.model.atom.urn import CensusUrn, SourceURN
from gen_desk.model.atom.year import HistoricalYear
from gen_desk.model.base.audit import AuditStamp
from gen_desk.model.source.enumerated import (
    AgriculturalScheduleEntry,
    AgriculturalScheduleRecord,
    DirectoryEntry,
    DirectoryRollRecord,
    HouseholdTallyEntry,
    Population1850_1870Entry,
    Population1880Entry,
    Population1900_1910Entry,
    Population1920Entry,
    PopulationLineEntry,
    PopulationSchedule1790_1840,
    PopulationSchedule1850_1870,
    PopulationSchedule1880,
    PopulationSchedule1900_1910,
    PopulationSchedule1920,
    PopulationScheduleRecord,
    SeptennialCensusRecord,
    TaxAssessmentRecord,
)
from gen_desk.repository.enumerated.collection import (
    DirectoryRollCollection,
    PopulationScheduleCollection,
    SupplementalScheduleCollection,
    TaxAssessmentCollection,
)

__version__ = "1.0.1+build.1"


def _audit() -> AuditStamp:
    ts = IsoTimestamp("2026-01-01T00:00:00Z")
    return AuditStamp(created_at=ts, updated_at=ts)


# ==============================================================================
# GROUP 1: Smoke & Primary Entrypoints
# Note: Public __all__ manifest and empty collection initialization smoke checks.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.smoke
@pytest.mark.integrity
def test_enumerated_collections_dunder_all_and_init(
    seeded_session: DatabaseSessionManager,
) -> None:
    """Verify gda.repository.enumerated.collection.__all__ and empty collection init."""
    assert enum_coll_mod.__all__ == sorted(enum_coll_mod.__all__)
    assert len(PopulationScheduleCollection.from_database(seeded_session)) == 0
    assert len(SupplementalScheduleCollection.from_database(seeded_session)) == 0
    assert len(DirectoryRollCollection.from_database(seeded_session)) == 0
    assert len(TaxAssessmentCollection.from_database(seeded_session)) == 0


# ==============================================================================
# GROUP 2: Core Logic & Happy Paths
# Note: Secondary index buckets and edit re-indexing across all 4 Enumerated collections.
# ==============================================================================


@pytest.mark.unit
def test_population_schedule_collection_indexing_and_edit(
    seeded_session: DatabaseSessionManager,
) -> None:
    """Verify PopulationScheduleCollection secondary index buckets and edit re-indexing."""
    pop_coll = PopulationScheduleCollection(
        repository=PopulationScheduleCollection.from_database(seeded_session).repository
    )
    schedules: list[PopulationScheduleRecord[Any]] = [
        PopulationSchedule1790_1840(
            source_id=SourceID("00000000-0000-4000-8000-000000000201"),
            source_urn=CensusUrn("URN:CENSUS:1800:US_PA:S1"),
            record_category=SourceRecordCategory.CENSUS,
            description="1800",
            repository_id=RepositoryID("REP-000001"),
            audit=_audit(),
            enumeration_year=HistoricalYear(1800),
            jurisdiction_raw="PA",
            jurisdiction_id=LocationID("LOC-000001"),
            state="PA",
            county="Cumberland",
            entries=(
                HouseholdTallyEntry(
                    entry_urn=CensusUrn("URN:CENSUS:1800:US_PA:S1_L1"),
                    line_number=1,
                    name_verbatim="John Lehman",
                ),
            ),
        ),
        PopulationSchedule1850_1870(
            source_id=SourceID("00000000-0000-4000-8000-000000000202"),
            source_urn=CensusUrn("URN:CENSUS:1860:US_PA:S2"),
            record_category=SourceRecordCategory.CENSUS,
            description="1860",
            repository_id=RepositoryID("REP-000001"),
            audit=_audit(),
            enumeration_year=HistoricalYear(1860),
            jurisdiction_raw="PA",
            state="PA",
            county="Cumberland",
            entries=(
                Population1850_1870Entry(
                    entry_urn=CensusUrn("URN:CENSUS:1860:US_PA:S2_L1"),
                    line_number=1,
                    name_verbatim="John Lehman",
                ),
            ),
        ),
        PopulationSchedule1880(
            source_id=SourceID("00000000-0000-4000-8000-000000000203"),
            source_urn=CensusUrn("URN:CENSUS:1880:US_PA:S3"),
            record_category=SourceRecordCategory.CENSUS,
            description="1880",
            repository_id=RepositoryID("REP-000001"),
            audit=_audit(),
            enumeration_year=HistoricalYear(1880),
            jurisdiction_raw="PA",
            state="PA",
            county="Cumberland",
            entries=(
                Population1880Entry(
                    entry_urn=CensusUrn("URN:CENSUS:1880:US_PA:S3_L1"),
                    line_number=1,
                    name_verbatim="John Lehman",
                ),
            ),
        ),
        PopulationSchedule1900_1910(
            source_id=SourceID("00000000-0000-4000-8000-000000000204"),
            source_urn=CensusUrn("URN:CENSUS:1900:US_PA:S4"),
            record_category=SourceRecordCategory.CENSUS,
            description="1900",
            repository_id=RepositoryID("REP-000001"),
            audit=_audit(),
            enumeration_year=HistoricalYear(1900),
            jurisdiction_raw="PA",
            state="PA",
            county="Cumberland",
            entries=(
                Population1900_1910Entry(
                    entry_urn=CensusUrn("URN:CENSUS:1900:US_PA:S4_L1"),
                    line_number=1,
                    name_verbatim="John Lehman",
                ),
            ),
        ),
        PopulationSchedule1920(
            source_id=SourceID("00000000-0000-4000-8000-000000000205"),
            source_urn=CensusUrn("URN:CENSUS:1920:US_PA:S5"),
            record_category=SourceRecordCategory.CENSUS,
            description="1920",
            repository_id=RepositoryID("REP-000001"),
            audit=_audit(),
            enumeration_year=HistoricalYear(1920),
            jurisdiction_raw="PA",
            state="PA",
            county="Cumberland",
            entries=(
                Population1920Entry(
                    entry_urn=CensusUrn("URN:CENSUS:1920:US_PA:S5_L1"),
                    line_number=1,
                    name_verbatim="John Lehman",
                ),
            ),
        ),
        PopulationScheduleRecord(
            source_id=SourceID("00000000-0000-4000-8000-000000000206"),
            source_urn=CensusUrn("URN:CENSUS:1890:US_PA:S6"),
            record_category=SourceRecordCategory.CENSUS,
            description="1890 Generic",
            repository_id=RepositoryID("REP-000001"),
            audit=_audit(),
            enumeration_year=HistoricalYear(1890),
            jurisdiction_raw="PA",
            state="PA",
            county="Cumberland",
            entries=(
                PopulationLineEntry(
                    entry_urn=CensusUrn("URN:CENSUS:1890:US_PA:S6_L1"),
                    line_number=1,
                    name_verbatim="John Lehman",
                ),
            ),
        ),
    ]
    for sch in schedules:
        pop_coll.add(sch)

    assert len(pop_coll.find_by_year(1800)) == 1
    assert len(pop_coll.find_by_jurisdiction("LOC-000001")) == 1
    pop_coll.edit(schedules[0].source_id, jurisdiction_id=None)
    assert len(pop_coll.find_by_jurisdiction("LOC-000001")) == 0
    pop_coll.edit(schedules[0].source_id, description="Pop None Branch")


@pytest.mark.unit
def test_supplemental_directory_and_tax_collections_indexing_and_edit(
    seeded_session: DatabaseSessionManager,
) -> None:
    """Verify Supplemental, DirectoryRoll, and TaxAssessment collections indexing and edit."""
    # 1. SupplementalScheduleCollection
    supp_coll = SupplementalScheduleCollection(
        repository=SupplementalScheduleCollection.from_database(seeded_session).repository
    )
    ag = AgriculturalScheduleRecord(
        source_id=SourceID("00000000-0000-4000-8000-000000000207"),
        source_urn=CensusUrn("URN:CENSUS:1880:US_PA:AG1"),
        record_category=SourceRecordCategory.CENSUS,
        description="Ag",
        repository_id=RepositoryID("REP-000001"),
        audit=_audit(),
        enumeration_year=HistoricalYear(1880),
        jurisdiction_raw="PA",
        jurisdiction_id=LocationID("LOC-000001"),
        state="PA",
        county="Cumberland",
        entries=(
            AgriculturalScheduleEntry(
                entry_urn=CensusUrn("URN:CENSUS:1880:US_PA:AG1_L1"),
                line_number=1,
                name_verbatim="John Lehman",
            ),
        ),
    )
    supp_coll.add(ag)
    assert len(supp_coll.find_by_year(1880)) == 1
    assert len(supp_coll.find_by_jurisdiction("LOC-000001")) == 1
    supp_coll.edit(ag.source_id, jurisdiction_id=None)
    assert len(supp_coll.find_by_jurisdiction("LOC-000001")) == 0
    supp_coll.edit(ag.source_id, description="Supp None Branch")
    supp_coll.add(
        dataclasses.replace(
            ag,
            source_id=SourceID("00000000-0000-4000-8000-000000000307"),
            source_urn=CensusUrn("URN:CENSUS:1880:US_PA:AG307"),
            jurisdiction_id=None,
        )
    )
    assert len(supp_coll) == 2

    # 2. DirectoryRollCollection
    dir_coll = DirectoryRollCollection(
        repository=DirectoryRollCollection.from_database(seeded_session).repository
    )
    drec = DirectoryRollRecord(
        source_id=SourceID("00000000-0000-4000-8000-000000000208"),
        source_urn=SourceURN("URN:SRC:1890:US_PA:DIR208"),
        record_category=SourceRecordCategory.DIRECTORY,
        record_type=SourceRecordType.CITY_DIRECTORY,
        description="Dir",
        repository_id=RepositoryID("REP-000001"),
        audit=_audit(),
        enumeration_year=HistoricalYear(1890),
        jurisdiction_raw="Carlisle",
        jurisdiction_id=LocationID("LOC-000001"),
        publication_title_raw="Boyd's",
        entries=(
            DirectoryEntry(
                entry_urn=SourceURN("URN:SRC:1890:US_PA:DIR208_E1"),
                name_verbatim="Lehman, John",
                residential_status=ResidentialStatus.HOUSEHOLDER,
            ),
        ),
    )
    dir_coll.add(drec)
    assert len(dir_coll.find_by_year(1890)) == 1
    assert len(dir_coll.find_by_jurisdiction("LOC-000001")) == 1
    dir_coll.edit(drec.source_id, jurisdiction_id=None)
    assert len(dir_coll.find_by_jurisdiction("LOC-000001")) == 0
    dir_coll.edit(drec.source_id, description="Dir None Branch")
    dir_coll.add(
        dataclasses.replace(
            drec,
            source_id=SourceID("00000000-0000-4000-8000-000000000308"),
            source_urn=SourceURN("URN:SRC:1890:US_PA:DIR308"),
            jurisdiction_id=None,
        )
    )
    assert len(dir_coll) == 2

    # 3. TaxAssessmentCollection (Tax + Septennial)
    tax_coll = TaxAssessmentCollection(
        repository=TaxAssessmentCollection.from_database(seeded_session).repository
    )
    trec = TaxAssessmentRecord(
        source_id=SourceID("00000000-0000-4000-8000-000000000209"),
        source_urn=SourceURN("URN:SRC:1835:US_PA:TAX209"),
        record_category=SourceRecordCategory.TAX,
        record_type=SourceRecordType.REAL_ESTATE_TAX,
        description="Tax",
        repository_id=RepositoryID("REP-000001"),
        audit=_audit(),
        enumeration_year=HistoricalYear(1835),
        jurisdiction_raw="Carlisle",
        roll_locator_raw="Vol 1",
        taxpayer_id=IndividualID("IND-000001"),
        taxpayer_name_raw="John Lehman",
        classification=TaxpayerClassification.FREEHOLDER,
    )
    srec = SeptennialCensusRecord(
        source_id=SourceID("00000000-0000-4000-8000-000000000210"),
        source_urn=SourceURN("URN:SRC:1800:US_PA:SEP210"),
        description="Septennial",
        repository_id=RepositoryID("REP-000001"),
        audit=_audit(),
        enumeration_year=HistoricalYear(1800),
        jurisdiction_raw="Carlisle",
        roll_locator_raw="Roll 1",
        taxpayer_name_raw="John Lehman",
    )
    tax_coll.add(trec)
    tax_coll.add(srec)
    assert len(tax_coll.find_by_year(1835)) == 1
    assert len(tax_coll.find_by_taxpayer("IND-000001")) == 1
    tax_coll.edit(trec.source_id, taxpayer_id=None)
    assert len(tax_coll.find_by_taxpayer("IND-000001")) == 0
    tax_coll.edit(trec.source_id, description="Tax None Branch")
    assert len(tax_coll) == 2


# ==============================================================================
# GROUP 3: Edge Cases & Boundary Conditions
# Note: Polymorphic schedule year dispatch (1790-1950 + fallback) and 1790-1840 tallies.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.regression
def test_enumerated_polymorphic_schedule_deserialization_all_era_branches() -> None:
    """Verify _deserialize_record covers 1790-1840, 1850-1870, 1900-1910, 1920-1950, and fallback."""
    coll = PopulationScheduleCollection()
    base_1800 = PopulationSchedule1790_1840(
        source_id=SourceID("00000000-0000-4000-8000-000000000201"),
        source_urn=CensusUrn("URN:CENSUS:1800:US_PA:S1"),
        record_category=SourceRecordCategory.CENSUS,
        description="1800",
        repository_id=RepositoryID("REP-000001"),
        audit=_audit(),
        enumeration_year=HistoricalYear(1800),
        jurisdiction_raw="PA",
        state="PA",
        county="Cumberland",
        entries=(
            HouseholdTallyEntry(
                entry_urn=CensusUrn("URN:CENSUS:1800:US_PA:S1_L1"),
                line_number=1,
                name_verbatim="John Lehman",
            ),
        ),
    )

    as_dict_payload = base_1800.to_dict()
    as_dict_payload["entries"][0]["age_bracket_tallies"] = {"white_males_under_10": 2}
    hydrated_from_dict = coll._deserialize_record(as_dict_payload)
    assert isinstance(hydrated_from_dict, PopulationSchedule1790_1840)

    as_json_str_payload = base_1800.to_dict()
    as_json_str_payload["entries"][0]["age_bracket_tallies"] = json.dumps(
        {"white_males_under_10": 2}
    )
    hydrated_from_str = coll._deserialize_record(as_json_str_payload)
    assert isinstance(hydrated_from_str, PopulationSchedule1790_1840)
    assert hydrated_from_str == hydrated_from_dict

    s_1860 = PopulationSchedule1850_1870(
        source_id=SourceID("00000000-0000-4000-8000-000000000202"),
        source_urn=CensusUrn("URN:CENSUS:1860:US_PA:S2"),
        record_category=SourceRecordCategory.CENSUS,
        description="1860",
        repository_id=RepositoryID("REP-000001"),
        audit=_audit(),
        enumeration_year=HistoricalYear(1860),
        jurisdiction_raw="PA",
        state="PA",
        county="Cumberland",
        entries=(
            Population1850_1870Entry(
                entry_urn=CensusUrn("URN:CENSUS:1860:US_PA:S2_L1"),
                line_number=1,
                name_verbatim="John Lehman",
            ),
        ),
    )
    assert isinstance(coll._deserialize_record(s_1860.to_dict()), PopulationSchedule1850_1870)

    s_1900 = PopulationSchedule1900_1910(
        source_id=SourceID("00000000-0000-4000-8000-000000000204"),
        source_urn=CensusUrn("URN:CENSUS:1900:US_PA:S4"),
        record_category=SourceRecordCategory.CENSUS,
        description="1900",
        repository_id=RepositoryID("REP-000001"),
        audit=_audit(),
        enumeration_year=HistoricalYear(1900),
        jurisdiction_raw="PA",
        state="PA",
        county="Cumberland",
        entries=(
            Population1900_1910Entry(
                entry_urn=CensusUrn("URN:CENSUS:1900:US_PA:S4_L1"),
                line_number=1,
                name_verbatim="John Lehman",
            ),
        ),
    )
    assert isinstance(coll._deserialize_record(s_1900.to_dict()), PopulationSchedule1900_1910)

    s_1920 = PopulationSchedule1920(
        source_id=SourceID("00000000-0000-4000-8000-000000000205"),
        source_urn=CensusUrn("URN:CENSUS:1920:US_PA:S5"),
        record_category=SourceRecordCategory.CENSUS,
        description="1920",
        repository_id=RepositoryID("REP-000001"),
        audit=_audit(),
        enumeration_year=HistoricalYear(1920),
        jurisdiction_raw="PA",
        state="PA",
        county="Cumberland",
        entries=(
            Population1920Entry(
                entry_urn=CensusUrn("URN:CENSUS:1920:US_PA:S5_L1"),
                line_number=1,
                name_verbatim="John Lehman",
            ),
        ),
    )
    assert isinstance(coll._deserialize_record(s_1920.to_dict()), PopulationSchedule1920)

    s_1890 = PopulationScheduleRecord(
        source_id=SourceID("00000000-0000-4000-8000-000000000206"),
        source_urn=CensusUrn("URN:CENSUS:1890:US_PA:S6"),
        record_category=SourceRecordCategory.CENSUS,
        description="1890 Generic",
        repository_id=RepositoryID("REP-000001"),
        audit=_audit(),
        enumeration_year=HistoricalYear(1890),
        jurisdiction_raw="PA",
        state="PA",
        county="Cumberland",
        entries=(
            PopulationLineEntry(
                entry_urn=CensusUrn("URN:CENSUS:1890:US_PA:S6_L1"),
                line_number=1,
                name_verbatim="John Lehman",
            ),
        ),
    )
    assert isinstance(coll._deserialize_record(s_1890.to_dict()), PopulationScheduleRecord)


# ==============================================================================
# GROUP 4: Error Handling & Validation Failures
# Note: Placeholder group for negative parity.
# ==============================================================================


# ==============================================================================
# GROUP 5: Filesystem, CLI & Integration
# Note: Polymorphic JSON export/import round-trips across all 4 Enumerated collections.
# ==============================================================================


@pytest.mark.integration
def test_enumerated_collections_json_export_import_roundtrip(
    seeded_session: DatabaseSessionManager,
    tmp_path: Path,
) -> None:
    """Verify GDAJsonIO export and import round-trips for all 4 Enumerated collections."""
    pop_coll = PopulationScheduleCollection.from_database(seeded_session)
    pop_coll.add(
        PopulationSchedule1880(
            source_id=SourceID("00000000-0000-4000-8000-000000000203"),
            source_urn=CensusUrn("URN:CENSUS:1880:US_PA:S3"),
            record_category=SourceRecordCategory.CENSUS,
            description="1880",
            repository_id=RepositoryID("REP-000001"),
            audit=_audit(),
            enumeration_year=HistoricalYear(1880),
            jurisdiction_raw="PA",
            state="PA",
            county="Cumberland",
            entries=(
                Population1880Entry(
                    entry_urn=CensusUrn("URN:CENSUS:1880:US_PA:S3_L1"),
                    line_number=1,
                    name_verbatim="John Lehman",
                ),
            ),
        )
    )
    p_pop = tmp_path / "pop.json"
    assert pop_coll.export_file(p_pop) == 1
    assert PopulationScheduleCollection().import_file(p_pop) == 1

    supp_coll = SupplementalScheduleCollection.from_database(seeded_session)
    supp_coll.add(
        AgriculturalScheduleRecord(
            source_id=SourceID("00000000-0000-4000-8000-000000000207"),
            source_urn=CensusUrn("URN:CENSUS:1880:US_PA:AG1"),
            record_category=SourceRecordCategory.CENSUS,
            description="Ag",
            repository_id=RepositoryID("REP-000001"),
            audit=_audit(),
            enumeration_year=HistoricalYear(1880),
            jurisdiction_raw="PA",
            state="PA",
            county="Cumberland",
            entries=(
                AgriculturalScheduleEntry(
                    entry_urn=CensusUrn("URN:CENSUS:1880:US_PA:AG1_L1"),
                    line_number=1,
                    name_verbatim="John Lehman",
                ),
            ),
        )
    )
    p_supp = tmp_path / "supp.json"
    assert supp_coll.export_file(p_supp) == 1
    assert SupplementalScheduleCollection().import_file(p_supp) == 1

    dir_coll = DirectoryRollCollection.from_database(seeded_session)
    dir_coll.add(
        DirectoryRollRecord(
            source_id=SourceID("00000000-0000-4000-8000-000000000208"),
            source_urn=SourceURN("URN:SRC:1890:US_PA:DIR208"),
            record_category=SourceRecordCategory.DIRECTORY,
            record_type=SourceRecordType.CITY_DIRECTORY,
            description="Dir",
            repository_id=RepositoryID("REP-000001"),
            audit=_audit(),
            enumeration_year=HistoricalYear(1890),
            jurisdiction_raw="Carlisle",
            publication_title_raw="Boyd's",
            entries=(
                DirectoryEntry(
                    entry_urn=SourceURN("URN:SRC:1890:US_PA:DIR208_E1"),
                    name_verbatim="Lehman, John",
                    residential_status=ResidentialStatus.HOUSEHOLDER,
                ),
            ),
        )
    )
    p_dir = tmp_path / "dir.json"
    assert dir_coll.export_file(p_dir) == 1
    assert DirectoryRollCollection().import_file(p_dir) == 1

    tax_coll = TaxAssessmentCollection.from_database(seeded_session)
    tax_coll.add(
        SeptennialCensusRecord(
            source_id=SourceID("00000000-0000-4000-8000-000000000210"),
            source_urn=SourceURN("URN:SRC:1800:US_PA:SEP210"),
            description="Septennial",
            repository_id=RepositoryID("REP-000001"),
            audit=_audit(),
            enumeration_year=HistoricalYear(1800),
            jurisdiction_raw="Carlisle",
            roll_locator_raw="Roll 1",
            taxpayer_name_raw="John Lehman",
        )
    )
    tax_coll.add(
        TaxAssessmentRecord(
            source_id=SourceID("00000000-0000-4000-8000-000000000209"),
            source_urn=SourceURN("URN:SRC:1835:US_PA:TAX209"),
            record_category=SourceRecordCategory.TAX,
            record_type=SourceRecordType.REAL_ESTATE_TAX,
            description="Tax",
            repository_id=RepositoryID("REP-000001"),
            audit=_audit(),
            enumeration_year=HistoricalYear(1835),
            jurisdiction_raw="Carlisle",
            roll_locator_raw="Vol 1",
            taxpayer_name_raw="John Lehman",
            classification=TaxpayerClassification.FREEHOLDER,
        )
    )
    p_tax = tmp_path / "tax.json"
    assert tax_coll.export_file(p_tax) == 2
    assert TaxAssessmentCollection().import_file(p_tax) == 2


# ==============================================================================
# GROUP 6: Integrity & Invariants
# Note: Placeholder group for invariant parity.
# ==============================================================================
