"""Path: tests/test_gen_desk/test_engine/test_fact_resolver.py

Atomized unit, regression, and smoke test suite for FactParticipantResolver.
"""

from __future__ import annotations

from collections.abc import Callable

import pytest
from hypothesis import given
from hypothesis import strategies as st

from gen_desk.core.enums.core import AssociatedRole, FactType
from gen_desk.engine.fact_resolver import FactParticipantResolver
from gen_desk.model.atom.id import FactID, IndividualID
from gen_desk.model.entity.fact import Fact, FactParticipant
from gen_desk.model.xref.fact_participant_xref import FactParticipantXRef

__version__ = "1.0.1+build.1"


# ==============================================================================
# GROUP 1: Smoke & Primary Entrypoints
# Note: Bulk hydration from Fact domain entities and primary gateway lookups.
# ==============================================================================


@pytest.mark.smoke
def test_resolver_from_facts_smoke(
    fact_factory: Callable[[str, str | None, list[FactParticipant]], Fact],
) -> None:
    """Verify bulk ingestion from an iterable of Fact domain entities."""
    ind_witness = IndividualID("IND-000002")
    fact = fact_factory(
        "FID-000001",
        "1865-06-15",
        [FactParticipant(individual_id=ind_witness, role=AssociatedRole.WITNESS)],
    )

    resolver = FactParticipantResolver.from_facts([fact])
    assert resolver.edge_count == 1
    assert resolver.get_facts_as_participant(ind_witness) == (fact.id,)
    assert resolver.get_participants_for_fact(fact.id) == ((ind_witness, AssociatedRole.WITNESS),)


# ==============================================================================
# GROUP 2: Core Logic & Happy Paths
# Note: Pure in-memory inverted indexation, role filters, and Hypothesis invariants.
# ==============================================================================


@pytest.mark.unit
def test_resolver_init_empty_and_introspection() -> None:
    """Verify clean initialization, zero edge count, and .help() documentation."""
    resolver = FactParticipantResolver()
    assert resolver.edge_count == 0
    assert resolver.last_compiled.value is not None
    assert resolver.export_xrefs() == []

    help_doc = FactParticipantResolver.help(as_str=True)
    assert help_doc is not None
    assert "FactParticipantResolver" in help_doc


@pytest.mark.unit
def test_resolver_from_xrefs() -> None:
    """Verify bulk instantiation from an iterable of FactParticipantXRef edges."""
    witness = IndividualID("IND-000002")
    fact = FactID("FID-000001")
    edge = FactParticipantXRef.create(
        fact_id=fact,
        individual_id=witness,
        fact_type=FactType.BIRTH,
        role=AssociatedRole.INFORMANT,
    )

    resolver = FactParticipantResolver.from_xrefs([edge])
    assert resolver.edge_count == 1
    assert resolver.get_facts_as_participant(witness) == (fact,)
    assert resolver.export_xrefs() == [edge]


@pytest.mark.unit
@pytest.mark.parametrize(
    ("role_filter", "expected_ids"),
    [
        pytest.param(None, (FactID("FID-000001"), FactID("FID-000002")), id="all-roles"),
        pytest.param(AssociatedRole.WITNESS, (FactID("FID-000001"),), id="witness-only"),
        pytest.param(AssociatedRole.INFORMANT, (FactID("FID-000002"),), id="informant-only"),
        pytest.param(AssociatedRole.CLERGY, (), id="unmatched-role"),
    ],
)
def test_get_facts_as_participant_filtered_by_role(
    role_filter: AssociatedRole | None,
    expected_ids: tuple[FactID, ...],
) -> None:
    """Verify querying facts with and without specific AssociatedRole filters."""
    witness = IndividualID("IND-000002")
    resolver = FactParticipantResolver()
    resolver.add_xref(
        FactParticipantXRef.create(
            fact_id=FactID("FID-000001"),
            individual_id=witness,
            fact_type=FactType.MARRIAGE,
            role=AssociatedRole.WITNESS,
        )
    )
    resolver.add_xref(
        FactParticipantXRef.create(
            fact_id=FactID("FID-000002"),
            individual_id=witness,
            fact_type=FactType.DEATH,
            role=AssociatedRole.INFORMANT,
        )
    )

    assert resolver.get_facts_as_participant(witness, role=role_filter) == expected_ids


@pytest.mark.unit
def test_get_roles_for_individual() -> None:
    """Verify returning all unique roles an individual served in."""
    witness = IndividualID("IND-000002")
    resolver = FactParticipantResolver()
    resolver.add_xref(
        FactParticipantXRef.create(
            fact_id=FactID("FID-000001"),
            individual_id=witness,
            fact_type=FactType.MARRIAGE,
            role=AssociatedRole.WITNESS,
        )
    )
    resolver.add_xref(
        FactParticipantXRef.create(
            fact_id=FactID("FID-000002"),
            individual_id=witness,
            fact_type=FactType.DEATH,
            role=AssociatedRole.INFORMANT,
        )
    )

    assert resolver.get_roles_for_individual(witness) == (
        AssociatedRole.INFORMANT,
        AssociatedRole.WITNESS,
    )


@pytest.mark.unit
@given(
    links=st.lists(
        st.tuples(
            st.integers(min_value=1, max_value=5),
            st.integers(min_value=1, max_value=6),
            st.sampled_from([AssociatedRole.WITNESS, AssociatedRole.INFORMANT]),
        ),
        min_size=1,
        max_size=20,
    )
)
def test_hypothesis_add_and_evict_preserves_index_symmetry(
    links: list[tuple[int, int, AssociatedRole]],
) -> None:
    """Verify edge_count and bidirectional lookups stay synchronized under arbitrary sequences."""
    resolver = FactParticipantResolver()
    for fact_num, ind_num, role in links:
        resolver.add_xref(
            FactParticipantXRef.create(
                fact_id=FactID(f"FID-{fact_num:06d}"),
                individual_id=IndividualID(f"IND-{ind_num:06d}"),
                fact_type=FactType.MARRIAGE,
                role=role,
            )
        )

    assert resolver.edge_count == len(resolver.export_xrefs())
    resolver.evict_fact(FactID("FID-000001"))
    assert resolver.edge_count == len(resolver.export_xrefs())


# ==============================================================================
# GROUP 3: Edge Cases & Boundary Conditions
# Note: Dateless facts, duplicate keys, multi-role participants, and eviction cleanup.
# ==============================================================================


@pytest.mark.regression
def test_index_fact_without_date_sets_none_temporal_year(
    fact_factory: Callable[[str, str | None, list[FactParticipant]], Fact],
) -> None:
    """Verify indexing a dateless Fact sets temporal_year=None on exported edges."""
    witness = IndividualID("IND-000002")
    fact = fact_factory(
        "FID-000001",
        None,
        [FactParticipant(individual_id=witness, role=AssociatedRole.WITNESS)],
    )

    resolver = FactParticipantResolver.from_facts([fact])
    exported = resolver.export_xrefs()
    assert len(exported) == 1
    assert exported[0].temporal_year is None


@pytest.mark.regression
def test_traversal_fallbacks_unlinked() -> None:
    """Verify unindexed entities return empty tuples."""
    resolver = FactParticipantResolver()
    unlinked = IndividualID("IND-000999")
    unlinked_fact = FactID("FID-000999")

    assert resolver.get_facts_as_participant(unlinked) == ()
    assert resolver.get_participants_for_fact(unlinked_fact) == ()
    assert resolver.get_roles_for_individual(unlinked) == ()


@pytest.mark.regression
def test_add_duplicate_xref_idempotent_and_prepopulated_participant_guard() -> None:
    """Verify duplicate xref_key is a no-op and pre-existing participant tuples are not duplicated."""
    witness = IndividualID("IND-000002")
    fact = FactID("FID-000001")
    edge = FactParticipantXRef.create(
        fact_id=fact,
        individual_id=witness,
        fact_type=FactType.MARRIAGE,
        role=AssociatedRole.WITNESS,
    )

    resolver = FactParticipantResolver()
    resolver._fact_to_participants[fact].append((witness, AssociatedRole.WITNESS))

    resolver.add_xref(edge)
    resolver.add_xref(edge)
    assert resolver.edge_count == 1
    assert resolver.get_participants_for_fact(fact) == ((witness, AssociatedRole.WITNESS),)


@pytest.mark.regression
def test_evict_individual_with_multiple_roles_purges_all_entries() -> None:
    """Verify evicting an individual with multiple roles on one fact removes all role entries."""
    witness1 = IndividualID("IND-000002")
    witness2 = IndividualID("IND-000003")
    fact = FactID("FID-000001")

    resolver = FactParticipantResolver()
    resolver.add_xref(
        FactParticipantXRef.create(
            fact_id=fact,
            individual_id=witness1,
            fact_type=FactType.MARRIAGE,
            role=AssociatedRole.WITNESS,
        )
    )
    resolver.add_xref(
        FactParticipantXRef.create(
            fact_id=fact,
            individual_id=witness1,
            fact_type=FactType.MARRIAGE,
            role=AssociatedRole.INFORMANT,
        )
    )
    resolver.add_xref(
        FactParticipantXRef.create(
            fact_id=fact,
            individual_id=witness2,
            fact_type=FactType.MARRIAGE,
            role=AssociatedRole.CLERGY,
        )
    )
    assert resolver.edge_count == 3
    assert resolver.get_facts_as_participant(witness1) == (fact,)

    resolver.evict_individual(witness1)
    assert resolver.edge_count == 1
    assert resolver.get_facts_as_participant(witness1) == ()
    assert resolver.get_participants_for_fact(fact) == ((witness2, AssociatedRole.CLERGY),)


@pytest.mark.regression
def test_evict_fact_purges_all_references() -> None:
    """Verify evicting a fact purges participant mappings for associated individuals."""
    witness = IndividualID("IND-000002")
    fact = FactID("FID-000001")

    resolver = FactParticipantResolver()
    resolver.add_xref(
        FactParticipantXRef.create(
            fact_id=fact,
            individual_id=witness,
            fact_type=FactType.MARRIAGE,
            role=AssociatedRole.WITNESS,
        )
    )
    assert resolver.edge_count == 1

    resolver.evict_fact(fact)
    assert resolver.edge_count == 0
    assert resolver.get_facts_as_participant(witness) == ()
    assert resolver.get_participants_for_fact(fact) == ()


@pytest.mark.regression
def test_evict_nonexistent_individual_or_fact_noop() -> None:
    """Verify evicting unknown individual or fact IDs is a safe no-op."""
    resolver = FactParticipantResolver()
    compiled_before = resolver.last_compiled

    resolver.evict_individual(IndividualID("IND-000999"))
    resolver.evict_fact(FactID("FID-000999"))
    assert resolver.edge_count == 0
    assert resolver.last_compiled == compiled_before
