"""Path: src/gen_desk/entity/facts/validation.py

Authoritative evidentiary fact validation, URN verification, and relational diagnostics.

Operational Role:
    Provides deterministic verification of Fact URN structure, subject and
    participant invariants, optional foreign key alignment with governing
    Location, Site, Individual, and Family entities, and collection-level index
    and graveyard lifecycle synchronization via shared gda.entity._validation helpers.
"""

from __future__ import annotations

import re
from typing import TYPE_CHECKING

from gen_desk.core.enums.core import FactType, SmartIDPrefix
from gen_desk.core.logging import GDALogger
from gen_desk.core.types import ENTITY_URN_REGEXES
from gen_desk.entity._validation import (
    validate_bucket_index,
    validate_collection_tombstones_base,
    validate_urn_index,
    validate_urn_pattern,
)
from gen_desk.entity.facts.errors import FactValidationError
from gen_desk.model.atom.id import FamilyID, IndividualID
from gen_desk.model.entity.fact import Fact
from gen_desk.util.id import smart

if TYPE_CHECKING:
    from gen_desk.entity.facts.collection import Facts
    from gen_desk.entity.families.collection import Families
    from gen_desk.entity.individuals.collection import Individuals
    from gen_desk.entity.locations.collection import Locations
    from gen_desk.entity.sites.collection import Sites

__version__ = "1.0.1+build.1"

__all__ = [
    "valid_collection_all",
    "valid_collection_indexes",
    "valid_collection_references",
    "valid_collection_tombstones",
    "valid_fact",
    "valid_urn",
]

_logger = GDALogger(__name__)

_FACT_URN_PATTERN: re.Pattern[str] = ENTITY_URN_REGEXES["FID"]


# ==============================================================================
# 1. ENTITY-LEVEL VALIDATORS
# ==============================================================================


def valid_urn(urn: str) -> bool:
    """Validate that an individual URN conforms to the canonical fact URN pattern."""
    return validate_urn_pattern(
        urn,
        pattern=_FACT_URN_PATTERN,
        prefix="urn:gda:fact:",
        error_cls=FactValidationError,
    )


def valid_fact(fact: Fact) -> bool:
    """Validate all individual structural, subject, and classification invariants of a Fact."""
    valid_urn(fact.canonical_urn)

    if not fact.title or not fact.title.strip():
        raise FactValidationError(
            f"Fact '{fact.id}' title cannot be blank or whitespace.",
            details={"fact_id": str(fact.id)},
        )

    if not isinstance(fact.fact_type, FactType):
        raise FactValidationError(
            f"Fact '{fact.id}' fact_type must be a FactType enum, "
            f"got {type(fact.fact_type).__name__}.",
            details={"fact_id": str(fact.id), "fact_type": str(fact.fact_type)},
        )

    if not isinstance(fact.primary_subject_id, (IndividualID, FamilyID)):
        raise FactValidationError(
            f"Fact '{fact.id}' primary_subject_id must be IndividualID or FamilyID.",
            details={"fact_id": str(fact.id)},
        )

    return True


# ==============================================================================
# 2. COLLECTION-LEVEL RELATIONAL & INDEX DIAGNOSTICS
# ==============================================================================


def _check_fact_subject_and_participants(
    fact: Fact,
    individuals_collection: Individuals | None,
    families_collection: Families | None,
    errors: list[str],
) -> None:
    """Verify primary_subject_id and participant_ids against active persona collections."""
    subj = fact.primary_subject_id
    if isinstance(subj, IndividualID):
        if individuals_collection is not None and subj not in individuals_collection:
            errors.append(
                f"Fact '{fact.id}' references missing or tombstoned primary subject Individual '{subj}'."
            )
    elif isinstance(subj, FamilyID):
        if families_collection is not None and subj not in families_collection:
            errors.append(
                f"Fact '{fact.id}' references missing or tombstoned primary subject Family '{subj}'."
            )
    else:
        errors.append(f"Fact '{fact.id}' has invalid primary_subject_id reference: '{subj}'.")

    if individuals_collection is not None:
        for pid in fact.participant_ids:
            if pid not in individuals_collection:
                errors.append(
                    f"Fact '{fact.id}' references missing or tombstoned participant Individual '{pid}'."
                )


def _check_fact_place_references(
    fact: Fact,
    locations_collection: Locations | None,
    sites_collection: Sites | None,
    errors: list[str],
) -> None:
    """Verify optional LocationID and SiteID references on a Fact."""
    if fact.location_id is not None:
        if not smart.verify(str(fact.location_id), prefix=SmartIDPrefix.LOC):
            errors.append(
                f"Fact '{fact.id}' has invalid LocationID reference: '{fact.location_id}'."
            )
        elif locations_collection is not None and fact.location_id not in locations_collection:
            errors.append(
                f"Fact '{fact.id}' references missing or tombstoned Location '{fact.location_id}'."
            )

    if fact.site_id is not None:
        if not smart.verify(str(fact.site_id), prefix=SmartIDPrefix.SID):
            errors.append(f"Fact '{fact.id}' has invalid SiteID reference: '{fact.site_id}'.")
        elif sites_collection is not None and fact.site_id not in sites_collection:
            errors.append(
                f"Fact '{fact.id}' references missing or tombstoned Site '{fact.site_id}'."
            )


def valid_collection_references(
    collection: Facts,
    locations_collection: Locations | None = None,
    sites_collection: Sites | None = None,
    individuals_collection: Individuals | None = None,
    families_collection: Families | None = None,
) -> bool:
    """Verify optional LocationID, SiteID, primary_subject_id, and participant references."""
    errors: list[str] = []

    for fact in collection:
        _check_fact_subject_and_participants(
            fact, individuals_collection, families_collection, errors
        )
        _check_fact_place_references(fact, locations_collection, sites_collection, errors)

    if errors:
        for err in errors:
            _logger.error(f"Fact Reference Error: {err}")
        return False
    return True


def valid_collection_tombstones(collection: Facts) -> bool:
    """Validate tombstone references and detect self, dangling, or deprecated supersession links."""
    return validate_collection_tombstones_base(
        collection,
        entity_label="fact",
        logger=_logger,
        log_prefix="Fact Tombstone Verification Error",
    )


def valid_collection_indexes(collection: Facts) -> bool:
    """Validate synchronization between internal registry and secondary lookup indexes."""
    errors: list[str] = []
    validate_urn_index(collection, errors)
    validate_bucket_index(
        collection,
        collection._subject_index,
        lambda f: (f.primary_subject_id,),
        index_label="subject",
        entity_label="Fact",
        errors=errors,
    )
    validate_bucket_index(
        collection,
        collection._type_index,
        lambda f: (f.fact_type,),
        index_label="type",
        entity_label="Fact",
        errors=errors,
    )
    validate_bucket_index(
        collection,
        collection._location_index,
        lambda f: (f.location_id,) if f.location_id is not None else (),
        index_label="location",
        entity_label="Fact",
        errors=errors,
    )
    validate_bucket_index(
        collection,
        collection._site_index,
        lambda f: (f.site_id,) if f.site_id is not None else (),
        index_label="site",
        entity_label="Fact",
        errors=errors,
    )
    validate_bucket_index(
        collection,
        collection._participant_index,
        lambda f: f.participant_ids,
        index_label="participant",
        entity_label="Fact",
        errors=errors,
    )

    if errors:
        for err in errors:
            _logger.error(f"Fact Index Verification Error: {err}")
        return False
    return True


def valid_collection_all(
    collection: Facts,
    locations_collection: Locations | None = None,
    sites_collection: Sites | None = None,
    individuals_collection: Individuals | None = None,
    families_collection: Families | None = None,
) -> bool:
    """Execute all collection-wide validation routines and aggregate diagnostic outcomes."""
    ref_ok = valid_collection_references(
        collection,
        locations_collection=locations_collection,
        sites_collection=sites_collection,
        individuals_collection=individuals_collection,
        families_collection=families_collection,
    )
    tomb_ok = valid_collection_tombstones(collection)
    idx_ok = valid_collection_indexes(collection)
    return bool(ref_ok and tomb_ok and idx_ok)
