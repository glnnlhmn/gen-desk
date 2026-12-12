"""Path: tests/test_gen_desk/test_db/test_mapper/test_enumerated_publications.py

Unit, integration, and regression tests for Enumerated and Publications row mappers.

Operational Role:
    1:1 verification suite for src/gda/db/mapper/enumerated_publications.py.
    Validates bidirectional to_row()/from_row() round-trips across all 7
    Enumerated and Publications mappers, polymorphic discriminator guards
    (RARE-04), and EntityMappingError wrapping (GAP-03).
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import pytest

import gen_desk.db.mapper.enumerated_publications as ep_mod
from gen_desk.core.enums.archival import PublicationFrequency
from gen_desk.core.enums.fiscal import ResidentialStatus, TaxpayerClassification
from gen_desk.core.enums.sources import SourceRecordCategory, SourceRecordType
from gen_desk.db.exceptions import EntityMappingError
from gen_desk.db.mapper.base import BaseRowMapper
from gen_desk.db.mapper.enumerated_publications import (
    DirectoryRollRecordMapper,
    NewspaperClipRecordMapper,
    PeriodicalArticleRecordMapper,
    PopulationScheduleMapper,
    PublicationMapper,
    SupplementalScheduleMapper,
    TaxAssessmentRecordMapper,
    _hydrate_polymorphic_payload,
)
from gen_desk.model.atom.id import (
    IndividualID,
    LocationID,
    OrganizationID,
    RepositoryID,
    SourceID,
)
from gen_desk.model.atom.urn import CensusUrn, SourceURN
from gen_desk.model.atom.year import HistoricalYear
from gen_desk.model.base.audit import AuditStamp
from gen_desk.model.base.date import EventDate
from gen_desk.model.base.name import NameThing
from gen_desk.model.source.enumerated import (
    AgriculturalScheduleEntry,
    AgriculturalScheduleRecord,
    AssessedProperty,
    DirectoryEntry,
    DirectoryRollRecord,
    Population1880Entry,
    PopulationSchedule1880,
    SeptennialCensusRecord,
    TaxAssessmentRecord,
)
from gen_desk.model.source.publications import (
    NewspaperClipRecord,
    PeriodicalArticleRecord,
    Publication,
    PublicationEntry,
)

__version__ = "1.0.1+build.1"


# ==============================================================================
# GROUP 1: Smoke & Primary Entrypoints
# Note: Public __all__ manifest smoke check.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.smoke
@pytest.mark.integrity
def test_enumerated_publications_dunder_all() -> None:
    """Verify gda.db.mapper.enumerated_publications.__all__ is sorted."""
    assert ep_mod.__all__ == sorted(ep_mod.__all__)


# ==============================================================================
# GROUP 2: Core Logic & Happy Paths
# Note: Round-trip mapping for Enumerated (4) and Publications (3) mappers.
# ==============================================================================


@pytest.mark.integration
def test_enumerated_mappers_roundtrip(valid_audit: AuditStamp) -> None:
    """Verify Population, Supplemental, DirectoryRoll, and TaxAssessment mappers round-trip."""
    pop_mapper = PopulationScheduleMapper()
    pop_1880 = PopulationSchedule1880(
        source_id=SourceID("00000000-0000-4000-8000-000000000011"),
        source_urn=CensusUrn("URN:CENSUS:1880:US_PA:ED12_SH1"),
        record_category=SourceRecordCategory.CENSUS,
        description="1880 US Federal Census, Carlisle, PA",
        repository_id=RepositoryID("REP-000001"),
        audit=valid_audit,
        enumeration_year=HistoricalYear(1880),
        jurisdiction_raw="Carlisle, Cumberland County, PA",
        jurisdiction_id=LocationID("LOC-000001"),
        state="PA",
        county="Cumberland",
        township_or_ward="Carlisle Borough",
        enumeration_district="ED-12",
        sheet_number="1A",
        entries=(
            Population1880Entry(
                entry_urn=CensusUrn("URN:CENSUS:1880:US_PA:ED12_SH1_L1"),
                line_number=1,
                name_verbatim="Lehman, John",
                individual_id=IndividualID("IND-000001"),
                age_raw="28",
                sex_raw="M",
                relationship_to_head_raw="Head",
            ),
        ),
    )
    assert pop_mapper.from_row(pop_mapper.to_row(pop_1880)) == pop_1880

    supp_mapper = SupplementalScheduleMapper()
    ag_1880 = AgriculturalScheduleRecord(
        source_id=SourceID("00000000-0000-4000-8000-000000000012"),
        source_urn=CensusUrn("URN:CENSUS:1880:US_PA:AG_ED12_SH1"),
        record_category=SourceRecordCategory.CENSUS,
        description="1880 Agricultural Schedule, Cumberland County, PA",
        repository_id=RepositoryID("REP-000001"),
        audit=valid_audit,
        enumeration_year=HistoricalYear(1880),
        jurisdiction_raw="Cumberland County, PA",
        jurisdiction_id=LocationID("LOC-000001"),
        state="PA",
        county="Cumberland",
        entries=(
            AgriculturalScheduleEntry(
                entry_urn=CensusUrn("URN:CENSUS:1880:US_PA:AG_ED12_SH1_L1"),
                line_number=1,
                name_verbatim="John Lehman",
                individual_id=IndividualID("IND-000001"),
                improved_acres=120,
                farm_cash_value_usd=4500,
            ),
        ),
    )
    assert supp_mapper.from_row(supp_mapper.to_row(ag_1880)) == ag_1880

    dir_mapper = DirectoryRollRecordMapper()
    directory = DirectoryRollRecord(
        source_id=SourceID("00000000-0000-4000-8000-000000000013"),
        source_urn=SourceURN("URN:SRC:1890:US_PA:DIR_CARLISLE_P42"),
        record_category=SourceRecordCategory.DIRECTORY,
        record_type=SourceRecordType.CITY_DIRECTORY,
        description="1890 Carlisle City Directory, p. 42",
        repository_id=RepositoryID("REP-000001"),
        audit=valid_audit,
        enumeration_year=HistoricalYear(1890),
        jurisdiction_raw="Carlisle, PA",
        jurisdiction_id=LocationID("LOC-000001"),
        publication_title_raw="Boyd's Cumberland County Directory",
        page_number_raw="42",
        entries=(
            DirectoryEntry(
                entry_urn=SourceURN("URN:SRC:1890:US_PA:DIR_CARLISLE_P42_E1"),
                name_verbatim="Lehman, John",
                individual_id=IndividualID("IND-000001"),
                occupation_verbatim="Blacksmith",
                residence_address_raw="114 N Hanover",
                residential_status=ResidentialStatus.HOUSEHOLDER,
                residence_location_id=LocationID("LOC-000001"),
            ),
        ),
    )
    assert dir_mapper.from_row(dir_mapper.to_row(directory)) == directory

    tax_mapper = TaxAssessmentRecordMapper()
    tax = TaxAssessmentRecord(
        source_id=SourceID("00000000-0000-4000-8000-000000000014"),
        source_urn=SourceURN("URN:SRC:1835:US_PA:TAX_CUMB_014"),
        record_category=SourceRecordCategory.TAX,
        record_type=SourceRecordType.REAL_ESTATE_TAX,
        description="1835 County Tax Roll, Carlisle",
        repository_id=RepositoryID("REP-000001"),
        audit=valid_audit,
        enumeration_year=HistoricalYear(1835),
        jurisdiction_raw="Carlisle, PA",
        jurisdiction_id=LocationID("LOC-000001"),
        roll_locator_raw="Vol 4, Page 19",
        line_number=8,
        taxpayer_id=IndividualID("IND-000001"),
        taxpayer_name_raw="John Lehman",
        classification=TaxpayerClassification.FREEHOLDER,
        stated_occupation="Yeoman",
        assessed_property=AssessedProperty(acres_seated=85.0, horses=2, cattle_or_cows=4),
    )
    septennial = SeptennialCensusRecord(
        source_id=SourceID("00000000-0000-4000-8000-000000000015"),
        source_urn=SourceURN("URN:SRC:1800:US_PA:SEPT_CUMB_015"),
        description="1800 PA Septennial Census, Carlisle",
        repository_id=RepositoryID("REP-000001"),
        audit=valid_audit,
        enumeration_year=HistoricalYear(1800),
        jurisdiction_raw="Carlisle, PA",
        jurisdiction_id=LocationID("LOC-000001"),
        roll_locator_raw="Septennial Roll 1800, p. 3",
        taxpayer_id=IndividualID("IND-000001"),
        taxpayer_name_raw="John Lehman",
        deaf_dumb_or_blind_note=None,
    )
    assert tax_mapper.from_row(tax_mapper.to_row(tax)) == tax
    assert tax_mapper.from_row(tax_mapper.to_row(septennial)) == septennial


@pytest.mark.integration
def test_publications_mappers_roundtrip(valid_audit: AuditStamp) -> None:
    """Verify Publication, NewspaperClip, and PeriodicalArticle mappers round-trip."""
    pub_mapper = PublicationMapper()
    pub = Publication(
        source_id=SourceID("00000000-0000-4000-8000-000000000016"),
        source_urn=SourceURN("URN:SRC:1850:US_PA:PUB_HERALD"),
        description="Carlisle Herald Master Entry",
        repository_id=RepositoryID("REP-000001"),
        audit=valid_audit,
        title=NameThing.create("The Carlisle Herald"),
        pub_code="PA-CARL-HERALD",
        frequency=PublicationFrequency.WEEKLY,
        location_id=LocationID("LOC-000001"),
        is_active=False,
    )
    assert pub_mapper.from_row(pub_mapper.to_row(pub)) == pub

    clip_mapper = NewspaperClipRecordMapper()
    clip = NewspaperClipRecord(
        source_id=SourceID("00000000-0000-4000-8000-000000000017"),
        source_urn=SourceURN("URN:SRC:1922:US_PA:CLIP_OBIT_017"),
        record_type=SourceRecordType.MISCELLANEOUS,
        description="Obituary of John Lehman",
        repository_id=RepositoryID("REP-000001"),
        audit=valid_audit,
        newspaper_name_raw="The Carlisle Herald",
        issue_date=EventDate.from_dict("1922-11-10"),
        news_category="OBITUARY",
        parent_source_id=pub.source_id,
        pub_code="PA-CARL-HERALD",
        publication_location_id=LocationID("LOC-000001"),
        headline_raw="Lifelong Resident Passes",
    )
    assert clip_mapper.from_row(clip_mapper.to_row(clip)) == clip

    art_mapper = PeriodicalArticleRecordMapper()
    article = PeriodicalArticleRecord(
        source_id=SourceID("00000000-0000-4000-8000-000000000018"),
        source_urn=SourceURN("URN:SRC:1915:US_PA:ART_ALUMNI_018"),
        record_category=SourceRecordCategory.EDUCATION,
        record_type=SourceRecordType.CLASS_ROSTER,
        description="Dickinson Alumni Quarterly Roster",
        repository_id=RepositoryID("REP-000001"),
        audit=valid_audit,
        publication_title_raw="Dickinson Alumni Quarterly",
        date_published=EventDate.from_dict("1915-06-01"),
        publication_kind="Alumni Magazine",
        parent_source_id=pub.source_id,
        pub_code="PA-DICKINSON-Q",
        institution_org_id=OrganizationID("ORG-000001"),
        entries=(
            PublicationEntry(
                line_number=1,
                subject_name_verbatim="John Lehman",
                individual_id=IndividualID("IND-000001"),
                role_or_class_raw="Class of 1874",
            ),
        ),
    )
    assert art_mapper.from_row(art_mapper.to_row(article)) == article


# ==============================================================================
# GROUP 4: Error Handling & Validation Failures
# Note: EntityMappingError guards and unknown polymorphic discriminators (RARE-04).
# ==============================================================================


@pytest.mark.unit
@pytest.mark.regression
@pytest.mark.parametrize(
    "mapper_cls",
    [
        PopulationScheduleMapper,
        SupplementalScheduleMapper,
        DirectoryRollRecordMapper,
        TaxAssessmentRecordMapper,
        PublicationMapper,
        NewspaperClipRecordMapper,
        PeriodicalArticleRecordMapper,
    ],
    ids=lambda cls: cls.__name__,
)
def test_enumerated_publications_to_row_invalid_entity_raises_error(
    mapper_cls: Callable[[], BaseRowMapper[Any]],
) -> None:
    """Verify invalid entities passed to to_row raise EntityMappingError."""
    with pytest.raises(EntityMappingError):
        mapper_cls().to_row(object())


@pytest.mark.unit
@pytest.mark.regression
@pytest.mark.parametrize(
    ("mapper_cls", "valid_class_name"),
    [
        (PopulationScheduleMapper, "PopulationSchedule1880"),
        (SupplementalScheduleMapper, "AgriculturalScheduleRecord"),
        (TaxAssessmentRecordMapper, "TaxAssessmentRecord"),
    ],
    ids=["population", "supplemental", "tax"],
)
def test_enumerated_polymorphic_mapper_error_branches(
    mapper_cls: Callable[[], BaseRowMapper[Any]],
    valid_class_name: str,
) -> None:
    """Verify unknown discriminator (RARE-04), empty payload, and corrupt JSON raise EntityMappingError."""
    poly_mapper = mapper_cls()
    with pytest.raises(EntityMappingError, match="Unknown"):
        poly_mapper.from_row({"schedule_class": "NonExistentClass", "payload_json": "{}"})

    with pytest.raises(EntityMappingError, match="Unknown"):
        poly_mapper.from_row({"payload_json": "{}"})

    with pytest.raises(EntityMappingError, match="Missing or invalid 'payload_json'"):
        poly_mapper.from_row({"schedule_class": valid_class_name, "payload_json": ""})

    with pytest.raises(EntityMappingError, match="Failed to hydrate"):
        poly_mapper.from_row({"schedule_class": valid_class_name, "payload_json": "{invalid"})


@pytest.mark.unit
@pytest.mark.regression
def test_hydrate_polymorphic_payload_none_raises_error() -> None:
    """Verify _hydrate_polymorphic_payload rejects None payload_json."""
    with pytest.raises(EntityMappingError):
        _hydrate_polymorphic_payload(
            {"schedule_class": "TaxAssessmentRecord", "payload_json": None},
            {"TaxAssessmentRecord": TaxAssessmentRecord},
            "tax",
        )
