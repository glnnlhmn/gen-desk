"""Path: tests/test_gen_desk/test_model/test_xref/test_individual_organization_xref.py

Comprehensive unit tests for gda.model.xref.individual_organization_xref.IndividualOrganizationXRef.

Operational Role:
    Exercises IndividualOrganizationXRef creation, from_organization() entity
    extraction, OrganizationCategory, AffiliationType, and MembershipStatus enum
    resolution, HistoricalYear start/end temporal bounds and range validation,
    dynamic xref_key and sort_key ordering, dict/JSON round-trip serialization,
    and defensive validation boundaries.
"""

from __future__ import annotations

import pytest
from tests.test_gen_desk.test_model.test_xref.conftest import assert_xref_contract

from gen_desk.core.enums.orgs import (
    AffiliationType,
    MembershipStatus,
    OrganizationCategory,
)
from gen_desk.core.errors import ModelFormatError, ModelPrefixMismatchError, ModelRangeError
from gen_desk.model.atom.id import IndividualID, OrganizationID
from gen_desk.model.atom.year import HistoricalYear
from gen_desk.model.entity import Organization
from gen_desk.model.xref import IndividualOrganizationXRef

__version__ = "1.0.1+build.1"


@pytest.mark.unit
@pytest.mark.smoke
def test_individual_organization_xref_roundtrip_and_ordering(
    sample_individual_id: IndividualID,
) -> None:
    """Verify IndividualOrganizationXRef creation, from_organization, dynamic keys, ordering, and serialization."""
    xref = IndividualOrganizationXRef.create(
        organization_id=" org-000005 ",
        individual_id=" ind-000010 ",
        org_category=" fraternal ",
        affiliation_type=" officer ",
        membership_status=" active ",
        start_year=1875,
        end_year=1880,
    )

    assert_xref_contract(xref, IndividualOrganizationXRef)
    assert xref.organization_id == OrganizationID("ORG-000005")
    assert xref.individual_id == sample_individual_id
    assert xref.org_category is OrganizationCategory.FRATERNAL
    assert xref.affiliation_type is AffiliationType.OFFICER
    assert xref.membership_status is MembershipStatus.ACTIVE
    assert xref.start_year == HistoricalYear(1875)
    assert xref.end_year == HistoricalYear(1880)
    assert xref.xref_key == "ORG-000005::IND-000010::OFFICER"
    assert xref.sort_key == ("ORG-000005", 1875, 1880, "IND-000010", "OFFICER")
    assert (
        str(xref)
        == "IndividualOrganizationXRef [ORG-000005::IND-000010::OFFICER] (FRATERNAL/ACTIVE) [1875-1880]"
    )
    assert "IndividualOrganizationXRef(" in repr(xref)

    # Construct directly from an active Organization entity
    org_entity = Organization.create(
        org_id="ORG-000005",
        name="Eureka Lodge No. 70",
        category=OrganizationCategory.FRATERNAL,
        canonical_urn="urn:gda:org:us:nh:concord:eureka_lodge_70",
    )
    from_org = IndividualOrganizationXRef.from_organization(
        organization=org_entity,
        individual_id=sample_individual_id,
        affiliation_type=AffiliationType.OFFICER,
        membership_status=MembershipStatus.ACTIVE,
        start_year=1875,
        end_year=1880,
    )
    assert from_org == xref

    # Direct typed instances with start_year only and end_year only
    earlier = IndividualOrganizationXRef.create(
        organization_id=OrganizationID("ORG-000005"),
        individual_id=sample_individual_id,
        org_category=OrganizationCategory.FRATERNAL,
        affiliation_type=AffiliationType.MEMBER,
        membership_status=MembershipStatus.ACTIVE,
        start_year=HistoricalYear(1870),
    )
    assert (
        str(earlier)
        == "IndividualOrganizationXRef [ORG-000005::IND-000010::MEMBER] (FRATERNAL/ACTIVE) [1870-?]"
    )

    end_only = IndividualOrganizationXRef.create(
        organization_id=OrganizationID("ORG-000005"),
        individual_id=sample_individual_id,
        org_category=OrganizationCategory.FRATERNAL,
        end_year=HistoricalYear(1890),
    )
    assert (
        str(end_only)
        == "IndividualOrganizationXRef [ORG-000005::IND-000010::MEMBER] (FRATERNAL/ACTIVE) [?-1890]"
    )

    # Undated minimal instance
    undated = IndividualOrganizationXRef.create(
        organization_id="ORG-000005",
        individual_id="IND-000020",
        org_category=OrganizationCategory.RELIGIOUS,
    )
    assert (
        str(undated)
        == "IndividualOrganizationXRef [ORG-000005::IND-000020::MEMBER] (RELIGIOUS/ACTIVE)"
    )
    min_dict = undated.to_dict()
    assert "start_year" not in min_dict
    assert "end_year" not in min_dict
    assert IndividualOrganizationXRef.from_dict(min_dict) == undated

    # Deterministic ordering: earlier (1870) < xref (1875) < end_only (start=9999, end=1890) < undated
    assert earlier < xref < end_only < undated


@pytest.mark.unit
@pytest.mark.integrity
def test_individual_organization_xref_validation_errors() -> None:
    """Verify temporal range, entity status, and format validation error branches."""
    with pytest.raises(ModelPrefixMismatchError, match="expected 'ORG'"):
        IndividualOrganizationXRef.create(
            organization_id="IND-000001",
            individual_id="IND-000001",
            org_category=OrganizationCategory.CIVIC_SERVICE,
        )

    with pytest.raises(ModelPrefixMismatchError, match="expected 'IND'"):
        IndividualOrganizationXRef.create(
            organization_id="ORG-000001",
            individual_id="ORG-000002",
            org_category=OrganizationCategory.CIVIC_SERVICE,
        )

    with pytest.raises(ModelFormatError, match="Invalid OrganizationCategory value"):
        IndividualOrganizationXRef.create(
            organization_id="ORG-000001",
            individual_id="IND-000001",
            org_category="INVALID_CAT",
        )

    with pytest.raises(ModelFormatError, match="Invalid AffiliationType value"):
        IndividualOrganizationXRef.create(
            organization_id="ORG-000001",
            individual_id="IND-000001",
            org_category=OrganizationCategory.CIVIC_SERVICE,
            affiliation_type="INVALID_AFF",
        )

    with pytest.raises(ModelFormatError, match="Invalid MembershipStatus value"):
        IndividualOrganizationXRef.create(
            organization_id="ORG-000001",
            individual_id="IND-000001",
            org_category=OrganizationCategory.CIVIC_SERVICE,
            membership_status="INVALID_STATUS",
        )

    with pytest.raises(ModelRangeError, match="cannot precede start_year"):
        IndividualOrganizationXRef.create(
            organization_id="ORG-000001",
            individual_id="IND-000001",
            org_category=OrganizationCategory.CIVIC_SERVICE,
            start_year=1900,
            end_year=1890,
        )

    with pytest.raises(
        ModelFormatError,
        match="requires 'organization_id', 'individual_id', and 'org_category'",
    ):
        IndividualOrganizationXRef.from_dict({"organization_id": "ORG-000001"})

    with pytest.raises(ModelFormatError, match="requires an Organization entity"):
        IndividualOrganizationXRef.from_organization(
            organization="not-an-org",  # type: ignore[arg-type]
            individual_id="IND-000001",
        )

    deprecated_org = Organization.create(
        org_id="ORG-000001",
        name="Defunct Society",
        category=OrganizationCategory.CIVIC_SERVICE,
        canonical_urn="urn:gda:org:defunct",
    ).deprecate(superseded_by=OrganizationID("ORG-000002"))
    with pytest.raises(ModelFormatError, match="Cannot index deprecated Organization"):
        IndividualOrganizationXRef.from_organization(
            organization=deprecated_org,
            individual_id="IND-000001",
        )
