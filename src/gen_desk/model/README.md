<!--Path: src/gda/model/README.md-->
# Package Documentation (src/gda/model)

## Architectural Role
Authoritative five-pillar domain model suite for the Genealogy Digital Archive.

## Quality Gate & Verification Status
- **Quality Gate:** >= 95.0% Statement & Branch Coverage
- **Verification Suite:** `tests/test_gda/test_model/`
- **Operational Invariant:** In-memory verification, hermetic test isolation, zero warnings.

## Subpackages
- **[atom/](atom/README.md)**: Atomic identification, temporal, metric, and spatial primitives package.
- **[base/](base/README.md)**: Foundational composite value objects, entity envelopes, and lifecycle mixins.
- **[entity/](entity/README.md)**: Authoritative domain entity dataclass definitions extending BaseEntity.
- **[source/](source/README.md)**: Archival documentary source record models across all historical domains.
- **[xref/](xref/README.md)**: Cross-reference bridge and derived index models for the GDA domain layer.

## Public Exports & Consumption Contract
Exports: `atom`, `base`, `entity`, `source`, `xref`.

---
Generated dynamically by `gen_desk_tools.readme_gen` (`gd-readme`).
<!-- gdrm-hash: fa105266dc5ec26b -->
