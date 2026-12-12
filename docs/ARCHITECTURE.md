<!-- Path: docs/ARCHITECTURE.md -->
# Gen-Desk Architecture Overview (`v1.1.1`)

High-level architectural map of **Gen-Desk** (`gen-desk`). Each subpackage under `src/gen_desk/` maintains its own AST-generated `README.md` with module inventories, version tags, and exported symbols—this document focuses on system-wide tier boundaries, data-integrity invariants, and operational data flows across `src/gen_desk/`, `src/system/`, and `src/cli/`.

## 1. Layered Dependency Hierarchy

`gen-desk` enforces a strict, acyclic bottom-up dependency progression across all packages. Lower tiers never import from higher tiers, keeping domain logic decoupled from physical I/O, SQLite schemas, and CLI plumbing:

```text
  Tier 0: Foundation (`gen_desk.core`)
    └── Config, constants, dates, enums, error hierarchy, hashes, introspection, logging, type guards
          │
          ▼
  Tier 1: Utilities & Physical I/O (`gen_desk.util`, `gen_desk.io`)
    ├── util: Smart/source ID minting, phonetics, and text normalization (pure in-memory)
    └── io:   Same-volume atomic staging, Safe Backups, and UTF-8 JSON/text persistence
          │
          ▼
  Tiers 2–3: Domain & Archival Source Models (`gen_desk.model`)
    ├── Value atoms (`AtomID`, `EventDate`, `IsoTimestamp`, `QuayScore`, `AuditStamp`) & base mixins
    ├── Core entities (`Individual`, `Family`, `Fact`, `Location`, `Organization`, `Site`)
    ├── 12 archival source schemas (`enumerated`, `military`, `vital`, `probate`, `land`, etc.)
    └── Immutable cross-reference edge models (`EntityXRef`, `MediaXRef`, `FactParticipantXRef`)
          │
          ▼
  Tier 4: Persistence Layer (`gen_desk.db`)
    └── SQLite session management, schema migrations, and bidirectional row mappers
          │
          ▼
  Tier 5+: Collection Services, Engines & Governance
    ├── entity:     In-memory entity collection managers, validation services, and lifecycle gateways
    ├── repository: Unified persistence repositories and query facades
    ├── engine:     Kinship graph traversal, bidirectional xref resolvers, and plausibility engines
    └── manager:    URN reference resolution and controlled vocabulary governance
          │
          ▼
  Administrative & Entrypoint Packages (`gen_desk_admin` role)
    ├── system: Git hooks, hook installers, backup management, and coverage-gap extraction
    └── cli:    Operational CLI orchestrators and output formatters
```

### Architectural Rules

* **Upward-only imports:** Modules may only import from their own tier or strictly lower tiers. Cross-entity linkages inside `model` reference entities by typed `AtomID` strings rather than direct object references to eliminate circular imports.
* **Runtime self-discovery:** Service, persistence, and manager classes inherit `IntrospectableMixin` from `gen_desk.core.introspectable`, supporting `.help()` inspection on both classes and live instances.
* **Typed error contracts:** All domain, I/O, and database exceptions inherit from `GenealogyDeskError` (`gen_desk.core.errors`) with structured `error_code`, UTC `timestamp`, and `details` serialization.

## 2. Core Data-Integrity Invariants

1. **Frozen Copy-on-Write Domain Models:** All domain entities, archival sources, value atoms, and cross-reference edges are immutable Pydantic models (`frozen=True`, `extra="forbid"`, `str_strip_whitespace=True`). Updates return a new instance via copy-on-write helpers with an incremented `AuditStamp` rather than mutating state in place.
2. **In-Place Soft-Delete Tombstoning:** Historical assertions are never physically erased from active collections. Deprecating a record marks it with `is_deprecated=True` and optional `superseded_by` linkage so conflicting census enumerations or corrected attributions retain full audit provenance.
3. **Zero Folder Assumptions & Same-Volume Atomic Staging (`gen_desk.io`):** `io` never hardcodes workspace paths (`data/`, `logs/`, `backups/`). Temporary files (`.[filename].[uuid].tmp`) are staged in the target file's parent directory, flushed with `os.fsync()`, and committed via `os.replace()` with bounded exponential backoff retries to handle transient Windows (`WinError 32`) and Google Drive file locks.
4. **Immutable Safe Backups:** Before mutating protected files, `io.backup` creates timestamped snapshots (`[filename].[YYYYMMDD_HHMMSS].bk`) with sub-second collision protection.

## 3. Core Operational Flows

### Persistence & Cross-Reference Pipeline

```text
  Raw Archival Record (JSON / Census Transcription)
         │
         ▼
  Pydantic Validation (`gen_desk.model`) ──▶ Frozen Entity / Source + `AuditStamp`
         │
         ├──▶ `gen_desk.entity` & `repository` ──▶ `gen_desk.db` (SQLite Session & Row Mappers)
         │
         └──▶ `gen_desk.engine` Resolvers (`EntityXRef`, `MediaXRef`, `FactParticipantXRef`)
                    └── Bidirectional in-memory indexes returning immutable `tuple[...]` projections
```

* **Cross-Reference Resolvers (`gen_desk.engine`):** Hydrate from bulk entity collections or serialized edge lists, support incremental `index_*()` updates and `evict_*()` purges, and expose read-only tuple queries (`get_families_as_partner()`, `get_facts_as_participant()`, `get_media_for_entity()`).
* **Administrative & QA Control Plane:** `src/system/` and `src/cli/` fulfill the `gen_desk_admin` workspace administration role, while `gen-desk-tools` provides multi-project telemetry (`gd-metrics`), Safe Backups (`gd-backup`), header-routed file intake (`gd-import` / `gsi`), and AST-synced subpackage READMEs (`gd-readme`) via `gen_desk_tools.toml`.