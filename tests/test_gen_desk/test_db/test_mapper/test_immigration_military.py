"""Path: tests/test_gen_desk/test_db/test_mapper/test_immigration_military.py

Unit, integration, and regression tests for Immigration and Military row mappers.

Operational Role:
    1:1 verification suite for src/gda/db/mapper/immigration_military.py.
    Validates bidirectional to_row()/from_row() round-trips across all 8
    Immigration and Military mappers, military serialization helpers,
    unknown polymorphic discriminators (RARE-04), and EntityMappingError guards.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import pytest

import gen_desk.db.mapper.immigration_military as im_mod
from gen_desk.core.enums.core import AssociatedRole, Sex
from gen_desk.core.enums.immigration import ArrivalPassageClass, NaturalizationStage
from gen_desk.core.enums.military import (
    AwardScope,
    BountyLandAct,
    CasualtyCategory,
    DraftCardTier,
    MilitaryAwardTier,
    MilitaryBranch,
    MusterRollType,
    PensionClaimantRole,
    PensionPaymentAuthority,
    WwiiDraftWave,
)
from gen_desk.core.enums.sources import SourceRecordCategory, SourceRecordType
from gen_desk.db.exceptions import EntityMappingError
from gen_desk.db.mapper.base import BaseRowMapper
from gen_desk.db.mapper.immigration_military import (
    BountyLandWarrantRecordMapper,
    ImmigrationManifestRecordMapper,
    MilitaryAwardRecordMapper,
    MilitaryCasualtyRecordMapper,
    MilitaryDraftRecordMapper,
    MilitaryPensionRecordMapper,
    MilitaryServiceRecordMapper,
    NaturalizationRecordMapper,
    _hydrate_polymorphic_record,
    deserialize_military_record,
    serialize_military_record,
)
from gen_desk.model.atom.date import IsoTimestamp
from gen_desk.model.atom.id import (
    DraftRecordID,
    IndividualID,
    LocationID,
    MediaID,
    RepositoryID,
    ServiceRecordID,
    SourceID,
)
from gen_desk.model.atom.urn import MilitaryDraftUrn, SourceURN
from gen_desk.model.atom.year import HistoricalYear
from gen_desk.model.base.association import AssociatedIndividual
from gen_desk.model.base.audit import AuditStamp
from gen_desk.model.base.date import EventDate
from gen_desk.model.base.tombstone import Tombstone
from gen_desk.model.source.immigration.manifest import (
    ImmigrationManifestRecord,
    ManifestPassenger,
)
from gen_desk.model.source.immigration.naturalization import (
    NaturalizationRecord,
    NaturalizationWitness,
)
from gen_desk.model.source.military import (
    BountyLandWarrantRecord,
    CombatCasualtyRecord,
    EnlistmentMusterRecord,
    MilitaryAwardRecord,
    PensionVeteranClaimRecord,
    WwiDraftCardRecord,
    WwiiDraftCardRecord,
    WwiiPhysicalMetrics,
    WwiPhysicalDescription,
)

__version__ = "1.0.1+build.1"


# ==============================================================================
# GROUP 1: Smoke & Primary Entrypoints
# Note: Public __all__ manifest smoke check.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.smoke
@pytest.mark.integrity
def test_immigration_military_dunder_all() -> None:
    """Verify gda.db.mapper.immigration_military.__all__ is sorted."""
    assert im_mod.__all__ == sorted(im_mod.__all__)


# ==============================================================================
# GROUP 2: Core Logic & Happy Paths
# Note: Round-trip mapping for Immigration (2) and Military (6) mappers.
# ==============================================================================


@pytest.mark.integration
def test_immigration_mappers_roundtrip(valid_audit: AuditStamp) -> None:
    """Verify ImmigrationManifest and Naturalization mappers round-trip losslessly."""
    man_mapper = ImmigrationManifestRecordMapper()
    manifest = ImmigrationManifestRecord(
        source_id=SourceID("00000000-0000-4000-8000-000000000031"),
        source_urn=SourceURN("URN:SRC:1882:US_PA:MAN_031"),
        record_type=SourceRecordType.PASSENGER_MANIFEST,
        description="Passenger Manifest of SS Vaderland",
        repository_id=RepositoryID("REP-000001"),
        audit=valid_audit,
        port_of_arrival_raw="Philadelphia, PA",
        arrival_date=EventDate.from_dict("1882-05-14"),
        manifest_locator="NARA M425 Roll 102",
        port_of_arrival_id=LocationID("LOC-000001"),
        ship_name="SS Vaderland",
        shipping_line="Red Star Line",
        passengers=(
            ManifestPassenger(
                full_name="Johann Lehman",
                line_number=4,
                individual_id=IndividualID("IND-000001"),
                age_raw="24",
                sex=Sex.MALE,
                passage_class=ArrivalPassageClass.STEERAGE,
            ),
        ),
    )
    assert man_mapper.from_row(man_mapper.to_row(manifest)) == manifest

    nat_mapper = NaturalizationRecordMapper()
    nat = NaturalizationRecord(
        source_id=SourceID("00000000-0000-4000-8000-000000000032"),
        source_urn=SourceURN("URN:SRC:1888:US_PA:NAT_032"),
        record_type=SourceRecordType.PETITION_FOR_NATURALIZATION,
        description="Petition for Naturalization of John Lehman",
        repository_id=RepositoryID("REP-000001"),
        audit=valid_audit,
        court_name="Court of Common Pleas of Cumberland County",
        docket_locator="Nat Docket B, p. 44",
        applicant_name_raw="John Lehman",
        event_date=EventDate.from_dict("1888-09-10"),
        court_location_id=LocationID("LOC-000001"),
        applicant_id=IndividualID("IND-000001"),
        stage=NaturalizationStage.PETITION,
        witnesses=(
            NaturalizationWitness(
                name="Mary Miller",
                individual_id=IndividualID("IND-000002"),
            ),
        ),
    )
    assert nat_mapper.from_row(nat_mapper.to_row(nat)) == nat


@pytest.mark.integration
def test_military_draft_and_service_mappers_roundtrip(valid_audit: AuditStamp) -> None:
    """Verify MilitaryDraft (WWI/WWII) and MilitaryService mappers round-trip losslessly."""
    draft_mapper = MilitaryDraftRecordMapper()
    draft = WwiDraftCardRecord(
        source_id=SourceID("00000000-0000-4000-8000-000000000033"),
        source_urn=MilitaryDraftUrn("URN:DRAFT:1917:US_PA:DRF_033"),
        record_category=SourceRecordCategory.MILITARY,
        description="WWI Draft Registration Card of John Lehman",
        repository_id=RepositoryID("REP-000001"),
        audit=valid_audit,
        media_ids=[MediaID("00000000-0000-4000-8000-000000000091")],
        associated_people=[
            AssociatedIndividual(
                role=AssociatedRole.NEXT_OF_KIN,
                individual_id=IndividualID("IND-000002"),
                name_raw="Mary Lehman",
            )
        ],
        tombstone=Tombstone[SourceID](
            is_deprecated=True,
            deprecated_at=IsoTimestamp("2026-02-01T00:00:00Z"),
            superseded_by=SourceID("00000000-0000-4000-8000-000000000099"),
        ),
        draft_record_id=DraftRecordID("DRF-000001"),
        registrant_id=IndividualID("IND-000001"),
        registrant_name_raw="John Lehman",
        draft_year=HistoricalYear(1917),
        board_jurisdiction_raw="Cumberland County Local Board No. 1",
        card_tier=DraftCardTier.WWI_FIRST,
        board_location_id=LocationID("LOC-000001"),
        occupation_verbatim="Blacksmith",
        physical_description=WwiPhysicalDescription(
            height_description="Tall",
            build_description="Medium",
            eye_color="Blue",
            hair_color="Brown",
        ),
    )
    assert draft_mapper.from_row(draft_mapper.to_row(draft)) == draft
    assert (
        deserialize_military_record(WwiDraftCardRecord, serialize_military_record(draft)) == draft
    )

    wwii_draft = WwiiDraftCardRecord(
        source_id=SourceID("00000000-0000-4000-8000-000000000039"),
        source_urn=MilitaryDraftUrn("URN:DRAFT:1942:US_PA:DRF_039"),
        record_category=SourceRecordCategory.MILITARY,
        description="WWII Fourth Registration Draft Card of John Lehman",
        repository_id=RepositoryID("REP-000001"),
        audit=valid_audit,
        draft_record_id=DraftRecordID("DRF-000002"),
        registrant_id=IndividualID("IND-000001"),
        registrant_name_raw="John Lehman",
        draft_year=HistoricalYear(1942),
        board_jurisdiction_raw="Cumberland County Local Board No. 2",
        card_tier=DraftCardTier.WWII_FOURTH,
        draft_wave=WwiiDraftWave.FOURTH_OLD_MANS,
        physical_metrics=WwiiPhysicalMetrics(
            height_inches=70,
            weight_lbs=172,
            complexion="Ruddy",
        ),
    )
    assert draft_mapper.from_row(draft_mapper.to_row(wwii_draft)) == wwii_draft

    svc_mapper = MilitaryServiceRecordMapper()
    svc = EnlistmentMusterRecord(
        source_id=SourceID("00000000-0000-4000-8000-000000000034"),
        source_urn=SourceURN("URN:SRC:1862:US_PA:SVC_034"),
        record_category=SourceRecordCategory.MILITARY,
        description="130th PA Infantry Muster-In Roll",
        repository_id=RepositoryID("REP-000001"),
        audit=valid_audit,
        service_record_id=ServiceRecordID("00000000-0000-4000-8000-000000000134"),
        veteran_id=IndividualID("IND-000001"),
        veteran_name_raw="John Lehman",
        branch=MilitaryBranch.ARMY,
        unit_designation_raw="Company E, 130th Pennsylvania Infantry",
        rank_raw="Private",
        enlistment_year=HistoricalYear(1862),
        separation_year=HistoricalYear(1863),
        enlistment_location_id=LocationID("LOC-000001"),
        roll_type=MusterRollType.MUSTER_IN,
    )
    assert svc_mapper.from_row(svc_mapper.to_row(svc)) == svc


@pytest.mark.integration
def test_military_pension_bounty_casualty_and_award_mappers_roundtrip(
    valid_audit: AuditStamp,
) -> None:
    """Verify Pension, BountyLandWarrant, Casualty, and Award mappers round-trip losslessly."""
    pen_mapper = MilitaryPensionRecordMapper()
    pension = PensionVeteranClaimRecord(
        source_id=SourceID("00000000-0000-4000-8000-000000000035"),
        source_urn=SourceURN("URN:SRC:1890:US_PA:PEN_035"),
        record_category=SourceRecordCategory.MILITARY,
        description="Civil War Invalid Pension File of John Lehman",
        repository_id=RepositoryID("REP-000001"),
        audit=valid_audit,
        veteran_id=IndividualID("IND-000001"),
        veteran_name_raw="John Lehman",
        claimant_id=IndividualID("IND-000001"),
        claimant_name_raw="John Lehman",
        claimant_role=PensionClaimantRole.VETERAN,
        payment_authority=PensionPaymentAuthority.US_BUREAU_OF_PENSIONS,
        application_year=HistoricalYear(1890),
        application_number_raw="SO-812345",
        certificate_number_raw="SC-512345",
        application_location_id=LocationID("LOC-000001"),
        disability_description_raw="Gunshot wound of left shoulder",
    )
    assert pen_mapper.from_row(pen_mapper.to_row(pension)) == pension

    blw_mapper = BountyLandWarrantRecordMapper()
    warrant = BountyLandWarrantRecord(
        source_id=SourceID("00000000-0000-4000-8000-000000000036"),
        source_urn=SourceURN("URN:SRC:1855:US_PA:BLW_036"),
        record_category=SourceRecordCategory.MILITARY,
        description="Bounty Land Warrant 160 Acres, Act of 1855",
        repository_id=RepositoryID("REP-000001"),
        audit=valid_audit,
        veteran_id=IndividualID("IND-000001"),
        veteran_name_raw="John Lehman",
        warrantee_id=IndividualID("IND-000001"),
        warrantee_name_raw="John Lehman",
        claimant_role=PensionClaimantRole.VETERAN,
        bounty_act=BountyLandAct.ACT_OF_1855,
        warrant_number_raw="BLWt-45102-160-55",
        acreage=160,
        warrant_year=HistoricalYear(1855),
        patent_location_id=LocationID("LOC-000001"),
        assignee_id=IndividualID("IND-000002"),
    )
    assert blw_mapper.from_row(blw_mapper.to_row(warrant)) == warrant

    cas_mapper = MilitaryCasualtyRecordMapper()
    casualty = CombatCasualtyRecord(
        source_id=SourceID("00000000-0000-4000-8000-000000000037"),
        source_urn=SourceURN("URN:SRC:1862:US_MD:CAS_037"),
        record_category=SourceRecordCategory.MILITARY,
        description="Antietam Casualty Roll Entry",
        repository_id=RepositoryID("REP-000001"),
        audit=valid_audit,
        servicemember_id=IndividualID("IND-000001"),
        servicemember_name_raw="John Lehman",
        branch=MilitaryBranch.ARMY,
        casualty_category=CasualtyCategory.WOUNDED_IN_ACTION,
        casualty_year=HistoricalYear(1862),
        unit_designation_raw="130th PA Infantry",
        rank_raw="Private",
        casualty_location_id=LocationID("LOC-000001"),
        engagement_name_raw="Battle of Antietam",
    )
    assert cas_mapper.from_row(cas_mapper.to_row(casualty)) == casualty

    awd_mapper = MilitaryAwardRecordMapper()
    award = MilitaryAwardRecord(
        source_id=SourceID("00000000-0000-4000-8000-000000000038"),
        source_urn=SourceURN("URN:SRC:1918:US_PA:AWD_038"),
        record_category=SourceRecordCategory.MILITARY,
        description="Purple Heart Citation",
        repository_id=RepositoryID("REP-000001"),
        audit=valid_audit,
        recipient_id=IndividualID("IND-000001"),
        recipient_name_raw="John Lehman",
        award_name_raw="Purple Heart",
        branch=MilitaryBranch.ARMY,
        award_tier=MilitaryAwardTier.PURPLE_HEART,
        award_scope=AwardScope.WOUND_IN_ACTION,
        award_year=HistoricalYear(1932),
        action_year=HistoricalYear(1918),
        is_posthumous=False,
        action_location_id=LocationID("LOC-000001"),
    )
    assert awd_mapper.from_row(awd_mapper.to_row(award)) == award


# ==============================================================================
# GROUP 4: Error Handling & Validation Failures
# Note: EntityMappingError guards and unknown polymorphic discriminators (RARE-04).
# ==============================================================================


@pytest.mark.unit
@pytest.mark.regression
@pytest.mark.parametrize(
    "mapper_cls",
    [
        ImmigrationManifestRecordMapper,
        NaturalizationRecordMapper,
        MilitaryDraftRecordMapper,
        MilitaryServiceRecordMapper,
        MilitaryPensionRecordMapper,
        BountyLandWarrantRecordMapper,
        MilitaryCasualtyRecordMapper,
        MilitaryAwardRecordMapper,
    ],
    ids=lambda cls: cls.__name__,
)
def test_immigration_military_to_row_invalid_entity_raises_error(
    mapper_cls: Callable[[], BaseRowMapper[Any]],
) -> None:
    """Verify invalid entities passed to to_row raise EntityMappingError."""
    with pytest.raises(EntityMappingError):
        mapper_cls().to_row(object())


@pytest.mark.unit
@pytest.mark.regression
@pytest.mark.parametrize(
    "mapper_cls",
    [
        ImmigrationManifestRecordMapper,
        NaturalizationRecordMapper,
        BountyLandWarrantRecordMapper,
        MilitaryAwardRecordMapper,
    ],
    ids=lambda cls: cls.__name__,
)
def test_immigration_military_single_mappers_from_row_errors(
    mapper_cls: Callable[[], BaseRowMapper[Any]],
) -> None:
    """Verify empty or corrupt payload_json raises EntityMappingError on single mappers."""
    mapper = mapper_cls()
    with pytest.raises(EntityMappingError, match="Missing or invalid 'payload_json'"):
        mapper.from_row({"payload_json": ""})
    with pytest.raises(EntityMappingError, match="Failed to hydrate"):
        mapper.from_row({"payload_json": "{bad-json"})


@pytest.mark.unit
@pytest.mark.regression
@pytest.mark.parametrize(
    "mapper_cls",
    [
        MilitaryDraftRecordMapper,
        MilitaryServiceRecordMapper,
        MilitaryPensionRecordMapper,
        MilitaryCasualtyRecordMapper,
    ],
    ids=lambda cls: cls.__name__,
)
def test_military_polymorphic_mappers_unknown_discriminator_raises_error(
    mapper_cls: Callable[[], BaseRowMapper[Any]],
) -> None:
    """Verify unknown or missing record_class raises EntityMappingError (RARE-04)."""
    poly_mapper = mapper_cls()
    with pytest.raises(EntityMappingError, match="Unknown .* record_class"):
        poly_mapper.from_row({"record_class": "UnknownClass", "payload_json": "{}"})
    with pytest.raises(EntityMappingError, match="Unknown .* record_class"):
        poly_mapper.from_row({"payload_json": "{}"})


@pytest.mark.unit
@pytest.mark.regression
def test_military_draft_mapper_payload_and_helper_errors() -> None:
    """Verify None/corrupt payload_json on MilitaryDraftRecordMapper and _hydrate_polymorphic_record."""
    with pytest.raises(EntityMappingError, match="Missing or invalid 'payload_json'"):
        MilitaryDraftRecordMapper().from_row(
            {"record_class": "WwiDraftCardRecord", "payload_json": None}
        )

    with pytest.raises(EntityMappingError, match="Failed to hydrate military draft"):
        MilitaryDraftRecordMapper().from_row(
            {"record_class": "WwiDraftCardRecord", "payload_json": "{bad-json"}
        )

    with pytest.raises(EntityMappingError):
        _hydrate_polymorphic_record(
            {"record_class": "WwiDraftCardRecord", "payload_json": "{}"},
            {"WwiDraftCardRecord": WwiDraftCardRecord},
            "draft",
        )
