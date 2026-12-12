"""Path: tests/test_gen_desk/test_engine/test_media_resolver.py

Atomized unit, regression, and smoke test suite for MediaXRefResolver.
"""

from __future__ import annotations

from collections.abc import Callable
from uuid import UUID, uuid4

import pytest
from hypothesis import given
from hypothesis import strategies as st

from gen_desk.core.errors import ModelFormatError
from gen_desk.engine.media_resolver import MediaXRefResolver
from gen_desk.model.atom.id import IndividualID, MediaID, SiteID
from gen_desk.model.xref.media_xref import MediaXRef

__version__ = "1.0.1+build.1"


# ==============================================================================
# GROUP 1: Smoke & Primary Entrypoints
# Note: Bulk hydration from MediaXRef edges and primary entity-media lookup checks.
# ==============================================================================


@pytest.mark.smoke
def test_resolver_from_xrefs_smoke(media_id_factory: Callable[[], MediaID]) -> None:
    """Verify bulk instantiation from an iterable of MediaXRef edges."""
    ind = IndividualID("IND-000001")
    media_id = media_id_factory()
    edge = MediaXRef.create(media_id=media_id, target_id=ind)

    resolver = MediaXRefResolver.from_xrefs([edge])
    assert resolver.edge_count == 1
    assert resolver.get_media_for_entity(ind) == (media_id,)


# ==============================================================================
# GROUP 2: Core Logic & Happy Paths
# Note: Pure in-memory bidirectional media traversals and Hypothesis state invariants.
# ==============================================================================


@pytest.mark.unit
def test_resolver_init_empty_and_introspection() -> None:
    """Verify clean initialization, zero edge count, and .help() documentation."""
    resolver = MediaXRefResolver()
    assert resolver.edge_count == 0
    assert resolver.last_compiled.value is not None
    assert resolver.export_xrefs() == []

    help_doc = MediaXRefResolver.help(as_str=True)
    assert help_doc is not None
    assert "MediaXRefResolver" in help_doc


@pytest.mark.unit
def test_resolver_export_xrefs_parity(media_id_factory: Callable[[], MediaID]) -> None:
    """Verify exported edges match internal indexed state."""
    ind = IndividualID("IND-000001")
    media_id = media_id_factory()
    edge = MediaXRef.create(media_id=media_id, target_id=ind)

    resolver = MediaXRefResolver()
    resolver.add_xref(edge)
    assert resolver.export_xrefs() == [edge]


@pytest.mark.unit
def test_get_media_for_entity_multiple(media_id_factory: Callable[[], MediaID]) -> None:
    """Verify retrieving multiple media assets attached to one entity."""
    ind = IndividualID("IND-000001")
    med1 = media_id_factory()
    med2 = media_id_factory()

    resolver = MediaXRefResolver()
    resolver.add_xref(MediaXRef.create(media_id=med1, target_id=ind))
    resolver.add_xref(MediaXRef.create(media_id=med2, target_id=ind))

    expected = tuple(sorted([med1, med2]))
    assert resolver.get_media_for_entity(ind) == expected


@pytest.mark.unit
def test_get_entities_for_media_group_portrait(media_id_factory: Callable[[], MediaID]) -> None:
    """Verify retrieving multiple entities linked to one media asset."""
    ind1 = IndividualID("IND-000001")
    ind2 = IndividualID("IND-000002")
    media_id = media_id_factory()

    resolver = MediaXRefResolver()
    resolver.add_xref(MediaXRef.create(media_id=media_id, target_id=ind1))
    resolver.add_xref(MediaXRef.create(media_id=media_id, target_id=ind2))

    assert resolver.get_entities_for_media(media_id) == (ind1, ind2)


@pytest.mark.unit
@given(
    pairs=st.lists(
        st.tuples(st.integers(min_value=1, max_value=5), st.uuids(version=4)),
        min_size=1,
        max_size=15,
    )
)
def test_hypothesis_media_index_and_evict_symmetry(pairs: list[tuple[int, UUID]]) -> None:
    """Verify edge_count and empty-bucket pruning hold across arbitrary media bindings."""
    resolver = MediaXRefResolver()
    for ind_num, raw_uuid in pairs:
        resolver.add_xref(
            MediaXRef.create(
                media_id=MediaID(str(raw_uuid)),
                target_id=IndividualID(f"IND-{ind_num:06d}"),
            )
        )

    assert resolver.edge_count == len(resolver.export_xrefs())
    resolver.evict_entity(IndividualID("IND-000001"))
    assert resolver.edge_count == len(resolver.export_xrefs())


# ==============================================================================
# GROUP 3: Edge Cases & Boundary Conditions
# Note: Input coercion (MediaID, UUID, uppercase padded str), deduplication, and pruning.
# ==============================================================================


@pytest.mark.regression
@pytest.mark.parametrize(
    "variant_builder",
    [
        pytest.param(lambda mid: mid, id="media-id-atom"),
        pytest.param(lambda mid: UUID(mid.value), id="raw-uuid"),
        pytest.param(lambda mid: f"  {mid.value.upper()}  ", id="uppercase-padded-str"),
    ],
)
def test_media_lookup_and_eviction_normalizes_input_variants(
    media_id_factory: Callable[[], MediaID],
    variant_builder: Callable[[MediaID], MediaID | UUID | str],
) -> None:
    """Verify lookups and eviction accept MediaID, UUID, and uppercase padded strings."""
    ind = IndividualID("IND-000001")
    media_id = media_id_factory()
    variant = variant_builder(media_id)

    resolver = MediaXRefResolver()
    resolver.add_xref(MediaXRef.create(media_id=media_id, target_id=ind))

    assert resolver.get_entities_for_media(variant) == (ind,)
    resolver.evict_media(variant)
    assert resolver.edge_count == 0
    assert resolver.get_media_for_entity(ind) == ()


@pytest.mark.regression
def test_traversal_fallbacks_unlinked(media_id_factory: Callable[[], MediaID]) -> None:
    """Verify unindexed entities and media return empty tuples."""
    resolver = MediaXRefResolver()
    assert resolver.get_media_for_entity(IndividualID("IND-000999")) == ()
    assert resolver.get_entities_for_media(media_id_factory()) == ()


@pytest.mark.regression
def test_add_duplicate_xref_idempotent(media_id_factory: Callable[[], MediaID]) -> None:
    """Verify re-adding an edge with the same xref_key is a safe no-op."""
    ind = IndividualID("IND-000001")
    edge = MediaXRef.create(media_id=media_id_factory(), target_id=ind)

    resolver = MediaXRefResolver()
    resolver.add_xref(edge)
    resolver.add_xref(edge)
    assert resolver.edge_count == 1


@pytest.mark.regression
def test_evict_entity_and_media_prunes_empty_reverse_buckets(
    media_id_factory: Callable[[], MediaID],
) -> None:
    """Verify evicting an entity or media deletes empty reverse-index dictionary keys."""
    ind = IndividualID("IND-000001")
    site = SiteID("SID-000001")
    m1 = media_id_factory()
    m2 = media_id_factory()

    resolver = MediaXRefResolver()
    resolver.add_xref(MediaXRef.create(media_id=m1, target_id=ind))
    resolver.add_xref(MediaXRef.create(media_id=m2, target_id=site))

    resolver.evict_entity(ind)
    assert ind not in resolver._entity_to_media
    assert m1 not in resolver._media_to_entities

    resolver.evict_media(m2)
    assert m2 not in resolver._media_to_entities
    assert site not in resolver._entity_to_media


@pytest.mark.regression
def test_evict_nonexistent_entity_or_media_noop() -> None:
    """Verify evicting unknown entity or media IDs is a safe no-op."""
    resolver = MediaXRefResolver()
    compiled_before = resolver.last_compiled

    resolver.evict_entity(IndividualID("IND-000999"))
    resolver.evict_media(uuid4())
    assert resolver.edge_count == 0
    assert resolver.last_compiled == compiled_before


# ==============================================================================
# GROUP 4: Error Handling & Validation Failures
# Note: Malformed UUID rejection during media lookup and eviction normalization.
# ==============================================================================


@pytest.mark.regression
def test_malformed_media_id_raises_model_format_error() -> None:
    """Verify non-UUID strings raise ModelFormatError during media lookup and eviction."""
    resolver = MediaXRefResolver()
    with pytest.raises(ModelFormatError):
        resolver.get_entities_for_media("not-a-valid-uuid")
    with pytest.raises(ModelFormatError):
        resolver.evict_media("not-a-valid-uuid")
