"""Path: tests/test_gen_desk/test_model/test_source/test_military/pension/test_bounty_land.py

Atomized behavioral test suite for BountyLandWarrantRecord domain entity.

Operational Role:
    Verifies federal bounty land warrant certificates, acreage allocations,
    statutory Congressional Act references, assignee transfer linkages,
    guarded evolve() coercion, and runtime frozen immutability.
"""

from __future__ import annotations

import pytest
from tests.test_gen_desk.test_model.conftest import assert_model_frozen_attr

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
    BountyLandAct,
    BountyLandWarrantRecord,
    PensionClaimantRole,
)

__version__ = "1.0.1+build.1"


# ==============================================================================
# GROUP 1: Smoke & Primary Entrypoints
# Note: Minimal valid BountyLandWarrantRecord instantiation and formatting.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.smoke
def test_bounty_land_warrant_smoke_valid_initialization(
    valid_source_id: SourceID,
    valid_bounty_urn: SourceURN,
    valid_repo_id: RepositoryID,
    valid_audit: AuditStamp,
) -> None:
    """Verify minimal valid instantiation of BountyLandWarrantRecord."""
    rec = BountyLandWarrantRecord(
        source_id=valid_source_id,
        source_urn=valid_bounty_urn,
        record_category=SourceRecordCategory.MILITARY,
        description="War of 1812 Bounty Land Warrant Certificate",
        repository_id=valid_repo_id,
        audit=valid_audit,
        veteran_id=IndividualID("IND-000001"),
        veteran_name_raw="  Glenn D. Lehman  ",
        warrantee_id=IndividualID("IND-000001"),
        warrantee_name_raw="  Glenn D. Lehman  ",
        claimant_role=PensionClaimantRole.VETERAN,
        bounty_act=BountyLandAct.ACT_OF_1855,
        warrant_number_raw="  BLW-10492  ",
        acreage=160,
        warrant_year=HistoricalYear(1855),
    )
    assert rec.veteran_name_raw == "Glenn D. Lehman"
    assert rec.warrantee_name_raw == "Glenn D. Lehman"
    assert rec.warrant_number_raw == "BLW-10492"
    assert rec.acreage == 160
    assert rec.bounty_act == BountyLandAct.ACT_OF_1855
    assert rec.warrant_year == HistoricalYear(1855)
    assert rec.assignee_id is None
    assert "160 acres" in str(rec)
    assert "Glenn D. Lehman" in str(rec)
    assert "BountyLandWarrantRecord(" in repr(rec)


# ==============================================================================
# GROUP 2: Core Logic & Happy Paths
# Note: Assignee transfers, GLO offices, and guarded evolve() coercion.
# ==============================================================================


@pytest.mark.unit
def test_bounty_land_warrant_full_assignee_and_patent_and_evolve(
    valid_source_id: SourceID,
    valid_bounty_urn: SourceURN,
    valid_repo_id: RepositoryID,
    valid_audit: AuditStamp,
) -> None:
    """Verify BountyLandWarrantRecord assignee transfers, GLO offices, and evolve()."""
    assignee_id = IndividualID("IND-000099")
    loc_id = LocationID("LOC-000044")
    trn_id = TranscriptID("e1a646d3-9c61-4a70-8b14-c48c8b417c8f")
    rec = BountyLandWarrantRecord(
        source_id=valid_source_id,
        source_urn=valid_bounty_urn,
        record_category=SourceRecordCategory.MILITARY,
        description="Assigned warrant located at Fort Des Moines Land Office",
        repository_id=valid_repo_id,
        audit=valid_audit,
        veteran_id=IndividualID("IND-000001"),
        veteran_name_raw="Glenn Lehman",
        warrantee_id=IndividualID("IND-000002"),
        warrantee_name_raw="Martha Lehman",
        claimant_role=PensionClaimantRole.WIDOW,
        bounty_act=BountyLandAct.ACT_OF_1850,
        warrant_number_raw="BLW-55120",
        acreage=80,
        warrant_year=HistoricalYear(1852),
        patent_land_office_raw="Fort Des Moines Land Office, Iowa",
        patent_location_id=loc_id,
        assignee_id=assignee_id,
        assignee_name_raw="  Josiah Bartlett  ",
        transcript_id=trn_id,
    )
    assert rec.assignee_id == assignee_id
    assert rec.assignee_name_raw == "Josiah Bartlett"
    assert rec.patent_land_office_raw == "Fort Des Moines Land Office, Iowa"
    assert rec.patent_location_id == loc_id
    assert rec.transcript_id == trn_id

    evolved = rec.evolve(
        warrant_year=1855,
        bounty_act="ACT_OF_1855",
        acreage=160,
    )
    assert evolved is not rec
    assert evolved.warrant_year == HistoricalYear(1855)
    assert evolved.bounty_act is BountyLandAct.ACT_OF_1855
    assert evolved.acreage == 160


@pytest.mark.unit
def test_bounty_land_warrant_assignee_id_only(
    valid_source_id: SourceID,
    valid_bounty_urn: SourceURN,
    valid_repo_id: RepositoryID,
    valid_audit: AuditStamp,
) -> None:
    """Verify BountyLandWarrantRecord handles blank and pre-trimmed assignee names."""
    assignee_id = IndividualID("IND-000099")
    rec_blank = BountyLandWarrantRecord(
        source_id=valid_source_id,
        source_urn=valid_bounty_urn,
        record_category=SourceRecordCategory.MILITARY,
        description="Assigned warrant with ID only",
        repository_id=valid_repo_id,
        audit=valid_audit,
        veteran_id=IndividualID("IND-000001"),
        veteran_name_raw="Glenn Lehman",
        warrantee_id=IndividualID("IND-000001"),
        warrantee_name_raw="Glenn Lehman",
        claimant_role=PensionClaimantRole.VETERAN,
        bounty_act=BountyLandAct.ACT_OF_1855,
        warrant_number_raw="BLW-10492",
        acreage=160,
        warrant_year=HistoricalYear(1855),
        assignee_id=assignee_id,
        assignee_name_raw="   ",
    )
    assert rec_blank.assignee_id == assignee_id
    assert rec_blank.assignee_name_raw is None

    rec_clean = BountyLandWarrantRecord(
        source_id=valid_source_id,
        source_urn=valid_bounty_urn,
        record_category=SourceRecordCategory.MILITARY,
        description="Assigned warrant with pre-trimmed name",
        repository_id=valid_repo_id,
        audit=valid_audit,
        veteran_id=IndividualID("IND-000001"),
        veteran_name_raw="Glenn Lehman",
        warrantee_id=IndividualID("IND-000001"),
        warrantee_name_raw="Glenn Lehman",
        claimant_role=PensionClaimantRole.VETERAN,
        bounty_act=BountyLandAct.ACT_OF_1855,
        warrant_number_raw="BLW-10492",
        acreage=160,
        warrant_year=HistoricalYear(1855),
        assignee_name_raw="Josiah Bartlett",
    )
    assert rec_clean.assignee_id is None
    assert rec_clean.assignee_name_raw == "Josiah Bartlett"


# ==============================================================================
# GROUP 4: Error Handling & Validation Failures
# Note: Category, required blank strings, and empty assignee coherence errors.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.regression
def test_bounty_land_warrant_invalid_category_fails(
    valid_source_id: SourceID,
    valid_bounty_urn: SourceURN,
    valid_repo_id: RepositoryID,
    valid_audit: AuditStamp,
) -> None:
    """Verify ModelFormatError raised if record_category is not MILITARY."""
    with pytest.raises(ModelFormatError, match="requires category 'MILITARY'"):
        BountyLandWarrantRecord(
            source_id=valid_source_id,
            source_urn=valid_bounty_urn,
            record_category=SourceRecordCategory.CENSUS,
            description="Mismatched category",
            repository_id=valid_repo_id,
            audit=valid_audit,
            veteran_id=IndividualID("IND-000001"),
            veteran_name_raw="Glenn Lehman",
            warrantee_id=IndividualID("IND-000001"),
            warrantee_name_raw="Glenn Lehman",
            claimant_role=PensionClaimantRole.VETERAN,
            bounty_act=BountyLandAct.ACT_OF_1855,
            warrant_number_raw="BLW-10492",
            acreage=160,
            warrant_year=HistoricalYear(1855),
        )


@pytest.mark.unit
@pytest.mark.regression
def test_bounty_land_warrant_empty_strings_fail(
    valid_source_id: SourceID,
    valid_bounty_urn: SourceURN,
    valid_repo_id: RepositoryID,
    valid_audit: AuditStamp,
) -> None:
    """Verify ModelFormatError raised if required raw strings are whitespace."""
    with pytest.raises(ModelFormatError, match="veteran_name_raw.*cannot be empty"):
        BountyLandWarrantRecord(
            source_id=valid_source_id,
            source_urn=valid_bounty_urn,
            record_category=SourceRecordCategory.MILITARY,
            description="Empty veteran name",
            repository_id=valid_repo_id,
            audit=valid_audit,
            veteran_id=IndividualID("IND-000001"),
            veteran_name_raw="   ",
            warrantee_id=IndividualID("IND-000001"),
            warrantee_name_raw="Glenn Lehman",
            claimant_role=PensionClaimantRole.VETERAN,
            bounty_act=BountyLandAct.ACT_OF_1855,
            warrant_number_raw="BLW-10492",
            acreage=160,
            warrant_year=HistoricalYear(1855),
        )

    with pytest.raises(ModelFormatError, match="warrantee_name_raw.*cannot be empty"):
        BountyLandWarrantRecord(
            source_id=valid_source_id,
            source_urn=valid_bounty_urn,
            record_category=SourceRecordCategory.MILITARY,
            description="Empty warrantee name",
            repository_id=valid_repo_id,
            audit=valid_audit,
            veteran_id=IndividualID("IND-000001"),
            veteran_name_raw="Glenn Lehman",
            warrantee_id=IndividualID("IND-000001"),
            warrantee_name_raw="   ",
            claimant_role=PensionClaimantRole.VETERAN,
            bounty_act=BountyLandAct.ACT_OF_1855,
            warrant_number_raw="BLW-10492",
            acreage=160,
            warrant_year=HistoricalYear(1855),
        )

    with pytest.raises(ModelFormatError, match="warrant_number_raw.*cannot be empty"):
        BountyLandWarrantRecord(
            source_id=valid_source_id,
            source_urn=valid_bounty_urn,
            record_category=SourceRecordCategory.MILITARY,
            description="Empty warrant number",
            repository_id=valid_repo_id,
            audit=valid_audit,
            veteran_id=IndividualID("IND-000001"),
            veteran_name_raw="Glenn Lehman",
            warrantee_id=IndividualID("IND-000001"),
            warrantee_name_raw="Glenn Lehman",
            claimant_role=PensionClaimantRole.VETERAN,
            bounty_act=BountyLandAct.ACT_OF_1855,
            warrant_number_raw="   ",
            acreage=160,
            warrant_year=HistoricalYear(1855),
        )


@pytest.mark.unit
@pytest.mark.regression
def test_bounty_land_warrant_empty_assignee_name_fails(
    valid_source_id: SourceID,
    valid_bounty_urn: SourceURN,
    valid_repo_id: RepositoryID,
    valid_audit: AuditStamp,
) -> None:
    """Verify ModelFormatError raised if assignee name is empty without an ID."""
    with pytest.raises(ModelFormatError, match="requires non-empty assignee_name_raw"):
        BountyLandWarrantRecord(
            source_id=valid_source_id,
            source_urn=valid_bounty_urn,
            record_category=SourceRecordCategory.MILITARY,
            description="Whitespace assignee name",
            repository_id=valid_repo_id,
            audit=valid_audit,
            veteran_id=IndividualID("IND-000001"),
            veteran_name_raw="Glenn Lehman",
            warrantee_id=IndividualID("IND-000001"),
            warrantee_name_raw="Glenn Lehman",
            claimant_role=PensionClaimantRole.VETERAN,
            bounty_act=BountyLandAct.ACT_OF_1855,
            warrant_number_raw="BLW-10492",
            acreage=160,
            warrant_year=HistoricalYear(1855),
            assignee_name_raw="   ",
        )


# ==============================================================================
# GROUP 6: Integrity & Invariants
# Note: Runtime frozen immutability check on BountyLandWarrantRecord.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.integrity
def test_bounty_land_warrant_runtime_immutability(
    valid_source_id: SourceID,
    valid_bounty_urn: SourceURN,
    valid_repo_id: RepositoryID,
    valid_audit: AuditStamp,
) -> None:
    """Verify BountyLandWarrantRecord rejects runtime attribute mutation on frozen instances."""
    rec = BountyLandWarrantRecord(
        source_id=valid_source_id,
        source_urn=valid_bounty_urn,
        record_category=SourceRecordCategory.MILITARY,
        description="Immutability check",
        repository_id=valid_repo_id,
        audit=valid_audit,
        veteran_id=IndividualID("IND-000001"),
        veteran_name_raw="Glenn Lehman",
        warrantee_id=IndividualID("IND-000001"),
        warrantee_name_raw="Glenn Lehman",
        claimant_role=PensionClaimantRole.VETERAN,
        bounty_act=BountyLandAct.ACT_OF_1855,
        warrant_number_raw="BLW-10492",
        acreage=160,
        warrant_year=HistoricalYear(1855),
    )
    assert_model_frozen_attr(rec, "acreage", 40)
    assert_model_frozen_attr(rec, "source_id", valid_source_id)
