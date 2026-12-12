"""Path: tests/test_gen_desk/test_model/test_source/test_orgs/test_orgs_roster.py

Atomized unit, regression, property-based, and invariant tests for
OrganizationRosterEntry and OrganizationRosterRecord.

Operational Role:
    Exercises entry creation, whitespace validation, dict/JSON serialization,
    roster duplicate-detection invariants (entry_urn, entry_id, line_number),
    entry lookup helpers (get_entry, require_entry), guarded evolve() coercion,
    tabular flattening, Hypothesis round-trip invariants, and runtime frozen
    immutability.
"""

from __future__ import annotations

from typing import Any

import pytest
from hypothesis import given
from hypothesis import strategies as st
from tests.test_gen_desk.test_model.conftest import assert_model_frozen_attr

from gen_desk.core.enums.orgs import AffiliationType, MembershipStatus, OrganizationCategory
from gen_desk.core.enums.sources import SourceRecordCategory, SourceRecordType
from gen_desk.core.errors import ModelFormatError
from gen_desk.model.atom.id import IndividualID, LocationID, OrganizationID, RepositoryID, SourceID
from gen_desk.model.atom.urn import SourceURN
from gen_desk.model.atom.year import HistoricalYear
from gen_desk.model.base.audit import AuditStamp
from gen_desk.model.source.orgs import OrganizationRosterEntry, OrganizationRosterRecord

__version__ = "1.0.1+build.1"

_ROSTER_SID = "44444444-4444-4444-8444-444444444444"
_ENTRY_1_SID = "55555555-5555-4555-8555-555555555555"
_ROSTER_URN = "URN:SRC:1900:US_NH_CONCORD:LODGE70-ROSTER"
_ENTRY_1_URN = "URN:SRC:1900:US_NH_CONCORD:LODGE70-ROSTER-L1"
_ENTRY_2_URN = "URN:SRC:1900:US_NH_CONCORD:LODGE70-ROSTER-L2"

_ST_TRIMMED_TEXT = st.text(
    alphabet=st.characters(blacklist_categories=("Cc", "Cs")),
    min_size=1,
    max_size=40,
).filter(lambda s: s == s.strip() and len(s) > 0)


def _make_entries() -> tuple[OrganizationRosterEntry, OrganizationRosterEntry]:
    entry_1 = OrganizationRosterEntry(
        entry_urn=SourceURN(_ENTRY_1_URN),
        entry_id=SourceID(_ENTRY_1_SID),
        line_number=1,
        member_name_verbatim="  Abbott, John H.  ",
        individual_id=IndividualID("IND-000001"),
        affiliation_type=AffiliationType.OFFICER,
        membership_status=MembershipStatus.ACTIVE,
        role_or_title_raw="Worshipful Master",
        degree_or_rank_raw="Master Mason",
        admission_date_raw="1888",
        residence_raw="42 Main St.",
        remarks_raw="Past Master 1899",
    )
    entry_2 = OrganizationRosterEntry(
        entry_urn=SourceURN(_ENTRY_2_URN),
        line_number=2,
        member_name_verbatim="Bean, Samuel W.",
        membership_status=MembershipStatus.DEMITTED,
    )
    return entry_1, entry_2


# ==============================================================================
# GROUP 1: Smoke & Primary Entrypoints
# Note: End-to-end roster entry/record creation, lookup, flattening, and JSON.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.smoke
def test_roster_entry_and_record_smoke_lifecycle(
    golden_audit: AuditStamp,
) -> None:
    """Verify OrganizationRosterEntry and OrganizationRosterRecord lifecycle and flattening."""
    entry_1, entry_2 = _make_entries()

    assert entry_1.member_name_verbatim == "Abbott, John H."
    assert str(entry_1) == f"Line 1: Abbott, John H. ({entry_1.entry_urn})"
    assert "OrganizationRosterEntry(line_number=1" in repr(entry_1)
    assert OrganizationRosterEntry.from_json(entry_1.to_json()) == entry_1

    e2_from_dict = OrganizationRosterEntry.from_dict(
        {
            "entry_urn": _ENTRY_2_URN,
            "entry_id": None,
            "line_number": 2,
            "member_name_verbatim": "Bean, Samuel W.",
            "individual_id": None,
            "membership_status": "DEMITTED",
        }
    )
    assert e2_from_dict == entry_2

    roster = OrganizationRosterRecord(
        source_id=SourceID(_ROSTER_SID),
        source_urn=SourceURN(_ROSTER_URN),
        record_category=SourceRecordCategory.FRATERNAL,
        record_type=SourceRecordType.MEMBERSHIP_ROSTER,
        description="Annual Return of Eureka Lodge No. 70, Concord, NH, 1900.",
        repository_id=RepositoryID("REP-000001"),
        audit=golden_audit,
        enumeration_year=HistoricalYear(1900),
        jurisdiction_raw="Concord, Merrimack County, NH",
        jurisdiction_id=LocationID("LOC-000001"),
        enumerator_or_assessor_raw="William H. Carter, Secretary",
        organization_name_raw="  Eureka Lodge No. 70, F. & A.M.  ",
        org_id=OrganizationID("ORG-000070"),
        org_category=OrganizationCategory.FRATERNAL,
        roster_title="Officers and Members",
        page_number="14",
        entries=(entry_1, entry_2),
    )

    assert roster.organization_name_raw == "Eureka Lodge No. 70, F. & A.M."
    assert roster.entry_count == 2
    assert roster.get_entry("") is None
    assert roster.get_entry(entry_1.entry_urn) == entry_1
    assert roster.get_entry(SourceID(_ENTRY_1_SID)) == entry_1
    assert roster.get_entry("URN:SRC:1900:US_NH_CONCORD:NONEXISTENT") is None
    assert roster.require_entry(entry_2.entry_urn) == entry_2

    rows = roster.flatten_entries()
    assert len(rows) == 2
    assert rows[0]["organization_name_raw"] == "Eureka Lodge No. 70, F. & A.M."
    assert OrganizationRosterRecord.from_json(roster.to_json()) == roster


# ==============================================================================
# GROUP 2: Core Logic & Happy Paths
# Note: Guarded evolve() coercion, direct entry pass-through, and Hypothesis.
# ==============================================================================


@pytest.mark.unit
def test_roster_record_evolve_and_direct_deserialization(
    golden_audit: AuditStamp,
) -> None:
    """Verify guarded evolve() coercion and direct entry pass-through in from_dict."""
    entry_1, _ = _make_entries()
    roster = OrganizationRosterRecord(
        source_id=SourceID(_ROSTER_SID),
        source_urn=SourceURN(_ROSTER_URN),
        record_category=SourceRecordCategory.FRATERNAL,
        description="Annual Return of Eureka Lodge No. 70.",
        repository_id=RepositoryID("REP-000001"),
        audit=golden_audit,
        enumeration_year=HistoricalYear(1900),
        jurisdiction_raw="Concord, NH",
        organization_name_raw="Eureka Lodge No. 70",
        entries=(entry_1,),
    )

    evolved = roster.evolve(
        org_id="ORG-000070",
        org_category="fraternal",
        page_number="15",
        entries=[
            {
                "entry_urn": _ENTRY_2_URN,
                "line_number": 2,
                "member_name_verbatim": "Bean, Samuel W.",
            }
        ],
    )
    assert evolved is not roster
    assert evolved.org_id == OrganizationID("ORG-000070")
    assert evolved.org_category is OrganizationCategory.FRATERNAL
    assert evolved.page_number == "15"
    assert evolved.entries[0].member_name_verbatim == "Bean, Samuel W."

    direct_payload: dict[str, Any] = {
        **roster.to_dict(),
        "entries": [entry_1],
    }
    assert OrganizationRosterRecord.from_dict(direct_payload) == roster


@pytest.mark.unit
@given(member_name=_ST_TRIMMED_TEXT)
def test_roster_entry_hypothesis_roundtrip_and_whitespace_idempotence(
    member_name: str,
) -> None:
    """Verify Hypothesis-generated roster entry names normalize and round-trip via JSON."""
    entry = OrganizationRosterEntry(
        entry_urn=SourceURN(_ENTRY_1_URN),
        line_number=1,
        member_name_verbatim=f"  {member_name}  ",
    )
    assert entry.member_name_verbatim == member_name
    assert OrganizationRosterEntry.from_json(entry.to_json()) == entry


# ==============================================================================
# GROUP 3: Edge Cases & Boundary Conditions
# Note: Lookup misses and duplicate URN/GUID/line_number boundary guards.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.regression
def test_roster_record_lookup_and_duplicate_entry_boundaries(
    golden_audit: AuditStamp,
) -> None:
    """Verify require_entry miss and duplicate entry_urn/entry_id/line_number guards."""
    entry_1, _ = _make_entries()
    roster = OrganizationRosterRecord(
        source_id=SourceID(_ROSTER_SID),
        source_urn=SourceURN(_ROSTER_URN),
        record_category=SourceRecordCategory.FRATERNAL,
        description="Baseline roster",
        repository_id=RepositoryID("REP-000001"),
        audit=golden_audit,
        enumeration_year=HistoricalYear(1900),
        jurisdiction_raw="Concord, NH",
        organization_name_raw="Eureka Lodge No. 70",
        entries=(entry_1,),
    )

    with pytest.raises(ModelFormatError, match="No roster entry matching identifier"):
        roster.require_entry("URN:SRC:1900:US_NH_CONCORD:MISSING")

    with pytest.raises(ModelFormatError, match="Duplicate OrganizationRosterEntry entry_urn"):
        OrganizationRosterRecord(
            source_id=SourceID(_ROSTER_SID),
            source_urn=SourceURN(_ROSTER_URN),
            record_category=SourceRecordCategory.FRATERNAL,
            description="Dup URN",
            repository_id=RepositoryID("REP-000001"),
            audit=golden_audit,
            enumeration_year=HistoricalYear(1900),
            jurisdiction_raw="Concord, NH",
            organization_name_raw="Eureka Lodge No. 70",
            entries=(
                entry_1,
                OrganizationRosterEntry(
                    entry_urn=entry_1.entry_urn,
                    line_number=2,
                    member_name_verbatim="Dup URN",
                ),
            ),
        )

    with pytest.raises(ModelFormatError, match="Duplicate OrganizationRosterEntry entry_id"):
        OrganizationRosterRecord(
            source_id=SourceID(_ROSTER_SID),
            source_urn=SourceURN(_ROSTER_URN),
            record_category=SourceRecordCategory.FRATERNAL,
            description="Dup GUID",
            repository_id=RepositoryID("REP-000001"),
            audit=golden_audit,
            enumeration_year=HistoricalYear(1900),
            jurisdiction_raw="Concord, NH",
            organization_name_raw="Eureka Lodge No. 70",
            entries=(
                entry_1,
                OrganizationRosterEntry(
                    entry_urn=SourceURN(_ENTRY_2_URN),
                    entry_id=entry_1.entry_id,
                    line_number=2,
                    member_name_verbatim="Dup GUID",
                ),
            ),
        )

    with pytest.raises(ModelFormatError, match="Duplicate OrganizationRosterEntry line_number"):
        OrganizationRosterRecord(
            source_id=SourceID(_ROSTER_SID),
            source_urn=SourceURN(_ROSTER_URN),
            record_category=SourceRecordCategory.FRATERNAL,
            description="Dup Line",
            repository_id=RepositoryID("REP-000001"),
            audit=golden_audit,
            enumeration_year=HistoricalYear(1900),
            jurisdiction_raw="Concord, NH",
            organization_name_raw="Eureka Lodge No. 70",
            entries=(
                entry_1,
                OrganizationRosterEntry(
                    entry_urn=SourceURN(_ENTRY_2_URN),
                    line_number=1,
                    member_name_verbatim="Dup Line",
                ),
            ),
        )


# ==============================================================================
# GROUP 4: Error Handling & Validation Failures
# Note: Parametrized category, type, blank strings, and serde error branches.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.regression
def test_roster_entry_validation_and_serde_errors() -> None:
    """Verify OrganizationRosterEntry rejects blank names and malformed dict/JSON payloads."""
    with pytest.raises(ModelFormatError, match="member_name_verbatim.*cannot be empty"):
        OrganizationRosterEntry(
            entry_urn=SourceURN(_ENTRY_1_URN),
            line_number=1,
            member_name_verbatim="   ",
        )

    with pytest.raises(ModelFormatError, match="payload must be a dictionary"):
        OrganizationRosterEntry.from_dict("bad")  # type: ignore[arg-type]

    with pytest.raises(ModelFormatError, match="Failed to parse OrganizationRosterEntry JSON"):
        OrganizationRosterEntry.from_json("{bad")


@pytest.mark.unit
@pytest.mark.regression
@pytest.mark.parametrize(
    ("overrides", "match_pattern"),
    [
        ({"record_category": SourceRecordCategory.VITAL}, "requires record_category in"),
        ({"record_type": SourceRecordType.DEATH_CERTIFICATE}, "requires record_type in"),
        ({"organization_name_raw": "   "}, "organization_name_raw"),
    ],
    ids=["invalid-category", "invalid-record-type", "blank-org-name"],
)
def test_roster_record_validation_errors(
    golden_audit: AuditStamp,
    overrides: dict[str, Any],
    match_pattern: str,
) -> None:
    """Verify OrganizationRosterRecord rejects invalid category, type, and blank org name."""
    entry_1, _ = _make_entries()
    base_kwargs: dict[str, Any] = {
        "source_id": SourceID(_ROSTER_SID),
        "source_urn": SourceURN(_ROSTER_URN),
        "record_category": SourceRecordCategory.FRATERNAL,
        "description": "Validation check",
        "repository_id": RepositoryID("REP-000001"),
        "audit": golden_audit,
        "enumeration_year": HistoricalYear(1900),
        "jurisdiction_raw": "Concord, NH",
        "organization_name_raw": "Eureka Lodge No. 70",
        "entries": (entry_1,),
    }
    base_kwargs.update(overrides)
    with pytest.raises(ModelFormatError, match=match_pattern):
        OrganizationRosterRecord(**base_kwargs)


@pytest.mark.unit
@pytest.mark.regression
def test_roster_record_from_dict_non_sequence_entries_error(
    golden_audit: AuditStamp,
) -> None:
    """Verify OrganizationRosterRecord.from_dict rejects non-list/tuple entries payloads."""
    entry_1, _ = _make_entries()
    roster = OrganizationRosterRecord(
        source_id=SourceID(_ROSTER_SID),
        source_urn=SourceURN(_ROSTER_URN),
        record_category=SourceRecordCategory.FRATERNAL,
        description="Baseline roster",
        repository_id=RepositoryID("REP-000001"),
        audit=golden_audit,
        enumeration_year=HistoricalYear(1900),
        jurisdiction_raw="Concord, NH",
        organization_name_raw="Eureka Lodge No. 70",
        entries=(entry_1,),
    )
    bad_payload = roster.to_dict()
    bad_payload["entries"] = "bad"
    with pytest.raises(ModelFormatError, match="'entries' must be a list or tuple"):
        OrganizationRosterRecord.from_dict(bad_payload)


# ==============================================================================
# GROUP 6: Integrity & Invariants
# Note: Runtime frozen immutability checks on OrganizationRosterEntry/Record.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.integrity
def test_roster_runtime_immutability(
    golden_audit: AuditStamp,
) -> None:
    """Verify OrganizationRosterEntry and OrganizationRosterRecord reject runtime mutation."""
    entry_1, _ = _make_entries()
    assert_model_frozen_attr(entry_1, "member_name_verbatim", "Mutated Member")

    roster = OrganizationRosterRecord(
        source_id=SourceID(_ROSTER_SID),
        source_urn=SourceURN(_ROSTER_URN),
        record_category=SourceRecordCategory.FRATERNAL,
        description="Immutability check",
        repository_id=RepositoryID("REP-000001"),
        audit=golden_audit,
        enumeration_year=HistoricalYear(1900),
        jurisdiction_raw="Concord, NH",
        organization_name_raw="Eureka Lodge No. 70",
        entries=(entry_1,),
    )
    assert_model_frozen_attr(roster, "organization_name_raw", "Mutated Lodge")
    assert_model_frozen_attr(roster, "source_id", SourceID(_ROSTER_SID))
