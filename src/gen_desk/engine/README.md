<!--Path: src/gen_desk/engine/README.md-->
# Package Documentation (src/gen_desk/engine)

## Architectural Role
Kinship graph analysis, plausibility engines, and relationship resolvers.

## Quality Gate & Verification Status
- **Quality Gate:** >= 95.0% Statement & Branch Coverage
- **Verification Suite:** `tests/test_gen_desk/test_engine/`
- **Operational Invariant:** In-memory verification, hermetic test isolation, zero warnings.

## Subpackages
- **[kinship/](kinship/README.md)**: Kinship graph traversal, reciprocal calculations, and common ancestor discovery.
- **[plausibility/](plausibility/README.md)**: Biological plausibility boundary audits and chronological validation rules.

## Module Inventory & Descriptions

| Module              | Version         | Canonical Description                                                                |
| :------------------ | :-------------- | :----------------------------------------------------------------------------------- |
| `_base_resolver.py` | `1.1.1+build.1` | Shared in-memory graph resolver primitives and reverse-index bucket pruning helpers. |
| `fact_resolver.py`  | `1.1.1+build.1` | Active in-memory fact participant inverted indexer and relationship resolver.        |
| `media_resolver.py` | `1.1.1+build.1` | Active in-memory media graph indexer and bidirectional resolver.                     |
| `resolver.py`       | `1.1.1+build.1` | Active in-memory graph indexers and bidirectional relationship resolvers.            |

## Public Exports & Consumption Contract
Exports: `FactParticipantResolver`, `IndividualFamilyResolver`, `MediaXRefResolver`.

---
Generated dynamically by `gen_desk_tools.readme_gen` (`gd-readme`).
<!-- gdrm-hash: f077464b23b3f62b -->
