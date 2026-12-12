"""Path: tests/test_gen_desk/test_model/test_source/test_military/awards/test_award_base.py

Atomized behavioral test suite for MilitaryAwardRecord domain entity.

Operational Role:
    Verifies military awards, valor medals, general orders, citation narratives,
    posthumous indicators, string hygiene, guarded evolve() coercion,
    chronological action invariants, and runtime frozen immutability with 100%
    statement and branch coverage.
"""

from __future__ import annotations

import pytest
from tests.test_gen_desk.conftest import INVALID_BOOL_VALUES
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
from gen_desk.model.source.military.awards import (
    AwardScope,
    MilitaryAwardRecord,
    MilitaryAwardTier,
)
from gen_desk.model.source.military.service import MilitaryBranch

__version__ = "1.0.1+build.1"


# ==============================================================================
# GROUP 1: Smoke & Primary Entrypoints
# Note: Minimal valid MilitaryAwardRecord instantiation and string formatting.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.smoke
def test_military_award_smoke_valid_initialization(
    valid_source_id: SourceID,
    valid_award_urn: SourceURN,
    valid_repo_id: RepositoryID,
    valid_audit: AuditStamp,
) -> None:
    """Verify minimal valid instantiation of MilitaryAwardRecord."""
    rec = MilitaryAwardRecord(
        source_id=valid_source_id,
        source_urn=valid_award_urn,
        record_category=SourceRecordCategory.MILITARY,
        description="WWII Silver Star Award Citation",
        repository_id=valid_repo_id,
        audit=valid_audit,
        recipient_id=IndividualID("IND-000001"),
        recipient_name_raw="  Glenn D. Lehman  ",
        award_name_raw="  Silver Star  ",
        branch=MilitaryBranch.ARMY,
        award_tier=MilitaryAwardTier.SILVER_STAR,
        award_scope=AwardScope.VALOR_IN_COMBAT,
        award_year=HistoricalYear(1945),
    )
    assert rec.recipient_id == IndividualID("IND-000001")
    assert rec.recipient_name_raw == "Glenn D. Lehman"
    assert rec.award_name_raw == "Silver Star"
    assert rec.award_tier == MilitaryAwardTier.SILVER_STAR
    assert rec.award_scope == AwardScope.VALOR_IN_COMBAT
    assert rec.award_year == HistoricalYear(1945)
    assert rec.action_year is None
    assert rec.is_posthumous is False
    assert "Silver Star" in str(rec)
    assert "1945" in str(rec)
    assert "MilitaryAwardRecord(" in repr(rec)


# ==============================================================================
# GROUP 2: Core Logic & Happy Paths
# Note: Full attributes, equal years, and guarded evolve() coercion branches.
# ==============================================================================


@pytest.mark.unit
def test_military_award_full_attributes_and_posthumous(
    valid_source_id: SourceID,
    valid_award_urn: SourceURN,
    valid_repo_id: RepositoryID,
    valid_audit: AuditStamp,
) -> None:
    """Verify MilitaryAwardRecord preserves general orders, posthumous flag, and location."""
    loc_id = LocationID("LOC-000155")
    trn_id = TranscriptID("e1a646d3-9c61-4a70-8b14-c48c8b417c8f")
    rec = MilitaryAwardRecord(
        source_id=valid_source_id,
        source_urn=valid_award_urn,
        record_category=SourceRecordCategory.MILITARY,
        description="Medal of Honor General Order Citation",
        repository_id=valid_repo_id,
        audit=valid_audit,
        recipient_id=IndividualID("IND-000001"),
        recipient_name_raw="Glenn Lehman",
        award_name_raw="Medal of Honor",
        branch=MilitaryBranch.ARMY,
        award_tier=MilitaryAwardTier.MEDAL_OF_HONOR,
        award_scope=AwardScope.VALOR_IN_COMBAT,
        award_year=HistoricalYear(1946),
        action_year=HistoricalYear(1944),
        general_order_raw="  War Department General Orders No. 71  ",
        issuing_authority_raw="  Headquarters, First United States Army  ",
        is_posthumous=True,
        action_location_raw="  St. Lo, Normandy, France  ",
        action_location_id=loc_id,
        transcript_id=trn_id,
    )
    assert rec.action_year == HistoricalYear(1944)
    assert rec.general_order_raw == "War Department General Orders No. 71"
    assert rec.issuing_authority_raw == "Headquarters, First United States Army"
    assert rec.is_posthumous is True
    assert rec.action_location_raw == "St. Lo, Normandy, France"
    assert rec.action_location_id == loc_id
    assert rec.transcript_id == trn_id
    assert "(Posthumous)" in str(rec)


@pytest.mark.unit
def test_military_award_same_action_and_award_year_and_evolve(
    valid_source_id: SourceID,
    valid_award_urn: SourceURN,
    valid_repo_id: RepositoryID,
    valid_audit: AuditStamp,
) -> None:
    """Verify pre-trimmed strings, equal years, and guarded evolve() coercion."""
    rec = MilitaryAwardRecord(
        source_id=valid_source_id,
        source_urn=valid_award_urn,
        record_category=SourceRecordCategory.MILITARY,
        description="Immediate Purple Heart presentation",
        repository_id=valid_repo_id,
        audit=valid_audit,
        recipient_id=IndividualID("IND-000001"),
        recipient_name_raw="Glenn Lehman",
        award_name_raw="Purple Heart",
        branch=MilitaryBranch.ARMY,
        award_tier=MilitaryAwardTier.PURPLE_HEART,
        award_scope=AwardScope.WOUND_IN_ACTION,
        award_year=HistoricalYear(1944),
        action_year=HistoricalYear(1944),
        general_order_raw="GO No. 12",
        issuing_authority_raw="HQ 1st Infantry Division",
        action_location_raw="Normandy, France",
    )
    assert rec.action_year == rec.award_year
    assert rec.general_order_raw == "GO No. 12"
    assert rec.issuing_authority_raw == "HQ 1st Infantry Division"
    assert rec.action_location_raw == "Normandy, France"

    # Guarded evolve() coerces int years, enums, optional None, and HistoricalYear pass-through.
    evolved = rec.evolve(
        award_year=1945,
        action_year=1944,
        award_tier="bronze_star",
        is_posthumous=True,
    )
    assert evolved is not rec
    assert evolved.award_year == HistoricalYear(1945)
    assert evolved.action_year == HistoricalYear(1944)
    assert evolved.award_tier is MilitaryAwardTier.BRONZE_STAR
    assert evolved.is_posthumous is True

    cleared = evolved.evolve(
        award_year=HistoricalYear(1946),
        action_year=None,
    )
    assert cleared.award_year == HistoricalYear(1946)
    assert cleared.action_year is None


# ==============================================================================
# GROUP 4: Error Handling & Validation Failures
# Note: Category, chronology, blank strings, and bool-as-int year rejection.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.regression
@pytest.mark.parametrize("bad_bool", INVALID_BOOL_VALUES, ids=["true", "false"])
def test_military_award_evolve_rejects_bool_as_year(
    valid_source_id: SourceID,
    valid_award_urn: SourceURN,
    valid_repo_id: RepositoryID,
    valid_audit: AuditStamp,
    bad_bool: bool,
) -> None:
    """Verify MilitaryAwardRecord.evolve rejects boolean values for award_year."""
    rec = MilitaryAwardRecord(
        source_id=valid_source_id,
        source_urn=valid_award_urn,
        record_category=SourceRecordCategory.MILITARY,
        description="Bool year rejection",
        repository_id=valid_repo_id,
        audit=valid_audit,
        recipient_id=IndividualID("IND-000001"),
        recipient_name_raw="Glenn Lehman",
        award_name_raw="Silver Star",
        branch=MilitaryBranch.ARMY,
        award_tier=MilitaryAwardTier.SILVER_STAR,
        award_scope=AwardScope.VALOR_IN_COMBAT,
        award_year=HistoricalYear(1945),
    )
    with pytest.raises(ModelFormatError, match="Invalid HistoricalYear payload"):
        rec.evolve(award_year=bad_bool)


@pytest.mark.unit
@pytest.mark.regression
def test_military_award_invalid_category_fails(
    valid_source_id: SourceID,
    valid_award_urn: SourceURN,
    valid_repo_id: RepositoryID,
    valid_audit: AuditStamp,
) -> None:
    """Verify ModelFormatError raised if record_category is not MILITARY."""
    with pytest.raises(ModelFormatError, match="requires category 'MILITARY'"):
        MilitaryAwardRecord(
            source_id=valid_source_id,
            source_urn=valid_award_urn,
            record_category=SourceRecordCategory.CENSUS,
            description="Mismatched category",
            repository_id=valid_repo_id,
            audit=valid_audit,
            recipient_id=IndividualID("IND-000001"),
            recipient_name_raw="Glenn Lehman",
            award_name_raw="Silver Star",
            branch=MilitaryBranch.ARMY,
            award_tier=MilitaryAwardTier.SILVER_STAR,
            award_scope=AwardScope.VALOR_IN_COMBAT,
            award_year=HistoricalYear(1945),
        )


@pytest.mark.unit
@pytest.mark.regression
def test_military_award_chronology_inverted_fails(
    valid_source_id: SourceID,
    valid_award_urn: SourceURN,
    valid_repo_id: RepositoryID,
    valid_audit: AuditStamp,
) -> None:
    """Verify ModelFormatError raised if award_year precedes action_year."""
    with pytest.raises(ModelFormatError, match="cannot precede action_year"):
        MilitaryAwardRecord(
            source_id=valid_source_id,
            source_urn=valid_award_urn,
            record_category=SourceRecordCategory.MILITARY,
            description="Inverted award dates",
            repository_id=valid_repo_id,
            audit=valid_audit,
            recipient_id=IndividualID("IND-000001"),
            recipient_name_raw="Glenn Lehman",
            award_name_raw="Bronze Star",
            branch=MilitaryBranch.ARMY,
            award_tier=MilitaryAwardTier.BRONZE_STAR,
            award_scope=AwardScope.MERITORIOUS_SERVICE,
            award_year=HistoricalYear(1943),
            action_year=HistoricalYear(1944),
        )


@pytest.mark.unit
@pytest.mark.regression
def test_military_award_empty_required_strings_fail(
    valid_source_id: SourceID,
    valid_award_urn: SourceURN,
    valid_repo_id: RepositoryID,
    valid_audit: AuditStamp,
) -> None:
    """Verify ModelFormatError raised if recipient_name_raw or award_name_raw is whitespace."""
    with pytest.raises(ModelFormatError, match="recipient_name_raw.*cannot be empty"):
        MilitaryAwardRecord(
            source_id=valid_source_id,
            source_urn=valid_award_urn,
            record_category=SourceRecordCategory.MILITARY,
            description="Empty recipient name",
            repository_id=valid_repo_id,
            audit=valid_audit,
            recipient_id=IndividualID("IND-000001"),
            recipient_name_raw="   ",
            award_name_raw="Silver Star",
            branch=MilitaryBranch.ARMY,
            award_tier=MilitaryAwardTier.SILVER_STAR,
            award_scope=AwardScope.VALOR_IN_COMBAT,
            award_year=HistoricalYear(1945),
        )

    with pytest.raises(ModelFormatError, match="award_name_raw.*cannot be empty"):
        MilitaryAwardRecord(
            source_id=valid_source_id,
            source_urn=valid_award_urn,
            record_category=SourceRecordCategory.MILITARY,
            description="Empty award name",
            repository_id=valid_repo_id,
            audit=valid_audit,
            recipient_id=IndividualID("IND-000001"),
            recipient_name_raw="Glenn Lehman",
            award_name_raw="   ",
            branch=MilitaryBranch.ARMY,
            award_tier=MilitaryAwardTier.SILVER_STAR,
            award_scope=AwardScope.VALOR_IN_COMBAT,
            award_year=HistoricalYear(1945),
        )


@pytest.mark.unit
@pytest.mark.regression
def test_military_award_empty_optional_strings_fail(
    valid_source_id: SourceID,
    valid_award_urn: SourceURN,
    valid_repo_id: RepositoryID,
    valid_audit: AuditStamp,
) -> None:
    """Verify ModelFormatError raised if optional strings are provided as whitespace."""
    with pytest.raises(ModelFormatError, match="general_order_raw.*cannot be empty"):
        MilitaryAwardRecord(
            source_id=valid_source_id,
            source_urn=valid_award_urn,
            record_category=SourceRecordCategory.MILITARY,
            description="Empty GO test",
            repository_id=valid_repo_id,
            audit=valid_audit,
            recipient_id=IndividualID("IND-000001"),
            recipient_name_raw="Glenn Lehman",
            award_name_raw="Silver Star",
            branch=MilitaryBranch.ARMY,
            award_tier=MilitaryAwardTier.SILVER_STAR,
            award_scope=AwardScope.VALOR_IN_COMBAT,
            award_year=HistoricalYear(1945),
            general_order_raw="   ",
        )

    with pytest.raises(ModelFormatError, match="issuing_authority_raw.*cannot be empty"):
        MilitaryAwardRecord(
            source_id=valid_source_id,
            source_urn=valid_award_urn,
            record_category=SourceRecordCategory.MILITARY,
            description="Empty authority test",
            repository_id=valid_repo_id,
            audit=valid_audit,
            recipient_id=IndividualID("IND-000001"),
            recipient_name_raw="Glenn Lehman",
            award_name_raw="Silver Star",
            branch=MilitaryBranch.ARMY,
            award_tier=MilitaryAwardTier.SILVER_STAR,
            award_scope=AwardScope.VALOR_IN_COMBAT,
            award_year=HistoricalYear(1945),
            issuing_authority_raw="   ",
        )

    with pytest.raises(ModelFormatError, match="action_location_raw.*cannot be empty"):
        MilitaryAwardRecord(
            source_id=valid_source_id,
            source_urn=valid_award_urn,
            record_category=SourceRecordCategory.MILITARY,
            description="Empty action location test",
            repository_id=valid_repo_id,
            audit=valid_audit,
            recipient_id=IndividualID("IND-000001"),
            recipient_name_raw="Glenn Lehman",
            award_name_raw="Silver Star",
            branch=MilitaryBranch.ARMY,
            award_tier=MilitaryAwardTier.SILVER_STAR,
            award_scope=AwardScope.VALOR_IN_COMBAT,
            award_year=HistoricalYear(1945),
            action_location_raw="   ",
        )


# ==============================================================================
# GROUP 6: Integrity & Invariants
# Note: Runtime frozen immutability check on MilitaryAwardRecord.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.integrity
def test_military_award_runtime_immutability(
    valid_source_id: SourceID,
    valid_award_urn: SourceURN,
    valid_repo_id: RepositoryID,
    valid_audit: AuditStamp,
) -> None:
    """Verify MilitaryAwardRecord rejects runtime attribute mutation on frozen instances."""
    rec = MilitaryAwardRecord(
        source_id=valid_source_id,
        source_urn=valid_award_urn,
        record_category=SourceRecordCategory.MILITARY,
        description="Immutability check",
        repository_id=valid_repo_id,
        audit=valid_audit,
        recipient_id=IndividualID("IND-000001"),
        recipient_name_raw="Glenn Lehman",
        award_name_raw="Silver Star",
        branch=MilitaryBranch.ARMY,
        award_tier=MilitaryAwardTier.SILVER_STAR,
        award_scope=AwardScope.VALOR_IN_COMBAT,
        award_year=HistoricalYear(1945),
    )
    assert_model_frozen_attr(rec, "award_name_raw", "Mutated Medal")
    assert_model_frozen_attr(rec, "source_id", valid_source_id)
