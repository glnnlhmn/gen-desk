"""Path: tests/test_gen_desk/test_model/test_source/test_orgs/test_orgs_membership.py

Atomized unit, regression, property-based, and invariant tests for OrganizationMembershipRecord.

Operational Role:
    Exercises factory creation, SourceRecord inheritance, category enforcement,
    period date accessors, guarded evolve() coercion, Hypothesis JSON round-trip
    invariants, runtime frozen immutability, and defensive deserialization
    boundaries.
"""

from __future__ import annotations

from typing import Any

import pytest
from hypothesis import given
from hypothesis import strategies as st
from tests.test_gen_desk.test_model.conftest import (
    SAMPLE_MEDIA_UUID_1,
    SAMPLE_SOURCE_UUID_1,
    assert_model_frozen_attr,
)

from gen_desk.core.enums.orgs import AffiliationType, MembershipStatus, OrganizationCategory
from gen_desk.core.enums.sources import SourceRecordCategory, SourceRecordType
from gen_desk.core.errors import ModelFormatError
from gen_desk.model.atom.id import IndividualID, MediaID, OrganizationID, RepositoryID, SourceID
from gen_desk.model.base.association import AssociatedIndividual
from gen_desk.model.base.audit import AuditStamp
from gen_desk.model.base.date import EventDate, TimePeriod
from gen_desk.model.base.tombstone import Tombstone
from gen_desk.model.source.orgs import OrganizationMembershipRecord

__version__ = "1.0.1+build.1"

_SRC_URN = "URN:SRC:1892:US_NH_CONCORD:CHURCH-ROLL-P12"
_SRC_URN_MIN = "URN:SRC:1901:US_NH_CONCORD:LODGE70-ENTRY1"

_ST_TRIMMED_TEXT = st.text(
    alphabet=st.characters(blacklist_categories=("Cc", "Cs")),
    min_size=1,
    max_size=40,
).filter(lambda s: s == s.strip() and len(s) > 0)


# ==============================================================================
# GROUP 1: Smoke & Primary Entrypoints
# Note: End-to-end OrganizationMembershipRecord creation and round-trip smoke.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.smoke
def test_membership_record_smoke_create_and_roundtrip(
    golden_audit: AuditStamp,
    sample_source_tombstone: Tombstone[SourceID],
    sample_source_associated_person: AssociatedIndividual,
) -> None:
    """Verify OrganizationMembershipRecord.create, properties, and dict/JSON serialization."""
    period = TimePeriod(
        start_date=EventDate.create("1892"),
        end_date=EventDate.create("1914"),
    )

    rec = OrganizationMembershipRecord.create(
        source_id=SAMPLE_SOURCE_UUID_1,
        source_urn=_SRC_URN,
        description="Admission of John Doe to First Congregational Church Men's Choir.",
        repository_id="REP-000001",
        individual_id="IND-000001",
        organization_name_raw="  First Congregational Church Men's Choir  ",
        record_category="church",
        record_type="membership_roster",
        org_id="ORG-000050",
        org_category="cultural_arts",
        affiliation_type="officer",
        membership_status="active",
        role_or_title_raw="First Tenor / Choir Secretary",
        degree_or_rank_raw="Senior Member",
        membership_period=period,
        dues_or_contribution_raw="$2.00 annual pew & choir assessment",
        audit=golden_audit,
        media_ids=[SAMPLE_MEDIA_UUID_1],
        associated_people=[sample_source_associated_person],
        tombstone=sample_source_tombstone,
    )

    assert rec.source_id == SourceID(SAMPLE_SOURCE_UUID_1)
    assert rec.record_category is SourceRecordCategory.CHURCH
    assert rec.record_type is SourceRecordType.MEMBERSHIP_ROSTER
    assert rec.individual_id == IndividualID("IND-000001")
    assert rec.organization_name_raw == "First Congregational Church Men's Choir"
    assert rec.org_id == OrganizationID("ORG-000050")
    assert rec.org_category is OrganizationCategory.CULTURAL_ARTS
    assert rec.affiliation_type is AffiliationType.OFFICER
    assert rec.membership_status is MembershipStatus.ACTIVE
    assert rec.date_joined == EventDate.create("1892")
    assert rec.date_ended == EventDate.create("1914")
    assert "First Congregational Church Men's Choir" in str(rec)

    payload = rec.to_dict()
    assert payload["org_id"] == "ORG-000050"
    assert OrganizationMembershipRecord.from_dict(payload) == rec
    assert OrganizationMembershipRecord.from_json(rec.to_json()) == rec


# ==============================================================================
# GROUP 2: Core Logic & Happy Paths
# Note: Minimal round-trip, guarded evolve(), pre-typed payloads, and Hypothesis.
# ==============================================================================


@pytest.mark.unit
def test_membership_record_minimal_evolve_and_direct_objects(
    golden_audit: AuditStamp,
) -> None:
    """Verify minimal round-trip, guarded evolve() coercion, and direct object pass-through."""
    minimal = OrganizationMembershipRecord.create(
        source_id=SourceID(SAMPLE_SOURCE_UUID_1),
        source_urn=_SRC_URN_MIN,
        description="Minimal lodge entry.",
        repository_id=RepositoryID("REP-000001"),
        individual_id=IndividualID("IND-000001"),
        organization_name_raw="Eureka Lodge No. 70",
        audit=golden_audit,
        media_ids=[MediaID(SAMPLE_MEDIA_UUID_1)],
    )
    assert minimal.date_joined is None
    assert minimal.date_ended is None
    assert OrganizationMembershipRecord.from_dict(minimal.to_dict()) == minimal

    evolved = minimal.evolve(
        org_id="ORG-000070",
        membership_status="demitted",
        role_or_title_raw="Past Master",
    )
    assert evolved is not minimal
    assert evolved.org_id == OrganizationID("ORG-000070")
    assert evolved.membership_status is MembershipStatus.DEMITTED
    assert evolved.role_or_title_raw == "Past Master"

    period = TimePeriod(start_date=EventDate.create("1892"), end_date=EventDate.create("1914"))
    direct_payload: dict[str, Any] = {
        **minimal.to_dict(),
        "audit": golden_audit,
        "membership_period": period,
    }
    assert OrganizationMembershipRecord.from_dict(direct_payload).membership_period == period


@pytest.mark.unit
@given(org_name=_ST_TRIMMED_TEXT)
def test_membership_record_hypothesis_roundtrip_and_whitespace_idempotence(
    org_name: str,
) -> None:
    """Verify Hypothesis-generated organization names normalize and round-trip via JSON."""
    rec = OrganizationMembershipRecord.create(
        source_id=SAMPLE_SOURCE_UUID_1,
        source_urn=_SRC_URN_MIN,
        description="Property-based membership record.",
        repository_id="REP-000001",
        individual_id="IND-000001",
        organization_name_raw=f"  {org_name}  ",
    )
    assert rec.organization_name_raw == org_name
    assert OrganizationMembershipRecord.from_json(rec.to_json()) == rec


# ==============================================================================
# GROUP 4: Error Handling & Validation Failures
# Note: Category, blank organization name, and from_dict error branches.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.regression
@pytest.mark.parametrize(
    ("overrides", "match_pattern"),
    [
        ({"record_category": SourceRecordCategory.VITAL}, "requires record_category in"),
        ({"organization_name_raw": "   "}, "organization_name_raw"),
    ],
    ids=["invalid-category", "blank-org-name"],
)
def test_membership_record_create_validation_errors(
    overrides: dict[str, Any],
    match_pattern: str,
) -> None:
    """Verify OrganizationMembershipRecord.create rejects invalid categories and blank names."""
    base_args: dict[str, Any] = {
        "source_id": SAMPLE_SOURCE_UUID_1,
        "source_urn": _SRC_URN_MIN,
        "description": "Validation check",
        "repository_id": "REP-000001",
        "individual_id": "IND-000001",
        "organization_name_raw": "Eureka Lodge No. 70",
    }
    base_args.update(overrides)
    with pytest.raises(ModelFormatError, match=match_pattern):
        OrganizationMembershipRecord.create(**base_args)


@pytest.mark.unit
@pytest.mark.regression
def test_membership_record_from_dict_error_branches(
    golden_audit: AuditStamp,
) -> None:
    """Verify OrganizationMembershipRecord.from_dict rejects non-dicts, missing keys, and bad audits."""
    minimal = OrganizationMembershipRecord.create(
        source_id=SAMPLE_SOURCE_UUID_1,
        source_urn=_SRC_URN_MIN,
        description="Baseline payload",
        repository_id="REP-000001",
        individual_id="IND-000001",
        organization_name_raw="Eureka Lodge No. 70",
        audit=golden_audit,
    )
    base_dict = minimal.to_dict()

    with pytest.raises(ModelFormatError, match="must be a dictionary"):
        OrganizationMembershipRecord.from_dict("bad")  # type: ignore[arg-type]

    with pytest.raises(ModelFormatError, match="requires source_id"):
        OrganizationMembershipRecord.from_dict({"source_id": SAMPLE_SOURCE_UUID_1})

    with pytest.raises(ModelFormatError, match="audit must be an AuditStamp or dictionary"):
        OrganizationMembershipRecord.from_dict({**base_dict, "audit": "bad"})


# ==============================================================================
# GROUP 6: Integrity & Invariants
# Note: Runtime frozen immutability checks on OrganizationMembershipRecord.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.integrity
def test_membership_record_runtime_immutability(
    golden_audit: AuditStamp,
) -> None:
    """Verify OrganizationMembershipRecord rejects runtime attribute mutation on frozen instances."""
    rec = OrganizationMembershipRecord.create(
        source_id=SAMPLE_SOURCE_UUID_1,
        source_urn=_SRC_URN_MIN,
        description="Immutability check",
        repository_id="REP-000001",
        individual_id="IND-000001",
        organization_name_raw="Eureka Lodge No. 70",
        audit=golden_audit,
    )
    assert_model_frozen_attr(rec, "organization_name_raw", "Mutated Lodge")
    assert_model_frozen_attr(rec, "source_id", SourceID(SAMPLE_SOURCE_UUID_1))
