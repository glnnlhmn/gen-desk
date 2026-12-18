"""Path: tests/test_gen_desk/test_repository/test_entity/test_repository.py

Unit, integration, and regression tests for core entity SQLite repositories.

Operational Role:
    1:1 verification suite for src/gda/repository/entity/repository.py.
    Validates CRUD and specialized analytical queries across LocationRepository,
    SiteRepository, OrganizationRepository, IndividualRepository, FamilyRepository,
    and FactRepository.
"""

from __future__ import annotations

import pytest

import gen_desk.repository.entity.repository as entity_repo_mod
from gen_desk.core.enums.core import FactType
from gen_desk.core.enums.location import JurisdictionCategory
from gen_desk.core.enums.orgs import OrganizationCategory
from gen_desk.core.enums.site import SiteType
from gen_desk.core.enums.vital import UnionType
from gen_desk.db.session import DatabaseSessionManager
from gen_desk.model.atom.gender import GenderAtom
from gen_desk.model.atom.id import (
    FactID,
    FamilyID,
    IndividualID,
    LocationID,
    OrganizationID,
    SiteID,
)
from gen_desk.model.base.audit import AuditStamp
from gen_desk.model.base.family import ChildLink, FamilyUnion
from gen_desk.model.base.name import NamePerson, NameThing
from gen_desk.model.entity.fact import Fact
from gen_desk.model.entity.family import Family
from gen_desk.model.entity.individual import Individual
from gen_desk.model.entity.location import Location
from gen_desk.model.entity.organization import Organization
from gen_desk.model.entity.site import Site
from gen_desk.repository.entity.repository import (
    FactRepository,
    FamilyRepository,
    IndividualRepository,
    LocationRepository,
    OrganizationRepository,
    SiteRepository,
)
from gen_desk.repository.errors import RecordNotFoundError

__version__ = "1.1.1+build.2"


# ==============================================================================
# GROUP 1: Smoke & Primary Entrypoints
# Note: Public __all__ manifest and table name wiring smoke checks.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.smoke
@pytest.mark.integrity
def test_entity_repositories_dunder_all_and_table_names(
    seeded_session: DatabaseSessionManager,
) -> None:
    """Verify gda.repository.entity.repository.__all__ and table name bindings."""
    assert entity_repo_mod.__all__ == sorted(entity_repo_mod.__all__)
    assert LocationRepository(session_manager=seeded_session).table_name == "locations"
    assert SiteRepository(session_manager=seeded_session).table_name == "sites"
    assert OrganizationRepository(session_manager=seeded_session).table_name == "organizations"
    assert IndividualRepository(session_manager=seeded_session).table_name == "individuals"
    assert FamilyRepository(session_manager=seeded_session).table_name == "families"
    assert FactRepository(session_manager=seeded_session).table_name == "facts"


# ==============================================================================
# GROUP 2: Core Logic & Happy Paths
# Note: CRUD and domain filter queries across all 6 core entity repositories.
# ==============================================================================


@pytest.mark.integration
def test_place_and_organization_repositories_crud_and_queries(
    seeded_session: DatabaseSessionManager,
    golden_audit: AuditStamp,
) -> None:
    """Verify LocationRepository, SiteRepository, and OrganizationRepository CRUD and filters."""
    loc_repo = LocationRepository(session_manager=seeded_session)
    loc = Location(
        id=LocationID("LOC-000010"),
        audit=golden_audit,
        name=NameThing.create("Carlisle Borough"),
        category=JurisdictionCategory.MUNICIPALITY,
        canonical_urn="urn:gda:loc:us:pa:cumberland:carlisle",
        parent_id=LocationID("LOC-000001"),
    )
    loc_repo.upsert(loc)
    assert loc_repo.get_or_raise("LOC-000010") == loc
    assert len(loc_repo.find_by_parent("LOC-000001")) == 1
    assert len(loc_repo.find_by_category("MUNICIPALITY")) == 1

    site_repo = SiteRepository(session_manager=seeded_session)
    site = Site(
        id=SiteID("SID-000010"),
        audit=golden_audit,
        name=NameThing.create("Old Graveyard"),
        category=SiteType.CEMETERY,
        canonical_urn="urn:gda:site:us:pa:carlisle:old_graveyard",
        location_id=LocationID("LOC-000010"),
    )
    site_repo.upsert(site)
    assert site_repo.get_or_raise("SID-000010") == site
    assert len(site_repo.find_by_location("LOC-000010")) == 1
    assert len(site_repo.find_by_category("CEMETERY")) >= 1

    org_repo = OrganizationRepository(session_manager=seeded_session)
    org = Organization(
        id=OrganizationID("ORG-000010"),
        audit=golden_audit,
        name=NameThing.create("First Presbyterian Church"),
        category=OrganizationCategory.RELIGIOUS,
        canonical_urn="urn:gda:org:us:pa:carlisle:first_presbyterian",
        location_id=LocationID("LOC-000010"),
        meeting_site_id=SiteID("SID-000010"),
    )
    org_repo.upsert(org)
    assert org_repo.get_or_raise("ORG-000010") == org
    assert len(org_repo.find_by_location("LOC-000010")) == 1
    assert len(org_repo.find_by_category("RELIGIOUS")) >= 1


@pytest.mark.integration
def test_persona_and_fact_repositories_crud_and_queries(
    seeded_session: DatabaseSessionManager,
    golden_audit: AuditStamp,
) -> None:
    """Verify IndividualRepository, FamilyRepository, and FactRepository CRUD and filters."""
    ind_repo = IndividualRepository(session_manager=seeded_session)
    ind = Individual(
        id=IndividualID("IND-000010"),
        audit=golden_audit,
        name=NamePerson(
            raw="Daniel Lehman",
            canonical="Daniel Lehman",
            given="Daniel",
            surname="Lehman",
        ),
        canonical_urn="urn:gda:ind:lehman_daniel_1820",
        gender=GenderAtom("M"),
    )
    ind_repo.upsert(ind)
    assert ind_repo.get_or_raise("IND-000010") == ind
    assert len(ind_repo.find_by_surname("Lehman")) >= 1

    fam_repo = FamilyRepository(session_manager=seeded_session)
    fam = Family(
        id=FamilyID("FAM-000010"),
        audit=golden_audit,
        canonical_urn="urn:gda:fam:lehman_miller_1875",
        union=FamilyUnion(union_type=UnionType.MARRIED),
        partner_ids=[IndividualID("IND-000001"), IndividualID("IND-000002")],
        children=[ChildLink(child_id=IndividualID("IND-000010"))],
    )
    fam_repo.upsert(fam)
    assert fam_repo.get_or_raise("FAM-000010") == fam
    assert len(fam_repo.find_by_union_type("MARRIED")) == 1

    fact_repo = FactRepository(session_manager=seeded_session)
    fact = Fact(
        id=FactID("FID-000010"),
        audit=golden_audit,
        canonical_urn="urn:gda:fact:lehman_occupation_1880",
        fact_type=FactType.OCCUPATION,
        title="Blacksmith in Carlisle",
        primary_subject_id=IndividualID("IND-000001"),
        location_id=LocationID("LOC-000001"),
        value="Blacksmith",
    )
    fact_repo.upsert(fact)
    assert fact_repo.get_or_raise("FID-000010") == fact
    assert len(fact_repo.find_by_primary_subject("IND-000001")) == 1
    assert len(fact_repo.find_by_fact_type("OCCUPATION")) == 1


# ==============================================================================
# GROUP 3: Edge Cases & Boundary Conditions
# Note: Non-matching domain filters return empty lists cleanly.
# ==============================================================================


@pytest.mark.integration
@pytest.mark.regression
def test_entity_repositories_empty_query_results(
    seeded_session: DatabaseSessionManager,
) -> None:
    """Verify domain query filters return empty lists when no rows match."""
    assert IndividualRepository(session_manager=seeded_session).find_by_surname("Zzzzz") == []
    assert FamilyRepository(session_manager=seeded_session).find_by_union_type("DIVORCED") == []
    assert FactRepository(session_manager=seeded_session).find_by_fact_type("CENSUS") == []


@pytest.mark.integration
@pytest.mark.regression
def test_entity_repositories_match_underscore_enum_values(
    seeded_session: DatabaseSessionManager,
    golden_audit: AuditStamp,
) -> None:
    """Verify category, union_type, and fact_type filters keep underscores in enum values."""
    loc_repo = LocationRepository(session_manager=seeded_session)
    loc_repo.upsert(
        Location(
            id=LocationID("LOC-000020"),
            audit=golden_audit,
            name=NameThing.create("Middlesex Township"),
            category=JurisdictionCategory.CIVIL_TOWNSHIP,
            canonical_urn="urn:gda:loc:us:pa:cumberland:middlesex",
            parent_id=LocationID("LOC-000001"),
        )
    )
    org_repo = OrganizationRepository(session_manager=seeded_session)
    org_repo.upsert(
        Organization(
            id=OrganizationID("ORG-000020"),
            audit=golden_audit,
            name=NameThing.create("Carlisle Fire Company"),
            category=OrganizationCategory.CIVIC_SERVICE,
            canonical_urn="urn:gda:org:us:pa:carlisle:fire_company",
        )
    )
    fam_repo = FamilyRepository(session_manager=seeded_session)
    fam_repo.upsert(
        Family(
            id=FamilyID("FAM-000020"),
            audit=golden_audit,
            canonical_urn="urn:gda:fam:lehman_miller_1880",
            union=FamilyUnion(union_type=UnionType.CIVIL_UNION),
            partner_ids=[IndividualID("IND-000001"), IndividualID("IND-000002")],
        )
    )
    fact_repo = FactRepository(session_manager=seeded_session)
    fact_repo.upsert(
        Fact(
            id=FactID("FID-000020"),
            audit=golden_audit,
            canonical_urn="urn:gda:fact:lehman_land_record_1880",
            fact_type=FactType.LAND_RECORD,
            title="Deed for lot on Hanover Street",
            primary_subject_id=IndividualID("IND-000001"),
        )
    )

    assert [loc.id for loc in loc_repo.find_by_category("CIVIL_TOWNSHIP")] == ["LOC-000020"]
    assert [org.id for org in org_repo.find_by_category("CIVIC_SERVICE")] == ["ORG-000020"]
    assert [fam.id for fam in fam_repo.find_by_union_type(UnionType.CIVIL_UNION)] == ["FAM-000020"]
    assert [fact.id for fact in fact_repo.find_by_fact_type(" LAND_RECORD ")] == ["FID-000020"]


# ==============================================================================
# GROUP 4: Error Handling & Validation Failures
# Note: Missing primary key lookups raise RecordNotFoundError.
# ==============================================================================


@pytest.mark.integration
@pytest.mark.regression
def test_entity_repositories_missing_id_raises_record_not_found(
    seeded_session: DatabaseSessionManager,
) -> None:
    """Verify get_or_raise raises RecordNotFoundError on unknown entity SmartIDs."""
    with pytest.raises(RecordNotFoundError):
        LocationRepository(session_manager=seeded_session).get_or_raise("LOC-999999")
    with pytest.raises(RecordNotFoundError):
        IndividualRepository(session_manager=seeded_session).get_or_raise("IND-999999")


# ==============================================================================
# GROUP 5: Filesystem, CLI & Integration
# Note: Placeholder group for integration parity.
# ==============================================================================


# ==============================================================================
# GROUP 6: Integrity & Invariants
# Note: Placeholder group for invariant parity.
# ==============================================================================
