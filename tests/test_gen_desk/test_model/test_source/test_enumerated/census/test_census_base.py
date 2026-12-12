"""Path: tests/test_gen_desk/test_model/test_source/test_enumerated/census/test_census_base.py

Atomized behavioral test suite for CensusLineEntry and CensusScheduleRecord.

Operational Role:
    Verifies row-level URN/GUID uniqueness, sheet side validation, line_count
    bounds, dual-path get_entry/require_entry lookup, immutable replace_entry,
    guarded evolve() coercion, flatten_entries(), Hypothesis round-trip
    properties, runtime frozen immutability, and dict/JSON serialization.
"""

from __future__ import annotations

import dataclasses
from typing import Any

import pytest
from hypothesis import given
from hypothesis import strategies as st
from tests.test_gen_desk.test_model.conftest import assert_model_frozen_attr

from gen_desk.core.enums.sources import SourceRecordCategory, SourceRecordType
from gen_desk.core.errors import ModelFormatError
from gen_desk.model.atom.id import IndividualID, RepositoryID, SourceID
from gen_desk.model.atom.urn import CensusUrn, SourceURN
from gen_desk.model.atom.year import HistoricalYear
from gen_desk.model.base.audit import AuditStamp
from gen_desk.model.source.enumerated.census.base import CensusLineEntry, CensusScheduleRecord
from gen_desk.model.source.enumerated.census.population import (
    Population1900_1910Entry,
    PopulationSchedule1900_1910,
)

__version__ = "1.0.1+build.1"

_ST_TRIMMED_TEXT = st.text(
    alphabet=st.characters(blacklist_categories=("Cc", "Cs")),
    min_size=1,
    max_size=40,
).filter(lambda s: s == s.strip() and len(s) > 0)


# ==============================================================================
# GROUP 1: Smoke & Primary Entrypoints
# Note: Dual-path lookup, replace_entry, flatten_entries, and round-trip smoke.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.smoke
def test_census_line_entry_dual_lookup_replace_flatten_and_roundtrip(
    valid_source_id: SourceID,
    valid_sheet_urn: CensusUrn,
    valid_repo_id: RepositoryID,
    valid_audit: AuditStamp,
) -> None:
    """Verify CensusLineEntry creation, dual lookup, replace_entry, flatten_entries, and JSON."""
    row1_urn = CensusUrn("URN:CENSUS:1880:NH_MERRIMACK:ED178_S12A_L01")
    row1_guid = SourceID("11111111-1111-4111-8111-111111111111")
    row2_urn = CensusUrn("URN:CENSUS:1880:NH_MERRIMACK:ED178_S12A_L02")

    entry1 = CensusLineEntry(
        entry_urn=row1_urn,
        entry_id=row1_guid,
        line_number=1,
        name_verbatim=" Glenn D. Leman ",
        individual_id=IndividualID("IND-000001"),
        age_raw="35",
        sex_raw="M",
    )
    entry2 = CensusLineEntry(
        entry_urn=row2_urn,
        line_number=2,
        name_verbatim="Sarah Lehman",
        age_raw="32",
        sex_raw="F",
    )
    assert entry1.name_verbatim == "Glenn D. Leman"
    assert "Line 1: Glenn D. Leman" in str(entry1)
    assert "CensusLineEntry(" in repr(entry1)
    assert CensusLineEntry.from_json(entry1.to_json()) == entry1
    assert CensusLineEntry.from_dict(
        {"entry_urn": str(row2_urn), "line_number": 2, "name_verbatim": "Sarah Lehman"}
    ) == CensusLineEntry(entry_urn=row2_urn, line_number=2, name_verbatim="Sarah Lehman")

    schedule = CensusScheduleRecord(
        source_id=valid_source_id,
        source_urn=valid_sheet_urn,
        record_category=SourceRecordCategory.CENSUS,
        record_type=SourceRecordType.POPULATION_SCHEDULE,
        description="1880 Merrimack County Sheet 12A",
        repository_id=valid_repo_id,
        audit=valid_audit,
        enumeration_year=HistoricalYear(1880),
        jurisdiction_raw="Concord, Merrimack County, NH",
        state=" New Hampshire ",
        county=" Merrimack ",
        township_or_ward="Concord Ward 4",
        supervisor_district="1",
        enumeration_district="178",
        sheet_number="12",
        sheet_side="A",
        line_count=40,
        entries=(entry1, entry2),
    )
    assert schedule.state == "New Hampshire"
    assert schedule.county == "Merrimack"
    assert schedule.entry_count == 2

    assert schedule.get_entry(row1_urn) is entry1
    assert schedule.get_entry(str(row2_urn)) is entry2
    assert schedule.require_entry(row2_urn) is entry2
    assert schedule.get_entry(row1_guid) is entry1
    assert schedule.require_entry(str(row1_guid)) is entry1
    assert schedule.get_entry("") is None
    assert schedule.get_entry("URN:CENSUS:1880:NH_MERRIMACK:MISSING") is None

    # Immutable transcription fix via replace_entry (matching by URN and by GUID).
    corrected_entry1 = dataclasses.replace(entry1, name_verbatim="Glenn D. Lehman")
    updated_schedule = schedule.replace_entry(corrected_entry1)
    assert updated_schedule.entries[0].name_verbatim == "Glenn D. Lehman"
    assert schedule.entries[0].name_verbatim == "Glenn D. Leman"

    guid_only_match = CensusLineEntry(
        entry_urn=CensusUrn("URN:CENSUS:1880:NH_MERRIMACK:ED178_S12A_L01_REV"),
        entry_id=row1_guid,
        line_number=1,
        name_verbatim="Glenn D. Lehman",
    )
    assert schedule.replace_entry(guid_only_match).entries[0].name_verbatim == "Glenn D. Lehman"

    flat_rows = updated_schedule.flatten_entries()
    assert len(flat_rows) == 2
    assert flat_rows[0]["enumeration_district"] == "178"
    assert flat_rows[0]["name_verbatim"] == "Glenn D. Lehman"
    assert flat_rows[1]["line_number"] == 2

    assert CensusScheduleRecord.from_json(updated_schedule.to_json()) == updated_schedule


# ==============================================================================
# GROUP 2: Core Logic & Happy Paths
# Note: Guarded evolve(), polymorphic entry class resolution, and Hypothesis.
# ==============================================================================


@pytest.mark.unit
def test_census_schedule_evolve_and_polymorphic_entry_resolution(
    valid_source_id: SourceID,
    valid_sheet_urn: CensusUrn,
    valid_repo_id: RepositoryID,
    valid_audit: AuditStamp,
) -> None:
    """Verify guarded evolve() record_type/entry coercion and _resolve_entry_class() dispatch."""
    row1 = CensusLineEntry(
        entry_urn=CensusUrn("URN:CENSUS:1880:NH_MERRIMACK:ED178_S12A_L01"),
        line_number=1,
        name_verbatim="Glenn Lehman",
    )
    schedule = CensusScheduleRecord(
        source_id=valid_source_id,
        source_urn=valid_sheet_urn,
        record_category=SourceRecordCategory.CENSUS,
        description="1880 Merrimack County Sheet 12A",
        repository_id=valid_repo_id,
        audit=valid_audit,
        enumeration_year=HistoricalYear(1880),
        jurisdiction_raw="Concord, NH",
        state="New Hampshire",
        county="Merrimack",
        entries=(row1,),
    )

    evolved = schedule.evolve(
        record_type="mortality_schedule",
        sheet_side="B",
        entries=[
            {
                "entry_urn": "URN:CENSUS:1880:NH_MERRIMACK:ED178_S12B_L01",
                "line_number": 1,
                "name_verbatim": "Sarah Lehman",
            }
        ],
    )
    assert evolved is not schedule
    assert evolved.record_type is SourceRecordType.MORTALITY_SCHEDULE
    assert evolved.sheet_side == "B"
    assert evolved.entries[0].name_verbatim == "Sarah Lehman"

    direct_payload: dict[str, Any] = {
        **schedule.to_dict(),
        "entries": [row1],
    }
    assert CensusScheduleRecord.from_dict(direct_payload) == schedule

    pop1910 = PopulationSchedule1900_1910(
        source_id=valid_source_id,
        source_urn=CensusUrn("URN:CENSUS:1910:NH_MERRIMACK:ED155_S04A"),
        record_category=SourceRecordCategory.CENSUS,
        description="1910 Schedule",
        repository_id=valid_repo_id,
        audit=valid_audit,
        enumeration_year=HistoricalYear(1910),
        jurisdiction_raw="Concord, NH",
        state="New Hampshire",
        county="Merrimack",
        entries=(
            Population1900_1910Entry(
                entry_urn=CensusUrn("URN:CENSUS:1910:NH_MERRIMACK:ED155_S04A_L01"),
                line_number=1,
                name_verbatim="Glenn Lehman",
                years_married=12,
            ),
        ),
    )
    restored_1910 = PopulationSchedule1900_1910.from_json(pop1910.to_json())
    assert restored_1910 == pop1910
    assert isinstance(restored_1910.entries[0], Population1900_1910Entry)

    class _ParameterizedMixin:
        pass

    class _MixedSchedule(_ParameterizedMixin, CensusScheduleRecord[CensusLineEntry]):
        pass

    class _GenericChild[TEntry: CensusLineEntry](CensusScheduleRecord[TEntry]):
        pass

    assert _MixedSchedule._resolve_entry_class() is CensusLineEntry
    assert _GenericChild._resolve_entry_class() is CensusLineEntry


@pytest.mark.unit
@given(
    line_number=st.integers(min_value=1, max_value=200),
    name_verbatim=_ST_TRIMMED_TEXT,
)
def test_census_line_entry_hypothesis_roundtrip_and_whitespace_idempotence(
    line_number: int,
    name_verbatim: str,
) -> None:
    """Verify Hypothesis-generated CensusLineEntry instances round-trip losslessly via JSON."""
    entry = CensusLineEntry(
        entry_urn=CensusUrn("URN:CENSUS:1880:NH_MERRIMACK:ED178_S12A_L01"),
        line_number=line_number,
        name_verbatim=f" {name_verbatim} ",
    )
    assert entry.name_verbatim == name_verbatim
    assert CensusLineEntry.from_json(entry.to_json()) == entry


# ==============================================================================
# GROUP 3: Edge Cases & Boundary Conditions
# Note: Lookup misses, replace_entry misses, line_count overflow, duplicates.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.regression
def test_census_schedule_lookup_replace_and_duplicate_boundaries(
    valid_source_id: SourceID,
    valid_sheet_urn: CensusUrn,
    valid_repo_id: RepositoryID,
    valid_audit: AuditStamp,
) -> None:
    """Verify require_entry, replace_entry, line_count overflow, and duplicate row guards."""
    row1 = CensusLineEntry(
        entry_urn=CensusUrn("URN:CENSUS:1880:NH_MERRIMACK:ED178_S12A_L01"),
        entry_id=SourceID("11111111-1111-4111-8111-111111111111"),
        line_number=1,
        name_verbatim="Glenn Lehman",
    )
    row2 = CensusLineEntry(
        entry_urn=CensusUrn("URN:CENSUS:1880:NH_MERRIMACK:ED178_S12A_L02"),
        line_number=2,
        name_verbatim="Sarah Lehman",
    )
    base_sched = CensusScheduleRecord(
        source_id=valid_source_id,
        source_urn=valid_sheet_urn,
        record_category=SourceRecordCategory.CENSUS,
        description="Base sheet",
        repository_id=valid_repo_id,
        audit=valid_audit,
        enumeration_year=HistoricalYear(1880),
        jurisdiction_raw="Concord, NH",
        state="New Hampshire",
        county="Merrimack",
        entries=(row1,),
    )

    with pytest.raises(ModelFormatError, match="No census line entry matching"):
        base_sched.require_entry("URN:CENSUS:1880:NH_MERRIMACK:MISSING")

    with pytest.raises(ModelFormatError, match="Cannot replace entry"):
        base_sched.replace_entry(
            CensusLineEntry(
                entry_urn=CensusUrn("URN:CENSUS:1880:NH_MERRIMACK:ED178_S12A_L99"),
                line_number=99,
                name_verbatim="Missing Row",
            )
        )

    # Entry count exceeds declared line_count.
    with pytest.raises(ModelFormatError, match="exceeds declared sheet line_count"):
        CensusScheduleRecord(
            source_id=valid_source_id,
            source_urn=valid_sheet_urn,
            record_category=SourceRecordCategory.CENSUS,
            description="Too many rows",
            repository_id=valid_repo_id,
            audit=valid_audit,
            enumeration_year=HistoricalYear(1880),
            jurisdiction_raw="Concord, NH",
            state="New Hampshire",
            county="Merrimack",
            line_count=1,
            entries=(row1, row2),
        )

    # Duplicate entry_urn, entry_id GUID, and line_number guards.
    with pytest.raises(ModelFormatError, match="Duplicate CensusLineEntry entry_urn"):
        CensusScheduleRecord(
            source_id=valid_source_id,
            source_urn=valid_sheet_urn,
            record_category=SourceRecordCategory.CENSUS,
            description="Dup URN",
            repository_id=valid_repo_id,
            audit=valid_audit,
            enumeration_year=HistoricalYear(1880),
            jurisdiction_raw="Concord, NH",
            state="New Hampshire",
            county="Merrimack",
            entries=(
                row1,
                CensusLineEntry(
                    entry_urn=row1.entry_urn,
                    line_number=2,
                    name_verbatim="Duplicate URN",
                ),
            ),
        )

    with pytest.raises(ModelFormatError, match="Duplicate CensusLineEntry entry_id"):
        CensusScheduleRecord(
            source_id=valid_source_id,
            source_urn=valid_sheet_urn,
            record_category=SourceRecordCategory.CENSUS,
            description="Dup GUID",
            repository_id=valid_repo_id,
            audit=valid_audit,
            enumeration_year=HistoricalYear(1880),
            jurisdiction_raw="Concord, NH",
            state="New Hampshire",
            county="Merrimack",
            entries=(
                row1,
                CensusLineEntry(
                    entry_urn=CensusUrn("URN:CENSUS:1880:NH_MERRIMACK:ED178_S12A_L02"),
                    entry_id=row1.entry_id,
                    line_number=2,
                    name_verbatim="Duplicate GUID",
                ),
            ),
        )

    with pytest.raises(ModelFormatError, match="Duplicate CensusLineEntry line_number"):
        CensusScheduleRecord(
            source_id=valid_source_id,
            source_urn=valid_sheet_urn,
            record_category=SourceRecordCategory.CENSUS,
            description="Dup Line",
            repository_id=valid_repo_id,
            audit=valid_audit,
            enumeration_year=HistoricalYear(1880),
            jurisdiction_raw="Concord, NH",
            state="New Hampshire",
            county="Merrimack",
            entries=(
                row1,
                CensusLineEntry(
                    entry_urn=CensusUrn("URN:CENSUS:1880:NH_MERRIMACK:ED178_S12A_L02"),
                    line_number=1,
                    name_verbatim="Duplicate Line",
                ),
            ),
        )


# ==============================================================================
# GROUP 4: Error Handling & Validation Failures
# Note: Parametrized category, type, URN, state/county, sheet_side, and serde errors.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.regression
def test_census_line_entry_validation_and_serde_errors() -> None:
    """Verify CensusLineEntry rejects blank names and malformed dict/JSON payloads."""
    with pytest.raises(ModelFormatError, match="name_verbatim.*cannot be empty"):
        CensusLineEntry(
            entry_urn=CensusUrn("URN:CENSUS:1880:NH_MERRIMACK:ED178_S12A_L09"),
            line_number=9,
            name_verbatim=" ",
        )

    with pytest.raises(ModelFormatError, match="CensusLineEntry payload must be a dictionary"):
        CensusLineEntry.from_dict("not-a-dict")  # type: ignore[arg-type]

    with pytest.raises(ModelFormatError, match="Failed to parse CensusLineEntry JSON"):
        CensusLineEntry.from_json("{bad-json")


@pytest.mark.unit
@pytest.mark.regression
@pytest.mark.parametrize(
    ("overrides", "match_pattern"),
    [
        ({"record_category": SourceRecordCategory.TAX}, "requires category 'CENSUS'"),
        ({"record_type": SourceRecordType.REAL_ESTATE_TAX}, "requires record_type in"),
        ({"source_urn": SourceURN("URN:SRC:1880:NH_MERRIMACK:DOC_01")}, "must be a CensusUrn"),
        ({"state": " "}, "'state' cannot be empty"),
        ({"county": " "}, "'county' cannot be empty"),
        ({"sheet_side": "C"}, "'sheet_side' must be one of"),
    ],
    ids=[
        "invalid-category",
        "invalid-record-type",
        "non-census-urn",
        "blank-state",
        "blank-county",
        "invalid-sheet-side",
    ],
)
def test_census_schedule_validation_errors(
    valid_source_id: SourceID,
    valid_sheet_urn: CensusUrn,
    valid_repo_id: RepositoryID,
    valid_audit: AuditStamp,
    overrides: dict[str, Any],
    match_pattern: str,
) -> None:
    """Verify CensusScheduleRecord rejects invalid category, type, URN, strings, and sheet_side."""
    row1 = CensusLineEntry(
        entry_urn=CensusUrn("URN:CENSUS:1880:NH_MERRIMACK:ED178_S12A_L01"),
        line_number=1,
        name_verbatim="Glenn Lehman",
    )
    base_kwargs: dict[str, Any] = {
        "source_id": valid_source_id,
        "source_urn": valid_sheet_urn,
        "record_category": SourceRecordCategory.CENSUS,
        "description": "Validation check",
        "repository_id": valid_repo_id,
        "audit": valid_audit,
        "enumeration_year": HistoricalYear(1880),
        "jurisdiction_raw": "Concord, NH",
        "state": "New Hampshire",
        "county": "Merrimack",
        "entries": (row1,),
    }
    base_kwargs.update(overrides)
    with pytest.raises(ModelFormatError, match=match_pattern):
        CensusScheduleRecord(**base_kwargs)


@pytest.mark.unit
@pytest.mark.regression
def test_census_schedule_from_dict_non_sequence_entries_error(
    valid_source_id: SourceID,
    valid_sheet_urn: CensusUrn,
    valid_repo_id: RepositoryID,
    valid_audit: AuditStamp,
) -> None:
    """Verify CensusScheduleRecord.from_dict rejects non-list/tuple entries payloads."""
    row1 = CensusLineEntry(
        entry_urn=CensusUrn("URN:CENSUS:1880:NH_MERRIMACK:ED178_S12A_L01"),
        line_number=1,
        name_verbatim="Glenn Lehman",
    )
    base_sched = CensusScheduleRecord(
        source_id=valid_source_id,
        source_urn=valid_sheet_urn,
        record_category=SourceRecordCategory.CENSUS,
        description="Base sheet",
        repository_id=valid_repo_id,
        audit=valid_audit,
        enumeration_year=HistoricalYear(1880),
        jurisdiction_raw="Concord, NH",
        state="New Hampshire",
        county="Merrimack",
        entries=(row1,),
    )
    bad_payload = base_sched.to_dict()
    bad_payload["entries"] = "not-a-list"
    with pytest.raises(ModelFormatError, match="'entries' must be a list or tuple"):
        CensusScheduleRecord.from_dict(bad_payload)


# ==============================================================================
# GROUP 6: Integrity & Invariants
# Note: Runtime frozen immutability checks on CensusLineEntry and CensusScheduleRecord.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.integrity
def test_census_schedule_runtime_immutability(
    valid_source_id: SourceID,
    valid_sheet_urn: CensusUrn,
    valid_repo_id: RepositoryID,
    valid_audit: AuditStamp,
) -> None:
    """Verify CensusLineEntry and CensusScheduleRecord reject runtime attribute mutation."""
    row1 = CensusLineEntry(
        entry_urn=CensusUrn("URN:CENSUS:1880:NH_MERRIMACK:ED178_S12A_L01"),
        line_number=1,
        name_verbatim="Glenn Lehman",
    )
    assert_model_frozen_attr(row1, "name_verbatim", "Mutated Name")

    sched = CensusScheduleRecord(
        source_id=valid_source_id,
        source_urn=valid_sheet_urn,
        record_category=SourceRecordCategory.CENSUS,
        description="Immutability check",
        repository_id=valid_repo_id,
        audit=valid_audit,
        enumeration_year=HistoricalYear(1880),
        jurisdiction_raw="Concord, NH",
        state="New Hampshire",
        county="Merrimack",
        entries=(row1,),
    )
    assert_model_frozen_attr(sched, "state", "Vermont")
    assert_model_frozen_attr(sched, "source_id", valid_source_id)
