"""Path: tests/test_gen_desk/test_model/test_source/test_military/casualty/test_burial_record.py

Atomized behavioral test suite for MilitaryBurialRecord domain entity.

Operational Role:
    Verifies military cemetery burials, national cemeteries, ABMC sites,
    plot/section assignments, and interment chronological coherence.
"""

from __future__ import annotations

import pytest

from gen_desk.core.enums.sources import SourceRecordCategory
from gen_desk.core.errors import ModelFormatError
from gen_desk.model.atom.id import IndividualID, LocationID, RepositoryID, SourceID
from gen_desk.model.atom.urn import SourceURN
from gen_desk.model.atom.year import HistoricalYear
from gen_desk.model.base.audit import AuditStamp
from gen_desk.model.source.military.casualty import (
    CasualtyCategory,
    IntermentCemeteryType,
    MilitaryBurialRecord,
)
from gen_desk.model.source.military.service import MilitaryBranch

__version__ = "1.0.1+build.1"


@pytest.mark.unit
@pytest.mark.smoke
def test_military_burial_smoke_valid_initialization(
    valid_source_id: SourceID,
    valid_casualty_urn: SourceURN,
    valid_repo_id: RepositoryID,
    valid_audit: AuditStamp,
) -> None:
    """Verify minimal valid instantiation of MilitaryBurialRecord."""
    rec = MilitaryBurialRecord(
        source_id=valid_source_id,
        source_urn=valid_casualty_urn,
        record_category=SourceRecordCategory.MILITARY,
        description="National Cemetery Burial Entry",
        repository_id=valid_repo_id,
        audit=valid_audit,
        servicemember_id=IndividualID("IND-000001"),
        servicemember_name_raw="Glenn D. Lehman",
        branch=MilitaryBranch.ARMY,
        casualty_category=CasualtyCategory.KILLED_IN_ACTION,
        casualty_year=HistoricalYear(1944),
        unit_designation_raw="Company C, 16th Infantry",
        rank_raw="Corporal",
        cemetery_type=IntermentCemeteryType.NATIONAL_CEMETERY,
        cemetery_name_raw="  Arlington National Cemetery  ",
        interment_year=HistoricalYear(1948),
    )
    assert rec.cemetery_type == IntermentCemeteryType.NATIONAL_CEMETERY
    assert rec.cemetery_name_raw == "Arlington National Cemetery"
    assert rec.interment_year == HistoricalYear(1948)
    assert rec.plot_section_raw is None
    assert rec.headstone_type_raw is None


@pytest.mark.unit
def test_military_burial_full_attributes(
    valid_source_id: SourceID,
    valid_casualty_urn: SourceURN,
    valid_repo_id: RepositoryID,
    valid_audit: AuditStamp,
) -> None:
    """Verify MilitaryBurialRecord preserves plot, headstone, and location identifiers."""
    loc_id = LocationID("LOC-000112")
    rec_padded = MilitaryBurialRecord(
        source_id=valid_source_id,
        source_urn=valid_casualty_urn,
        record_category=SourceRecordCategory.MILITARY,
        description="ABMC Overseas Military Cemetery Register",
        repository_id=valid_repo_id,
        audit=valid_audit,
        servicemember_id=IndividualID("IND-000001"),
        servicemember_name_raw="Glenn Lehman",
        branch=MilitaryBranch.ARMY,
        casualty_category=CasualtyCategory.KILLED_IN_ACTION,
        casualty_year=HistoricalYear(1944),
        unit_designation_raw="116th Infantry Regiment, 29th Division",
        rank_raw="Sergeant",
        cemetery_type=IntermentCemeteryType.ABMC_OVERSEAS,
        cemetery_name_raw="Normandy American Cemetery",
        interment_year=HistoricalYear(1944),
        plot_section_raw="  Plot D, Row 12, Grave 28  ",
        headstone_type_raw="Latin Cross (White Marble)",
        cemetery_location_id=loc_id,
    )
    assert rec_padded.plot_section_raw == "Plot D, Row 12, Grave 28"
    assert rec_padded.headstone_type_raw == "Latin Cross (White Marble)"
    assert rec_padded.cemetery_location_id == loc_id

    rec_clean = MilitaryBurialRecord(
        source_id=valid_source_id,
        source_urn=valid_casualty_urn,
        record_category=SourceRecordCategory.MILITARY,
        description="Pre-trimmed plot section",
        repository_id=valid_repo_id,
        audit=valid_audit,
        servicemember_id=IndividualID("IND-000001"),
        servicemember_name_raw="Glenn Lehman",
        branch=MilitaryBranch.ARMY,
        casualty_category=CasualtyCategory.KILLED_IN_ACTION,
        casualty_year=HistoricalYear(1944),
        unit_designation_raw="116th Infantry Regiment",
        rank_raw="Sergeant",
        cemetery_type=IntermentCemeteryType.ABMC_OVERSEAS,
        cemetery_name_raw="Normandy American Cemetery",
        interment_year=HistoricalYear(1944),
        plot_section_raw="Plot D, Row 12, Grave 28",
    )
    assert rec_clean.plot_section_raw == "Plot D, Row 12, Grave 28"


@pytest.mark.unit
@pytest.mark.regression
def test_military_burial_non_deceased_category_fails(
    valid_source_id: SourceID,
    valid_casualty_urn: SourceURN,
    valid_repo_id: RepositoryID,
    valid_audit: AuditStamp,
) -> None:
    """Verify ModelFormatError raised if casualty_category represents living servicemember."""
    with pytest.raises(ModelFormatError, match="requires deceased casualty_category"):
        MilitaryBurialRecord(
            source_id=valid_source_id,
            source_urn=valid_casualty_urn,
            record_category=SourceRecordCategory.MILITARY,
            description="Living wounded soldier burial attempt",
            repository_id=valid_repo_id,
            audit=valid_audit,
            servicemember_id=IndividualID("IND-000001"),
            servicemember_name_raw="Glenn Lehman",
            branch=MilitaryBranch.ARMY,
            casualty_category=CasualtyCategory.WOUNDED_IN_ACTION,
            casualty_year=HistoricalYear(1944),
            unit_designation_raw="Co. C",
            rank_raw="Private",
            cemetery_type=IntermentCemeteryType.NATIONAL_CEMETERY,
            cemetery_name_raw="Arlington",
            interment_year=HistoricalYear(1948),
        )


@pytest.mark.unit
@pytest.mark.regression
def test_military_burial_interment_precedes_casualty_fails(
    valid_source_id: SourceID,
    valid_casualty_urn: SourceURN,
    valid_repo_id: RepositoryID,
    valid_audit: AuditStamp,
) -> None:
    """Verify ModelFormatError raised if interment_year precedes casualty_year."""
    with pytest.raises(ModelFormatError, match="cannot precede casualty_year"):
        MilitaryBurialRecord(
            source_id=valid_source_id,
            source_urn=valid_casualty_urn,
            record_category=SourceRecordCategory.MILITARY,
            description="Inverted burial year",
            repository_id=valid_repo_id,
            audit=valid_audit,
            servicemember_id=IndividualID("IND-000001"),
            servicemember_name_raw="Glenn Lehman",
            branch=MilitaryBranch.ARMY,
            casualty_category=CasualtyCategory.KILLED_IN_ACTION,
            casualty_year=HistoricalYear(1944),
            unit_designation_raw="Co. C",
            rank_raw="Private",
            cemetery_type=IntermentCemeteryType.NATIONAL_CEMETERY,
            cemetery_name_raw="Arlington",
            interment_year=HistoricalYear(1943),
        )


@pytest.mark.unit
@pytest.mark.regression
def test_military_burial_empty_strings_fail(
    valid_source_id: SourceID,
    valid_casualty_urn: SourceURN,
    valid_repo_id: RepositoryID,
    valid_audit: AuditStamp,
) -> None:
    """Verify ModelFormatError raised if cemetery_name_raw or plot_section_raw is whitespace."""
    with pytest.raises(ModelFormatError, match="cemetery_name_raw.*cannot be empty"):
        MilitaryBurialRecord(
            source_id=valid_source_id,
            source_urn=valid_casualty_urn,
            record_category=SourceRecordCategory.MILITARY,
            description="Empty cemetery name",
            repository_id=valid_repo_id,
            audit=valid_audit,
            servicemember_id=IndividualID("IND-000001"),
            servicemember_name_raw="Glenn Lehman",
            branch=MilitaryBranch.ARMY,
            casualty_category=CasualtyCategory.KILLED_IN_ACTION,
            casualty_year=HistoricalYear(1944),
            unit_designation_raw="Co. C",
            rank_raw="Private",
            cemetery_type=IntermentCemeteryType.NATIONAL_CEMETERY,
            cemetery_name_raw="   ",
            interment_year=HistoricalYear(1944),
        )

    with pytest.raises(ModelFormatError, match="plot_section_raw.*cannot be empty"):
        MilitaryBurialRecord(
            source_id=valid_source_id,
            source_urn=valid_casualty_urn,
            record_category=SourceRecordCategory.MILITARY,
            description="Empty plot section",
            repository_id=valid_repo_id,
            audit=valid_audit,
            servicemember_id=IndividualID("IND-000001"),
            servicemember_name_raw="Glenn Lehman",
            branch=MilitaryBranch.ARMY,
            casualty_category=CasualtyCategory.KILLED_IN_ACTION,
            casualty_year=HistoricalYear(1944),
            unit_designation_raw="Co. C",
            rank_raw="Private",
            cemetery_type=IntermentCemeteryType.NATIONAL_CEMETERY,
            cemetery_name_raw="Arlington",
            interment_year=HistoricalYear(1944),
            plot_section_raw="   ",
        )
