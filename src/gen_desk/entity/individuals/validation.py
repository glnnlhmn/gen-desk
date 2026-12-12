"""Path: src/gen_desk/entity/individuals/validation.py

Authoritative individual validation, URN verification, and relational diagnostics.

Operational Role:
    Provides deterministic verification of Individual URN structure, naming
    and gender invariants, optional vital place foreign key alignment with
    governing Location and Site entities, and collection-level index and
    graveyard lifecycle synchronization via shared gda.entity._validation helpers.
"""

from __future__ import annotations

import re
from typing import TYPE_CHECKING

from gen_desk.core.logging import GDALogger
from gen_desk.core.types import ENTITY_URN_REGEXES
from gen_desk.entity._validation import (
    validate_bucket_index,
    validate_collection_tombstones_base,
    validate_urn_index,
    validate_urn_pattern,
)
from gen_desk.entity.individuals.collection import (
    _extract_location_keys,
    _extract_site_keys,
    _extract_surname_keys,
)
from gen_desk.entity.individuals.errors import IndividualValidationError
from gen_desk.model.atom.gender import GenderAtom
from gen_desk.model.atom.id import LocationID, SiteID
from gen_desk.model.entity.individual import Individual

if TYPE_CHECKING:
    from gen_desk.entity.individuals.collection import Individuals
    from gen_desk.entity.locations.collection import Locations
    from gen_desk.entity.sites.collection import Sites

__version__ = "1.0.1+build.1"

__all__ = [
    "valid_collection_all",
    "valid_collection_indexes",
    "valid_collection_references",
    "valid_collection_tombstones",
    "valid_individual",
    "valid_urn",
]

_logger = GDALogger(__name__)

_INDIVIDUAL_URN_PATTERN: re.Pattern[str] = ENTITY_URN_REGEXES["IND"]


# ==============================================================================
# 1. ENTITY-LEVEL VALIDATORS
# ==============================================================================


def valid_urn(urn: str) -> bool:
    """Validate that an individual URN conforms to the canonical individual URN pattern."""
    return validate_urn_pattern(
        urn,
        pattern=_INDIVIDUAL_URN_PATTERN,
        prefix="urn:gda:ind:",
        error_cls=IndividualValidationError,
    )


def valid_individual(ind: Individual) -> bool:
    """Validate all individual structural, naming, and gender invariants of an Individual."""
    valid_urn(ind.canonical_urn)

    if not ind.name.canonical or not ind.name.canonical.strip():
        raise IndividualValidationError(
            f"Individual '{ind.id}' canonical name cannot be blank or whitespace.",
            details={"individual_id": str(ind.id)},
        )

    if not isinstance(ind.gender, GenderAtom):
        raise IndividualValidationError(
            f"Individual '{ind.id}' gender must be a GenderAtom instance, "
            f"got {type(ind.gender).__name__}.",
            details={"individual_id": str(ind.id)},
        )

    return True


# ==============================================================================
# 2. COLLECTION-LEVEL RELATIONAL & INDEX DIAGNOSTICS
# ==============================================================================


def _validate_place_fk(
    ind_id: object,
    place_id: object,
    label: str,
    locations_collection: Locations | None,
    sites_collection: Sites | None,
    errors: list[str],
) -> None:
    """Validate a single vital place foreign key on an Individual."""
    if place_id is None:
        return
    if isinstance(place_id, LocationID):
        if locations_collection is not None and place_id not in locations_collection:
            errors.append(
                f"Individual '{ind_id}' {label} references missing or tombstoned Location '{place_id}'."
            )
    elif isinstance(place_id, SiteID):
        if sites_collection is not None and place_id not in sites_collection:
            errors.append(
                f"Individual '{ind_id}' {label} references missing or tombstoned Site '{place_id}'."
            )
    else:
        errors.append(f"Individual '{ind_id}' has invalid {label} reference: '{place_id}'.")


def valid_collection_references(
    collection: Individuals,
    locations_collection: Locations | None = None,
    sites_collection: Sites | None = None,
) -> bool:
    """Verify optional birth_place_id and death_place_id references against active collections."""
    errors: list[str] = []

    for ind in collection:
        _validate_place_fk(
            ind.id,
            ind.birth_place_id,
            "birth_place_id",
            locations_collection,
            sites_collection,
            errors,
        )
        _validate_place_fk(
            ind.id,
            ind.death_place_id,
            "death_place_id",
            locations_collection,
            sites_collection,
            errors,
        )

    if errors:
        for err in errors:
            _logger.error(f"Individual Reference Error: {err}")
        return False
    return True


def valid_collection_tombstones(collection: Individuals) -> bool:
    """Validate tombstone references and detect self, dangling, or deprecated supersession links."""
    return validate_collection_tombstones_base(
        collection,
        entity_label="individual",
        logger=_logger,
        log_prefix="Individual Tombstone Verification Error",
    )


def valid_collection_indexes(collection: Individuals) -> bool:
    """Validate synchronization between internal registry and secondary lookup indexes."""
    errors: list[str] = []
    validate_urn_index(collection, errors)
    validate_bucket_index(
        collection,
        collection._alias_index,
        lambda ind: (a.strip().lower() for a in ind.aliases),
        index_label="alias",
        entity_label="Individual",
        errors=errors,
    )
    validate_bucket_index(
        collection,
        collection._surname_index,
        _extract_surname_keys,
        index_label="surname",
        entity_label="Individual",
        errors=errors,
    )
    validate_bucket_index(
        collection,
        collection._location_index,
        _extract_location_keys,
        index_label="location",
        entity_label="Individual",
        errors=errors,
    )
    validate_bucket_index(
        collection,
        collection._site_index,
        _extract_site_keys,
        index_label="site",
        entity_label="Individual",
        errors=errors,
    )

    if errors:
        for err in errors:
            _logger.error(f"Individual Index Verification Error: {err}")
        return False
    return True


def valid_collection_all(
    collection: Individuals,
    locations_collection: Locations | None = None,
    sites_collection: Sites | None = None,
) -> bool:
    """Execute all collection-wide validation routines and aggregate diagnostic outcomes."""
    ref_ok = valid_collection_references(
        collection,
        locations_collection=locations_collection,
        sites_collection=sites_collection,
    )
    tomb_ok = valid_collection_tombstones(collection)
    idx_ok = valid_collection_indexes(collection)
    return bool(ref_ok and tomb_ok and idx_ok)
