"""Path: tests/test_gen_desk/test_model/test_source/test_military/pension/test_pension_base.py

Atomized behavioral test suite for MilitaryPensionRecord domain entity.

Operational Role:
    Verifies pension record instantiation invariants, claimant roles, certificate
    numbers, and identity consistency between veteran and claimant with 100% coverage.
"""

from __future__ import annotations

import pytest

from gen_desk.core.enums.sources import SourceRecordCategory
from gen_desk.core.errors import ModelFormatError
from gen_desk.model.atom.id import (
    IndividualID,
    LocationID,
    RepositoryID,
    SourceID,
    TranscriptID,
)
from gen_desk.model.atom.urn import SourceURN
from gen_desk.model.atom.year import HistoricalYear
from gen_desk.model.base.audit import AuditStamp
from gen_desk.model.source.military.pension import (
    MilitaryPensionRecord,
    PensionClaimantRole,
    PensionPaymentAuthority,
)

__version__ = "1.0.1+build.1"


@pytest.mark.unit
@pytest.mark.smoke
def test_military_pension_smoke_valid_initialization(
    valid_source_id: SourceID,
    valid_pension_urn: SourceURN,
    valid_repo_id: RepositoryID,
    valid_audit: AuditStamp,
) -> None:
    """Verify minimal valid instantiation of MilitaryPensionRecord."""
    rec = MilitaryPensionRecord(
        source_id=valid_source_id,
        source_urn=valid_pension_urn,
        record_category=SourceRecordCategory.MILITARY,
        description="Civil War Invalid Pension Declaration for Glenn Lehman",
        repository_id=valid_repo_id,
        audit=valid_audit,
        veteran_id=IndividualID("IND-000001"),
        veteran_name_raw="  Glenn D. Lehman  ",
        claimant_id=IndividualID("IND-000001"),
        claimant_name_raw="  Glenn D. Lehman  ",
        claimant_role=PensionClaimantRole.VETERAN,
        payment_authority=PensionPaymentAuthority.US_BUREAU_OF_PENSIONS,
        application_year=HistoricalYear(1890),
        application_number_raw="SO-982.102",
        certificate_number_raw="SC-741.002",
    )
    assert rec.veteran_id == IndividualID("IND-000001")
    assert rec.claimant_id == IndividualID("IND-000001")
    assert rec.veteran_name_raw == "Glenn D. Lehman"
    assert rec.claimant_name_raw == "Glenn D. Lehman"
    assert rec.claimant_role == PensionClaimantRole.VETERAN
    assert rec.payment_authority == PensionPaymentAuthority.US_BUREAU_OF_PENSIONS
    assert rec.application_year == HistoricalYear(1890)
    assert rec.application_number_raw == "SO-982.102"
    assert rec.certificate_number_raw == "SC-741.002"
    assert "Glenn D. Lehman" in str(rec)
    assert "SC-741.002" in str(rec)
    assert "MilitaryPensionRecord(" in repr(rec)


@pytest.mark.unit
def test_military_pension_full_attributes_widow_claim(
    valid_source_id: SourceID,
    valid_pension_urn: SourceURN,
    valid_repo_id: RepositoryID,
    valid_audit: AuditStamp,
) -> None:
    """Verify MilitaryPensionRecord allows distinct claimant and optional metadata."""
    loc_id = LocationID("LOC-000012")
    trn_id = TranscriptID("e1a646d3-9c61-4a70-8b14-c48c8b417c8f")
    rec = MilitaryPensionRecord(
        source_id=valid_source_id,
        source_urn=valid_pension_urn,
        record_category=SourceRecordCategory.MILITARY,
        description="Widow pension claim file",
        repository_id=valid_repo_id,
        audit=valid_audit,
        veteran_id=IndividualID("IND-000001"),
        veteran_name_raw="Glenn Lehman",
        claimant_id=IndividualID("IND-000002"),
        claimant_name_raw="Martha Lehman",
        claimant_role=PensionClaimantRole.WIDOW,
        payment_authority=PensionPaymentAuthority.US_BUREAU_OF_PENSIONS,
        application_year=HistoricalYear(1898),
        application_number_raw="WO-412.301",
        law_or_act_raw="Act of June 27, 1890",
        service_unit_raw="Co. E, 1st NH Heavy Artillery",
        application_location_raw="Concord, Merrimack Co., NH",
        application_location_id=loc_id,
        transcript_id=trn_id,
    )
    assert rec.claimant_id == IndividualID("IND-000002")
    assert rec.claimant_name_raw == "Martha Lehman"
    assert rec.service_unit_raw == "Co. E, 1st NH Heavy Artillery"
    assert rec.application_location_id == loc_id
    assert rec.transcript_id == trn_id


@pytest.mark.unit
@pytest.mark.regression
def test_military_pension_invalid_category_fails(
    valid_source_id: SourceID,
    valid_pension_urn: SourceURN,
    valid_repo_id: RepositoryID,
    valid_audit: AuditStamp,
) -> None:
    """Verify ModelFormatError raised if record_category is not MILITARY."""
    with pytest.raises(ModelFormatError, match="requires category 'MILITARY'"):
        MilitaryPensionRecord(
            source_id=valid_source_id,
            source_urn=valid_pension_urn,
            record_category=SourceRecordCategory.CENSUS,
            description="Mismatched category",
            repository_id=valid_repo_id,
            audit=valid_audit,
            veteran_id=IndividualID("IND-000001"),
            veteran_name_raw="Glenn Lehman",
            claimant_id=IndividualID("IND-000001"),
            claimant_name_raw="Glenn Lehman",
            claimant_role=PensionClaimantRole.VETERAN,
            payment_authority=PensionPaymentAuthority.US_BUREAU_OF_PENSIONS,
            application_year=HistoricalYear(1890),
        )


@pytest.mark.unit
@pytest.mark.regression
def test_military_pension_veteran_role_mismatched_id_fails(
    valid_source_id: SourceID,
    valid_pension_urn: SourceURN,
    valid_repo_id: RepositoryID,
    valid_audit: AuditStamp,
) -> None:
    """Verify ModelFormatError raised if claimant_role is VETERAN but IDs differ."""
    with pytest.raises(ModelFormatError, match="must equal veteran_id"):
        MilitaryPensionRecord(
            source_id=valid_source_id,
            source_urn=valid_pension_urn,
            record_category=SourceRecordCategory.MILITARY,
            description="Mismatched veteran claimant",
            repository_id=valid_repo_id,
            audit=valid_audit,
            veteran_id=IndividualID("IND-000001"),
            veteran_name_raw="Glenn Lehman",
            claimant_id=IndividualID("IND-000002"),
            claimant_name_raw="Glenn Lehman",
            claimant_role=PensionClaimantRole.VETERAN,
            payment_authority=PensionPaymentAuthority.US_BUREAU_OF_PENSIONS,
            application_year=HistoricalYear(1890),
        )


@pytest.mark.unit
@pytest.mark.regression
def test_military_pension_empty_names_fail(
    valid_source_id: SourceID,
    valid_pension_urn: SourceURN,
    valid_repo_id: RepositoryID,
    valid_audit: AuditStamp,
) -> None:
    """Verify ModelFormatError raised if raw names are empty or whitespace."""
    with pytest.raises(ModelFormatError, match="veteran_name_raw.*cannot be empty"):
        MilitaryPensionRecord(
            source_id=valid_source_id,
            source_urn=valid_pension_urn,
            record_category=SourceRecordCategory.MILITARY,
            description="Empty veteran name",
            repository_id=valid_repo_id,
            audit=valid_audit,
            veteran_id=IndividualID("IND-000001"),
            veteran_name_raw="   ",
            claimant_id=IndividualID("IND-000001"),
            claimant_name_raw="Glenn Lehman",
            claimant_role=PensionClaimantRole.VETERAN,
            payment_authority=PensionPaymentAuthority.US_BUREAU_OF_PENSIONS,
            application_year=HistoricalYear(1890),
        )

    with pytest.raises(ModelFormatError, match="claimant_name_raw.*cannot be empty"):
        MilitaryPensionRecord(
            source_id=valid_source_id,
            source_urn=valid_pension_urn,
            record_category=SourceRecordCategory.MILITARY,
            description="Empty claimant name",
            repository_id=valid_repo_id,
            audit=valid_audit,
            veteran_id=IndividualID("IND-000001"),
            veteran_name_raw="Glenn Lehman",
            claimant_id=IndividualID("IND-000001"),
            claimant_name_raw="   ",
            claimant_role=PensionClaimantRole.VETERAN,
            payment_authority=PensionPaymentAuthority.US_BUREAU_OF_PENSIONS,
            application_year=HistoricalYear(1890),
        )
