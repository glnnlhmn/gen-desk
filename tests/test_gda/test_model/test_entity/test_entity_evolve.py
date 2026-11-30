"""Path: tests/test_gda/test_model/test_entity/test_entity_evolve.py

Focused unit, regression, and integrity test suite for entity evolve() contracts.

Operational Role:
    Verifies guarded copy-on-write multi-field atomic evolution (evolve()),
    field coercion hooks, no-op identity preservation, defensive list copying,
    read-only/unknown key rejection, cross-field invariant checks, and legacy
    _compat update_* parity across all 6 gda.model.entity classes.
"""

from __future__ import annotations

from typing import Any

import pytest

from gda.core.enums.core import AssociatedRole, FactType
from gda.core.enums.location import JurisdictionCategory
from gda.core.enums.orgs import OrganizationCategory
from gda.core.enums.site import SiteType
from gda.core.enums.vital import PedigreeType, UnionDissolutionType, UnionType
from gda.core.errors import ModelFormatError
from gda.model.atom.id import (
    IndividualID,
    LocationID,
    OrganizationID,
    SiteID,
)
from gda.model.base.entity import BaseEntity
from gda.model.entity.fact import Fact
from gda.model.entity.family import Family
from gda.model.entity.individual import Individual
from gda.model.entity.location import Location
from gda.model.entity.organization import Organization
from gda.model.entity.site import Site

__version__ = "1.0.0+build.1"


# ==============================================================================
# GROUP 1: Smoke & Primary Entrypoints
# Note: Representative multi-field atomic evolve() smoke check on Site.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.smoke
def test_site_evolve_atomic_multi_field_coercion_and_dirty_flag(golden_site: Site) -> None:
    """Verify Site.evolve() coerces multiple fields in one atomic snapshot and marks dirty."""
    evolved = golden_site.evolve(
        name="Bow Center Church",
        category="church",
        location_id="LOC-000003",
        is_active=True,
    )

    assert evolved is not golden_site
    assert evolved.canonical_name == "Bow Center Church"
    assert evolved.category is SiteType.CHURCH
    assert evolved.location_id == LocationID("LOC-000003")
    assert evolved.is_active is True
    assert evolved.is_dirty is True
    assert golden_site.is_dirty is False
    assert golden_site.category is SiteType.CEMETERY


# ==============================================================================
# GROUP 2: Core Logic & Happy Paths
# Note: Per-entity atomic evolve() coercions and legacy _compat wrapper parity.
# ==============================================================================


@pytest.mark.unit
def test_location_evolve_atomic_coercion_and_lineage_lists(sample_location: Location) -> None:
    """Verify Location.evolve() coerces name, category, parent_id, and lineage IDs atomically."""
    preds = ["LOC-000001"]
    succs = ["LOC-000009"]

    evolved = sample_location.evolve(
        name="Bow Township",
        category="municipality",
        parent_id="LOC-000002",
        predecessor_ids=preds,
        successor_ids=succs,
        is_unincorporated=True,
    )
    # Mutating caller lists after evolve() must not leak into frozen entity state.
    preds.append("LOC-000099")
    succs.clear()

    assert evolved.canonical_name == "Bow Township"
    assert evolved.category is JurisdictionCategory.MUNICIPALITY
    assert evolved.parent_id == LocationID("LOC-000002")
    assert evolved.predecessor_ids == [LocationID("LOC-000001")]
    assert evolved.successor_ids == [LocationID("LOC-000009")]
    assert evolved.is_unincorporated is True
    assert evolved.is_dirty is True


@pytest.mark.unit
def test_organization_evolve_atomic_coercion_and_compat_parity(
    valid_organization: Organization,
) -> None:
    """Verify Organization.evolve() coerces hierarchy/place fields and matches update_* parity."""
    evolved = valid_organization.evolve(
        name="Eureka Lodge No. 70",
        category="fraternal",
        parent_org_id="ORG-000002",
        location_id="LOC-000010",
        meeting_site_id="SID-000020",
        is_active=False,
    )

    assert evolved.canonical_name == "Eureka Lodge No. 70"
    assert evolved.category is OrganizationCategory.FRATERNAL
    assert evolved.parent_org_id == OrganizationID("ORG-000002")
    assert evolved.location_id == LocationID("LOC-000010")
    assert evolved.meeting_site_id == SiteID("SID-000020")
    assert evolved.is_active is False
    assert evolved.is_dirty is True

    # Legacy _compat wrapper delegates identically to evolve().
    via_legacy = valid_organization.update_category("fraternal")
    assert via_legacy.category is OrganizationCategory.FRATERNAL
    assert via_legacy.is_dirty is True


@pytest.mark.unit
def test_individual_evolve_atomic_living_toggle_and_coercions(
    valid_individual: Individual,
) -> None:
    """Verify Individual.evolve() atomically clears death bounds when toggling to living."""
    living = valid_individual.evolve(
        name="Jonathan E. Smith",
        gender="Male",
        birth_date="1842-05-14",
        birth_place_id="SID-000005",
        is_deceased=False,
        death_date=None,
        death_place_id=None,
    )

    assert living.full_name == "Jonathan E. Smith"
    assert living.gender.value == "M"
    assert living.birth_place_id == SiteID("SID-000005")
    assert living.is_deceased is False
    assert living.death_date is None
    assert living.death_place_id is None
    assert living.is_dirty is True


@pytest.mark.unit
def test_family_evolve_atomic_union_partners_and_children(valid_family: Family) -> None:
    """Verify Family.evolve() coerces union dict, partner IDs, and child tuples atomically."""
    evolved = valid_family.evolve(
        union={"union_type": "COMMON_LAW", "dissolution_type": "DEATH"},
        partner_ids=["IND-000301", "IND-000302"],
        children=[("IND-000401", "Foster")],
    )

    assert evolved.union_type is UnionType.COMMON_LAW
    assert evolved.dissolution_type is UnionDissolutionType.DEATH
    assert evolved.partner_ids == [IndividualID("IND-000301"), IndividualID("IND-000302")]
    assert len(evolved.children) == 1
    assert evolved.children[0].pedigree is PedigreeType.FOSTER
    assert evolved.is_dirty is True


@pytest.mark.unit
def test_fact_evolve_atomic_fields_participants_and_citations(valid_fact: Fact) -> None:
    """Verify Fact.evolve() coerces scalar fields, participants, and citations atomically."""
    evolved = valid_fact.evolve(
        title="  Baptism of John Smith  ",
        fact_type="baptism",
        date="1842-06-01",
        location_id="LOC-000011",
        site_id="SID-000021",
        value="  First Parish  ",
        description="  Parish register p. 12  ",
        narrative="  Recorded by pastor.  ",
        participants=[{"individual_id": "IND-000009", "role": "CLERGY"}],
        citations=[{"citation_text": "Parish Register Vol. 1, p. 12"}],
    )

    assert evolved.title == "Baptism of John Smith"
    assert evolved.fact_type is FactType.BAPTISM
    assert evolved.location_id == LocationID("LOC-000011")
    assert evolved.site_id == SiteID("SID-000021")
    assert evolved.value == "First Parish"
    assert evolved.description == "Parish register p. 12"
    assert evolved.narrative == "Recorded by pastor."
    assert evolved.participants[0].role is AssociatedRole.CLERGY
    assert evolved.citations[0].citation_text == "Parish Register Vol. 1, p. 12"
    assert evolved.is_dirty is True


# ==============================================================================
# GROUP 3: Edge Cases & Boundary Conditions
# Note: Empty and no-op evolve() identity preservation across all 6 entities.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.regression
@pytest.mark.parametrize(
    ("fixture_name", "noop_kwargs"),
    [
        ("golden_site", {"is_active": False, "category": "CEMETERY"}),
        ("sample_location", {"is_primary_local_authority": True, "parent_id": "LOC-000003"}),
        ("valid_organization", {"is_active": True, "category": "VETERANS"}),
        ("valid_individual", {"gender": "M", "is_deceased": True}),
        ("valid_family", {"partner_ids": ["IND-000101", "IND-000102"]}),
        ("valid_fact", {"title": "  Birth of John Smith  ", "fact_type": "birth"}),
    ],
    ids=["site", "location", "organization", "individual", "family", "fact"],
)
def test_entity_evolve_empty_and_noop_preserve_identity(
    request: pytest.FixtureRequest,
    fixture_name: str,
    noop_kwargs: dict[str, Any],
) -> None:
    """Verify empty and identical-value evolve() calls return self without setting _dirty."""
    entity: BaseEntity[Any] = request.getfixturevalue(fixture_name)

    assert entity.evolve() is entity
    assert entity.evolve(**noop_kwargs) is entity
    assert entity.is_dirty is False


# ==============================================================================
# GROUP 4: Error Handling & Validation Failures
# Note: Read-only key guards, unknown keys, and cross-field invariant failures.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.regression
@pytest.mark.parametrize(
    "fixture_name",
    [
        "golden_site",
        "sample_location",
        "valid_organization",
        "valid_individual",
        "valid_family",
        "valid_fact",
    ],
    ids=["site", "location", "organization", "individual", "family", "fact"],
)
def test_entity_evolve_rejects_readonly_and_unknown_fields(
    request: pytest.FixtureRequest,
    fixture_name: str,
) -> None:
    """Verify evolve() blocks mutating id or _dirty and rejects unknown field names."""
    entity: BaseEntity[Any] = request.getfixturevalue(fixture_name)

    with pytest.raises(ModelFormatError, match="Cannot mutate read-only field 'id'"):
        entity.evolve(id=entity.id)

    with pytest.raises(ModelFormatError, match="Cannot mutate read-only field '_dirty'"):
        entity.evolve(_dirty=True)

    with pytest.raises(ModelFormatError, match="Unknown field 'not_a_real_field'"):
        entity.evolve(not_a_real_field="bad")


@pytest.mark.unit
@pytest.mark.regression
def test_entity_evolve_enforces_domain_and_cross_field_invariants(
    sample_location: Location,
    valid_organization: Organization,
    valid_individual: Individual,
    valid_family: Family,
    valid_fact: Fact,
) -> None:
    """Verify evolve() runs __post_init__ invariants on the evolved snapshot."""
    with pytest.raises(ModelFormatError, match="cannot be its own parent"):
        sample_location.evolve(parent_id=sample_location.id)

    with pytest.raises(ModelFormatError, match="cannot be its own parent_org_id"):
        valid_organization.evolve(parent_org_id=valid_organization.id)

    with pytest.raises(
        ModelFormatError, match="cannot define death_date while is_deceased is False"
    ):
        valid_individual.evolve(is_deceased=False)

    with pytest.raises(ModelFormatError, match="cannot exceed 2 partners"):
        valid_family.evolve(partner_ids=["IND-000101", "IND-000102", "IND-000103"])

    with pytest.raises(ModelFormatError, match="Fact 'title' cannot be empty or whitespace"):
        valid_fact.evolve(title="   ")
