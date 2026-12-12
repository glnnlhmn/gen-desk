"""Path: tests/test_gen_desk/test_model/test_source/test_military/service/test_enlistment.py

Atomized behavioral test suite for EnlistmentMusterRecord domain entity.

Operational Role:
    Verifies enlistment contracts, muster rolls, CMSR jacket structures,
    term length constraints, bounties, and substitute linkages with 100% coverage.
"""

from __future__ import annotations

import pytest

from gen_desk.core.enums.sources import SourceRecordCategory
from gen_desk.core.errors import ModelFormatError
from gen_desk.model.atom.id import IndividualID, RepositoryID, ServiceRecordID, SourceID
from gen_desk.model.atom.urn import SourceURN
from gen_desk.model.atom.year import HistoricalYear
from gen_desk.model.base.audit import AuditStamp
from gen_desk.model.source.military.service.base import (
    MilitaryBranch,
    SeparationCharacter,
    ServiceComponent,
)
from gen_desk.model.source.military.service.enlistment import (
    EnlistmentMusterRecord,
    MusterRollType,
)

__version__ = "1.0.1+build.1"


@pytest.mark.unit
@pytest.mark.smoke
def test_enlistment_muster_smoke_valid_initialization(
    valid_source_id: SourceID,
    valid_service_urn: SourceURN,
    valid_repo_id: RepositoryID,
    valid_audit: AuditStamp,
    valid_service_record_id: ServiceRecordID,
) -> None:
    """Verify minimal valid instantiation of EnlistmentMusterRecord."""
    rec = EnlistmentMusterRecord(
        source_id=valid_source_id,
        source_urn=valid_service_urn,
        record_category=SourceRecordCategory.MILITARY,
        description="Muster-in roll for Glenn Lehman",
        repository_id=valid_repo_id,
        audit=valid_audit,
        service_record_id=valid_service_record_id,
        veteran_id=IndividualID("IND-000001"),
        veteran_name_raw="Glenn D. Lehman",
        branch=MilitaryBranch.ARMY,
        service_component=ServiceComponent.VOLUNTEER,
        unit_designation_raw="Co. B, 2nd New Hampshire Volunteer Infantry",
        rank_raw="Private",
        enlistment_year=HistoricalYear(1861),
        separation_year=HistoricalYear(1864),
        roll_type=MusterRollType.MUSTER_IN,
    )
    assert rec.roll_type == MusterRollType.MUSTER_IN
    assert rec.enlistment_term_months is None
    assert rec.bounty_paid_usd is None
    assert rec.substitute_for_id is None
    assert "Private" in str(rec)


@pytest.mark.unit
def test_enlistment_muster_full_bounty_and_substitute(
    valid_source_id: SourceID,
    valid_service_urn: SourceURN,
    valid_repo_id: RepositoryID,
    valid_audit: AuditStamp,
    valid_service_record_id: ServiceRecordID,
) -> None:
    """Verify EnlistmentMusterRecord preserves bounty, credit, and substitute data."""
    sub_principal_id = IndividualID("IND-000099")
    rec = EnlistmentMusterRecord(
        source_id=valid_source_id,
        source_urn=valid_service_urn,
        record_category=SourceRecordCategory.MILITARY,
        description="Substitute enlistment roll entry",
        repository_id=valid_repo_id,
        audit=valid_audit,
        service_record_id=valid_service_record_id,
        veteran_id=IndividualID("IND-000001"),
        veteran_name_raw="Glenn Lehman",
        branch=MilitaryBranch.ARMY,
        service_component=ServiceComponent.VOLUNTEER,
        unit_designation_raw="Co. E, 14th New Hampshire Volunteers",
        rank_raw="Private",
        enlistment_year=HistoricalYear(1863),
        separation_year=HistoricalYear(1865),
        separation_character=SeparationCharacter.HONORABLE,
        roll_type=MusterRollType.ENLISTMENT_CONTRACT,
        enlistment_term_months=36,
        muster_officer_raw="Capt. William H. Chaffin",
        bounty_paid_usd=100.0,
        bounty_due_usd=200.0,
        credited_town_or_ward_raw="Concord, Ward 4",
        substitute_for_id=sub_principal_id,
        substitute_for_name_raw="  Ebenezer Sargent  ",
    )
    assert rec.enlistment_term_months == 36
    assert rec.muster_officer_raw == "Capt. William H. Chaffin"
    assert rec.bounty_paid_usd == 100.0
    assert rec.bounty_due_usd == 200.0
    assert rec.credited_town_or_ward_raw == "Concord, Ward 4"
    assert rec.substitute_for_id == sub_principal_id
    assert rec.substitute_for_name_raw == "Ebenezer Sargent"


@pytest.mark.unit
def test_enlistment_muster_substitute_id_only(
    valid_source_id: SourceID,
    valid_service_urn: SourceURN,
    valid_repo_id: RepositoryID,
    valid_audit: AuditStamp,
    valid_service_record_id: ServiceRecordID,
) -> None:
    """Verify EnlistmentMusterRecord handles blank and pre-trimmed substitute names."""
    sub_principal_id = IndividualID("IND-000099")
    rec_blank = EnlistmentMusterRecord(
        source_id=valid_source_id,
        source_urn=valid_service_urn,
        record_category=SourceRecordCategory.MILITARY,
        description="Substitute with resolved ID only",
        repository_id=valid_repo_id,
        audit=valid_audit,
        service_record_id=valid_service_record_id,
        veteran_id=IndividualID("IND-000001"),
        veteran_name_raw="Glenn Lehman",
        branch=MilitaryBranch.ARMY,
        unit_designation_raw="Co. A",
        rank_raw="Private",
        roll_type=MusterRollType.CMSR_JACKET,
        substitute_for_id=sub_principal_id,
        substitute_for_name_raw="   ",
    )
    assert rec_blank.substitute_for_id == sub_principal_id
    assert rec_blank.substitute_for_name_raw is None

    rec_clean = EnlistmentMusterRecord(
        source_id=valid_source_id,
        source_urn=valid_service_urn,
        record_category=SourceRecordCategory.MILITARY,
        description="Substitute with pre-trimmed name",
        repository_id=valid_repo_id,
        audit=valid_audit,
        service_record_id=valid_service_record_id,
        veteran_id=IndividualID("IND-000001"),
        veteran_name_raw="Glenn Lehman",
        branch=MilitaryBranch.ARMY,
        unit_designation_raw="Co. A",
        rank_raw="Private",
        roll_type=MusterRollType.CMSR_JACKET,
        substitute_for_name_raw="Ebenezer Sargent",
    )
    assert rec_clean.substitute_for_id is None
    assert rec_clean.substitute_for_name_raw == "Ebenezer Sargent"


@pytest.mark.unit
@pytest.mark.regression
def test_enlistment_muster_empty_substitute_name_fails(
    valid_source_id: SourceID,
    valid_service_urn: SourceURN,
    valid_repo_id: RepositoryID,
    valid_audit: AuditStamp,
    valid_service_record_id: ServiceRecordID,
) -> None:
    """Verify ModelFormatError raised when substitute name is empty without an ID."""
    with pytest.raises(ModelFormatError, match="requires non-empty substitute_for_name_raw"):
        EnlistmentMusterRecord(
            source_id=valid_source_id,
            source_urn=valid_service_urn,
            record_category=SourceRecordCategory.MILITARY,
            description="Empty substitute name",
            repository_id=valid_repo_id,
            audit=valid_audit,
            service_record_id=valid_service_record_id,
            veteran_id=IndividualID("IND-000001"),
            veteran_name_raw="Glenn Lehman",
            branch=MilitaryBranch.ARMY,
            unit_designation_raw="Co. A",
            rank_raw="Private",
            roll_type=MusterRollType.MUSTER_IN,
            substitute_for_name_raw="   ",
        )
