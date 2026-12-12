"""Path: src/gen_desk/entity/sites/validation.py

Authoritative site validation, URN pattern verification, and relational diagnostics.

Operational Role:
    Provides deterministic verification of Site URN structure, physical address,
    foreign key alignment with governing Location entities, and collection-level
    index and graveyard lifecycle synchronization via shared gda.entity._validation
    helpers.
"""

from __future__ import annotations

import re
from typing import TYPE_CHECKING

from gen_desk.core.enums.core import SmartIDPrefix
from gen_desk.core.enums.site import SiteType
from gen_desk.core.logging import GDALogger
from gen_desk.core.types import ENTITY_URN_REGEXES
from gen_desk.entity._validation import (
    validate_bucket_index,
    validate_collection_tombstones_base,
    validate_urn_index,
    validate_urn_pattern,
)
from gen_desk.entity.sites.errors import SiteValidationError
from gen_desk.model.entity.site import Site
from gen_desk.util.id import smart

if TYPE_CHECKING:
    from gen_desk.entity.locations.collection import Locations
    from gen_desk.entity.sites.collection import Sites

__version__ = "1.0.1+build.1"

__all__ = [
    "valid_collection_all",
    "valid_collection_indexes",
    "valid_collection_locations",
    "valid_collection_tombstones",
    "valid_site",
    "valid_site_address",
    "valid_urn",
]

_logger = GDALogger(__name__)

_SITE_URN_PATTERN: re.Pattern[str] = ENTITY_URN_REGEXES["SID"]


# ==============================================================================
# 1. ENTITY-LEVEL VALIDATORS
# ==============================================================================


def valid_urn(urn: str) -> bool:
    """Validate that an individual URN conforms to the canonical site URN pattern."""
    return validate_urn_pattern(
        urn,
        pattern=_SITE_URN_PATTERN,
        prefix="urn:gda:site:",
        error_cls=SiteValidationError,
    )


def valid_site_address(site: Site) -> bool:
    """Validate that an optional physical street address complies with domain invariants."""
    if site.address is not None:
        if not site.address.address_line_1 or not site.address.address_line_1.strip():
            raise SiteValidationError(
                f"Site '{site.id}' address must contain non-empty address_line_1.",
                details={"site_id": str(site.id)},
            )
    return True


def valid_site(site: Site) -> bool:
    """Validate all individual structural, naming, and classification invariants of a Site."""
    valid_urn(site.canonical_urn)
    valid_site_address(site)

    if not site.name.canonical or not site.name.canonical.strip():
        raise SiteValidationError(
            f"Site '{site.id}' canonical name cannot be blank or whitespace.",
            details={"site_id": str(site.id)},
        )

    if not isinstance(site.category, SiteType):
        raise SiteValidationError(
            f"Site '{site.id}' category must be a SiteType enum, got {type(site.category).__name__}.",
            details={"site_id": str(site.id), "category": str(site.category)},
        )

    return True


# ==============================================================================
# 2. COLLECTION-LEVEL RELATIONAL & INDEX DIAGNOSTICS
# ==============================================================================


def valid_collection_locations(
    collection: Sites,
    locations_collection: Locations | None = None,
) -> bool:
    """Verify that every active Site references an active, non-tombstoned LocationID."""
    errors: list[str] = []

    for site in collection:
        loc_id = site.location_id
        if not loc_id or not smart.verify(str(loc_id), prefix=SmartIDPrefix.LOC):
            errors.append(f"Site '{site.id}' has invalid LocationID reference: '{loc_id}'.")
            continue
        if locations_collection is not None and loc_id not in locations_collection:
            errors.append(f"Site '{site.id}' references missing or tombstoned Location '{loc_id}'.")

    if errors:
        for err in errors:
            _logger.error(f"Location Reference Error: {err}")
        return False
    return True


def valid_collection_tombstones(collection: Sites) -> bool:
    """Validate tombstone references and detect circular or dangling supersession links."""
    return validate_collection_tombstones_base(
        collection,
        entity_label="site",
        logger=_logger,
        log_prefix="Site Tombstone Verification Error",
    )


def valid_collection_indexes(collection: Sites) -> bool:
    """Validate synchronization between internal registry and secondary lookup indexes."""
    errors: list[str] = []
    validate_urn_index(collection, errors)
    validate_bucket_index(
        collection,
        collection._alias_index,
        lambda site: (a.strip().lower() for a in site.aliases),
        index_label="alias",
        entity_label="Site",
        errors=errors,
    )
    validate_bucket_index(
        collection,
        collection._location_index,
        lambda site: (site.location_id,),
        index_label="location",
        entity_label="Site",
        errors=errors,
    )
    validate_bucket_index(
        collection,
        collection._category_index,
        lambda site: (site.category,),
        index_label="category",
        entity_label="Site",
        errors=errors,
    )

    if errors:
        for err in errors:
            _logger.error(f"Site Index Verification Error: {err}")
        return False
    return True


def valid_collection_all(
    collection: Sites,
    locations_collection: Locations | None = None,
) -> bool:
    """Execute all collection-wide validation routines and aggregate diagnostic outcomes."""
    loc_ok = valid_collection_locations(collection, locations_collection)
    tomb_ok = valid_collection_tombstones(collection)
    idx_ok = valid_collection_indexes(collection)
    return bool(loc_ok and tomb_ok and idx_ok)
