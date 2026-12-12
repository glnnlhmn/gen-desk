<!-- Path: src/gen_desk/README.md -->

# Gen-Desk Domain Framework (`src/gen_desk`)

## Architectural Role
Top-level genealogical domain framework uniting Tier 0 foundation primitives, atomic/Safe-Backup I/O, pure utilities, frozen domain and archival source models, SQLite persistence mappers, entity collection managers, repositories, analytical engines, and vocabulary/reference governance.

## Dependency Progression (Tiers 0–5+)
- **Tier 0 (`core`):** Configuration, constants, dates, enums, canonical errors, hashing, `IntrospectableMixin`, structured logging, and type guards.
- **Tier 1 (`util`, `io`):** Pure ID/phonetic/text helpers and same-volume atomic disk persistence with Safe Backups.
- **Tiers 2–3 (`model`):** Value atoms, shared base mixins, core entities, archival source schemas, and cross-reference edge models.
- **Tier 4 (`db`):** Transactional SQLite session management, schema migrations, and row mappers.
- **Tier 5+ (`entity`, `repository`, `engine`, `manager`):** Collection managers, repositories, kinship/plausibility engines, and URN/vocabulary governance.

## Quality Gate & Verification Status
- **Quality Gate:** >= 95.00% Statement & Branch Coverage (100.00% target on core layers)
- **Verification Suite:** `tests/test_gen_desk/`
- **Operational Invariant:** Frozen models with copy-on-write `AuditStamp` transitions, in-place tombstoning, and hermetic test isolation.

## Subpackages
- **[core/](core/README.md)**: Core infrastructure, configuration, error contracts, and runtime introspection.
- **[db/](db/README.md)**: Database persistence, schema migration, and entity row mapping facade.
- **[engine/](engine/README.md)**: Kinship graph analysis, plausibility engines, and cross-reference resolvers.
- **[entity/](entity/README.md)**: Domain entity collection managers, validation services, and persistence gateways.
- **[io/](io/README.md)**: Atomic staging, Safe Backups, and UTF-8 JSON/text persistence infrastructure.
- **[manager/](manager/README.md)**: Domain governance, URN reference resolution, and controlled vocabulary management.
- **[model/](model/README.md)**: Authoritative value atoms, domain entities, archival sources, and cross-reference models.
- **[repository/](repository/README.md)**: Unified persistence repositories and in-memory query collections.
- **[util/](util/README.md)**: Public ID, phonetic, and text utility facade.

## Public Exports & Consumption Contract
Exports: `core`, `db`, `engine`, `entity`, `io`, `manager`, `model`, `repository`, `util`.