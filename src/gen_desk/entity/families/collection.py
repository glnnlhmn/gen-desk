"""Path: src/gen_desk/entity/families/collection.py

Authoritative in-memory collection and relational lookup manager for family units.

Operational Role:
    Acts as the primary domain API facade for creating, querying, tombstoning,
    undeleting, and indexing Family entities across spousal partners, filial
    child links, union classifications, and canonical URNs. Inherits shared
    registry, URN lookup, graveyard isolation, supersession resolution, and
    atomic evolve() from BaseEntityCollection.
"""

from __future__ import annotations

from collections import defaultdict
from pathlib import Path
from typing import TYPE_CHECKING, Any

from gen_desk.core.dates import utc_now_iso
from gen_desk.core.enums.core import SmartIDPrefix
from gen_desk.core.enums.vital import PedigreeType, UnionType, normalize_union_type
from gen_desk.entity._base import (
    BaseEntityCollection,
    active_entities_for_ids,
    sync_multi_bucket,
    sync_single_bucket,
)
from gen_desk.entity.families.errors import FamilyNotFoundError, FamilyValidationError
from gen_desk.entity.families.util import (
    export_file,
    import_file,
    load_from_db,
    save_to_db,
    tombstone_family,
    undelete_family,
)
from gen_desk.model.atom.date import IsoTimestamp
from gen_desk.model.atom.id import FamilyID, IndividualID
from gen_desk.model.base.audit import AuditStamp
from gen_desk.model.base.family import ChildLink, FamilyUnion
from gen_desk.model.base.note import Note
from gen_desk.model.base.tombstone import Tombstone
from gen_desk.model.entity.family import Family

if TYPE_CHECKING:
    from gen_desk.entity.individuals.collection import Individuals

__version__ = "1.0.1+build.1"

__all__ = [
    "Families",
]


# ==============================================================================
# 1. FOREIGN KEY & URN HELPERS
# ==============================================================================


def _validate_individual_fks(
    ids: list[IndividualID],
    label: str,
    individuals_collection: Individuals | None,
) -> None:
    """Verify every IndividualID in ids exists in individuals_collection when provided."""
    if individuals_collection is None:
        return
    for ind_id in ids:
        if ind_id not in individuals_collection:
            raise FamilyValidationError(
                f"{label} individual '{ind_id}' does not exist or is tombstoned."
            )


def _resolve_family_urn(
    canonical_urn: str | None,
    partner_ids: list[IndividualID],
    fam_id: FamilyID,
) -> str:
    """Resolve an explicit canonical URN or mint a deterministic family URN."""
    if canonical_urn and canonical_urn.strip():
        return canonical_urn.strip()
    if partner_ids:
        partner_slug = "_".join(str(p).lower().replace("-", "_") for p in partner_ids)
        return f"urn:gda:fam:{partner_slug}_f{fam_id.suffix.lower()}"
    return f"urn:gda:fam:union_f{fam_id.suffix.lower()}"


# ==============================================================================
# 2. FAMILIES COLLECTION MANAGER
# ==============================================================================


class Families(BaseEntityCollection[Family, FamilyID]):
    """Authoritative in-memory collection and relational lookup index for family entities."""

    _ID_CLS = FamilyID
    _ID_PREFIX = SmartIDPrefix.FAM
    _NOT_FOUND_ERROR = FamilyNotFoundError
    _ENTITY_LABEL = "Family"

    def __init__(self, families: list[Family] | None = None) -> None:
        """Initialize family registry and secondary URN, partner, child, and union_type indexes."""
        super().__init__()
        self._partner_index: dict[IndividualID, set[FamilyID]] = defaultdict(set)
        self._child_index: dict[IndividualID, set[FamilyID]] = defaultdict(set)
        self._union_type_index: dict[UnionType, set[FamilyID]] = defaultdict(set)

        if families:
            for fam in families:
                self.add(fam)

    @classmethod
    def from_database(cls) -> Families:
        """Factory method initializing a collection and loading family records from SQLite."""
        instance = cls()
        load_from_db(instance)
        return instance

    def add(self, family: Family) -> None:
        """Add a family entity to registry and update all secondary lookup indexes."""
        if not isinstance(family, Family):
            raise TypeError(f"Expected Family instance, got {type(family).__name__}")

        self._registry[family.id] = family
        self._urn_index[family.canonical_urn] = family.id
        self._union_type_index[family.union_type].add(family.id)
        for pid in family.partner_ids:
            self._partner_index[pid].add(family.id)
        for cid in family.child_ids:
            self._child_index[cid].add(family.id)
        self._is_dirty = True

    def update(self, family: Family) -> None:
        """Replace an existing family in the collection, re-indexing URNs, partners, children, and union_type."""
        if not isinstance(family, Family):
            raise TypeError(f"Expected Family instance, got {type(family).__name__}")

        target_id = family.id
        if target_id not in self._registry:
            raise FamilyNotFoundError(f"Cannot update family '{target_id}'; not found in registry.")

        old_fam = self._registry[target_id]
        if old_fam.canonical_urn != family.canonical_urn:
            self._urn_index.pop(old_fam.canonical_urn, None)

        sync_single_bucket(self._union_type_index, old_fam.union_type, family.union_type, target_id)
        sync_multi_bucket(self._partner_index, old_fam.partner_ids, family.partner_ids, target_id)
        sync_multi_bucket(self._child_index, old_fam.child_ids, family.child_ids, target_id)
        self.add(family)

    def soft_delete(
        self,
        item: FamilyID | str,
        reason: str | None = None,
        superseded_by: FamilyID | str | None = None,
    ) -> Family:
        """Soft-delete a family entity and mark the collection dirty."""
        retired = tombstone_family(
            collection=self,
            family_id=item,
            reason=reason or "Family retired",
            superseded_by=superseded_by,
        )
        self._is_dirty = True
        return retired

    def undelete(
        self,
        item: FamilyID | str,
        individuals_collection: Individuals | None = None,
    ) -> Family:
        """Restore a tombstoned family back to active status and mark dirty."""
        restored = undelete_family(
            collection=self,
            family_id=item,
            individuals_collection=individuals_collection,
        )
        self._is_dirty = True
        return restored

    def find_by_partner(self, individual_id: IndividualID | str) -> list[Family]:
        """Query all active families in which an individual is a partner, sorted by sort_key."""
        ind_id = (
            individual_id
            if isinstance(individual_id, IndividualID)
            else IndividualID(individual_id)
        )
        results = active_entities_for_ids(self._registry, self._partner_index.get(ind_id, set()))
        results.sort(key=lambda fam: fam.sort_key)
        return results

    def find_by_child(self, individual_id: IndividualID | str) -> list[Family]:
        """Query all active families in which an individual is a child, sorted by sort_key."""
        ind_id = (
            individual_id
            if isinstance(individual_id, IndividualID)
            else IndividualID(individual_id)
        )
        results = active_entities_for_ids(self._registry, self._child_index.get(ind_id, set()))
        results.sort(key=lambda fam: fam.sort_key)
        return results

    def find_by_union_type(self, union_type: UnionType | str) -> list[Family]:
        """Query all active families matching a specific union classification."""
        u_type = normalize_union_type(union_type)
        return active_entities_for_ids(self._registry, self._union_type_index.get(u_type, set()))

    def load_from_db(self) -> int:
        """Populate this collection directly from SQLite via util helper."""
        return load_from_db(self)

    def save_to_db(self) -> int:
        """Persist this collection directly to SQLite via util helper and refresh clean state."""
        written = save_to_db(self)
        self.mark_clean()
        return written

    def refresh(self) -> int:
        """Reload the collection state entirely from the database."""
        self._registry.clear()
        self._urn_index.clear()
        self._partner_index.clear()
        self._child_index.clear()
        self._union_type_index.clear()
        loaded = load_from_db(self)
        self.mark_clean()
        return loaded

    def import_file(self, path: Path | str) -> int:
        """Import family entities from a formatted JSON file via util helper."""
        return import_file(self, path)

    def export_file(self, path: Path | str, include_graveyard: bool = True) -> int:
        """Export family entities to a JSON file via util helper."""
        return export_file(self, path, include_graveyard=include_graveyard)

    def create(
        self,
        partner_ids: list[IndividualID | str] | None = None,
        children: list[ChildLink | tuple[IndividualID | str, PedigreeType | str] | dict[str, Any]]
        | None = None,
        union: FamilyUnion | dict[str, Any] | None = None,
        canonical_urn: str | None = None,
        notes: list[Note] | None = None,
        individuals_collection: Individuals | None = None,
    ) -> Family:
        """Create, register, and index a new Family entity using sequential smart ID minting."""
        res_partners = [
            pid if isinstance(pid, IndividualID) else IndividualID(pid)
            for pid in (partner_ids or [])
        ]
        _validate_individual_fks(res_partners, "Partner", individuals_collection)

        fam_id = self.next_smart_id()
        urn = _resolve_family_urn(canonical_urn, res_partners, fam_id)
        now = IsoTimestamp(utc_now_iso())

        fam = Family.create(
            family_id=fam_id,
            canonical_urn=urn,
            partner_ids=res_partners,
            children=children,
            union=union,
            audit=AuditStamp(created_at=now, updated_at=now),
            notes=notes or [],
            tombstone=Tombstone[FamilyID](),
        )
        _validate_individual_fks(list(fam.child_ids), "Child", individuals_collection)
        self.add(fam)
        return fam
