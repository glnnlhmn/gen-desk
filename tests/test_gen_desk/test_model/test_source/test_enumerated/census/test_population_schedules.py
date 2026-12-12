"""Path: tests/test_gen_desk/test_model/test_source/test_enumerated/census/test_population_schedules.py

Atomized behavioral test suite for all decennial U.S. Federal Population Schedules.

Operational Role:
    Verifies valid instantiation, specialized entry columns, decennial
    enumeration year boundaries, JSON round-trip serialization, and runtime
    frozen immutability across 1790-1840, 1850-1870, 1880, 1900-1910, 1920,
    1930, 1940, and 1950 population schedules.
"""

from __future__ import annotations

from typing import Any

import pytest
from tests.test_gen_desk.test_model.conftest import assert_model_frozen_attr

from gen_desk.core.enums.fiscal import CitizenshipStatus, HomeOwnership
from gen_desk.core.enums.sources import SourceRecordCategory
from gen_desk.core.errors import ModelFormatError
from gen_desk.model.atom.id import RepositoryID, SourceID
from gen_desk.model.atom.urn import CensusUrn
from gen_desk.model.atom.year import HistoricalYear
from gen_desk.model.base.audit import AuditStamp
from gen_desk.model.source.enumerated.census.population import (
    HouseholdTallyEntry,
    Population1850_1870Entry,
    Population1880Entry,
    Population1900_1910Entry,
    Population1920Entry,
    Population1930Entry,
    Population1940Entry,
    Population1950Entry,
    PopulationSchedule1790_1840,
    PopulationSchedule1850_1870,
    PopulationSchedule1880,
    PopulationSchedule1900_1910,
    PopulationSchedule1920,
    PopulationSchedule1930,
    PopulationSchedule1940,
    PopulationSchedule1950,
)

__version__ = "1.0.1+build.1"

_POPULATION_SCHEDULE_CASES: list[tuple[type[Any], int, int, Any]] = [
    (
        PopulationSchedule1790_1840,
        1840,
        1850,
        HouseholdTallyEntry(
            entry_urn=CensusUrn("URN:CENSUS:1840:NH_MERRIMACK:P102_L04"),
            line_number=4,
            name_verbatim="Samuel Lehman",
            free_white_males_under_16=2,
            free_white_males_16_and_over=1,
            free_white_females=3,
            total_in_household=6,
            revolutionary_pensioners_count=1,
            age_bracket_tallies={"FWM_30_40": 1},
        ),
    ),
    (
        PopulationSchedule1850_1870,
        1870,
        1880,
        Population1850_1870Entry(
            entry_urn=CensusUrn("URN:CENSUS:1870:NH_MERRIMACK:P014_L11"),
            line_number=11,
            name_verbatim="Glenn Lehman",
            dwelling_number="84",
            family_number="88",
            age_raw="28",
            sex_raw="M",
            color_raw="W",
            occupation_raw="Farmer",
            real_estate_value_usd=2400,
            personal_estate_value_usd=650,
            birthplace_raw="New Hampshire",
            father_foreign_born=False,
            mother_foreign_born=False,
        ),
    ),
    (
        PopulationSchedule1880,
        1880,
        1900,
        Population1880Entry(
            entry_urn=CensusUrn("URN:CENSUS:1880:NH_MERRIMACK:ED178_S12A_L05"),
            line_number=5,
            name_verbatim="Glenn Lehman",
            relationship_to_head_raw="Head",
            marital_status_raw="M",
            birthplace_raw="New Hampshire",
            father_birthplace_raw="Pennsylvania",
            mother_birthplace_raw="New Hampshire",
        ),
    ),
    (
        PopulationSchedule1900_1910,
        1900,
        1920,
        Population1900_1910Entry(
            entry_urn=CensusUrn("URN:CENSUS:1900:NH_MERRIMACK:ED155_S04A_L12"),
            line_number=12,
            name_verbatim="Glenn Lehman",
            birth_month_raw="May",
            birth_year_raw="1864",
            years_married=10,
            citizenship_status=CitizenshipStatus.NATIVE_BORN,
            home_ownership=HomeOwnership.OWNED,
        ),
    ),
    (
        PopulationSchedule1920,
        1920,
        1930,
        Population1920Entry(
            entry_urn=CensusUrn("URN:CENSUS:1920:NH_MERRIMACK:ED082_S07B_L03"),
            line_number=3,
            name_verbatim="Glenn Lehman",
            naturalization_year=1912,
            mother_tongue_raw="English",
        ),
    ),
    (
        PopulationSchedule1930,
        1930,
        1940,
        Population1930Entry(
            entry_urn=CensusUrn("URN:CENSUS:1930:NH_MERRIMACK:ED07_0015_S03A_L18"),
            line_number=18,
            name_verbatim="Glenn Lehman",
            home_value_or_monthly_rent_raw="4500",
            has_radio_set=True,
            age_at_first_marriage=24,
            veteran_war_code_raw="WW",
        ),
    ),
    (
        PopulationSchedule1940,
        1940,
        1950,
        Population1940Entry(
            entry_urn=CensusUrn("URN:CENSUS:1940:NH_MERRIMACK:ED07_0021_S02A_L14"),
            line_number=14,
            name_verbatim="Glenn Lehman",
            highest_grade_completed_raw="H-4",
            residence_1935_raw="Same House",
            weeks_worked_1939=52,
            wage_salary_income_usd=1850,
            is_sample_line=True,
        ),
    ),
    (
        PopulationSchedule1950,
        1950,
        1940,
        Population1950Entry(
            entry_urn=CensusUrn("URN:CENSUS:1950:NH_MERRIMACK:ED07_0030_P05_L09"),
            line_number=9,
            name_verbatim="Glenn Lehman",
            hours_worked_last_week=40,
            is_sample_line=True,
            residence_1949_raw="Same house",
            veteran_service_raw="WWII",
        ),
    ),
]


# ==============================================================================
# GROUP 1: Smoke & Primary Entrypoints
# Note: Smoke round-trip check for decennial population schedule instantiation.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.smoke
def test_population_schedule_1790_1840_smoke_roundtrip(
    valid_source_id: SourceID,
    valid_repo_id: RepositoryID,
    valid_audit: AuditStamp,
) -> None:
    """Verify PopulationSchedule1790_1840 valid tally entries and JSON round-trip."""
    entry = HouseholdTallyEntry(
        entry_urn=CensusUrn("URN:CENSUS:1840:NH_MERRIMACK:P102_L04"),
        line_number=4,
        name_verbatim="Samuel Lehman",
        free_white_males_under_16=2,
        free_white_males_16_and_over=1,
        free_white_females=3,
        total_in_household=6,
        revolutionary_pensioners_count=1,
        age_bracket_tallies={"FWM_30_40": 1},
    )
    sched = PopulationSchedule1790_1840(
        source_id=valid_source_id,
        source_urn=CensusUrn("URN:CENSUS:1840:NH_MERRIMACK:P102"),
        record_category=SourceRecordCategory.CENSUS,
        description="1840 Concord Tally Sheet",
        repository_id=valid_repo_id,
        audit=valid_audit,
        enumeration_year=HistoricalYear(1840),
        jurisdiction_raw="Concord, NH",
        state="New Hampshire",
        county="Merrimack",
        entries=(entry,),
    )
    assert sched.entries[0].revolutionary_pensioners_count == 1
    assert PopulationSchedule1790_1840.from_json(sched.to_json()) == sched


# ==============================================================================
# GROUP 2: Core Logic & Happy Paths
# Note: Parametrized happy-path instantiation and round-trip across all 8 eras.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.parametrize(
    ("schedule_cls", "valid_year", "_bad_year", "entry"),
    _POPULATION_SCHEDULE_CASES,
    ids=lambda val: val.__name__ if isinstance(val, type) else str(val),
)
def test_population_schedules_valid_roundtrip_across_all_eras(
    valid_source_id: SourceID,
    valid_repo_id: RepositoryID,
    valid_audit: AuditStamp,
    schedule_cls: type[Any],
    valid_year: int,
    _bad_year: int,
    entry: Any,
) -> None:
    """Verify every decennial population schedule instantiates and round-trips via JSON."""
    sched = schedule_cls(
        source_id=valid_source_id,
        source_urn=CensusUrn(f"URN:CENSUS:{valid_year}:NH_MERRIMACK:ED01_S01"),
        record_category=SourceRecordCategory.CENSUS,
        description=f"{valid_year} Population Schedule",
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


# ==============================================================================
# GROUP 4: Error Handling & Validation Failures
# Note: Parametrized statutory enumeration_year guards across all 8 eras.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.regression
@pytest.mark.parametrize(
    ("schedule_cls", "_valid_year", "bad_year", "entry"),
    _POPULATION_SCHEDULE_CASES,
    ids=lambda val: val.__name__ if isinstance(val, type) else str(val),
)
def test_population_schedules_reject_out_of_era_years(
    valid_source_id: SourceID,
    valid_repo_id: RepositoryID,
    valid_audit: AuditStamp,
    schedule_cls: type[Any],
    _valid_year: int,
    bad_year: int,
    entry: Any,
) -> None:
    """Verify every decennial population schedule enforces its statutory year bounds."""
    with pytest.raises(ModelFormatError, match=f"{schedule_cls.__name__} enumeration_year"):
        schedule_cls(
            source_id=valid_source_id,
            source_urn=CensusUrn(f"URN:CENSUS:{bad_year}:NH_MERRIMACK:ED01_S01"),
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


# ==============================================================================
# GROUP 6: Integrity & Invariants
# Note: Runtime frozen immutability check on population schedule and entry.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.integrity
def test_population_schedule_runtime_immutability(
    valid_source_id: SourceID,
    valid_repo_id: RepositoryID,
    valid_audit: AuditStamp,
) -> None:
    """Verify population schedule and entry instances reject runtime mutation."""
    entry = Population1950Entry(
        entry_urn=CensusUrn("URN:CENSUS:1950:NH_MERRIMACK:ED07_0030_P05_L09"),
        line_number=9,
        name_verbatim="Glenn Lehman",
    )
    assert_model_frozen_attr(entry, "name_verbatim", "Mutated Name")

    sched = PopulationSchedule1950(
        source_id=valid_source_id,
        source_urn=CensusUrn("URN:CENSUS:1950:NH_MERRIMACK:ED07_0030_P05"),
        record_category=SourceRecordCategory.CENSUS,
        description="1950 Immutability check",
        repository_id=valid_repo_id,
        audit=valid_audit,
        enumeration_year=HistoricalYear(1950),
        jurisdiction_raw="Concord, NH",
        state="New Hampshire",
        county="Merrimack",
        entries=(entry,),
    )
    assert_model_frozen_attr(sched, "state", "Vermont")
    assert_model_frozen_attr(sched, "source_id", valid_source_id)
