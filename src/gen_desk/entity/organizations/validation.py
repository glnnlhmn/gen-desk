"""Path: src/gen_desk/entity/organizations/validation.py

Authoritative organization validation, URN pattern verification, and relational diagnostics.

Operational Role:
    Provides deterministic verification of Organization URN structure, optional
    parent/child chapter hierarchies, optional foreign key alignment with
    governing Location and Site entities, and collection-level index and
    graveyard lifecycle synchronization via shared gda.entity._validation helpers.
"""

from __future__ import annotations

import re
from typing import TYPE_CHECKING

from gen_desk.core.enums.core import SmartIDPrefix
from gen_desk.core.enums.orgs import OrganizationCategory
from gen_desk.core.logging import GDALogger
from gen_desk.core.types import ENTITY_URN_REGEXES
from gen_desk.entity._validation import (
    detect_parent_cycles,
    validate_bucket_index,
    validate_urn_index,
    validate_urn_pattern,
)
from gen_desk.entity.organizations.errors import OrganizationValidationError
from gen_desk.model.atom.id import OrganizationID
from gen_desk.model.entity.organization import Organization
from gen_desk.util.id import smart

if TYPE_CHECKING:
    from gen_desk.entity.locations.collection import Locations
    from gen_desk.entity.organizations.collection import Organizations
    from gen_desk.entity.sites.collection import Sites

__version__ = "1.0.1+build.1"

__all__ = [
    "valid_collection_all",
    "valid_collection_hierarchy",
    "valid_collection_indexes",
    "valid_collection_references",
    "valid_collection_tombstones",
    "valid_organization",
    "valid_urn",
]

_logger = GDALogger(__name__)

_ORG_URN_PATTERN: re.Pattern[str] = ENTITY_URN_REGEXES["ORG"]


# ==============================================================================
# 1. ENTITY-LEVEL VALIDATORS
# ==============================================================================


def valid_urn(urn: str) -> bool:
    """Validate that an individual URN conforms to the canonical organization URN pattern."""
    return validate_urn_pattern(
        urn,
        pattern=_ORG_URN_PATTERN,
        prefix="urn:gda:org:",
        error_cls=OrganizationValidationError,
    )


def valid_organization(org: Organization) -> bool:
    """Validate all individual structural, naming, and classification invariants of an Organization."""
    valid_urn(org.canonical_urn)

    if not org.name.canonical or not org.name.canonical.strip():
        raise OrganizationValidationError(
            f"Organization '{org.id}' canonical name cannot be blank or whitespace.",
            details={"org_id": str(org.id)},
        )

    if not isinstance(org.category, OrganizationCategory):
        raise OrganizationValidationError(
            f"Organization '{org.id}' category must be an OrganizationCategory enum, "
            f"got {type(org.category).__name__}.",
            details={"org_id": str(org.id), "category": str(org.category)},
        )

    return True


# ==============================================================================
# 2. COLLECTION-LEVEL HIERARCHY, REFERENCE & INDEX DIAGNOSTICS
# ==============================================================================


def valid_collection_hierarchy(collection: Organizations) -> bool:
    """Validate optional parent_org_id links for cycles, missing parents, or tombstoned parents."""
    all_nodes = {org.id: org for org in collection.iter_all()}
    errors = detect_parent_cycles(all_nodes, lambda n: n.parent_org_id, entity_label="organization")

    for org in collection:
        if org.parent_org_id is None:
            continue
        if org.parent_org_id not in all_nodes:
            errors.append(
                f"Active organization '{org.id}' references missing parent '{org.parent_org_id}'."
            )
            continue
        parent = all_nodes[org.parent_org_id]
        if parent.tombstone.is_deprecated:
            errors.append(
                f"Active organization '{org.id}' references tombstoned parent '{parent.id}'."
            )

    if errors:
        for err in errors:
            _logger.error(f"Organization Hierarchy Error: {err}")
        return False
    return True


def _check_org_place_refs(
    org: Organization,
    locations_collection: Locations | None,
    sites_collection: Sites | None,
    errors: list[str],
) -> None:
    """Verify optional LocationID and meeting SiteID references on one Organization."""
    if org.location_id is not None:
        if not smart.verify(str(org.location_id), prefix=SmartIDPrefix.LOC):
            errors.append(
                f"Organization '{org.id}' has invalid LocationID reference: '{org.location_id}'."
            )
        elif locations_collection is not None and org.location_id not in locations_collection:
            errors.append(
                f"Organization '{org.id}' references missing or tombstoned Location '{org.location_id}'."
            )

    if org.meeting_site_id is not None:
        if not smart.verify(str(org.meeting_site_id), prefix=SmartIDPrefix.SID):
            errors.append(
                f"Organization '{org.id}' has invalid SiteID reference: '{org.meeting_site_id}'."
            )
        elif sites_collection is not None and org.meeting_site_id not in sites_collection:
            errors.append(
                f"Organization '{org.id}' references missing or tombstoned Site '{org.meeting_site_id}'."
            )


def valid_collection_references(
    collection: Organizations,
    locations_collection: Locations | None = None,
    sites_collection: Sites | None = None,
) -> bool:
    """Verify optional LocationID and meeting SiteID references against active collections."""
    errors: list[str] = []

    for org in collection:
        _check_org_place_refs(org, locations_collection, sites_collection, errors)

    if errors:
        for err in errors:
            _logger.error(f"Organization Reference Error: {err}")
        return False
    return True


def _validate_org_tombstone_link(
    org: Organization,
    all_orgs: dict[OrganizationID, Organization],
    errors: list[str],
) -> None:
    """Validate superseded_by reference and category parity for one tombstoned Organization."""
    sup_id = org.tombstone.superseded_by
    if sup_id is None:
        return
    if sup_id == org.id:
        errors.append(f"Tombstoned organization '{org.id}' cannot supersede itself.")
    elif sup_id not in all_orgs:
        errors.append(
            f"Tombstoned organization '{org.id}' superseded by missing organization '{sup_id}'."
        )
    elif all_orgs[sup_id].tombstone.is_deprecated:
        errors.append(
            f"Tombstoned organization '{org.id}' superseded by another tombstoned organization '{sup_id}'."
        )
    elif all_orgs[sup_id].category != org.category:
        errors.append(
            f"Tombstoned organization '{org.id}' [{org.category.value}] superseded by "
            f"mismatched category '{sup_id}' [{all_orgs[sup_id].category.value}]."
        )


def valid_collection_tombstones(collection: Organizations) -> bool:
    """Validate tombstone references and detect self, dangling, or mismatched supersession links."""
    errors: list[str] = []
    all_orgs = {o.id: o for o in collection.iter_all()}

    for org in collection.iter_all():
        if org.tombstone.is_deprecated:
            _validate_org_tombstone_link(org, all_orgs, errors)

    if errors:
        for err in errors:
            _logger.error(f"Organization Tombstone Verification Error: {err}")
        return False
    return True


def valid_collection_indexes(collection: Organizations) -> bool:
    """Validate synchronization between internal registry and secondary lookup indexes."""
    errors: list[str] = []
    validate_urn_index(collection, errors)
    validate_bucket_index(
        collection,
        collection._alias_index,
        lambda org: (a.strip().lower() for a in org.aliases),
        index_label="alias",
        entity_label="Organization",
        errors=errors,
    )
    validate_bucket_index(
        collection,
        collection._category_index,
        lambda org: (org.category,),
        index_label="category",
        entity_label="Organization",
        errors=errors,
    )
    validate_bucket_index(
        collection,
        collection._location_index,
        lambda org: (org.location_id,) if org.location_id is not None else (),
        index_label="location",
        entity_label="Organization",
        errors=errors,
    )
    validate_bucket_index(
        collection,
        collection._site_index,
        lambda org: (org.meeting_site_id,) if org.meeting_site_id is not None else (),
        index_label="site",
        entity_label="Organization",
        errors=errors,
    )
    validate_bucket_index(
        collection,
        collection._parent_index,
        lambda org: (org.parent_org_id,) if org.parent_org_id is not None else (),
        index_label="parent",
        entity_label="Organization",
        errors=errors,
    )

    if errors:
        for err in errors:
            _logger.error(f"Organization Index Verification Error: {err}")
        return False
    return True


def valid_collection_all(
    collection: Organizations,
    locations_collection: Locations | None = None,
    sites_collection: Sites | None = None,
) -> bool:
    """Execute all collection-wide validation routines and aggregate diagnostic outcomes."""
    hier_ok = valid_collection_hierarchy(collection)
    ref_ok = valid_collection_references(
        collection,
        locations_collection=locations_collection,
        sites_collection=sites_collection,
    )
    tomb_ok = valid_collection_tombstones(collection)
    idx_ok = valid_collection_indexes(collection)
    return bool(hier_ok and ref_ok and tomb_ok and idx_ok)
