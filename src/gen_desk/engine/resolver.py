"""Path: src/gen_desk/engine/resolver.py

Active in-memory graph indexers and bidirectional relationship resolvers.

Operational Role:
    Provides high-performance, in-memory graph resolution infrastructure for
    genealogical traversals. 'IndividualFamilyResolver' indexes individual personas,
    union partnerships, parentage, and child pedigree classifications, enabling
    O(1) kinship lookups, dynamic incremental indexing, and safe entity eviction.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterable

from gen_desk.core.enums.vital import PedigreeType
from gen_desk.core.logging import GDALogger
from gen_desk.engine._base_resolver import (
    BaseXRefResolver,
    discard_from_set_bucket,
    prune_list_bucket,
)
from gen_desk.model.atom.id import FamilyID, IndividualID
from gen_desk.model.entity.family import Family
from gen_desk.model.entity.individual import Individual
from gen_desk.model.xref.individual_family_xref import IndividualFamilyXRef

__version__ = "1.0.1+build.1"

__all__ = ["IndividualFamilyResolver"]

_logger = GDALogger(__name__)


class IndividualFamilyResolver(BaseXRefResolver[IndividualFamilyXRef]):
    """In-memory bidirectional kinship indexer and family tree resolver."""

    def __init__(self) -> None:
        """Initialize empty graph index tables and compilation timestamp."""
        super().__init__()
        self._individuals: set[IndividualID] = set()

        # Bidirectional adjacency indexes for O(1) partner and child traversals
        self._ind_to_fam_partner: dict[IndividualID, set[FamilyID]] = defaultdict(set)
        self._ind_to_fam_child: dict[IndividualID, set[FamilyID]] = defaultdict(set)
        self._fam_to_partners: dict[FamilyID, list[IndividualID]] = defaultdict(list)
        self._fam_to_children: dict[FamilyID, list[tuple[IndividualID, PedigreeType]]] = (
            defaultdict(list)
        )

    @classmethod
    def from_collections(
        cls,
        individuals: Iterable[Individual] = (),
        families: Iterable[Family] = (),
    ) -> IndividualFamilyResolver:
        """Hydrate graph index from collections of Individual and Family entities."""
        resolver = cls()
        for ind in individuals:
            resolver.index_individual(ind)
        for fam in families:
            resolver.index_family(fam)
        return resolver

    @classmethod
    def from_xrefs(cls, xrefs: Iterable[IndividualFamilyXRef]) -> IndividualFamilyResolver:
        """Hydrate graph index directly from an iterable of pre-formed IndividualFamilyXRef edges."""
        resolver = cls()
        for edge in xrefs:
            resolver.add_xref(edge)
        return resolver

    def add_xref(self, edge: IndividualFamilyXRef) -> None:
        """Add a single pre-formed IndividualFamilyXRef edge into index tables."""
        key = edge.xref_key
        if key in self._edges:
            return

        self._edges[key] = edge
        if edge.is_partner:
            self._index_partner_edge(edge)
        else:
            self._index_child_edge(edge)

        self._mark_updated()

    def _index_partner_edge(self, edge: IndividualFamilyXRef) -> None:
        """Register a partner relationship in forward and reverse family indexes."""
        self._ind_to_fam_partner[edge.individual_id].add(edge.family_id)
        if edge.individual_id not in self._fam_to_partners[edge.family_id]:
            self._fam_to_partners[edge.family_id].append(edge.individual_id)

    def _index_child_edge(self, edge: IndividualFamilyXRef) -> None:
        """Register a child relationship with resolved PedigreeType in index tables."""
        pedigree = edge.pedigree if edge.pedigree is not None else PedigreeType.BIRTH
        self._ind_to_fam_child[edge.individual_id].add(edge.family_id)
        entry = (edge.individual_id, pedigree)
        if entry not in self._fam_to_children[edge.family_id]:
            self._fam_to_children[edge.family_id].append(entry)

    def index_individual(self, individual: Individual) -> None:
        """Register an Individual domain entity in the resolver."""
        self._individuals.add(individual.id)
        self._mark_updated()

    def index_family(self, family: Family) -> None:
        """Index a Family entity, domestic partners, and children links."""
        fam_id = family.id

        for partner_id in family.partner_ids:
            edge = IndividualFamilyXRef(
                family_id=fam_id,
                individual_id=partner_id,
                is_partner=True,
            )
            self.add_xref(edge)

        for idx, child_link in enumerate(family.children, start=1):
            child_id = child_link.child_id
            pedigree = child_link.pedigree or PedigreeType.BIRTH
            edge = IndividualFamilyXRef(
                family_id=fam_id,
                individual_id=child_id,
                is_partner=False,
                pedigree=pedigree,
                child_order=idx,
            )
            self.add_xref(edge)

    def evict_entity(self, entity_id: IndividualID | FamilyID) -> None:
        """Safely remove all cross-reference edges and index mappings for an entity."""
        keys_to_delete = [
            k
            for k, edge in self._edges.items()
            if edge.individual_id == entity_id or edge.family_id == entity_id
        ]
        if not self._delete_edge_keys(keys_to_delete):
            return

        if isinstance(entity_id, IndividualID):
            self._evict_individual(entity_id)
        else:
            self._evict_family(entity_id)

        self._mark_updated()

    def _evict_individual(self, individual_id: IndividualID) -> None:
        """Purge all partner and child adjacency references for an evicted IndividualID."""
        self._individuals.discard(individual_id)
        partner_fams = self._ind_to_fam_partner.pop(individual_id, set())
        child_fams = self._ind_to_fam_child.pop(individual_id, set())

        for fam_id in partner_fams:
            prune_list_bucket(self._fam_to_partners, fam_id, lambda pid: pid == individual_id)

        for fam_id in child_fams:
            prune_list_bucket(self._fam_to_children, fam_id, lambda item: item[0] == individual_id)

    def _evict_family(self, family_id: FamilyID) -> None:
        """Purge all partner and child reverse lookups for an evicted FamilyID."""
        partners = self._fam_to_partners.pop(family_id, [])
        children = self._fam_to_children.pop(family_id, [])

        for partner_id in partners:
            discard_from_set_bucket(self._ind_to_fam_partner, partner_id, family_id)

        for child_id, _ in children:
            discard_from_set_bucket(self._ind_to_fam_child, child_id, family_id)

    def get_families_as_partner(self, individual_id: IndividualID) -> tuple[FamilyID, ...]:
        """Return tuple of FamilyIDs where individual is registered as a partner."""
        return tuple(sorted(self._ind_to_fam_partner.get(individual_id, set())))

    def get_families_as_child(self, individual_id: IndividualID) -> tuple[FamilyID, ...]:
        """Return tuple of FamilyIDs where individual is registered as a child."""
        return tuple(sorted(self._ind_to_fam_child.get(individual_id, set())))

    def get_spouses(self, individual_id: IndividualID) -> tuple[IndividualID, ...]:
        """Return tuple of all co-partner IndividualIDs across shared families."""
        spouses: set[IndividualID] = set()
        for fam_id in self._ind_to_fam_partner.get(individual_id, set()):
            for partner in self._fam_to_partners.get(fam_id, []):
                if partner != individual_id:
                    spouses.add(partner)
        return tuple(sorted(spouses))

    def get_children(self, individual_id: IndividualID) -> tuple[IndividualID, ...]:
        """Return tuple of all child IndividualIDs across partner families."""
        children: set[IndividualID] = set()
        for fam_id in self._ind_to_fam_partner.get(individual_id, set()):
            for child_id, _ in self._fam_to_children.get(fam_id, []):
                children.add(child_id)
        return tuple(sorted(children))

    def get_parents(self, individual_id: IndividualID) -> tuple[IndividualID, ...]:
        """Return tuple of all parental IndividualIDs for an individual child."""
        parents: set[IndividualID] = set()
        for fam_id in self._ind_to_fam_child.get(individual_id, set()):
            for parent_id in self._fam_to_partners.get(fam_id, []):
                parents.add(parent_id)
        return tuple(sorted(parents))

    def get_pedigree_for_child(
        self, child_id: IndividualID, family_id: FamilyID
    ) -> PedigreeType | None:
        """Return lineage pedigree classification for a child in a given family."""
        for c_id, pedigree in self._fam_to_children.get(family_id, []):
            if c_id == child_id:
                return pedigree
        return None
