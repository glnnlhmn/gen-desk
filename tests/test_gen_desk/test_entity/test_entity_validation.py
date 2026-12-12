"""Path: tests/test_gen_desk/test_entity/test_entity_validation.py

Unit, regression, property-based, and invariant tests for src/gda/entity/_validation.py.

Operational Role:
    Exercises validate_urn_pattern (with Hypothesis), detect_parent_cycles,
    validate_collection_tombstones_base, validate_urn_index, and
    validate_bucket_index across all valid and corrupt-state branches.
"""

from __future__ import annotations

from collections.abc import Callable

import pytest
from hypothesis import given
from hypothesis import strategies as st
from tests.test_gen_desk.test_entity.conftest import (
    DummyEntity,
    DummyEntityCollection,
    DummyEntityError,
)

from gen_desk.core.logging import GDALogger
from gen_desk.core.types import ENTITY_URN_REGEXES
from gen_desk.entity._validation import (
    detect_parent_cycles,
    validate_bucket_index,
    validate_collection_tombstones_base,
    validate_urn_index,
    validate_urn_pattern,
)
from gen_desk.model.atom.id import LocationID

__version__ = "1.0.1+build.1"

_ST_URN_SEGMENT = st.from_regex(r"[a-z0-9][a-z0-9_-]{0,12}", fullmatch=True)


# ==============================================================================
# GROUP 1: Smoke & Primary Entrypoints
# Note: Valid URN, acyclic graph, clean tombstones, and synced indexes.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.smoke
def test_validation_helpers_happy_path_smoke(
    make_dummy_entity: Callable[..., DummyEntity],
    managed_gda_logger: Callable[..., GDALogger],
) -> None:
    """Verify all shared validation helpers pass on a clean collection."""
    logger = managed_gda_logger("test.entity.validation")
    e1 = make_dummy_entity("LOC-000001", canonical_urn="urn:gda:loc:us", tag="root")
    e2 = make_dummy_entity(
        "LOC-000002",
        canonical_urn="urn:gda:loc:us:nh",
        parent_id="LOC-000001",
        tag="state",
    )
    dead = make_dummy_entity(
        "LOC-000003",
        canonical_urn="urn:gda:loc:us:old",
        is_deprecated=True,
        superseded_by="LOC-000001",
    )
    dead_no_sup = make_dummy_entity(
        "LOC-000004",
        canonical_urn="urn:gda:loc:us:gone",
        is_deprecated=True,
    )
    # Insert child e2 before parent e1 so DFS traverses an unvisited acyclic parent edge.
    coll = DummyEntityCollection([e2, e1, dead, dead_no_sup])

    assert (
        validate_urn_pattern(
            "urn:gda:loc:us:nh",
            pattern=ENTITY_URN_REGEXES["LOC"],
            prefix="urn:gda:loc:",
            error_cls=DummyEntityError,
        )
        is True
    )
    all_nodes = {e.id: e for e in coll.iter_all()}
    assert detect_parent_cycles(all_nodes, lambda n: n.parent_id, entity_label="dummy") == []
    assert (
        validate_collection_tombstones_base(
            coll, entity_label="dummy", logger=logger, log_prefix="Dummy Tombstone"
        )
        is True
    )

    errors: list[str] = []
    validate_urn_index(coll, errors)
    validate_bucket_index(
        coll,
        coll._tag_index,
        lambda e: (e.tag,),
        index_label="tag",
        entity_label="Dummy",
        errors=errors,
    )
    assert errors == []


# ==============================================================================
# GROUP 2: Core Logic & Property-Based Tests
# Note: Hypothesis verification of valid_urn_pattern across generated tokens.
# ==============================================================================


@pytest.mark.unit
@given(segments=st.lists(_ST_URN_SEGMENT, min_size=1, max_size=4))
def test_validate_urn_pattern_accepts_hypothesis_valid_urns(segments: list[str]) -> None:
    """Verify validate_urn_pattern accepts any valid lowercase colon-delimited URN."""
    urn = "urn:gda:loc:" + ":".join(segments)
    assert (
        validate_urn_pattern(
            urn,
            pattern=ENTITY_URN_REGEXES["LOC"],
            prefix="urn:gda:loc:",
            error_cls=DummyEntityError,
        )
        is True
    )


# ==============================================================================
# GROUP 4: Error Handling & Validation Failures
# Note: Malformed URNs, parent cycles, bad tombstones, and corrupt indexes.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.regression
@pytest.mark.parametrize(
    ("bad_urn", "match_pattern"),
    [
        ("", "Invalid canonical_urn format"),
        ("urn:gda:site:wrong", "Invalid canonical_urn format"),
        ("urn:gda:loc:us::nh", "Contains empty or adjacent delimiters"),
    ],
    ids=["empty", "wrong-prefix", "adjacent-colons"],
)
def test_validate_urn_pattern_rejects_malformed_inputs(
    bad_urn: str,
    match_pattern: str,
) -> None:
    """Verify validate_urn_pattern raises error_cls on invalid URN syntax."""
    with pytest.raises(DummyEntityError, match=match_pattern):
        validate_urn_pattern(
            bad_urn,
            pattern=ENTITY_URN_REGEXES["LOC"],
            prefix="urn:gda:loc:",
            error_cls=DummyEntityError,
        )


@pytest.mark.unit
@pytest.mark.regression
def test_detect_parent_cycles_flags_direct_and_indirect_cycles(
    make_dummy_entity: Callable[..., DummyEntity],
) -> None:
    """Verify detect_parent_cycles detects 2-node cycles and handles missing parents."""
    a = make_dummy_entity("LOC-000001", parent_id="LOC-000002")
    b = make_dummy_entity("LOC-000002", parent_id="LOC-000001")
    orphan = make_dummy_entity("LOC-000003", parent_id="LOC-000099")
    nodes = {e.id: e for e in (a, b, orphan)}

    errs = detect_parent_cycles(nodes, lambda n: n.parent_id, entity_label="dummy")
    assert len(errs) == 1
    assert "Cycle detected in dummy hierarchy" in errs[0]


@pytest.mark.unit
@pytest.mark.regression
def test_validate_collection_tombstones_base_detects_all_bad_links(
    make_dummy_entity: Callable[..., DummyEntity],
    managed_gda_logger: Callable[..., GDALogger],
) -> None:
    """Verify self, missing, and deprecated supersession links are all flagged."""
    logger = managed_gda_logger("test.entity.validation.tomb")
    dead_self = make_dummy_entity("LOC-000001", is_deprecated=True, superseded_by="LOC-000001")
    dead_missing = make_dummy_entity("LOC-000002", is_deprecated=True, superseded_by="LOC-000099")
    dead_target = make_dummy_entity("LOC-000003", is_deprecated=True)
    dead_to_dead = make_dummy_entity("LOC-000004", is_deprecated=True, superseded_by="LOC-000003")
    coll = DummyEntityCollection([dead_self, dead_missing, dead_target, dead_to_dead])

    assert (
        validate_collection_tombstones_base(
            coll, entity_label="dummy", logger=logger, log_prefix="Dummy Tombstone"
        )
        is False
    )


@pytest.mark.unit
@pytest.mark.regression
def test_validate_urn_and_bucket_indexes_detect_corruption(
    make_dummy_entity: Callable[..., DummyEntity],
) -> None:
    """Verify validate_urn_index and validate_bucket_index report missing, mismatched, and dangling keys."""
    e1 = make_dummy_entity("LOC-000001", canonical_urn="urn:gda:loc:one", tag="t1")
    e2 = make_dummy_entity("LOC-000002", canonical_urn="urn:gda:loc:two", tag="t2")
    coll = DummyEntityCollection([e1, e2])

    # Corrupt URN index: delete e1, mismatch e2, add dangling reference.
    del coll._urn_index[e1.canonical_urn]
    coll._urn_index[e2.canonical_urn] = e1.id
    coll._urn_index["urn:gda:loc:ghost"] = LocationID("LOC-000099")

    # Corrupt tag bucket index: remove e1 from bucket, add dangling ID.
    coll._tag_index["t1"].discard(e1.id)
    coll._tag_index["t2"].add(LocationID("LOC-000099"))

    errors: list[str] = []
    validate_urn_index(coll, errors)
    validate_bucket_index(
        coll,
        coll._tag_index,
        lambda e: (e.tag,),
        index_label="tag",
        entity_label="Dummy",
        errors=errors,
    )
    assert any("missing from URN index" in err for err in errors)
    assert any("URN index mismatch" in err for err in errors)
    assert any("URN index contains dangling" in err for err in errors)
    assert any("missing from tag index" in err for err in errors)
    assert any("tag index 't2' contains dangling" in err for err in errors)
