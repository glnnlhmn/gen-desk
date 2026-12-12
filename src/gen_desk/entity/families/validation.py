"""Path: src/gen_desk/entity/families/validation.py

Authoritative family validation, URN verification, and relational diagnostics.

Operational Role:
    Provides deterministic verification of Family URN structure, spousal and
    filial invariants, optional foreign key alignment with governing Individual
    entities, and collection-level index and graveyard lifecycle synchronization
    via shared gda.entity._validation helpers.
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from typing import TYPE_CHECKING

from gen_desk.core.enums.core import SmartIDPrefix
from gen_desk.core.logging import GDALogger
from gen_desk.core.types import ENTITY_URN_REGEXES
from gen_desk.entity._validation import (
    validate_bucket_index,
    validate_collection_tombstones_base,
    validate_urn_index,
    validate_urn_pattern,
)
from gen_desk.entity.families.errors import FamilyValidationError
from gen_desk.model.atom.id import FamilyID, IndividualID
from gen_desk.model.base.family import ChildLink, FamilyUnion
from gen_desk.model.entity.family import Family
from gen_desk.util.id import smart

if TYPE_CHECKING:
    from gen_desk.entity.families.collection import Families
    from gen_desk.entity.individuals.collection import Individuals

__version__ = "1.0.1+build.1"

__all__ = [
    "valid_collection_all",
    "valid_collection_indexes",
    "valid_collection_references",
    "valid_collection_tombstones",
    "valid_family",
    "valid_urn",
]

_logger = GDALogger(__name__)

_FAMILY_URN_PATTERN: re.Pattern[str] = ENTITY_URN_REGEXES["FAM"]


# ==============================================================================
# 1. ENTITY-LEVEL VALIDATORS
# ==============================================================================


def valid_urn(urn: str) -> bool:
    """Validate that an individual URN conforms to the canonical family URN pattern."""
    return validate_urn_pattern(
        urn,
        pattern=_FAMILY_URN_PATTERN,
        prefix="urn:gda:fam:",
        error_cls=FamilyValidationError,
    )


def valid_family(fam: Family) -> bool:
    """Validate all individual structural, partner, child, and union invariants of a Family."""
    valid_urn(fam.canonical_urn)

    if not isinstance(fam.union, FamilyUnion):
        raise FamilyValidationError(
            f"Family '{fam.id}' union must be a FamilyUnion instance, "
            f"got {type(fam.union).__name__}.",
            details={"family_id": str(fam.id)},
        )

    if len(fam.partner_ids) > 2:
        raise FamilyValidationError(
            f"Family '{fam.id}' cannot exceed 2 partners.",
            details={"family_id": str(fam.id)},
        )

    for pid in fam.partner_ids:
        if not isinstance(pid, IndividualID):
            raise FamilyValidationError(
                f"Family '{fam.id}' partner_ids must contain IndividualID instances.",
                details={"family_id": str(fam.id)},
            )

    for link in fam.children:
        if not isinstance(link, ChildLink):
            raise FamilyValidationError(
                f"Family '{fam.id}' children must contain ChildLink instances.",
                details={"family_id": str(fam.id)},
            )

    return True


# ==============================================================================
# 2. COLLECTION-LEVEL RELATIONAL & INDEX DIAGNOSTICS
# ==============================================================================


def _check_individual_refs(
    fam_id: FamilyID,
    ids: Iterable[IndividualID],
    role_label: str,
    individuals_collection: Individuals | None,
    errors: list[str],
) -> None:
    """Verify a sequence of partner or child IndividualIDs against active Individuals."""
    for ind_id in ids:
        if not smart.verify(str(ind_id), prefix=SmartIDPrefix.IND):
            errors.append(
                f"Family '{fam_id}' has invalid {role_label} IndividualID reference: '{ind_id}'."
            )
        elif individuals_collection is not None and ind_id not in individuals_collection:
            errors.append(
                f"Family '{fam_id}' references missing or tombstoned {role_label} Individual '{ind_id}'."
            )


def valid_collection_references(
    collection: Families,
    individuals_collection: Individuals | None = None,
) -> bool:
    """Verify partner_ids and child_ids references against active Individuals collection."""
    errors: list[str] = []

    for fam in collection:
        _check_individual_refs(fam.id, fam.partner_ids, "partner", individuals_collection, errors)
        _check_individual_refs(fam.id, fam.child_ids, "child", individuals_collection, errors)

    if errors:
        for err in errors:
            _logger.error(f"Family Reference Error: {err}")
        return False
    return True


def valid_collection_tombstones(collection: Families) -> bool:
    """Validate tombstone references and detect self, dangling, or deprecated supersession links."""
    return validate_collection_tombstones_base(
        collection,
        entity_label="family",
        logger=_logger,
        log_prefix="Family Tombstone Verification Error",
    )


def valid_collection_indexes(collection: Families) -> bool:
    """Validate synchronization between internal registry and secondary lookup indexes."""
    errors: list[str] = []
    validate_urn_index(collection, errors)
    validate_bucket_index(
        collection,
        collection._union_type_index,
        lambda fam: (fam.union_type,),
        index_label="union_type",
        entity_label="Family",
        errors=errors,
    )
    validate_bucket_index(
        collection,
        collection._partner_index,
        lambda fam: fam.partner_ids,
        index_label="partner",
        entity_label="Family",
        errors=errors,
    )
    validate_bucket_index(
        collection,
        collection._child_index,
        lambda fam: fam.child_ids,
        index_label="child",
        entity_label="Family",
        errors=errors,
    )

    if errors:
        for err in errors:
            _logger.error(f"Family Index Verification Error: {err}")
        return False
    return True


def valid_collection_all(
    collection: Families,
    individuals_collection: Individuals | None = None,
) -> bool:
    """Execute all collection-wide validation routines and aggregate diagnostic outcomes."""
    ref_ok = valid_collection_references(
        collection,
        individuals_collection=individuals_collection,
    )
    tomb_ok = valid_collection_tombstones(collection)
    idx_ok = valid_collection_indexes(collection)
    return bool(ref_ok and tomb_ok and idx_ok)
