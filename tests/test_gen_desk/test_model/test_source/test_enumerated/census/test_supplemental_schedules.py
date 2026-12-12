"""Path: tests/test_gen_desk/test_model/test_source/test_enumerated/census/test_supplemental_schedules.py

Atomized behavioral test suite for non-population federal census schedules.

Operational Role:
    Verifies Mortality, Agricultural, Manufacturing, Slave, and 1890 Veterans
    census schedule records, entry constraints, statutory year invariants,
    JSON round-trip serialization, and runtime frozen immutability.
"""

from __future__ import annotations

from typing import Any

import pytest
from tests.test_gen_desk.test_model.conftest import assert_model_frozen_attr

from gen_desk.core.enums.sources import SourceRecordCategory
from gen_desk.core.errors import ModelFormatError
from gen_desk.model.atom.id import IndividualID, RepositoryID, SourceID
from gen_desk.model.atom.urn import CensusUrn
from gen_desk.model.atom.year import HistoricalYear
from gen_desk.model.base.audit import AuditStamp
from gen_desk.model.source.enumerated.census.supplemental import (
    AgriculturalScheduleEntry,
    AgriculturalScheduleRecord,
    ManufacturingScheduleEntry,
    ManufacturingScheduleRecord,
    MortalityScheduleEntry,
    MortalityScheduleRecord,
    SlaveScheduleEntry,
    SlaveScheduleRecord,
    Veterans1890Entry,
    Veterans1890ScheduleRecord,
)

__version__ = "1.0.1+build.1"

_SUPPLEMENTAL_SCHEDULE_CASES: list[tuple[type[Any], int, int, Any]] = [
    (
        MortalityScheduleRecord,
        1880,
        1900,
        MortalityScheduleEntry(
            entry_urn=CensusUrn("URN:CENSUS:1880:NH_MERRIMACK:MORT_P02_L07"),
            line_number=7,
            name_verbatim="Samuel Lehman",
            age_raw="68",
            sex_raw="M",
            month_of_death_raw="Feb",
            cause_of_death_raw="Pneumonia",
            attending_physician_raw="Dr. H. M. French",
        ),
    ),
    (
        AgriculturalScheduleRecord,
        1870,
        1900,
        AgriculturalScheduleEntry(
            entry_urn=CensusUrn("URN:CENSUS:1870:NH_MERRIMACK:AGRI_P05_L02"),
            line_number=2,
            name_verbatim="Glenn Lehman",
            tenure_raw="Owner",
            improved_acres=85,
            unimproved_acres=40,
            farm_cash_value_usd=3200,
        ),
    ),
    (
        ManufacturingScheduleRecord,
        1860,
        1900,
        ManufacturingScheduleEntry(
            entry_urn=CensusUrn("URN:CENSUS:1860:NH_MERRIMACK:MFG_P01_L04"),
            line_number=4,
            name_verbatim="Lehman Carriage Works",
            business_or_product_raw="Carriages & Wagons",
            capital_invested_usd=5000,
            male_hands_count=8,
            annual_product_value_usd=12000,
        ),
    ),
    (
        SlaveScheduleRecord,
        1860,
        1870,
        SlaveScheduleEntry(
            entry_urn=CensusUrn("URN:CENSUS:1860:VA_HENRICO:SLV_P10_L01"),
            line_number=1,
            name_verbatim="Unnamed Enslaved Person #1",
            slaveholder_name_raw="Thomas Carter",
            slaveholder_id=IndividualID("IND-000050"),
            age_raw="34",
            sex_raw="M",
            color_raw="B",
        ),
    ),
    (
        Veterans1890ScheduleRecord,
        1890,
        1880,
        Veterans1890Entry(
            entry_urn=CensusUrn("URN:CENSUS:1890:NH_MERRIMACK:VET_ED178_P01_L03"),
            line_number=3,
            name_verbatim="Glenn Lehman",
            rank_raw="Private",
            company_raw="B",
            regiment_or_vessel_raw="2nd NH Infantry",
            enlistment_date_raw="1861-05-20",
            discharge_date_raw="1864-06-21",
            service_length_raw="3 yrs, 1 mo, 1 day",
            post_office_address_raw="Concord, NH",
        ),
    ),
]


# ==============================================================================
# GROUP 1: Smoke & Primary Entrypoints
# Note: Smoke round-trip check for supplemental census schedule instantiation.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.smoke
def test_mortality_schedule_smoke_roundtrip(
    valid_source_id: SourceID,
    valid_repo_id: RepositoryID,
    valid_audit: AuditStamp,
) -> None:
    """Verify MortalityScheduleRecord valid entries and JSON round-trip."""
    entry = MortalityScheduleEntry(
        entry_urn=CensusUrn("URN:CENSUS:1880:NH_MERRIMACK:MORT_P02_L07"),
        line_number=7,
        name_verbatim="Samuel Lehman",
        age_raw="68",
        sex_raw="M",
        month_of_death_raw="Feb",
        cause_of_death_raw="Pneumonia",
        attending_physician_raw="Dr. H. M. French",
    )
    sched = MortalityScheduleRecord(
        source_id=valid_source_id,
        source_urn=CensusUrn("URN:CENSUS:1880:NH_MERRIMACK:MORT_P02"),
        record_category=SourceRecordCategory.CENSUS,
        description="1880 Mortality Schedule",
        repository_id=valid_repo_id,
        audit=valid_audit,
        enumeration_year=HistoricalYear(1880),
        jurisdiction_raw="Concord, NH",
        state="New Hampshire",
        county="Merrimack",
        entries=(entry,),
    )
    assert sched.entries[0].cause_of_death_raw == "Pneumonia"
    assert MortalityScheduleRecord.from_json(sched.to_json()) == sched


# ==============================================================================
# GROUP 2: Core Logic & Happy Paths
# Note: Parametrized valid instantiation and SlaveScheduleEntry whitespace hygiene.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.parametrize(
    ("schedule_cls", "valid_year", "_bad_year", "entry"),
    _SUPPLEMENTAL_SCHEDULE_CASES,
    ids=lambda val: val.__name__ if isinstance(val, type) else str(val),
)
def test_supplemental_schedules_valid_roundtrip_across_all_types(
    valid_source_id: SourceID,
    valid_repo_id: RepositoryID,
    valid_audit: AuditStamp,
    schedule_cls: type[Any],
    valid_year: int,
    _bad_year: int,
    entry: Any,
) -> None:
    """Verify every supplemental schedule instantiates and round-trips via JSON."""
    sched = schedule_cls(
        source_id=valid_source_id,
        source_urn=CensusUrn(f"URN:CENSUS:{valid_year}:NH_MERRIMACK:SUP_P01"),
        record_category=SourceRecordCategory.CENSUS,
        description=f"{valid_year} Supplemental Schedule",
        repository_id=valid_repo_id,
        audit=valid_audit,
        enumeration_year=HistoricalYear(valid_year),
        jurisdiction_raw="Concord, NH",
        state="New Hampshire",
        county="Merrimack",
        entries=(entry,),
    )
    assert sched.entry_count == 1
    assert schedule_cls.from_json(sched.to_json()) == sched


@pytest.mark.unit
def test_slave_schedule_entry_slaveholder_whitespace_normalization() -> None:
    """Verify SlaveScheduleEntry trims padded slaveholder names while keeping clean ones."""
    entry_padded = SlaveScheduleEntry(
        entry_urn=CensusUrn("URN:CENSUS:1860:VA_HENRICO:SLV_P10_L01"),
        line_number=1,
        name_verbatim="Unnamed Enslaved Person #1",
        slaveholder_name_raw="  Thomas Carter  ",
    )
    assert entry_padded.slaveholder_name_raw == "Thomas Carter"

    entry_clean = SlaveScheduleEntry(
        entry_urn=CensusUrn("URN:CENSUS:1860:VA_HENRICO:SLV_P10_L02"),
        line_number=2,
        name_verbatim="Unnamed Enslaved Person #2",
        slaveholder_name_raw="Thomas Carter",
    )
    assert entry_clean.slaveholder_name_raw == "Thomas Carter"


# ==============================================================================
# GROUP 4: Error Handling & Validation Failures
# Note: Parametrized statutory year guards and blank slaveholder_name_raw error.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.regression
@pytest.mark.parametrize(
    ("schedule_cls", "_valid_year", "bad_year", "entry"),
    _SUPPLEMENTAL_SCHEDULE_CASES,
    ids=lambda val: val.__name__ if isinstance(val, type) else str(val),
)
def test_supplemental_schedules_reject_out_of_range_years(
    valid_source_id: SourceID,
    valid_repo_id: RepositoryID,
    valid_audit: AuditStamp,
    schedule_cls: type[Any],
    _valid_year: int,
    bad_year: int,
    entry: Any,
) -> None:
    """Verify every supplemental schedule enforces its statutory year bounds."""
    with pytest.raises(ModelFormatError, match=f"{schedule_cls.__name__} enumeration_year"):
        schedule_cls(
            source_id=valid_source_id,
            source_urn=CensusUrn(f"URN:CENSUS:{bad_year}:NH_MERRIMACK:SUP_P01"),
            record_category=SourceRecordCategory.CENSUS,
            description=f"Invalid {bad_year} year",
            repository_id=valid_repo_id,
            audit=valid_audit,
            enumeration_year=HistoricalYear(bad_year),
            jurisdiction_raw="Concord, NH",
            state="New Hampshire",
            county="Merrimack",
            entries=(entry,),
        )


@pytest.mark.unit
@pytest.mark.regression
def test_slave_schedule_entry_rejects_blank_slaveholder() -> None:
    """Verify SlaveScheduleEntry rejects empty or whitespace-only slaveholder_name_raw."""
    with pytest.raises(ModelFormatError, match="slaveholder_name_raw.*cannot be empty"):
        SlaveScheduleEntry(
            entry_urn=CensusUrn("URN:CENSUS:1860:VA_HENRICO:SLV_P10_L03"),
            line_number=3,
            name_verbatim="Unnamed Enslaved Person #3",
            slaveholder_name_raw="   ",
        )


# ==============================================================================
# GROUP 6: Integrity & Invariants
# Note: Runtime frozen immutability checks on supplemental schedule and entry.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.integrity
def test_supplemental_schedule_runtime_immutability(
    valid_source_id: SourceID,
    valid_repo_id: RepositoryID,
    valid_audit: AuditStamp,
) -> None:
    """Verify supplemental schedule and entry instances reject runtime mutation."""
    entry = Veterans1890Entry(
        entry_urn=CensusUrn("URN:CENSUS:1890:NH_MERRIMACK:VET_ED178_P01_L03"),
        line_number=3,
        name_verbatim="Glenn Lehman",
    )
    assert_model_frozen_attr(entry, "name_verbatim", "Mutated Name")

    sched = Veterans1890ScheduleRecord(
        source_id=valid_source_id,
        source_urn=CensusUrn("URN:CENSUS:1890:NH_MERRIMACK:VET_ED178_P01"),
        record_category=SourceRecordCategory.CENSUS,
        description="1890 Immutability check",
        repository_id=valid_repo_id,
        audit=valid_audit,
        enumeration_year=HistoricalYear(1890),
        jurisdiction_raw="Concord, NH",
        state="New Hampshire",
        county="Merrimack",
        entries=(entry,),
    )
    assert_model_frozen_attr(sched, "state", "Vermont")
    assert_model_frozen_attr(sched, "source_id", valid_source_id)
