"""Path: tests/test_gen_desk/test_entity/test_entity_base.py

Unit, regression, and invariant tests for src/gda/entity/_base.py.

Operational Role:
    Exercises secondary-index bucket helpers (discard_from_bucket,
    sync_single_bucket, sync_multi_bucket, active_entities_for_ids) and
    BaseEntityCollection contracts (containment, lookup, graveyard isolation,
    resolve_active chains/cycles, next_smart_id, dirty tracking, and evolve()).
"""

from __future__ import annotations

from collections.abc import Callable

import pytest
from tests.test_gen_desk.test_entity.conftest import (
    DummyEntity,
    DummyEntityCollection,
    DummyNotFoundError,
)

from gen_desk.core.enums.core import SmartIDPrefix
from gen_desk.entity._base import (
    BaseEntityCollection,
    active_entities_for_ids,
    discard_from_bucket,
    sync_multi_bucket,
    sync_single_bucket,
)
from gen_desk.model.atom.id import LocationID

__version__ = "1.0.1+build.1"


# ==============================================================================
# GROUP 1: Smoke & Primary Entrypoints
# Note: Core BaseEntityCollection registration, lookup, and evolve() smoke check.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.smoke
def test_base_collection_registration_lookup_and_evolve_smoke(
    dummy_collection: DummyEntityCollection,
    make_dummy_entity: Callable[..., DummyEntity],
) -> None:
    """Verify BaseEntityCollection lookup by ID/str/URN and atomic evolve() re-indexing."""
    e1 = make_dummy_entity("LOC-000001", tag="alpha")
    dummy_collection.add(e1)

    assert len(dummy_collection) == 1
    assert e1.id in dummy_collection
    assert "LOC-000001" in dummy_collection
    assert e1.canonical_urn in dummy_collection
    assert dummy_collection[e1.id] == e1
    assert dummy_collection.get("LOC-000001") == e1

    updated = dummy_collection.evolve(e1.id, tag="beta")
    assert updated.tag == "beta"
    assert updated.is_dirty is True
    assert "alpha" not in dummy_collection._tag_index
    assert e1.id in dummy_collection._tag_index["beta"]


# ==============================================================================
# GROUP 2: Core Logic & Happy Paths
# Note: Bucket sync helpers, dirty tracking, iteration, and next_smart_id.
# ==============================================================================


@pytest.mark.unit
def test_bucket_sync_and_active_filter_helpers(
    make_dummy_entity: Callable[..., DummyEntity],
) -> None:
    """Verify discard_from_bucket, sync_single_bucket, sync_multi_bucket, and active filter."""
    idx: dict[str, set[LocationID]] = {
        "a": {LocationID("LOC-000001"), LocationID("LOC-000002")},
        "b": {LocationID("LOC-000001")},
    }
    discard_from_bucket(idx, "missing", LocationID("LOC-000001"))
    discard_from_bucket(idx, "a", LocationID("LOC-000001"))
    assert idx["a"] == {LocationID("LOC-000002")}

    sync_single_bucket(idx, "b", "c", LocationID("LOC-000001"))
    assert "b" not in idx
    sync_single_bucket(idx, None, "c", LocationID("LOC-000001"))
    sync_single_bucket(idx, "a", "a", LocationID("LOC-000002"))
    assert "a" in idx

    multi: dict[str, set[LocationID]] = {
        "x": {LocationID("LOC-000001")},
        "y": {LocationID("LOC-000001")},
    }
    sync_multi_bucket(multi, ["x", "y"], ["y"], LocationID("LOC-000001"))
    assert "x" not in multi
    assert "y" in multi

    active = make_dummy_entity("LOC-000001")
    dead = make_dummy_entity("LOC-000002", is_deprecated=True)
    registry = {active.id: active, dead.id: dead}
    assert active_entities_for_ids(registry, [active.id, dead.id, LocationID("LOC-000099")]) == [
        active
    ]


@pytest.mark.unit
def test_base_collection_dirty_tracking_iteration_and_smart_id(
    make_dummy_entity: Callable[..., DummyEntity],
) -> None:
    """Verify dirty_entities, mark_clean, __iter__, iter_all, and next_smart_id."""
    e1 = make_dummy_entity("LOC-000005", is_dirty=True)
    e2 = make_dummy_entity("LOC-000002", is_deprecated=True, is_dirty=False)
    coll = DummyEntityCollection([e1, e2])

    assert coll.is_dirty is True
    assert coll.dirty_entities() == [e1]
    assert list(coll) == [e1]
    assert len(list(coll.iter_all())) == 2
    assert coll.find_tombstoned() == [e2]
    assert coll.next_smart_id() == LocationID("LOC-000006")

    coll.mark_clean()
    assert coll.is_dirty is False
    assert coll.dirty_entities() == []


# ==============================================================================
# GROUP 3: Edge Cases & Boundary Conditions
# Note: Graveyard isolation, resolve_active multi-hop/cycle/missing chains.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.regression
def test_base_collection_graveyard_and_resolve_active_chains(
    make_dummy_entity: Callable[..., DummyEntity],
) -> None:
    """Verify get_any, resolve_active multi-hop chains, cycles, and missing targets."""
    active = make_dummy_entity("LOC-000001")
    hop1 = make_dummy_entity("LOC-000002", is_deprecated=True, superseded_by="LOC-000003")
    hop2 = make_dummy_entity("LOC-000003", is_deprecated=True, superseded_by="LOC-000001")
    dead_no_sup = make_dummy_entity("LOC-000004", is_deprecated=True)
    cyc1 = make_dummy_entity("LOC-000005", is_deprecated=True, superseded_by="LOC-000006")
    cyc2 = make_dummy_entity("LOC-000006", is_deprecated=True, superseded_by="LOC-000005")
    broken = make_dummy_entity("LOC-000007", is_deprecated=True, superseded_by="LOC-000099")
    coll = DummyEntityCollection([active, hop1, hop2, dead_no_sup, cyc1, cyc2, broken])

    assert coll.get_any("LOC-000002") == hop1
    assert coll.get_any("LOC-000099") is None
    assert coll.get_any(12345) is None  # type: ignore[arg-type]
    assert coll.get("LOC-000002") is None
    assert coll.get("LOC-000099") is None

    assert coll.resolve_active("LOC-000001") == active
    assert coll.resolve_active("LOC-000002") == active
    assert coll.resolve_active("LOC-000004") is None
    assert coll.resolve_active("LOC-000005") is None
    assert coll.resolve_active("LOC-000007") is None
    assert coll.resolve_active("LOC-000099") is None


# ==============================================================================
# GROUP 4: Error Handling & Validation Failures
# Note: Not-found, tombstoned, non-string lookup, and abstract update() errors.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.regression
def test_base_collection_lookup_errors_and_abstract_update(
    make_dummy_entity: Callable[..., DummyEntity],
) -> None:
    """Verify __getitem__ raises on missing/tombstoned keys and base update() raises."""
    dead = make_dummy_entity("LOC-000002", is_deprecated=True)
    coll = DummyEntityCollection([dead])

    assert (12345 in coll) is False  # type: ignore[operator]
    assert ("urn:gda:loc:missing" in coll) is False

    with pytest.raises(DummyNotFoundError, match="Dummy not found"):
        _ = coll["LOC-000099"]

    with pytest.raises(DummyNotFoundError, match="Dummy has been tombstoned"):
        _ = coll["LOC-000002"]

    class _BareCollection(BaseEntityCollection[DummyEntity, LocationID]):
        _ID_CLS = LocationID
        _ID_PREFIX = SmartIDPrefix.LOC
        _NOT_FOUND_ERROR = DummyNotFoundError
        _ENTITY_LABEL = "Bare"

    bare = _BareCollection()
    with pytest.raises(NotImplementedError, match="Subclasses must implement update"):
        bare.update(dead)
