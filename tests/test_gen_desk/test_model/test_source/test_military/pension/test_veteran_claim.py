"""Path: tests/test_gen_desk/test_model/test_source/test_military/pension/test_veteran_claim.py

Atomized behavioral test suite for PensionVeteranClaimRecord domain entity.

Operational Role:
    Verifies invalid veteran disability claims, monthly allowance metrics,
    disability percentages, and surgeon board evaluations.
"""

from __future__ import annotations

import pytest

from gen_desk.core.enums.sources import SourceRecordCategory
from gen_desk.core.errors import ModelFormatError
from gen_desk.model.atom.id import IndividualID, RepositoryID, SourceID
from gen_desk.model.atom.urn import SourceURN
from gen_desk.model.atom.year import HistoricalYear
from gen_desk.model.base.audit import AuditStamp
from gen_desk.model.source.military.pension import (
    PensionClaimantRole,
    PensionPaymentAuthority,
    PensionVeteranClaimRecord,
)

__version__ = "1.0.1+build.1"


@pytest.mark.unit
@pytest.mark.smoke
def test_pension_veteran_claim_smoke_valid_initialization(
    valid_source_id: SourceID,
    valid_pension_urn: SourceURN,
    valid_repo_id: RepositoryID,
    valid_audit: AuditStamp,
) -> None:
    """Verify minimal valid instantiation of PensionVeteranClaimRecord."""
    rec = PensionVeteranClaimRecord(
        source_id=valid_source_id,
        source_urn=valid_pension_urn,
        record_category=SourceRecordCategory.MILITARY,
        description="Invalid disability pension certificate",
        repository_id=valid_repo_id,
        audit=valid_audit,
        veteran_id=IndividualID("IND-000001"),
        veteran_name_raw="Glenn D. Lehman",
        claimant_id=IndividualID("IND-000001"),
        claimant_name_raw="Glenn D. Lehman",
        claimant_role=PensionClaimantRole.VETERAN,
        payment_authority=PensionPaymentAuthority.US_BUREAU_OF_PENSIONS,
        application_year=HistoricalYear(1885),
        application_number_raw="SO-410.291",
        certificate_number_raw="SC-302.119",
        disability_description_raw="Gunshot wound to left shoulder received at Cold Harbor",
        monthly_allowance_usd=12.0,
        disability_rating_percentage=50,
        examining_surgeon_raw="Dr. Charles P. Bancroft",
    )
    assert rec.claimant_role == PensionClaimantRole.VETERAN
    assert rec.disability_rating_percentage == 50
    assert rec.monthly_allowance_usd == 12.0
    assert rec.examining_surgeon_raw == "Dr. Charles P. Bancroft"
    assert "Cold Harbor" in str(rec.disability_description_raw)


@pytest.mark.unit
@pytest.mark.regression
def test_pension_veteran_claim_invalid_claimant_role_fails(
    valid_source_id: SourceID,
    valid_pension_urn: SourceURN,
    valid_repo_id: RepositoryID,
    valid_audit: AuditStamp,
) -> None:
    """Verify ModelFormatError raised if claimant_role is not VETERAN."""
    with pytest.raises(ModelFormatError, match="requires claimant_role 'VETERAN'"):
        PensionVeteranClaimRecord(
            source_id=valid_source_id,
            source_urn=valid_pension_urn,
            record_category=SourceRecordCategory.MILITARY,
            description="Widow filed under veteran claim",
            repository_id=valid_repo_id,
            audit=valid_audit,
            veteran_id=IndividualID("IND-000001"),
            veteran_name_raw="Glenn Lehman",
            claimant_id=IndividualID("IND-000002"),
            claimant_name_raw="Martha Lehman",
            claimant_role=PensionClaimantRole.WIDOW,
            payment_authority=PensionPaymentAuthority.US_BUREAU_OF_PENSIONS,
            application_year=HistoricalYear(1885),
        )
