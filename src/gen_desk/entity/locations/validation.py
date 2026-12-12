"""Path: src/gen_desk/entity/locations/validation.py

Authoritative jurisdictional URN, structural hierarchy, and path validation routines.

Operational Role:
    Provides deterministic verification of jurisdictional tier sequences,
    URN structural conformity across Patterns 1-7, formatted location display
    strings, and deep relational graph integrity including cycle, tombstone,
    and index synchronization diagnostics via shared gda.entity._validation helpers.
"""

from __future__ import annotations

import re
from typing import TYPE_CHECKING

from gen_desk.core.enums.location import JurisdictionCategory
from gen_desk.core.errors import ModelFormatError
from gen_desk.core.logging import GDALogger
from gen_desk.core.types import ENTITY_URN_REGEXES
from gen_desk.entity._validation import (
    detect_parent_cycles,
    validate_bucket_index,
    validate_urn_index,
)
from gen_desk.entity.locations.errors import LocationHierarchyError
from gen_desk.model.atom.id import LocationID
from gen_desk.model.entity.location import Location
from gen_desk.util.text import clean_string

if TYPE_CHECKING:
    from gen_desk.entity.locations.collection import Locations

__version__ = "1.0.1+build.1"

__all__ = [
    "valid_collection_all",
    "valid_collection_cycles",
    "valid_collection_indexes",
    "valid_collection_patterns",
    "valid_collection_roots",
    "valid_collection_tombstones",
    "valid_display_text",
    "valid_hierarchy",
    "valid_urn",
    "validate_urn_tier_sequence",
]

_logger = GDALogger(__name__)

_LOCATION_URN_PATTERN: re.Pattern[str] = ENTITY_URN_REGEXES["LOC"]

_CATEGORY_ALLOWED_SEGMENT_COUNTS: dict[JurisdictionCategory, set[int]] = {
    JurisdictionCategory.COUNTRY: {1},
    JurisdictionCategory.STATOID: {2},
    JurisdictionCategory.COUNTY_EQUIVALENT: {3},
    JurisdictionCategory.CIVIL_TOWNSHIP: {4},
    JurisdictionCategory.MUNICIPALITY: {3, 4, 5},
    JurisdictionCategory.UNINCORPORATED_PLACE: {3, 4, 5},
}

_CATEGORY_ALLOWED_COMMA_COUNTS: dict[JurisdictionCategory, set[int]] = {
    JurisdictionCategory.COUNTRY: {0},
    JurisdictionCategory.STATOID: {1},
    JurisdictionCategory.COUNTY_EQUIVALENT: {2},
    JurisdictionCategory.CIVIL_TOWNSHIP: {3},
    JurisdictionCategory.MUNICIPALITY: {2, 3, 4},
    JurisdictionCategory.UNINCORPORATED_PLACE: {2, 3, 4},
}

_VALID_PARENT_CATEGORIES: dict[JurisdictionCategory, tuple[JurisdictionCategory, ...]] = {
    JurisdictionCategory.STATOID: (JurisdictionCategory.COUNTRY,),
    JurisdictionCategory.COUNTY_EQUIVALENT: (JurisdictionCategory.STATOID,),
    JurisdictionCategory.CIVIL_TOWNSHIP: (JurisdictionCategory.COUNTY_EQUIVALENT,),
    JurisdictionCategory.MUNICIPALITY: (
        JurisdictionCategory.CIVIL_TOWNSHIP,
        JurisdictionCategory.COUNTY_EQUIVALENT,
        JurisdictionCategory.STATOID,
    ),
    JurisdictionCategory.UNINCORPORATED_PLACE: (
        JurisdictionCategory.CIVIL_TOWNSHIP,
        JurisdictionCategory.COUNTY_EQUIVALENT,
        JurisdictionCategory.STATOID,
    ),
}

type _NodeTuple = tuple[str | None, JurisdictionCategory, bool]


# ==============================================================================
# 1. URN, DISPLAY TEXT & RAW HIERARCHY VALIDATORS
# ==============================================================================


def _parse_location_urn_tokens(clean_urn: str) -> list[str]:
    """Extract and validate non-empty colon-delimited path segments after 'urn:gda:loc:'."""
    suffix = clean_urn.removeprefix("urn:gda:loc:")
    raw_tokens = suffix.split(":") if suffix else []
    if not raw_tokens or all(not tok for tok in raw_tokens):
        raise ModelFormatError(
            f"Invalid canonical_urn format: '{clean_urn}'. Missing path segments after prefix.",
            details={"urn": clean_urn},
        )
    if any(not tok for tok in raw_tokens):
        raise ModelFormatError(
            f"Invalid canonical_urn format: '{clean_urn}'. Contains empty or adjacent delimiters.",
            details={"urn": clean_urn},
        )
    return raw_tokens


def _validate_location_urn_syntax(urn: str) -> tuple[str, list[str]]:
    """Verify canonical location URN prefix, non-empty segments, and regex syntax."""
    clean_urn = urn.strip() if isinstance(urn, str) else ""
    if not clean_urn or not clean_urn.startswith("urn:gda:loc:"):
        raise ModelFormatError(
            f"Invalid canonical_urn format: '{clean_urn}'. "
            "Must match 'urn:gda:loc:<namespace>' with lowercase alphanumeric, underscore, "
            "hyphen, and colon tokens.",
            details={"urn": clean_urn},
        )

    raw_tokens = _parse_location_urn_tokens(clean_urn)
    if not _LOCATION_URN_PATTERN.match(clean_urn):
        raise ModelFormatError(
            f"Invalid canonical_urn format: '{clean_urn}'. "
            "Must match 'urn:gda:loc:<namespace>' with lowercase alphanumeric, underscore, "
            "hyphen, and colon tokens.",
            details={"urn": clean_urn},
        )
    return clean_urn, raw_tokens


def _validate_urn_category_depth(
    clean_urn: str,
    raw_tokens: list[str],
    category: JurisdictionCategory | str,
) -> None:
    """Verify URN segment count matches allowed depth for category."""
    if isinstance(category, JurisdictionCategory):
        res_cat = category
    else:
        try:
            res_cat = JurisdictionCategory(category)
        except ValueError as exc:
            raise ModelFormatError(f"Invalid jurisdiction category: '{category}'.") from exc

    if res_cat not in _CATEGORY_ALLOWED_SEGMENT_COUNTS:
        raise ModelFormatError(f"Unsupported jurisdiction category: '{res_cat.value}'.")

    allowed_counts = _CATEGORY_ALLOWED_SEGMENT_COUNTS[res_cat]
    actual_count = len(raw_tokens)
    if actual_count not in allowed_counts:
        raise ModelFormatError(
            f"URN '{clean_urn}' has {actual_count} hierarchical segment(s), "
            f"which is invalid for category '{res_cat.value}' "
            f"(allowed segment counts: {sorted(allowed_counts)}).",
            details={
                "urn": clean_urn,
                "category": res_cat.value,
                "segment_count": actual_count,
            },
        )


def valid_urn(
    urn: str,
    category: JurisdictionCategory | str | None = None,
) -> bool:
    """Validate that an individual URN conforms to the canonical location URN pattern."""
    clean_urn, raw_tokens = _validate_location_urn_syntax(urn)
    if category is not None:
        _validate_urn_category_depth(clean_urn, raw_tokens, category)
    return True


def _split_and_validate_path_parts(display_text: str) -> list[str]:
    """Split and validate a comma-delimited location path string."""
    clean_text = clean_string(display_text)
    if not clean_text:
        raise ModelFormatError("Location path string cannot be empty or whitespace.")

    if clean_text.startswith(",") or clean_text.endswith(","):
        raise ModelFormatError(
            f"Invalid location path '{clean_text}': cannot have leading or trailing commas."
        )

    parts = [clean_string(part) for part in clean_text.split(",")]
    if any(not p for p in parts):
        raise ModelFormatError(
            f"Invalid location path '{clean_text}': Contains empty segments between commas."
        )

    if len(parts) - 1 > 4:
        raise ModelFormatError(
            f"Location path '{clean_text}' exceeds maximum allowed depth of 4 commas (5 tiers)."
        )

    return [p for p in parts if p]


def valid_display_text(
    display_text: str,
    category: JurisdictionCategory | str | None = None,
) -> bool:
    """Validate that a comma-separated location display string conforms to tier depth rules."""
    parts = _split_and_validate_path_parts(display_text)

    if category is not None:
        res_cat = (
            category
            if isinstance(category, JurisdictionCategory)
            else JurisdictionCategory(category)
        )
        allowed_commas = _CATEGORY_ALLOWED_COMMA_COUNTS[res_cat]
        comma_count = len(parts) - 1
        if comma_count not in allowed_commas:
            raise ModelFormatError(
                f"Display text '{display_text}' has {comma_count} comma delimiter(s), "
                f"which is invalid for category '{res_cat.value}' "
                f"(allowed comma counts: {sorted(allowed_commas)}).",
                details={
                    "display_text": display_text,
                    "category": res_cat.value,
                    "comma_count": comma_count,
                },
            )
    return True


def _build_hierarchy_node_map(
    nodes: list[tuple[str, str | None, JurisdictionCategory, bool]],
) -> dict[str, _NodeTuple]:
    """Validate raw tuple IDs for blanks, duplicates, and self-cycles and return node map."""
    node_map: dict[str, _NodeTuple] = {}
    for raw_id, parent_id, category, is_deprecated in nodes:
        loc_id = clean_string(raw_id)
        if not loc_id:
            raise ModelFormatError("Location ID in hierarchy cannot be blank.")
        if loc_id in node_map:
            raise ModelFormatError(f"Duplicate location ID encountered: '{loc_id}'.")
        if parent_id == loc_id:
            raise LocationHierarchyError(
                f"Cyclic reference detected: '{loc_id}' references itself as parent."
            )
        node_map[loc_id] = (parent_id, category, is_deprecated)
    return node_map


def _validate_active_ancestors(
    loc_id: str,
    parent_id: str,
    node_map: dict[str, _NodeTuple],
) -> None:
    """Verify an active node has no tombstoned parent or ancestor."""
    parent_parent_id, _, parent_deprecated = node_map[parent_id]
    if parent_deprecated:
        raise LocationHierarchyError(
            f"Active location '{loc_id}' cannot link to tombstoned parent '{parent_id}'."
        )
    curr_anc_id = parent_parent_id
    while curr_anc_id is not None and curr_anc_id in node_map:
        next_anc_id, _, anc_deprecated = node_map[curr_anc_id]
        if anc_deprecated:
            raise LocationHierarchyError(
                f"Active location '{loc_id}' has tombstoned ancestor '{curr_anc_id}'."
            )
        curr_anc_id = next_anc_id


def _validate_hierarchy_node(
    loc_id: str,
    entry: _NodeTuple,
    node_map: dict[str, _NodeTuple],
) -> None:
    """Verify parent presence, category compatibility, and ancestor active status for one node."""
    parent_id, category, is_deprecated = entry
    if category == JurisdictionCategory.COUNTRY:
        if parent_id is not None:
            raise ModelFormatError(
                f"COUNTRY location '{loc_id}' cannot have a parent jurisdiction."
            )
        return

    if parent_id is None:
        raise ModelFormatError(
            f"Non-COUNTRY location '{loc_id}' ({category.value}) must have a valid parent jurisdiction."
        )
    if parent_id not in node_map:
        raise ModelFormatError(f"Location '{loc_id}' references non-existent parent '{parent_id}'.")

    _, parent_cat, _ = node_map[parent_id]
    allowed_parents = _VALID_PARENT_CATEGORIES.get(category, ())
    if parent_cat not in allowed_parents:
        allowed_str = ", ".join(p.value for p in allowed_parents)
        raise ModelFormatError(
            f"Invalid parent category '{parent_cat.value}' for '{loc_id}' ({category.value}). "
            f"Expected parent of type: {allowed_str}."
        )
    if not is_deprecated:
        _validate_active_ancestors(loc_id, parent_id, node_map)


def valid_hierarchy(
    nodes: list[tuple[str, str | None, JurisdictionCategory, bool]],
) -> bool:
    """Validate a raw list of (loc_id, parent_id, category, is_deprecated) location tuples."""
    if not nodes:
        return True
    node_map = _build_hierarchy_node_map(nodes)
    for loc_id, entry in node_map.items():
        _validate_hierarchy_node(loc_id, entry, node_map)
    return True


def validate_urn_tier_sequence(
    country: str | None,
    state: str | None = None,
    county: str | None = None,
    township: str | None = None,
    local: str | None = None,
) -> None:
    """Validate that a 5-tier jurisdictional input sequence satisfies dependency rules."""
    c = clean_string(country)
    s = clean_string(state)
    co = clean_string(county)
    twp = clean_string(township)
    loc = clean_string(local)

    if not c:
        raise ModelFormatError("Location hierarchy must contain a country.")
    if (co or twp or loc) and not s:
        raise ModelFormatError("Cannot attach sub-tiers to country without state.")
    if twp and not co:
        raise ModelFormatError("Cannot attach township without county.")


# ==============================================================================
# 2. COLLECTION-LEVEL GRAPH, TOMBSTONE & INDEX DIAGNOSTICS
# ==============================================================================


def valid_collection_cycles(collection: Locations) -> bool:
    """Detect circular parent references across all records in the collection."""
    all_nodes = {loc.id: loc for loc in collection.iter_all()}
    errors = detect_parent_cycles(all_nodes, lambda n: n.parent_id, entity_label="location")
    if errors:
        for err in errors:
            _logger.error(f"Hierarchy Cycle Error: {err}")
        return False
    return True


def valid_collection_roots(collection: Locations) -> bool:
    """Verify that every active location branch terminates at a COUNTRY root."""
    errors: list[str] = []
    all_nodes = {loc.id: loc for loc in collection.iter_all()}

    for loc in collection:
        curr = loc
        seen: set[LocationID] = set()
        while curr.parent_id is not None:
            if curr.id in seen:
                errors.append(f"Cycle encountered while resolving root for '{loc.id}'")
                break
            seen.add(curr.id)
            parent = all_nodes.get(curr.parent_id)
            if not parent:
                errors.append(
                    f"Active location '{loc.id}' references non-existent parent '{curr.parent_id}'"
                )
                break
            curr = parent
        else:
            if curr.category != JurisdictionCategory.COUNTRY:
                errors.append(
                    f"Hierarchy branch for '{loc.id}' terminates at non-COUNTRY root "
                    f"'{curr.id}' ({curr.category.value})"
                )

    if errors:
        for err in errors:
            _logger.error(f"Root Anchoring Error: {err}")
        return False
    return True


def valid_collection_patterns(collection: Locations) -> bool:
    """Verify that all active locations comply with Pattern 1-7 jurisdictional tier rules."""
    errors: list[str] = []
    all_nodes = {loc.id: loc for loc in collection.iter_all()}

    for loc in collection:
        if loc.category == JurisdictionCategory.COUNTRY:
            if loc.parent_id is not None:
                errors.append(f"COUNTRY node '{loc.id}' cannot have parent_id '{loc.parent_id}'")
            continue
        if loc.parent_id is None:
            errors.append(
                f"Non-COUNTRY node '{loc.id}' ({loc.category.value}) is missing parent_id"
            )
            continue
        parent = all_nodes.get(loc.parent_id)
        if not parent:
            continue
        allowed_parents = _VALID_PARENT_CATEGORIES.get(loc.category, ())
        if parent.category not in allowed_parents:
            errors.append(
                f"Pattern violation on '{loc.id}': '{loc.category.value}' under '{parent.category.value}'"
            )

    if errors:
        for err in errors:
            _logger.error(f"Pattern Compliance Error: {err}")
        return False
    return True


def _check_active_tombstoned_ancestors(
    collection: Locations,
    all_nodes: dict[LocationID, Location],
    errors: list[str],
) -> None:
    """Flag any active location whose ancestor chain contains a tombstoned node."""
    for loc in collection:
        curr = loc
        seen: set[LocationID] = set()
        while curr.parent_id is not None:
            if curr.id in seen:
                break
            seen.add(curr.id)
            parent = all_nodes.get(curr.parent_id)
            if not parent:
                break
            if parent.tombstone.is_deprecated:
                errors.append(f"Active location '{loc.id}' has tombstoned ancestor '{parent.id}'")
                break
            curr = parent


def _check_tombstone_supersession_tiers(
    collection: Locations,
    all_nodes: dict[LocationID, Location],
    errors: list[str],
) -> None:
    """Flag tombstoned locations superseded by missing or category-mismatched targets."""
    for loc in collection.iter_all():
        if not loc.tombstone.is_deprecated:
            continue
        sup_id = loc.tombstone.superseded_by
        if sup_id is None:
            continue
        target = all_nodes.get(sup_id)
        if not target:
            errors.append(f"Tombstoned location '{loc.id}' superseded by missing '{sup_id}'")
        elif target.category != loc.category:
            errors.append(
                f"Tombstoned location '{loc.id}' ({loc.category.value}) superseded by "
                f"mismatched category '{target.id}' ({target.category.value})"
            )


def valid_collection_tombstones(collection: Locations) -> bool:
    """Verify graveyard isolation and superseded_by integrity across the collection."""
    errors: list[str] = []
    all_nodes = {loc.id: loc for loc in collection.iter_all()}
    _check_active_tombstoned_ancestors(collection, all_nodes, errors)
    _check_tombstone_supersession_tiers(collection, all_nodes, errors)

    if errors:
        for err in errors:
            _logger.error(f"Tombstone Boundary Error: {err}")
        return False
    return True


def valid_collection_indexes(collection: Locations) -> bool:
    """Verify that URN, alias, category, and parent indexes are synchronized with registry."""
    errors: list[str] = []
    validate_urn_index(collection, errors)
    validate_bucket_index(
        collection,
        collection._alias_index,
        lambda loc: (a.strip().lower() for a in loc.aliases),
        index_label="alias",
        entity_label="Location",
        errors=errors,
    )
    validate_bucket_index(
        collection,
        collection._category_index,
        lambda loc: (loc.category,),
        index_label="category",
        entity_label="Location",
        errors=errors,
    )
    validate_bucket_index(
        collection,
        collection._parent_index,
        lambda loc: (loc.parent_id,) if loc.parent_id is not None else (),
        index_label="parent",
        entity_label="Location",
        errors=errors,
    )

    if errors:
        for err in errors:
            _logger.error(f"Index Verification Error: {err}")
        return False
    return True


def valid_collection_all(collection: Locations) -> bool:
    """Execute all collection-wide validation routines and aggregate diagnostic logging."""
    c_ok = valid_collection_cycles(collection)
    if not c_ok:
        _logger.error("Collection validation aborted early due to cyclic parent links.")
        return False

    r_ok = valid_collection_roots(collection)
    p_ok = valid_collection_patterns(collection)
    t_ok = valid_collection_tombstones(collection)
    i_ok = valid_collection_indexes(collection)
    return bool(r_ok and p_ok and t_ok and i_ok)
