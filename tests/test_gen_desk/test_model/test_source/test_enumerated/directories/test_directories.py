"""Path: tests/test_gen_desk/test_model/test_source/test_enumerated/directories/test_directories.py

Atomized behavioral test suite for DirectoryEntry and DirectoryRollRecord.

Operational Role:
    Verifies city, business, farmers', and civic/voter directory entries,
    duplicate guards, dual-path URN/GUID lookup, immutable replace_entry,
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
from gen_desk.model.atom.id import IndividualID, LocationID, RepositoryID, SourceID
from gen_desk.model.atom.urn import SourceURN
from gen_desk.model.atom.year import HistoricalYear
from gen_desk.model.base.audit import AuditStamp
from gen_desk.model.source.enumerated.directories import (
    DirectoryEntry,
    DirectoryRollRecord,
    ResidentialStatus,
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
def test_directory_roll_dual_lookup_replace_flatten_and_roundtrip(
    valid_source_id: SourceID,
    valid_dir_urn: SourceURN,
    valid_repo_id: RepositoryID,
    valid_audit: AuditStamp,
) -> None:
    """Verify DirectoryEntry creation, lookup, replace_entry, flatten_entries, and JSON."""
    e1_urn = SourceURN("URN:SRC:1925:NH_CONCORD:CITY_DIR_P214_E01")
    e1_guid = SourceID("22222222-2222-4222-8222-222222222222")
    e2_urn = SourceURN("URN:SRC:1925:NH_CONCORD:CITY_DIR_P214_E02")

    entry1 = DirectoryEntry(
        entry_urn=e1_urn,
        entry_id=e1_guid,
        name_verbatim="  Glenn D. Leman  ",
        individual_id=IndividualID("IND-000001"),
        spouse_name_raw="(Sarah)",
        occupation_verbatim="machinist",
        employer_or_business_raw="B&M RR Shops",
        residence_address_raw="42 N. State St.",
        residential_status=ResidentialStatus.HOUSEHOLDER,
        residence_location_id=LocationID("LOC-000042"),
    )
    entry2 = DirectoryEntry(
        entry_urn=e2_urn,
        name_verbatim="Sarah Lehman",
        residential_status=ResidentialStatus.WIDOW,
    )
    assert entry1.name_verbatim == "Glenn D. Leman"
    assert "Glenn D. Leman" in str(entry1)
    assert "DirectoryEntry(" in repr(entry1)
    assert DirectoryEntry.from_json(entry1.to_json()) == entry1
    assert DirectoryEntry.from_dict(
        {"entry_urn": str(e2_urn), "name_verbatim": "Sarah Lehman"}
    ) == DirectoryEntry(entry_urn=e2_urn, name_verbatim="Sarah Lehman")

    roll = DirectoryRollRecord(
        source_id=valid_source_id,
        source_urn=valid_dir_urn,
        record_category=SourceRecordCategory.DIRECTORY,
        record_type=SourceRecordType.CITY_DIRECTORY,
        description="1925 Concord City Directory Page 214",
        repository_id=valid_repo_id,
        audit=valid_audit,
        enumeration_year=HistoricalYear(1925),
        jurisdiction_raw="Concord, NH",
        publication_title_raw="  Concord City Directory 1925  ",
        page_number_raw="214",
        entries=(entry1, entry2),
    )
    assert roll.publication_title_raw == "Concord City Directory 1925"
    assert roll.entry_count == 2
    assert roll.get_entry(e1_urn) is entry1
    assert roll.get_entry(e1_guid) is entry1
    assert roll.require_entry(e2_urn) is entry2
    assert roll.get_entry("") is None
    assert roll.get_entry("URN:SRC:1925:NH_CONCORD:MISSING") is None

    # Immutable replace_entry by URN and by GUID.
    fixed_e1 = dataclasses.replace(entry1, name_verbatim="Glenn D. Lehman")
    updated_roll = roll.replace_entry(fixed_e1)
    assert updated_roll.entries[0].name_verbatim == "Glenn D. Lehman"

    guid_match = DirectoryEntry(
        entry_urn=SourceURN("URN:SRC:1925:NH_CONCORD:CITY_DIR_P214_E01_REV"),
        entry_id=e1_guid,
        name_verbatim="Glenn D. Lehman",
    )
    assert roll.replace_entry(guid_match).entries[0].name_verbatim == "Glenn D. Lehman"

    flat = updated_roll.flatten_entries()
    assert len(flat) == 2
    assert flat[0]["publication_title_raw"] == "Concord City Directory 1925"
    assert flat[0]["name_verbatim"] == "Glenn D. Lehman"

    assert DirectoryRollRecord.from_json(updated_roll.to_json()) == updated_roll


# ==============================================================================
# GROUP 2: Core Logic & Happy Paths
# Note: Guarded evolve(), direct entry pass-through, and Hypothesis properties.
# ==============================================================================


@pytest.mark.unit
def test_directory_roll_evolve_and_direct_deserialization(
    valid_source_id: SourceID,
    valid_dir_urn: SourceURN,
    valid_repo_id: RepositoryID,
    valid_audit: AuditStamp,
) -> None:
    """Verify guarded evolve() record_type/entries coercion and direct entry pass-through."""
    e1 = DirectoryEntry(
        entry_urn=SourceURN("URN:SRC:1925:NH_CONCORD:CITY_DIR_P214_E01"),
        name_verbatim="Glenn Lehman",
    )
    roll = DirectoryRollRecord(
        source_id=valid_source_id,
        source_urn=valid_dir_urn,
        record_category=SourceRecordCategory.DIRECTORY,
        description="Concord Directory",
        repository_id=valid_repo_id,
        audit=valid_audit,
        enumeration_year=HistoricalYear(1925),
        jurisdiction_raw="Concord, NH",
        publication_title_raw="Concord Directory",
        entries=(e1,),
    )

    evolved = roll.evolve(
        record_type="business_directory",
        page_number_raw="215",
        entries=[
            {
                "entry_urn": "URN:SRC:1925:NH_CONCORD:BIZ_DIR_P215_E01",
                "name_verbatim": "Abbott & Colby Hardware",
            }
        ],
    )
    assert evolved is not roll
    assert evolved.record_type is SourceRecordType.BUSINESS_DIRECTORY
    assert evolved.page_number_raw == "215"
    assert evolved.entries[0].name_verbatim == "Abbott & Colby Hardware"

    direct_payload: dict[str, Any] = {
        **roll.to_dict(),
        "entries": [e1],
    }
    assert DirectoryRollRecord.from_dict(direct_payload) == roll


@pytest.mark.unit
@given(name_verbatim=_ST_TRIMMED_TEXT)
def test_directory_entry_hypothesis_roundtrip_and_whitespace_idempotence(
    name_verbatim: str,
) -> None:
    """Verify Hypothesis-generated DirectoryEntry instances round-trip losslessly via JSON."""
    entry = DirectoryEntry(
        entry_urn=SourceURN("URN:SRC:1925:NH_CONCORD:CITY_DIR_P214_E01"),
        name_verbatim=f"  {name_verbatim}  ",
    )
    assert entry.name_verbatim == name_verbatim
    assert DirectoryEntry.from_json(entry.to_json()) == entry


# ==============================================================================
# GROUP 3: Edge Cases & Boundary Conditions
# Note: Lookup/replace misses and duplicate URN/GUID boundary guards.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.regression
def test_directory_roll_lookup_replace_and_duplicate_boundaries(
    valid_source_id: SourceID,
    valid_dir_urn: SourceURN,
    valid_repo_id: RepositoryID,
    valid_audit: AuditStamp,
) -> None:
    """Verify require_entry, replace_entry, and duplicate URN/GUID guards."""
    e1 = DirectoryEntry(
        entry_urn=SourceURN("URN:SRC:1925:NH_CONCORD:CITY_DIR_P214_E01"),
        entry_id=SourceID("22222222-2222-4222-8222-222222222222"),
        name_verbatim="Glenn Lehman",
    )
    roll = DirectoryRollRecord(
        source_id=valid_source_id,
        source_urn=valid_dir_urn,
        record_category=SourceRecordCategory.DIRECTORY,
        description="Concord Directory",
        repository_id=valid_repo_id,
        audit=valid_audit,
        enumeration_year=HistoricalYear(1925),
        jurisdiction_raw="Concord, NH",
        publication_title_raw="Concord Directory",
        entries=(e1,),
    )

    with pytest.raises(ModelFormatError, match="No directory entry matching"):
        roll.require_entry("URN:SRC:1925:NH_CONCORD:MISSING")

    with pytest.raises(ModelFormatError, match="Cannot replace entry"):
        roll.replace_entry(
            DirectoryEntry(
                entry_urn=SourceURN("URN:SRC:1925:NH_CONCORD:CITY_DIR_P214_E99"),
                name_verbatim="Missing",
            )
        )

    dup_urn = DirectoryEntry(entry_urn=e1.entry_urn, name_verbatim="Dup URN")
    with pytest.raises(ModelFormatError, match="Duplicate DirectoryEntry entry_urn"):
        DirectoryRollRecord(
            source_id=valid_source_id,
            source_urn=valid_dir_urn,
            record_category=SourceRecordCategory.DIRECTORY,
            description="Dup URN",
            repository_id=valid_repo_id,
            audit=valid_audit,
            enumeration_year=HistoricalYear(1925),
            jurisdiction_raw="Concord, NH",
            publication_title_raw="Concord Directory",
            entries=(e1, dup_urn),
        )

    dup_guid = DirectoryEntry(
        entry_urn=SourceURN("URN:SRC:1925:NH_CONCORD:CITY_DIR_P214_E02"),
        entry_id=e1.entry_id,
        name_verbatim="Dup GUID",
    )
    with pytest.raises(ModelFormatError, match="Duplicate DirectoryEntry entry_id"):
        DirectoryRollRecord(
            source_id=valid_source_id,
            source_urn=valid_dir_urn,
            record_category=SourceRecordCategory.DIRECTORY,
            description="Dup GUID",
            repository_id=valid_repo_id,
            audit=valid_audit,
            enumeration_year=HistoricalYear(1925),
            jurisdiction_raw="Concord, NH",
            publication_title_raw="Concord Directory",
            entries=(e1, dup_guid),
        )


# ==============================================================================
# GROUP 4: Error Handling & Validation Failures
# Note: Parametrized category, record_type, blank strings, and serde errors.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.regression
def test_directory_entry_validation_and_serde_errors() -> None:
    """Verify DirectoryEntry rejects blank names and malformed dict/JSON payloads."""
    with pytest.raises(ModelFormatError, match="name_verbatim.*cannot be empty"):
        DirectoryEntry(
            entry_urn=SourceURN("URN:SRC:1925:NH_CONCORD:CITY_DIR_P214_E09"),
            name_verbatim="   ",
        )

    with pytest.raises(ModelFormatError, match="DirectoryEntry payload must be a dictionary"):
        DirectoryEntry.from_dict("bad")  # type: ignore[arg-type]

    with pytest.raises(ModelFormatError, match="Failed to parse DirectoryEntry JSON"):
        DirectoryEntry.from_json("{bad")


@pytest.mark.unit
@pytest.mark.regression
@pytest.mark.parametrize(
    ("overrides", "match_pattern"),
    [
        ({"record_category": SourceRecordCategory.CENSUS}, "requires record_category in"),
        ({"record_type": SourceRecordType.POPULATION_SCHEDULE}, "requires record_type in"),
        ({"publication_title_raw": "   "}, "'publication_title_raw' cannot be empty"),
    ],
    ids=["invalid-category", "invalid-record-type", "blank-publication-title"],
)
def test_directory_roll_validation_errors(
    valid_source_id: SourceID,
    valid_dir_urn: SourceURN,
    valid_repo_id: RepositoryID,
    valid_audit: AuditStamp,
    overrides: dict[str, Any],
    match_pattern: str,
) -> None:
    """Verify DirectoryRollRecord rejects invalid category, record_type, and publication title."""
    e1 = DirectoryEntry(
        entry_urn=SourceURN("URN:SRC:1925:NH_CONCORD:CITY_DIR_P214_E01"),
        name_verbatim="Glenn Lehman",
    )
    base_kwargs: dict[str, Any] = {
        "source_id": valid_source_id,
        "source_urn": valid_dir_urn,
        "record_category": SourceRecordCategory.DIRECTORY,
        "description": "Concord Directory",
        "repository_id": valid_repo_id,
        "audit": valid_audit,
        "enumeration_year": HistoricalYear(1925),
        "jurisdiction_raw": "Concord, NH",
        "publication_title_raw": "Concord Directory",
        "entries": (e1,),
    }
    base_kwargs.update(overrides)
    with pytest.raises(ModelFormatError, match=match_pattern):
        DirectoryRollRecord(**base_kwargs)


@pytest.mark.unit
@pytest.mark.regression
def test_directory_roll_from_dict_non_sequence_entries_error(
    valid_source_id: SourceID,
    valid_dir_urn: SourceURN,
    valid_repo_id: RepositoryID,
    valid_audit: AuditStamp,
) -> None:
    """Verify DirectoryRollRecord.from_dict rejects non-list/tuple entries payloads."""
    e1 = DirectoryEntry(
        entry_urn=SourceURN("URN:SRC:1925:NH_CONCORD:CITY_DIR_P214_E01"),
        name_verbatim="Glenn Lehman",
    )
    roll = DirectoryRollRecord(
        source_id=valid_source_id,
        source_urn=valid_dir_urn,
        record_category=SourceRecordCategory.DIRECTORY,
        description="Concord Directory",
        repository_id=valid_repo_id,
        audit=valid_audit,
        enumeration_year=HistoricalYear(1925),
        jurisdiction_raw="Concord, NH",
        publication_title_raw="Concord Directory",
        entries=(e1,),
    )
    bad_payload = roll.to_dict()
    bad_payload["entries"] = "bad"
    with pytest.raises(ModelFormatError, match="'entries' must be a list or tuple"):
        DirectoryRollRecord.from_dict(bad_payload)


# ==============================================================================
# GROUP 6: Integrity & Invariants
# Note: Runtime frozen immutability checks on DirectoryEntry and DirectoryRollRecord.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.integrity
def test_directory_roll_runtime_immutability(
    valid_source_id: SourceID,
    valid_dir_urn: SourceURN,
    valid_repo_id: RepositoryID,
    valid_audit: AuditStamp,
) -> None:
    """Verify DirectoryEntry and DirectoryRollRecord reject runtime attribute mutation."""
    e1 = DirectoryEntry(
        entry_urn=SourceURN("URN:SRC:1925:NH_CONCORD:CITY_DIR_P214_E01"),
        name_verbatim="Glenn Lehman",
    )
    assert_model_frozen_attr(e1, "name_verbatim", "Mutated Name")

    roll = DirectoryRollRecord(
        source_id=valid_source_id,
        source_urn=valid_dir_urn,
        record_category=SourceRecordCategory.DIRECTORY,
        description="Immutability check",
        repository_id=valid_repo_id,
        audit=valid_audit,
        enumeration_year=HistoricalYear(1925),
        jurisdiction_raw="Concord, NH",
        publication_title_raw="Concord Directory",
        entries=(e1,),
    )
    assert_model_frozen_attr(roll, "publication_title_raw", "Mutated Title")
    assert_model_frozen_attr(roll, "source_id", valid_source_id)
