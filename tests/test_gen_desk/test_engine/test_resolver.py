"""Path: tests/test_gen_desk/test_engine/test_resolver.py

Atomized unit, regression, and smoke test suite for IndividualFamilyResolver.
"""

from __future__ import annotations

from collections.abc import Callable

import pytest
from hypothesis import given
from hypothesis import strategies as st

from gen_desk.core.enums.vital import PedigreeType
from gen_desk.engine.resolver import IndividualFamilyResolver
from gen_desk.model.atom.id import FamilyID, IndividualID
from gen_desk.model.base.family import ChildLink
from gen_desk.model.entity.family import Family
from gen_desk.model.entity.individual import Individual
from gen_desk.model.xref.individual_family_xref import IndividualFamilyXRef

__version__ = "1.0.1+build.1"


# ==============================================================================
# GROUP 1: Smoke & Primary Entrypoints
# Note: Bulk hydration factories and primary kinship graph gateway checks.
# ==============================================================================


@pytest.mark.smoke
def test_from_collections_hydrates_individuals_and_families(
    individual_factory: Callable[[str, str, str], Individual],
    family_factory: Callable[[str, list[IndividualID], list[ChildLink]], Family],
) -> None:
    """Verify bulk ingestion from Individual and Family collections."""
    ind = individual_factory("IND-000001", "John", "Doe")
    fam = family_factory("FAM-000001", [ind.id], [])

    resolver = IndividualFamilyResolver.from_collections(individuals=[ind], families=[fam])
    assert resolver.edge_count == 1
    assert resolver.get_families_as_partner(ind.id) == (fam.id,)


# ==============================================================================
# GROUP 2: Core Logic & Happy Paths
# Note: Pure in-memory edge registration, bidirectional queries, and Hypothesis invariants.
# ==============================================================================


@pytest.mark.unit
def test_resolver_init_empty_state_and_introspection() -> None:
    """Verify clean initialization, zero edge count, and .help() discovery."""
    resolver = IndividualFamilyResolver()
    assert resolver.edge_count == 0
    assert resolver.last_compiled.value is not None
    assert resolver.export_xrefs() == []

    help_doc = IndividualFamilyResolver.help(as_str=True)
    assert help_doc is not None
    assert "IndividualFamilyResolver" in help_doc


@pytest.mark.unit
def test_from_xrefs_bulk_hydration() -> None:
    """Verify hydrating directly from an iterable of IndividualFamilyXRef edges."""
    edge = IndividualFamilyXRef.create(
        family_id=FamilyID("FAM-000001"),
        individual_id=IndividualID("IND-000002"),
        is_partner=False,
    )
    resolver = IndividualFamilyResolver.from_xrefs([edge])
    assert resolver.edge_count == 1
    assert resolver.get_families_as_child(IndividualID("IND-000002")) == (FamilyID("FAM-000001"),)


@pytest.mark.unit
def test_add_xref_partner_and_child_lists() -> None:
    """Verify partner and child edge registration."""
    resolver = IndividualFamilyResolver()
    p1 = IndividualID("IND-000001")
    c1 = IndividualID("IND-000002")
    fam = FamilyID("FAM-000001")

    resolver.add_xref(IndividualFamilyXRef.create(family_id=fam, individual_id=p1, is_partner=True))
    resolver.add_xref(
        IndividualFamilyXRef.create(
            family_id=fam,
            individual_id=c1,
            is_partner=False,
            pedigree=PedigreeType.BIRTH,
        )
    )
    assert resolver.edge_count == 2


@pytest.mark.unit
def test_spouses_children_and_parents_traversals(
    family_factory: Callable[[str, list[IndividualID], list[ChildLink]], Family],
) -> None:
    """Verify bidirectional kinship traversals across partners, children, and parents."""
    father = IndividualID("IND-000001")
    mother = IndividualID("IND-000002")
    child1 = IndividualID("IND-000003")
    child2 = IndividualID("IND-000004")
    stepchild = IndividualID("IND-000005")

    fam = family_factory(
        "FAM-000001",
        [father, mother],
        [
            ChildLink(child_id=child1, pedigree=PedigreeType.BIRTH),
            ChildLink(child_id=child2, pedigree=PedigreeType.ADOPTED),
            ChildLink(child_id=stepchild, pedigree=PedigreeType.STEP),
        ],
    )

    resolver = IndividualFamilyResolver()
    resolver.index_family(fam)

    assert resolver.get_spouses(father) == (mother,)
    assert resolver.get_spouses(mother) == (father,)
    assert resolver.get_children(father) == (child1, child2, stepchild)
    assert resolver.get_parents(child1) == (father, mother)
    assert resolver.get_pedigree_for_child(child1, fam.id) == PedigreeType.BIRTH
    assert resolver.get_pedigree_for_child(child2, fam.id) == PedigreeType.ADOPTED
    assert resolver.get_pedigree_for_child(stepchild, fam.id) == PedigreeType.STEP
    assert resolver.get_pedigree_for_child(IndividualID("IND-000099"), fam.id) is None


@pytest.mark.unit
@given(
    edges=st.lists(
        st.tuples(
            st.integers(min_value=1, max_value=5),
            st.integers(min_value=1, max_value=8),
            st.booleans(),
        ),
        min_size=1,
        max_size=20,
    )
)
def test_hypothesis_add_and_evict_preserves_edge_count_invariant(
    edges: list[tuple[int, int, bool]],
) -> None:
    """Verify edge_count matches exported edges across arbitrary add/evict sequences."""
    resolver = IndividualFamilyResolver()
    for fam_num, ind_num, is_partner in edges:
        edge = IndividualFamilyXRef.create(
            family_id=FamilyID(f"FAM-{fam_num:06d}"),
            individual_id=IndividualID(f"IND-{ind_num:06d}"),
            is_partner=is_partner,
        )
        resolver.add_xref(edge)

    assert resolver.edge_count == len(resolver.export_xrefs())
    resolver.evict_entity(IndividualID("IND-000001"))
    assert resolver.edge_count == len(resolver.export_xrefs())


# ==============================================================================
# GROUP 3: Edge Cases & Boundary Conditions
# Note: Deduplication, pre-populated index list guards, empty lookups, and eviction branches.
# ==============================================================================


@pytest.mark.regression
def test_add_xref_idempotent_and_preserves_timestamp() -> None:
    """Verify duplicate edge insertion is a no-op and does not churn last_compiled."""
    resolver = IndividualFamilyResolver()
    edge = IndividualFamilyXRef.create(
        family_id=FamilyID("FAM-000001"),
        individual_id=IndividualID("IND-000001"),
        is_partner=True,
    )
    resolver.add_xref(edge)
    compiled_before = resolver.last_compiled

    resolver.add_xref(edge)
    assert resolver.edge_count == 1
    assert resolver.last_compiled == compiled_before


@pytest.mark.regression
def test_add_xref_skips_duplicate_entry_when_reverse_lists_prepopulated() -> None:
    """Verify _index_partner_edge and _index_child_edge skip appending existing list entries."""
    resolver = IndividualFamilyResolver()
    fam = FamilyID("FAM-000001")
    partner = IndividualID("IND-000001")
    child = IndividualID("IND-000002")

    resolver._fam_to_partners[fam].append(partner)
    resolver._fam_to_children[fam].append((child, PedigreeType.BIRTH))

    resolver.add_xref(
        IndividualFamilyXRef.create(family_id=fam, individual_id=partner, is_partner=True)
    )
    resolver.add_xref(
        IndividualFamilyXRef.create(
            family_id=fam,
            individual_id=child,
            is_partner=False,
            pedigree=PedigreeType.BIRTH,
        )
    )

    assert resolver._fam_to_partners[fam] == [partner]
    assert resolver._fam_to_children[fam] == [(child, PedigreeType.BIRTH)]


@pytest.mark.regression
def test_traversal_fallbacks_on_empty_and_parentless_family(
    family_factory: Callable[[str, list[IndividualID], list[ChildLink]], Family],
) -> None:
    """Verify lookups return empty tuples on missing entities and parentless families."""
    resolver = IndividualFamilyResolver()
    unlinked = IndividualID("IND-000099")

    assert resolver.get_families_as_partner(unlinked) == ()
    assert resolver.get_families_as_child(unlinked) == ()
    assert resolver.get_spouses(unlinked) == ()
    assert resolver.get_children(unlinked) == ()
    assert resolver.get_parents(unlinked) == ()

    fam_no_parents = family_factory(
        "FAM-000002",
        [],
        [ChildLink(child_id=unlinked, pedigree=PedigreeType.BIRTH)],
    )
    resolver.index_family(fam_no_parents)
    assert resolver.get_parents(unlinked) == ()


@pytest.mark.regression
def test_evict_individual_purges_all_referencing_edges(
    family_factory: Callable[[str, list[IndividualID], list[ChildLink]], Family],
) -> None:
    """Verify evicting an individual safely purges partner and child relationships."""
    ind1 = IndividualID("IND-000001")
    ind2 = IndividualID("IND-000002")
    child = IndividualID("IND-000003")

    fam = family_factory(
        "FAM-000001",
        [ind1, ind2],
        [ChildLink(child_id=child, pedigree=PedigreeType.BIRTH)],
    )

    resolver = IndividualFamilyResolver()
    resolver.index_family(fam)
    assert resolver.edge_count == 3

    resolver.evict_entity(ind1)
    assert resolver.get_spouses(ind2) == ()
    assert resolver.get_families_as_partner(ind1) == ()
    assert resolver.get_families_as_partner(ind2) == (fam.id,)

    resolver.evict_entity(child)
    assert resolver.get_children(ind2) == ()
    assert resolver.get_families_as_child(child) == ()


@pytest.mark.regression
def test_evict_family_cleanses_partner_and_child_buckets(
    family_factory: Callable[[str, list[IndividualID], list[ChildLink]], Family],
) -> None:
    """Verify evicting a FamilyID clears both partner and child set references."""
    p1 = IndividualID("IND-000001")
    c1 = IndividualID("IND-000002")
    fam = family_factory(
        "FAM-000001",
        [p1],
        [ChildLink(child_id=c1, pedigree=PedigreeType.BIRTH)],
    )

    resolver = IndividualFamilyResolver()
    resolver.index_family(fam)
    assert resolver.edge_count == 2

    resolver.evict_entity(fam.id)
    assert resolver.edge_count == 0
    assert resolver.get_families_as_partner(p1) == ()
    assert resolver.get_families_as_child(c1) == ()


@pytest.mark.regression
def test_evict_unknown_entity_is_noop() -> None:
    """Verify evicting an unindexed entity ID leaves resolver state untouched."""
    resolver = IndividualFamilyResolver()
    compiled_before = resolver.last_compiled

    resolver.evict_entity(IndividualID("IND-000999"))
    assert resolver.edge_count == 0
    assert resolver.last_compiled == compiled_before


# ==============================================================================
# GROUP 4: Error Handling & Validation Failures
# Note: Malformed self-referential partner+child edge eviction resilience.
# ==============================================================================


@pytest.mark.regression
def test_evict_self_referential_partner_and_child_purges_both_roles() -> None:
    """Verify evicting an individual linked as both partner and child in one family cleans both."""
    ind = IndividualID("IND-000001")
    fam = FamilyID("FAM-000001")
    resolver = IndividualFamilyResolver()

    resolver.add_xref(
        IndividualFamilyXRef.create(family_id=fam, individual_id=ind, is_partner=True)
    )
    resolver.add_xref(
        IndividualFamilyXRef.create(family_id=fam, individual_id=ind, is_partner=False)
    )
    assert resolver.edge_count == 2

    resolver.evict_entity(ind)
    assert resolver.edge_count == 0
    assert resolver.get_families_as_partner(ind) == ()
    assert resolver.get_families_as_child(ind) == ()
