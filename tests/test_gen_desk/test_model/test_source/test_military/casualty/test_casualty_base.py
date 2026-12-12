"""Path: tests/test_gen_desk/test_model/test_source/test_military/casualty/test_casualty_base.py

Atomized behavioral test suite for MilitaryCasualtyRecord domain entity.

Operational Role:
    Verifies base military casualty report instantiation, string sanitization,
    guarded evolve() coercion, source category enforcement, runtime frozen
    immutability, and representation contracts with 100% coverage.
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
from gen_desk.model.source.military.casualty import CasualtyCategory
from gen_desk.model.source.military.casualty.base import MilitaryCasualtyRecord
from gen_desk.model.source.military.service import MilitaryBranch

__version__ = "1.0.1+build.1"


# ==============================================================================
# GROUP 1: Smoke & Primary Entrypoints
# Note: Minimal valid MilitaryCasualtyRecord instantiation and formatting.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.smoke
def test_military_casualty_smoke_valid_initialization(
    valid_source_id: SourceID,
    valid_casualty_urn: SourceURN,
    valid_repo_id: RepositoryID,
    valid_audit: AuditStamp,
) -> None:
    """Verify minimal valid instantiation of MilitaryCasualtyRecord."""
    rec = MilitaryCasualtyRecord(
        source_id=valid_source_id,
        source_urn=valid_casualty_urn,
        record_category=SourceRecordCategory.MILITARY,
        description="WWII Army Casualty Telegram",
        repository_id=valid_repo_id,
        audit=valid_audit,
        servicemember_id=IndividualID("IND-000001"),
        servicemember_name_raw="  Glenn D. Lehman  ",
        branch=MilitaryBranch.ARMY,
        casualty_category=CasualtyCategory.WOUNDED_IN_ACTION,
        casualty_year=HistoricalYear(1944),
        unit_designation_raw="  Company C, 16th Infantry  ",
        rank_raw="  Sergeant  ",
    )
    assert rec.servicemember_id == IndividualID("IND-000001")
    assert rec.servicemember_name_raw == "Glenn D. Lehman"
    assert rec.branch == MilitaryBranch.ARMY
    assert rec.casualty_category == CasualtyCategory.WOUNDED_IN_ACTION
    assert rec.casualty_year == HistoricalYear(1944)
    assert rec.unit_designation_raw == "Company C, 16th Infantry"
    assert rec.rank_raw == "Sergeant"
    assert rec.service_number_raw is None
    assert rec.casualty_location_id is None
    assert "WOUNDED_IN_ACTION" in str(rec)
    assert "Sergeant" in str(rec)
    assert "MilitaryCasualtyRecord(" in repr(rec)


# ==============================================================================
# GROUP 2: Core Logic & Happy Paths
# Note: Full attributes, pre-trimmed strings, and guarded evolve() coercion.
# ==============================================================================


@pytest.mark.unit
def test_military_casualty_full_attributes_and_evolve(
    valid_source_id: SourceID,
    valid_casualty_urn: SourceURN,
    valid_repo_id: RepositoryID,
    valid_audit: AuditStamp,
) -> None:
    """Verify MilitaryCasualtyRecord optional strings and guarded evolve() coercion."""
    loc_id = LocationID("LOC-000088")
    trn_id = TranscriptID("e1a646d3-9c61-4a70-8b14-c48c8b417c8f")
    rec_padded = MilitaryCasualtyRecord(
        source_id=valid_source_id,
        source_urn=valid_casualty_urn,
        record_category=SourceRecordCategory.MILITARY,
        description="Detailed casualty notification",
        repository_id=valid_repo_id,
        audit=valid_audit,
        servicemember_id=IndividualID("IND-000001"),
        servicemember_name_raw="Glenn Lehman",
        branch=MilitaryBranch.NAVY,
        casualty_category=CasualtyCategory.KILLED_IN_ACTION,
        casualty_year=HistoricalYear(1942),
        unit_designation_raw="USS Hornet (CV-8)",
        rank_raw="Aviation Machinist's Mate 2nd Class",
        service_number_raw="  312-99-01  ",
        theater_of_operations_raw="Pacific Theater of Operations",
        casualty_location_raw="  Battle of the Santa Cruz Islands  ",
        casualty_location_id=loc_id,
        transcript_id=trn_id,
    )
    assert rec_padded.service_number_raw == "312-99-01"
    assert rec_padded.theater_of_operations_raw == "Pacific Theater of Operations"
    assert rec_padded.casualty_location_raw == "Battle of the Santa Cruz Islands"
    assert rec_padded.casualty_location_id == loc_id
    assert rec_padded.transcript_id == trn_id

    rec_clean = MilitaryCasualtyRecord(
        source_id=valid_source_id,
        source_urn=valid_casualty_urn,
        record_category=SourceRecordCategory.MILITARY,
        description="Pre-trimmed optional attributes",
        repository_id=valid_repo_id,
        audit=valid_audit,
        servicemember_id=IndividualID("IND-000001"),
        servicemember_name_raw="Glenn Lehman",
        branch=MilitaryBranch.NAVY,
        casualty_category=CasualtyCategory.KILLED_IN_ACTION,
        casualty_year=HistoricalYear(1942),
        unit_designation_raw="USS Hornet (CV-8)",
        rank_raw="Aviation Machinist's Mate 2nd Class",
        service_number_raw="312-99-01",
        casualty_location_raw="Battle of the Santa Cruz Islands",
    )
    assert rec_clean.service_number_raw == "312-99-01"
    assert rec_clean.casualty_location_raw == "Battle of the Santa Cruz Islands"

    evolved = rec_clean.evolve(
        casualty_year=1943,
        casualty_location_id="LOC-000099",
        rank_raw="Chief Petty Officer",
    )
    assert evolved is not rec_clean
    assert evolved.casualty_year == HistoricalYear(1943)
    assert evolved.casualty_location_id == LocationID("LOC-000099")
    assert evolved.rank_raw == "Chief Petty Officer"


# ==============================================================================
# GROUP 4: Error Handling & Validation Failures
# Note: Category, required blank strings, and optional blank string errors.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.regression
def test_military_casualty_invalid_category_fails(
    valid_source_id: SourceID,
    valid_casualty_urn: SourceURN,
    valid_repo_id: RepositoryID,
    valid_audit: AuditStamp,
) -> None:
    """Verify ModelFormatError raised if record_category is not MILITARY."""
    with pytest.raises(ModelFormatError, match="requires category 'MILITARY'"):
        MilitaryCasualtyRecord(
            source_id=valid_source_id,
            source_urn=valid_casualty_urn,
            record_category=SourceRecordCategory.CENSUS,
            description="Mismatched category",
            repository_id=valid_repo_id,
            audit=valid_audit,
            servicemember_id=IndividualID("IND-000001"),
            servicemember_name_raw="Glenn Lehman",
            branch=MilitaryBranch.ARMY,
            casualty_category=CasualtyCategory.WOUNDED_IN_ACTION,
            casualty_year=HistoricalYear(1944),
            unit_designation_raw="Company C",
            rank_raw="Private",
        )


@pytest.mark.unit
@pytest.mark.regression
def test_military_casualty_empty_required_strings_fail(
    valid_source_id: SourceID,
    valid_casualty_urn: SourceURN,
    valid_repo_id: RepositoryID,
    valid_audit: AuditStamp,
) -> None:
    """Verify ModelFormatError raised if required text fields are empty or whitespace."""
    with pytest.raises(ModelFormatError, match="servicemember_name_raw.*cannot be empty"):
        MilitaryCasualtyRecord(
            source_id=valid_source_id,
            source_urn=valid_casualty_urn,
            record_category=SourceRecordCategory.MILITARY,
            description="Empty name",
            repository_id=valid_repo_id,
            audit=valid_audit,
            servicemember_id=IndividualID("IND-000001"),
            servicemember_name_raw="   ",
            branch=MilitaryBranch.ARMY,
            casualty_category=CasualtyCategory.WOUNDED_IN_ACTION,
            casualty_year=HistoricalYear(1944),
            unit_designation_raw="Company C",
            rank_raw="Private",
        )

    with pytest.raises(ModelFormatError, match="unit_designation_raw.*cannot be empty"):
        MilitaryCasualtyRecord(
            source_id=valid_source_id,
            source_urn=valid_casualty_urn,
            record_category=SourceRecordCategory.MILITARY,
            description="Empty unit",
            repository_id=valid_repo_id,
            audit=valid_audit,
            servicemember_id=IndividualID("IND-000001"),
            servicemember_name_raw="Glenn Lehman",
            branch=MilitaryBranch.ARMY,
            casualty_category=CasualtyCategory.WOUNDED_IN_ACTION,
            casualty_year=HistoricalYear(1944),
            unit_designation_raw="   ",
            rank_raw="Private",
        )

    with pytest.raises(ModelFormatError, match="rank_raw.*cannot be empty"):
        MilitaryCasualtyRecord(
            source_id=valid_source_id,
            source_urn=valid_casualty_urn,
            record_category=SourceRecordCategory.MILITARY,
            description="Empty rank",
            repository_id=valid_repo_id,
            audit=valid_audit,
            servicemember_id=IndividualID("IND-000001"),
            servicemember_name_raw="Glenn Lehman",
            branch=MilitaryBranch.ARMY,
            casualty_category=CasualtyCategory.WOUNDED_IN_ACTION,
            casualty_year=HistoricalYear(1944),
            unit_designation_raw="Company C",
            rank_raw="   ",
        )


@pytest.mark.unit
@pytest.mark.regression
def test_military_casualty_empty_optional_strings_fail(
    valid_source_id: SourceID,
    valid_casualty_urn: SourceURN,
    valid_repo_id: RepositoryID,
    valid_audit: AuditStamp,
) -> None:
    """Verify ModelFormatError raised if optional strings are provided as whitespace."""
    with pytest.raises(ModelFormatError, match="service_number_raw.*cannot be empty"):
        MilitaryCasualtyRecord(
            source_id=valid_source_id,
            source_urn=valid_casualty_urn,
            record_category=SourceRecordCategory.MILITARY,
            description="Empty serial",
            repository_id=valid_repo_id,
            audit=valid_audit,
            servicemember_id=IndividualID("IND-000001"),
            servicemember_name_raw="Glenn Lehman",
            branch=MilitaryBranch.ARMY,
            casualty_category=CasualtyCategory.WOUNDED_IN_ACTION,
            casualty_year=HistoricalYear(1944),
            unit_designation_raw="Company C",
            rank_raw="Private",
            service_number_raw="   ",
        )

    with pytest.raises(ModelFormatError, match="casualty_location_raw.*cannot be empty"):
        MilitaryCasualtyRecord(
            source_id=valid_source_id,
            source_urn=valid_casualty_urn,
            record_category=SourceRecordCategory.MILITARY,
            description="Empty location",
            repository_id=valid_repo_id,
            audit=valid_audit,
            servicemember_id=IndividualID("IND-000001"),
            servicemember_name_raw="Glenn Lehman",
            branch=MilitaryBranch.ARMY,
            casualty_category=CasualtyCategory.WOUNDED_IN_ACTION,
            casualty_year=HistoricalYear(1944),
            unit_designation_raw="Company C",
            rank_raw="Private",
            casualty_location_raw="   ",
        )


# ==============================================================================
# GROUP 6: Integrity & Invariants
# Note: Runtime frozen immutability check on MilitaryCasualtyRecord.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.integrity
def test_military_casualty_runtime_immutability(
    valid_source_id: SourceID,
    valid_casualty_urn: SourceURN,
    valid_repo_id: RepositoryID,
    valid_audit: AuditStamp,
) -> None:
    """Verify MilitaryCasualtyRecord rejects runtime attribute mutation on frozen instances."""
    rec = MilitaryCasualtyRecord(
        source_id=valid_source_id,
        source_urn=valid_casualty_urn,
        record_category=SourceRecordCategory.MILITARY,
        description="Immutability check",
        repository_id=valid_repo_id,
        audit=valid_audit,
        servicemember_id=IndividualID("IND-000001"),
        servicemember_name_raw="Glenn Lehman",
        branch=MilitaryBranch.ARMY,
        casualty_category=CasualtyCategory.WOUNDED_IN_ACTION,
        casualty_year=HistoricalYear(1944),
        unit_designation_raw="Company C",
        rank_raw="Private",
    )
    assert_model_frozen_attr(rec, "rank_raw", "General")
    assert_model_frozen_attr(rec, "source_id", valid_source_id)
