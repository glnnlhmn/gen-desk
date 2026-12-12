"""Path: tests/test_gen_desk/test_entity/test_families/test_families_validation.py

Comprehensive test suite for gda.entity.families.validation.

Operational Role:
    Exercises valid_urn (with parametrized and Hypothesis property checks),
    valid_family, valid_collection_references, valid_collection_tombstones,
    valid_collection_indexes, and valid_collection_all.
"""

from __future__ import annotations

from collections.abc import Callable
from unittest.mock import MagicMock

import pytest
from hypothesis import given
from hypothesis import strategies as st

from gen_desk.entity.families.collection import Families
from gen_desk.entity.families.errors import FamilyValidationError
from gen_desk.entity.families.validation import (
    valid_collection_all,
    valid_collection_indexes,
    valid_collection_references,
    valid_collection_tombstones,
    valid_family,
    valid_urn,
)
from gen_desk.model.atom.date import IsoTimestamp
from gen_desk.model.atom.id import FamilyID, IndividualID
from gen_desk.model.base.tombstone import Tombstone
from gen_desk.model.entity.family import Family

__version__ = "1.0.1+build.1"

_ST_URN_SEGMENT = st.from_regex(r"[a-z0-9][a-z0-9_-]{0,12}", fullmatch=True)


# ==============================================================================
# GROUP 1: Smoke & Primary Entrypoints
# Note: Conforming Family URN, entity, and full collection validation smoke check.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.smoke
def test_valid_family_and_collection_all_smoke(make_family: Callable[..., Family]) -> None:
    """Verify valid_urn, valid_family, and valid_collection_all pass on clean state."""
    assert valid_urn("urn:gda:fam:adams_smith_1764") is True
    fam = make_family("FAM-000001")
    assert valid_family(fam) is True
    assert valid_collection_all(Families([fam])) is True


# ==============================================================================
# GROUP 2: Core Logic & Happy Paths
# Note: Hypothesis URN generation and partner/child FK reference verification.
# ==============================================================================


@pytest.mark.unit
@given(segments=st.lists(_ST_URN_SEGMENT, min_size=1, max_size=4))
def test_valid_urn_accepts_hypothesis_generated_family_urns(segments: list[str]) -> None:
    """Verify valid_urn accepts any valid lowercase colon-delimited family URN."""
    urn = "urn:gda:fam:" + ":".join(segments)
    assert valid_urn(urn) is True


@pytest.mark.unit
def test_valid_collection_references_passes_for_empty_and_valid_fks(
    make_family: Callable[..., Family],
    mock_individuals_collection: MagicMock,
) -> None:
    """Verify valid_collection_references passes when partner/child FKs are active."""
    f_empty = make_family("FAM-000001", partner_ids=[], children=[])
    f_valid = make_family("FAM-000002")
    coll = Families([f_empty, f_valid])
    assert (
        valid_collection_references(
            coll,
            individuals_collection=mock_individuals_collection,
        )
        is True
    )
    assert valid_collection_references(coll) is True


# ==============================================================================
# GROUP 4: Error Handling & Validation Failures
# Note: Malformed URNs, corrupt Family attributes, broken FKs, tombstones, indexes.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.regression
@pytest.mark.parametrize(
    ("bad_urn", "match_pattern"),
    [
        ("", "Invalid canonical_urn format"),
        ("urn:gda:site:wrong_prefix", "Invalid canonical_urn format"),
        ("urn:gda:fam:adams::smith", "Contains empty or adjacent delimiters"),
    ],
    ids=["empty", "wrong-prefix", "adjacent-colons"],
)
def test_valid_urn_rejects_malformed_inputs(bad_urn: str, match_pattern: str) -> None:
    """Verify valid_urn raises FamilyValidationError on invalid URN strings."""
    with pytest.raises(FamilyValidationError, match=match_pattern):
        valid_urn(bad_urn)


@pytest.mark.unit
@pytest.mark.regression
def test_valid_family_rejects_corrupt_union_partners_and_children(
    make_family: Callable[..., Family],
) -> None:
    """Verify valid_family enforces union type, max partners, and typed IDs/links."""
    bad_union_fam = make_family("FAM-000002")
    object.__setattr__(bad_union_fam, "union", "NOT_A_UNION")
    with pytest.raises(FamilyValidationError, match="must be a FamilyUnion instance"):
        valid_family(bad_union_fam)

    too_many_partners = make_family("FAM-000003")
    object.__setattr__(
        too_many_partners,
        "partner_ids",
        [IndividualID("IND-000001"), IndividualID("IND-000002"), IndividualID("IND-000003")],
    )
    with pytest.raises(FamilyValidationError, match="cannot exceed 2 partners"):
        valid_family(too_many_partners)

    bad_partner_type = make_family("FAM-000004")
    object.__setattr__(bad_partner_type, "partner_ids", ["NOT_AN_ID"])
    with pytest.raises(FamilyValidationError, match="must contain IndividualID instances"):
        valid_family(bad_partner_type)

    bad_child_type = make_family("FAM-000005")
    object.__setattr__(bad_child_type, "children", ["NOT_A_CHILD_LINK"])
    with pytest.raises(FamilyValidationError, match="must contain ChildLink instances"):
        valid_family(bad_child_type)


@pytest.mark.unit
@pytest.mark.regression
def test_valid_collection_references_detects_missing_and_malformed_fks(
    make_family: Callable[..., Family],
    mock_individuals_collection: MagicMock,
) -> None:
    """Verify valid_collection_references flags missing and malformed partner/child FKs."""
    f_missing = make_family(
        "FAM-000003",
        partner_ids=["IND-000099"],
        children=[("IND-000098", "BIRTH")],
    )
    f_bad_prefix = make_family("FAM-000004", partner_ids=[], children=[])
    object.__setattr__(f_bad_prefix, "partner_ids", ["BAD-1"])
    mock_bad_child = MagicMock()
    mock_bad_child.child_id = "BAD-2"
    object.__setattr__(f_bad_prefix, "children", [mock_bad_child])

    bad_coll = Families([f_missing, f_bad_prefix])
    assert (
        valid_collection_references(
            bad_coll,
            individuals_collection=mock_individuals_collection,
        )
        is False
    )


@pytest.mark.unit
@pytest.mark.regression
def test_valid_collection_tombstones_checks_all_supersession_branches(
    make_family: Callable[..., Family],
    fixed_utc_timestamp: IsoTimestamp,
) -> None:
    """Verify valid_collection_tombstones validates self, missing, and deprecated replacements."""
    active = make_family("FAM-000001")
    dead_no_sup = make_family(
        "FAM-000002",
        tombstone=Tombstone[FamilyID]().retire(timestamp=fixed_utc_timestamp),
    )
    dead_valid_sup = make_family(
        "FAM-000003",
        tombstone=Tombstone[FamilyID]().retire(
            timestamp=fixed_utc_timestamp, superseded_by=FamilyID("FAM-000001")
        ),
    )
    assert valid_collection_tombstones(Families([active, dead_no_sup, dead_valid_sup])) is True

    dead_self = make_family(
        "FAM-000004",
        tombstone=Tombstone[FamilyID]().retire(timestamp=fixed_utc_timestamp),
    )
    object.__setattr__(dead_self.tombstone, "superseded_by", FamilyID("FAM-000004"))

    dead_missing = make_family(
        "FAM-000005",
        tombstone=Tombstone[FamilyID]().retire(
            timestamp=fixed_utc_timestamp, superseded_by=FamilyID("FAM-000099")
        ),
    )
    dead_to_dead = make_family(
        "FAM-000006",
        tombstone=Tombstone[FamilyID]().retire(
            timestamp=fixed_utc_timestamp, superseded_by=FamilyID("FAM-000002")
        ),
    )
    bad_coll = Families([active, dead_no_sup, dead_self, dead_missing, dead_to_dead])
    assert valid_collection_tombstones(bad_coll) is False


@pytest.mark.unit
@pytest.mark.regression
def test_valid_collection_indexes_and_valid_collection_all_detect_corruption(
    make_family: Callable[..., Family],
) -> None:
    """Verify valid_collection_indexes detects desynchronization across all secondary indexes."""
    f1 = make_family("FAM-000001", partner_ids=[], children=[])
    f2 = make_family("FAM-000002", canonical_urn="urn:gda:fam:unit_2")
    coll = Families([f1, f2])
    assert valid_collection_indexes(coll) is True

    coll._urn_index["urn:gda:fam:unit_2"] = f1.id
    coll._urn_index.pop(f1.canonical_urn, None)
    coll._urn_index["urn:gda:fam:dangling"] = FamilyID("FAM-999999")
    coll._union_type_index.clear()
    coll._partner_index.clear()
    coll._child_index.clear()
    assert valid_collection_indexes(coll) is False

    coll2 = Families([f1, f2])
    coll2._union_type_index[f2.union_type].discard(f2.id)
    coll2._partner_index[IndividualID("IND-000001")].discard(f2.id)
    coll2._child_index[IndividualID("IND-000003")].discard(f2.id)
    assert valid_collection_indexes(coll2) is False
    assert valid_collection_all(coll2) is False
