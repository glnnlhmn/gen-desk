"""Path: src/gen_desk/engine/fact_resolver.py

Active in-memory fact participant inverted indexer and relationship resolver.

Operational Role:
    Provides in-memory inverted index resolution infrastructure for event
    participants. 'FactParticipantResolver' manages bidirectional mappings between
    individual persons and domain fact assertions, enabling O(1) witness/informant
    lookups, dynamic incremental indexing, and safe entity eviction.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterable

from gen_desk.core.enums.core import AssociatedRole
from gen_desk.core.logging import GDALogger
from gen_desk.engine._base_resolver import (
    BaseXRefResolver,
    discard_from_set_bucket,
    prune_list_bucket,
)
from gen_desk.model.atom.id import FactID, IndividualID
from gen_desk.model.atom.year import HistoricalYear
from gen_desk.model.entity.fact import Fact
from gen_desk.model.xref.fact_participant_xref import FactParticipantXRef

__version__ = "1.0.1+build.1"

__all__ = ["FactParticipantResolver"]

_logger = GDALogger(__name__)


class FactParticipantResolver(BaseXRefResolver[FactParticipantXRef]):
    """In-memory inverted indexer resolving individuals to fact participation roles."""

    def __init__(self) -> None:
        """Initialize empty graph index tables and compilation timestamp."""
        super().__init__()

        # Bidirectional inverted indexes mapping persons <-> fact assertions
        self._ind_to_facts: dict[IndividualID, set[tuple[FactID, AssociatedRole]]] = defaultdict(
            set
        )
        self._fact_to_participants: dict[FactID, list[tuple[IndividualID, AssociatedRole]]] = (
            defaultdict(list)
        )

    @classmethod
    def from_facts(cls, facts: Iterable[Fact]) -> FactParticipantResolver:
        """Hydrate graph index directly from an iterable of Fact domain entities."""
        resolver = cls()
        for fact in facts:
            resolver.index_fact(fact)
        return resolver

    @classmethod
    def from_xrefs(cls, xrefs: Iterable[FactParticipantXRef]) -> FactParticipantResolver:
        """Hydrate graph index directly from an iterable of pre-formed FactParticipantXRef edges."""
        resolver = cls()
        for edge in xrefs:
            resolver.add_xref(edge)
        return resolver

    def add_xref(self, edge: FactParticipantXRef) -> None:
        """Add a single pre-formed FactParticipantXRef edge into index tables."""
        key = edge.xref_key
        if key in self._edges:
            return

        self._edges[key] = edge
        self._ind_to_facts[edge.individual_id].add((edge.fact_id, edge.role))

        entry = (edge.individual_id, edge.role)
        if entry not in self._fact_to_participants[edge.fact_id]:
            self._fact_to_participants[edge.fact_id].append(entry)

        self._mark_updated()

    def index_fact(self, fact: Fact) -> None:
        """Index all secondary participants recorded on a Fact domain entity."""
        raw_year = fact.year_lower_bound
        year_atom = HistoricalYear(raw_year) if raw_year is not None else None

        for participant in fact.participants:
            edge = FactParticipantXRef(
                fact_id=fact.id,
                individual_id=participant.individual_id,
                role=participant.role,
                fact_type=fact.fact_type,
                is_primary_subject=False,
                temporal_year=year_atom,
                location_id=fact.location_id,
                site_id=fact.site_id,
            )
            self.add_xref(edge)

    def evict_individual(self, individual_id: IndividualID) -> None:
        """Safely remove all participation edges and index mappings for an individual."""
        keys_to_delete = [
            k for k, edge in self._edges.items() if edge.individual_id == individual_id
        ]
        if not self._delete_edge_keys(keys_to_delete):
            return

        # Deduplicate affected FactIDs so multi-role participation on one fact prunes cleanly
        associated_facts = self._ind_to_facts.pop(individual_id, set())
        for fid in {fact_id for fact_id, _ in associated_facts}:
            prune_list_bucket(
                self._fact_to_participants,
                fid,
                lambda item: item[0] == individual_id,
            )

        self._mark_updated()

    def evict_fact(self, fact_id: FactID) -> None:
        """Safely remove all participant edges and index mappings for a fact."""
        keys_to_delete = [k for k, edge in self._edges.items() if edge.fact_id == fact_id]
        if not self._delete_edge_keys(keys_to_delete):
            return

        participants = self._fact_to_participants.pop(fact_id, [])
        for iid, role in participants:
            discard_from_set_bucket(self._ind_to_facts, iid, (fact_id, role))

        self._mark_updated()

    def get_facts_as_participant(
        self,
        individual_id: IndividualID,
        role: AssociatedRole | None = None,
    ) -> tuple[FactID, ...]:
        """Return tuple of FactIDs where individual participated, optionally filtered by role."""
        entries = self._ind_to_facts.get(individual_id, set())
        if role is not None:
            return tuple(sorted(fid for fid, r in entries if r == role))
        return tuple(sorted({fid for fid, _ in entries}))

    def get_participants_for_fact(
        self, fact_id: FactID
    ) -> tuple[tuple[IndividualID, AssociatedRole], ...]:
        """Return ordered tuple of all participants and roles linked to a fact assertion."""
        return tuple(self._fact_to_participants.get(fact_id, []))

    def get_roles_for_individual(self, individual_id: IndividualID) -> tuple[AssociatedRole, ...]:
        """Return sorted tuple of unique roles an individual has served in across all facts."""
        entries = self._ind_to_facts.get(individual_id, set())
        return tuple(sorted({r for _, r in entries}, key=lambda x: x.value))
