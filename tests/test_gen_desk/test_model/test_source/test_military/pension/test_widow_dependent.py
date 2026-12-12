"""Path: tests/test_gen_desk/test_model/test_source/test_military/pension/test_widow_dependent.py

Atomized behavioral test suite for PensionWidowDependentRecord domain entity.

Operational Role:
    Verifies widow, minor orphan, and dependent parent pension claims, marriage
    chronology invariants, guardian appointments, and child schedules.
"""

from __future__ import annotations

import pytest

from gen_desk.core.enums.sources import SourceRecordCategory
from gen_desk.core.errors import ModelFormatError
from gen_desk.model.atom.id import IndividualID, LocationID, RepositoryID, SourceID
from gen_desk.model.atom.urn import SourceURN
from gen_desk.model.atom.year import HistoricalYear
from gen_desk.model.base.audit import AuditStamp
from gen_desk.model.source.military.pension import (
    PensionClaimantRole,
    PensionPaymentAuthority,
    PensionWidowDependentRecord,
)

__version__ = "1.0.1+build.1"


@pytest.mark.unit
@pytest.mark.smoke
def test_pension_widow_smoke_valid_initialization(
    valid_source_id: SourceID,
    valid_pension_urn: SourceURN,
    valid_repo_id: RepositoryID,
    valid_audit: AuditStamp,
) -> None:
    """Verify minimal valid instantiation of PensionWidowDependentRecord."""
    rec = PensionWidowDependentRecord(
        source_id=valid_source_id,
        source_urn=valid_pension_urn,
        record_category=SourceRecordCategory.MILITARY,
        description="Widow pension claim certificate",
        repository_id=valid_repo_id,
        audit=valid_audit,
        veteran_id=IndividualID("IND-000001"),
        veteran_name_raw="Glenn D. Lehman",
        claimant_id=IndividualID("IND-000002"),
        claimant_name_raw="Martha Lehman",
        claimant_role=PensionClaimantRole.WIDOW,
        payment_authority=PensionPaymentAuthority.US_BUREAU_OF_PENSIONS,
        application_year=HistoricalYear(1895),
        application_number_raw="WO-512.901",
        certificate_number_raw="WC-399.112",
        veteran_death_year=HistoricalYear(1894),
        marriage_year=HistoricalYear(1866),
        minor_children_count=2,
        monthly_allowance_usd=12.0,
    )
    assert rec.claimant_role == PensionClaimantRole.WIDOW
    assert rec.marriage_year == HistoricalYear(1866)
    assert rec.veteran_death_year == HistoricalYear(1894)
    assert rec.minor_children_count == 2


@pytest.mark.unit
def test_pension_minor_orphan_guardian_claim(
    valid_source_id: SourceID,
    valid_pension_urn: SourceURN,
    valid_repo_id: RepositoryID,
    valid_audit: AuditStamp,
) -> None:
    """Verify PensionWidowDependentRecord supports minor orphan guardian claims."""
    guardian_id = IndividualID("IND-000005")
    loc_id = LocationID("LOC-000022")
    rec = PensionWidowDependentRecord(
        source_id=valid_source_id,
        source_urn=valid_pension_urn,
        record_category=SourceRecordCategory.MILITARY,
        description="Minor child pension executed by guardian",
        repository_id=valid_repo_id,
        audit=valid_audit,
        veteran_id=IndividualID("IND-000001"),
        veteran_name_raw="Glenn Lehman",
        claimant_id=IndividualID("IND-000003"),
        claimant_name_raw="Franklin Lehman",
        claimant_role=PensionClaimantRole.MINOR_CHILD,
        payment_authority=PensionPaymentAuthority.US_BUREAU_OF_PENSIONS,
        application_year=HistoricalYear(1896),
        guardian_id=guardian_id,
        guardian_name_raw="Horace Greeley",
        marriage_year=HistoricalYear(1866),
        marriage_location_raw="Concord, NH",
        marriage_location_id=loc_id,
    )
    assert rec.guardian_id == guardian_id
    assert rec.guardian_name_raw == "Horace Greeley"
    assert rec.claimant_role == PensionClaimantRole.MINOR_CHILD


@pytest.mark.unit
def test_pension_remarried_widow_valid_chronology(
    valid_source_id: SourceID,
    valid_pension_urn: SourceURN,
    valid_repo_id: RepositoryID,
    valid_audit: AuditStamp,
) -> None:
    """Verify PensionWidowDependentRecord permits valid remarriage sequence."""
    rec = PensionWidowDependentRecord(
        source_id=valid_source_id,
        source_urn=valid_pension_urn,
        record_category=SourceRecordCategory.MILITARY,
        description="Remarried widow restoration application",
        repository_id=valid_repo_id,
        audit=valid_audit,
        veteran_id=IndividualID("IND-000001"),
        veteran_name_raw="Glenn Lehman",
        claimant_id=IndividualID("IND-000002"),
        claimant_name_raw="Martha Lehman-Smith",
        claimant_role=PensionClaimantRole.REMARRIED_WIDOW,
        payment_authority=PensionPaymentAuthority.US_BUREAU_OF_PENSIONS,
        application_year=HistoricalYear(1901),
        marriage_year=HistoricalYear(1866),
        veteran_death_year=HistoricalYear(1894),
        remarriage_year=HistoricalYear(1898),
    )
    assert rec.claimant_role == PensionClaimantRole.REMARRIED_WIDOW
    assert rec.remarriage_year == HistoricalYear(1898)
    assert rec.marriage_year == HistoricalYear(1866)


@pytest.mark.unit
@pytest.mark.regression
def test_pension_widow_invalid_claimant_role_fails(
    valid_source_id: SourceID,
    valid_pension_urn: SourceURN,
    valid_repo_id: RepositoryID,
    valid_audit: AuditStamp,
) -> None:
    """Verify ModelFormatError raised if claimant_role is VETERAN."""
    with pytest.raises(ModelFormatError, match="requires claimant_role in"):
        PensionWidowDependentRecord(
            source_id=valid_source_id,
            source_urn=valid_pension_urn,
            record_category=SourceRecordCategory.MILITARY,
            description="Veteran filed under widow model",
            repository_id=valid_repo_id,
            audit=valid_audit,
            veteran_id=IndividualID("IND-000001"),
            veteran_name_raw="Glenn Lehman",
            claimant_id=IndividualID("IND-000001"),
            claimant_name_raw="Glenn Lehman",
            claimant_role=PensionClaimantRole.VETERAN,
            payment_authority=PensionPaymentAuthority.US_BUREAU_OF_PENSIONS,
            application_year=HistoricalYear(1895),
        )


@pytest.mark.unit
@pytest.mark.regression
def test_pension_widow_chronology_violations_fail(
    valid_source_id: SourceID,
    valid_pension_urn: SourceURN,
    valid_repo_id: RepositoryID,
    valid_audit: AuditStamp,
) -> None:
    """Verify ModelFormatError raised if death or remarriage precede marriage."""
    with pytest.raises(ModelFormatError, match="cannot precede marriage_year"):
        PensionWidowDependentRecord(
            source_id=valid_source_id,
            source_urn=valid_pension_urn,
            record_category=SourceRecordCategory.MILITARY,
            description="Death before marriage",
            repository_id=valid_repo_id,
            audit=valid_audit,
            veteran_id=IndividualID("IND-000001"),
            veteran_name_raw="Glenn Lehman",
            claimant_id=IndividualID("IND-000002"),
            claimant_name_raw="Martha Lehman",
            claimant_role=PensionClaimantRole.WIDOW,
            payment_authority=PensionPaymentAuthority.US_BUREAU_OF_PENSIONS,
            application_year=HistoricalYear(1895),
            marriage_year=HistoricalYear(1870),
            veteran_death_year=HistoricalYear(1865),
        )

    with pytest.raises(ModelFormatError, match="cannot precede marriage_year"):
        PensionWidowDependentRecord(
            source_id=valid_source_id,
            source_urn=valid_pension_urn,
            record_category=SourceRecordCategory.MILITARY,
            description="Remarriage before marriage",
            repository_id=valid_repo_id,
            audit=valid_audit,
            veteran_id=IndividualID("IND-000001"),
            veteran_name_raw="Glenn Lehman",
            claimant_id=IndividualID("IND-000002"),
            claimant_name_raw="Martha Lehman",
            claimant_role=PensionClaimantRole.REMARRIED_WIDOW,
            payment_authority=PensionPaymentAuthority.US_BUREAU_OF_PENSIONS,
            application_year=HistoricalYear(1895),
            marriage_year=HistoricalYear(1870),
            remarriage_year=HistoricalYear(1868),
        )
