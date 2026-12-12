"""Path: tests/test_gen_desk/test_entity/test_entity_lifecycle.py

Unit and regression tests for src/gda/entity/_lifecycle.py.

Operational Role:
    Exercises can_tombstone_base, can_undelete_base, execute_tombstone
    (including GDALogger reason emission and blank-reason fallback), and
    execute_undelete across all guard and execution branches.
"""

from __future__ import annotations

from collections.abc import Callable
from unittest.mock import patch

import pytest
from tests.test_gen_desk.test_entity.conftest import (
    DummyEntity,
    DummyEntityCollection,
    DummyEntityError,
)

from gen_desk.entity import _lifecycle as lifecycle_mod
from gen_desk.entity._lifecycle import (
    can_tombstone_base,
    can_undelete_base,
    execute_tombstone,
    execute_undelete,
)
from gen_desk.model.atom.id import LocationID

__version__ = "1.0.1+build.1"


# ==============================================================================
# GROUP 1: Smoke & Primary Entrypoints
# Note: End-to-end tombstone and undelete execution with reason logging.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.smoke
def test_execute_tombstone_and_undelete_smoke(
    make_dummy_entity: Callable[..., DummyEntity],
) -> None:
    """Verify execute_tombstone logs cleaned reason and execute_undelete restores entity."""
    e1 = make_dummy_entity("LOC-000001")
    e2 = make_dummy_entity("LOC-000002")
    coll = DummyEntityCollection([e1, e2])

    with patch.object(lifecycle_mod._logger, "info") as mock_info:
        retired = execute_tombstone(
            coll,
            "LOC-000001",
            id_cls=LocationID,
            reason="  Duplicate record  ",
            error_cls=DummyEntityError,
            guard_result=can_tombstone_base(
                coll,
                "LOC-000001",
                id_cls=LocationID,
                entity_label="Dummy",
                superseded_by="LOC-000002",
            ),
            superseded_by="LOC-000002",
        )

    assert retired.tombstone.is_deprecated is True
    assert retired.tombstone.superseded_by == e2.id
    assert retired.is_dirty is True
    mock_info.assert_called_once()
    assert "Duplicate record" in mock_info.call_args.args[0]

    ok, err, target = can_undelete_base(coll, "LOC-000001", id_cls=LocationID, entity_label="Dummy")
    assert ok is True
    assert err is None
    assert target == retired

    restored = execute_undelete(
        coll,
        "LOC-000001",
        id_cls=LocationID,
        error_cls=DummyEntityError,
        guard_result=(ok, err),
    )
    assert restored.tombstone.is_deprecated is False
    assert restored.is_dirty is True


# ==============================================================================
# GROUP 3: Edge Cases & Boundary Conditions
# Note: Blank reason fallback and no-replacement tombstone guard path.
# ==============================================================================


@pytest.mark.unit
def test_execute_tombstone_blank_reason_uses_default_fallback(
    make_dummy_entity: Callable[..., DummyEntity],
) -> None:
    """Verify whitespace-only reason falls back to 'Entity retired' and superseded_by=None passes."""
    e1 = make_dummy_entity("LOC-000001")
    coll = DummyEntityCollection([e1])

    guard_result = can_tombstone_base(
        coll,
        "LOC-000001",
        id_cls=LocationID,
        entity_label="Dummy",
        superseded_by=None,
    )
    assert guard_result == (True, None)

    with patch.object(lifecycle_mod._logger, "info") as mock_info:
        execute_tombstone(
            coll,
            "LOC-000001",
            id_cls=LocationID,
            reason="   ",
            error_cls=DummyEntityError,
            guard_result=guard_result,
        )

    mock_info.assert_called_once()
    assert "Entity retired" in mock_info.call_args.args[0]


# ==============================================================================
# GROUP 4: Error Handling & Validation Failures
# Note: Parametrized pre-flight guard rejections and executor error paths.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.regression
@pytest.mark.parametrize(
    ("target_id", "superseded_by", "expected_msg"),
    [
        ("LOC-000099", None, "does not exist in collection"),
        ("LOC-000003", None, "is already tombstoned"),
        ("LOC-000001", "LOC-000001", "cannot be the entity itself"),
        ("LOC-000001", "LOC-000099", "does not exist in collection"),
        ("LOC-000001", "LOC-000003", "is itself tombstoned"),
    ],
    ids=[
        "missing-target",
        "already-tombstoned",
        "self-supersession",
        "missing-replacement",
        "tombstoned-replacement",
    ],
)
def test_can_tombstone_base_guard_rejections(
    make_dummy_entity: Callable[..., DummyEntity],
    target_id: str,
    superseded_by: str | None,
    expected_msg: str,
) -> None:
    """Verify can_tombstone_base rejects all invalid retirement preconditions."""
    e1 = make_dummy_entity("LOC-000001")
    dead = make_dummy_entity("LOC-000003", is_deprecated=True)
    coll = DummyEntityCollection([e1, dead])

    ok, err = can_tombstone_base(
        coll,
        target_id,
        id_cls=LocationID,
        entity_label="Dummy",
        superseded_by=superseded_by,
    )
    assert ok is False
    assert err is not None and expected_msg in err


@pytest.mark.unit
@pytest.mark.regression
def test_can_undelete_base_and_executor_error_paths(
    make_dummy_entity: Callable[..., DummyEntity],
) -> None:
    """Verify can_undelete_base rejections and executor raises on failed guard tuples."""
    active = make_dummy_entity("LOC-000001")
    coll = DummyEntityCollection([active])

    ok_missing, err_missing, target_missing = can_undelete_base(
        coll, "LOC-000099", id_cls=LocationID, entity_label="Dummy"
    )
    assert ok_missing is False
    assert err_missing is not None and "does not exist" in err_missing
    assert target_missing is None

    ok_active, err_active, target_active = can_undelete_base(
        coll, "LOC-000001", id_cls=LocationID, entity_label="Dummy"
    )
    assert ok_active is False
    assert err_active is not None and "is not tombstoned" in err_active
    assert target_active is None

    with pytest.raises(DummyEntityError, match="Cannot tombstone"):
        execute_tombstone(
            coll,
            "LOC-000001",
            id_cls=LocationID,
            reason="Test",
            error_cls=DummyEntityError,
            guard_result=(False, None),
        )

    with pytest.raises(DummyEntityError, match="Cannot undelete"):
        execute_undelete(
            coll,
            "LOC-000001",
            id_cls=LocationID,
            error_cls=DummyEntityError,
            guard_result=(False, None),
        )
