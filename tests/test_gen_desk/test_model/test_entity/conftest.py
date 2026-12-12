"""Path: tests/test_gen_desk/test_model/test_entity/conftest.py

Shared pytest fixtures and entity helpers for the gda.model.entity suite.

Operational Role:
    Centralizes domain entity fixtures (Fact, Family, Individual, Location,
    Organization, Site, citations, names, notes, and date bounds) and
    entity-specific dirty-state mutator assertion helpers. Inherits shared
    model fixtures and assert_model_frozen_attr from
    tests/test_gda/test_model/conftest.py.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import pytest

from gen_desk.core.enums.archival import NoteType
from gen_desk.core.enums.core import AssociatedRole, FactType
from gen_desk.core.enums.date import DateModifier
from gen_desk.core.enums.location import JurisdictionCategory
from gen_desk.core.enums.orgs import OrganizationCategory
from gen_desk.core.enums.site import SiteType
from gen_desk.core.enums.vital import (
    HistoricNameType,
    PedigreeType,
    UnionDissolutionType,
    UnionType,
)
from gen_desk.model.atom.date import DateString
from gen_desk.model.atom.gender import GenderAtom
from gen_desk.model.atom.geo import Latitude, Longitude
from gen_desk.model.atom.id import (
    FactID,
    FamilyID,
    IndividualID,
    LocationID,
    OrganizationID,
    SiteID,
)
from gen_desk.model.base.address import Address
from gen_desk.model.base.audit import AuditStamp
from gen_desk.model.base.date import EventDate, TimePeriod
from gen_desk.model.base.family import ChildLink, FamilyUnion
from gen_desk.model.base.geo import Coordinates
from gen_desk.model.base.name import HistoricVariant, NamePerson, NameThing
from gen_desk.model.base.note import Note
from gen_desk.model.base.source import SourceReference
from gen_desk.model.entity.fact import Fact, FactParticipant
from gen_desk.model.entity.family import Family
from gen_desk.model.entity.individual import Individual
from gen_desk.model.entity.location import Location
from gen_desk.model.entity.organization import Organization
from gen_desk.model.entity.site import Site

__version__ = "1.0.1+build.1"


def assert_frozen_and_dirty_cycle(entity: Any, mutator: Callable[[Any], Any]) -> Any:
    """Assert copy-on-write mutator marks entity dirty and supports clean/dirty toggles."""
    assert entity.is_dirty is False
    updated = mutator(entity)
    assert updated is not entity
    assert updated.is_dirty is True

    cleaned = updated.mark_clean()
    assert cleaned.is_dirty is False

    re_dirtied = cleaned.mark_dirty()
    assert re_dirtied.is_dirty is True
    return updated


@pytest.fixture
def six_note_bundle() -> list[Note]:
    """Provide a 6-note research bundle spanning multiple NoteType categories."""
    return [
        Note.create(
            note_id="NOT-000001",
            text="Census records confirm residence in Merrimack County.",
            title="Census Residence",
            note_type=NoteType.RESEARCH,
            tags=["census", "merrimack"],
        ),
        Note.create(
            note_id="NOT-000002",
            text="Tombstone inscription lists birth year as 1841 instead of 1842.",
            title="Birth Year Conflict",
            note_type=NoteType.DISCREPANCY,
            tags=["headstone", "conflict"],
        ),
        Note.create(
            note_id="NOT-000003",
            text="Town clerk register verified in Bow archive.",
            title="Register Proof",
            note_type=NoteType.PROOF,
            tags=["bow", "vital"],
        ),
        Note.create(
            note_id="NOT-000004",
            text="Tax inventory lists 40 acres of improved land.",
            title="Tax Assessment",
            note_type=NoteType.RESEARCH,
            tags=["tax", "census"],
        ),
        Note.create(
            note_id="NOT-000005",
            text="Surname spelled Smyth on militia muster roll.",
            title="Surname Spelling Variance",
            note_type=NoteType.DISCREPANCY,
            tags=["spelling", "militia"],
        ),
        Note.create(
            note_id="NOT-000006",
            text="Probate docket names surviving spouse and children.",
            title="Probate Docket",
            note_type=NoteType.RESEARCH,
            tags=["probate"],
        ),
    ]


@pytest.fixture
def valid_citation() -> SourceReference:
    """Provide a valid synthetic SourceReference fixture matching model contracts."""
    return SourceReference.create(
        source_id="a0000000-0000-4000-8000-000000000001",
        citation_text="Page 42, Entry 15",
    )


@pytest.fixture
def valid_fact(golden_audit: AuditStamp, valid_citation: SourceReference) -> Fact:
    """Provide a fully populated Fact fixture."""
    p1 = FactParticipant.create(
        individual_id="IND-000002",
        role=AssociatedRole.INFORMANT,
        notes="Attending neighbor",
    )
    return Fact(
        id=FactID("FID-000001"),
        audit=golden_audit,
        canonical_urn="urn:gda:fact:smith_birth_1842",
        fact_type=FactType.BIRTH,
        title="Birth of John Smith",
        primary_subject_id=IndividualID("IND-000001"),
        date=EventDate.create("1842-05-12"),
        location_id=LocationID("LOC-000010"),
        site_id=SiteID("SID-000020"),
        value="Born at home",
        description="Recorded in City Register Vol. 3",
        narrative="First child born to the family.",
        participants=[p1],
        citations=[valid_citation],
    )


@pytest.fixture
def valid_period() -> TimePeriod:
    """Fixture providing a standard bounded temporal interval for marriage."""
    marr = EventDate(date=DateString(value="1865-04-12"))
    div = EventDate(date=DateString(value="1880-09-01"))
    return TimePeriod(start_date=marr, end_date=div)


@pytest.fixture
def valid_family(golden_audit: AuditStamp, valid_period: TimePeriod) -> Family:
    """Fixture providing a complete standard Family instance."""
    p1 = IndividualID(value="IND-000101")
    p2 = IndividualID(value="IND-000102")
    c1 = ChildLink(child_id=IndividualID(value="IND-000201"), pedigree=PedigreeType.BIRTH)
    c2 = ChildLink(child_id=IndividualID(value="IND-000202"), pedigree=PedigreeType.ADOPTED)
    union = FamilyUnion(
        union_type=UnionType.MARRIED,
        dissolution_type=UnionDissolutionType.DIVORCE,
        period=valid_period,
    )

    return Family(
        id=FamilyID(value="FAM-000001"),
        audit=golden_audit,
        canonical_urn="urn:gda:fam:smith_jones_1865",
        union=union,
        partner_ids=[p1, p2],
        children=[c1, c2],
    )


@pytest.fixture
def valid_name() -> NamePerson:
    """Fixture providing a structured NamePerson instance."""
    return NamePerson.create(
        raw="Johnathan Edward Smith",
        given="Johnathan",
        middle="Edward",
        surname="Smith",
        aliases=["Johnny"],
        married=["Jones"],
    )


@pytest.fixture
def point_birth_date() -> EventDate:
    """Fixture providing a standard point birth date."""
    return EventDate.create("1842-05-12")


@pytest.fixture
def point_death_date() -> EventDate:
    """Fixture providing a standard point death date."""
    return EventDate.create("1910-10-15")


@pytest.fixture
def range_death_date() -> EventDate:
    """Fixture providing a bounded BETWEEN death date."""
    return EventDate.create("1910-01-01", DateModifier.BETWEEN, "1912-12-31")


@pytest.fixture
def valid_individual(
    golden_audit: AuditStamp,
    valid_name: NamePerson,
    point_birth_date: EventDate,
    range_death_date: EventDate,
) -> Individual:
    """Fixture providing a complete standard Individual instance with NamePerson."""
    return Individual(
        id=IndividualID(value="IND-000101"),
        audit=golden_audit,
        name=valid_name,
        canonical_urn="urn:gda:ind:smith_johnathan_1842",
        gender=GenderAtom("M"),
        birth_date=point_birth_date,
        death_date=range_death_date,
        birth_place_id=LocationID(value="LOC-000010"),
        death_place_id=SiteID(value="SID-000020"),
    )


@pytest.fixture
def sample_period() -> TimePeriod:
    """Fixture providing a standard bounded temporal period."""
    return TimePeriod(
        start_date=EventDate(date=DateString("1727"), modifier=DateModifier.EXACT),
        end_date=EventDate(date=DateString("1900"), modifier=DateModifier.EXACT),
    )


@pytest.fixture
def sample_coords() -> Coordinates:
    """Fixture providing standard benchmark spatial coordinates."""
    return Coordinates(latitude=Latitude(43.1319), longitude=Longitude(-71.5497))


@pytest.fixture
def sample_location(
    golden_audit: AuditStamp, sample_period: TimePeriod, sample_coords: Coordinates
) -> Location:
    """Fixture providing a complete standard Location instance with NameThing."""
    hv = HistoricVariant.create(
        raw="Bow Mills",
        name="Bow Mills",
        historic_name_type=HistoricNameType.COLLOQUIAL,
    )
    name_obj = NameThing.create(
        raw="Bow",
        canonical="Bow",
        aliases=["Bow Town"],
        alt_spellings=["Bowe"],
        historic=[hv],
    )
    return Location(
        id=LocationID("LOC-000004"),
        audit=golden_audit,
        name=name_obj,
        category=JurisdictionCategory.CIVIL_TOWNSHIP,
        canonical_urn="urn:gda:loc:us:nh:merrimack:bow",
        parent_id=LocationID("LOC-000003"),
        is_primary_local_authority=True,
        is_unincorporated=False,
        period=sample_period,
        coordinates=sample_coords,
    )


@pytest.fixture
def golden_period() -> TimePeriod:
    """Fixture providing a standard bounded temporal period."""
    return TimePeriod(
        start_date=EventDate(date=DateString("1730"), modifier=DateModifier.EXACT),
        end_date=EventDate(date=DateString("1920"), modifier=DateModifier.ABOUT),
    )


@pytest.fixture
def golden_address() -> Address:
    """Fixture providing a structured Address instance."""
    return Address(
        address_line_1="Woodhill Hook Road",
        city="Bow",
        state="NH",
        postal_code="03304",
    )


@pytest.fixture
def golden_site(
    golden_audit: AuditStamp, golden_period: TimePeriod, golden_address: Address
) -> Site:
    """Fixture providing a complete standard Site instance with NameThing."""
    site_id = SiteID("SID-000001")
    loc_id = LocationID("LOC-000004")
    coords = Coordinates(latitude=Latitude(43.1319), longitude=Longitude(-71.5497))
    hv = HistoricVariant.create(
        raw="Center Burying Ground",
        name="Center Burying Ground",
        historic_name_type=HistoricNameType.COLLOQUIAL,
    )
    name_obj = NameThing.create(
        raw="Old Bow Center Cemetery",
        canonical="Old Bow Center Cemetery",
        aliases=["Town Hall Graveyard"],
        historic=[hv],
    )

    return Site(
        id=site_id,
        audit=golden_audit,
        name=name_obj,
        category=SiteType.CEMETERY,
        canonical_urn="urn:gda:site:us:nh:merrimack:bow:old-bow-center-cemetery",
        location_id=loc_id,
        address=golden_address,
        coordinates=coords,
        period=golden_period,
        is_active=False,
    )


@pytest.fixture
def valid_organization(golden_audit: AuditStamp, golden_period: TimePeriod) -> Organization:
    """Fixture providing a complete standard Organization instance."""
    return Organization.create(
        org_id=OrganizationID("ORG-000411"),
        name="VFW Post 411",
        category=OrganizationCategory.VETERANS,
        canonical_urn="urn:gda:org:us:nh:concord:vfw_post_411",
        parent_org_id=OrganizationID("ORG-000001"),
        location_id=LocationID("LOC-000004"),
        meeting_site_id=SiteID("SID-000001"),
        period=golden_period,
        is_active=True,
        audit=golden_audit,
    )
