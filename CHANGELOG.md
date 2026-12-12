<!-- Path: CHANGELOG.md -->

# Changelog

All notable architectural milestones, quality hardening releases, and package transitions for **Gen-Desk** (`gen-desk`) are documented in this file.

## [1.1.1] — Package Namespace Migration & Unified Release Baseline

### Changed
* **Top-Level Package Rename (`gda` -> `gen_desk`):** Migrated the primary domain framework package from `src/gda/` (`tests/test_gda/`) to `src/gen_desk/` (`tests/test_gen_desk/`), updating all source imports, docstrings, test suites, issue templates, and `config/readme_gen.toml`.
* **Unified Documentation Suite:** Standardized repository documentation to the `gen-desk-tools` format—establishing root `README.md`, `src/gen_desk/README.md`, `CHANGELOG.md`, `docs/PROJECT_HISTORY.md`, `docs/ARCHITECTURE.md`, `docs/CODE_QUALITY.md`, and `docs/WORKFLOW_AND_GIT_PRACTICES.md`—while regenerating subpackage `README.md` inventories via `gd-readme`.
* **Release Baseline Alignment:** Solidified `pyproject.toml` at `1.1.1` and aligned module build versions (`1.1.1+build.1`) as the post-migration release baseline.

### Removed
* **Retired Legacy Design Stubs & Point-in-Time Specs:** Replaced superseded `docs/design/` drafts and historical `docs/architecture/` ADRs and task specifications with consolidated living documentation.

## [1.1.0] — Standalone Tooling Extraction & CLI Standardization

### Changed
* **Extracted `gen-desk-tools` Control Plane (`pre-gdt-migration`):** Separated the internal automation, telemetry, backup, structure, and documentation suite into the standalone [`gen-desk-tools`](https://github.com/glnnlhmn/gen-desk-tools) dependency governed by `gen_desk_tools.toml`.
* **Canonical `gd-*` CLI Entrypoints:** Standardized console commands (`gd-menu`, `gd-import`, `gd-backup`, `gd-metrics`, `gd-radon`, `gd-struct`, `gd-readme`, `gd-gaps`) with `gsi` retained as the sole short alias, unified `--config`, `--include-tests`, and `-q/--quiet` flags, removed dead `--prompts` and CLI output-directory flags, and standardized timestamped report filenames (`<program>[_<scope>][_<batch>]_YYYYMMDD_HHMMSS.<ext>`).
* **Interactive Menu Modularization:** Decomposed `menu.py` (`737 LOC`, `MI 31.44`) into a modular `menu/` package (`cli`, `actions`, `display`, `state`, `runners`) with Maintainability Index `>= 50`.

### Added
* **Cross-Platform CI & Contract Tests:** Added GitHub Actions CI matrix verification across `ubuntu-latest` and `windows-latest` alongside cross-CLI contract tests.

## [1.0.1] — Cyclomatic Complexity, Maintainability Index & Test Suite Hardening

### Changed
* **Cyclomatic Complexity & Maintainability Hardening:** Eliminated all 11 Grade C+ cyclomatic complexity hotspots across 59 source files (reducing max `CC` from `23` to `<= 10` and average `CC` from `4.56` to `<= 3.50`) and raised Maintainability Index to `MI >= 35.0` (Grade A) across every module.
* **Documentation Density & Hygiene:** Increased combined comment and docstring density from `16.1%` to `~21.5%`, resolved all 10 module hygiene findings, enforced 3-tier import boundary rules, and standardized `kebab-case` project registry keys.

### Added
* **100% Coverage & Rare-Edge Regression Suite:** Achieved `100.00%` statement and branch coverage across 44 mirror-parity test files, hoisted shared fixtures into `conftest.py`, added Hypothesis property-based tests, and added regression coverage for Windows file-lock contention (`WinError 32`), cross-drive `EXDEV` moves, UTF-8 BOM/CRLF headers, and multi-chunk SHA-256 verification.

## [1.0.0] — Genealogical Domain Framework Foundation

### Added
* **Nine-Subpackage Domain Architecture:** Established `src/gen_desk/` (`core`, `util`, `io`, `model`, `db`, `entity`, `repository`, `engine`, `manager`) paired with `src/system/` Git hooks and `src/cli/` operational orchestrators.
* **Decoupled Core & Atomic Safe-Backup I/O (ADR 001):** Separated zero-dependency Tier 0 primitives (`core`: `GenealogyDeskError`, multi-tiered Pydantic `AppConfig`, dual-channel structured logging, `IntrospectableMixin`) from Tier 1 same-volume atomic staging (`io.atomic`), timestamped Safe Backups (`io.backup`), and deterministic UTF-8 JSON/text serializers (`io.json`, `io.text`).
* **Frozen Copy-on-Write Domain & Source Models:** Implemented immutable Pydantic value atoms (`AtomID`, `EventDate`, `IsoTimestamp`, `QuayScore`, `AuditStamp`), core entities (`Individual`, `Family`, `Fact`, `Location`, `Organization`, `Site`), and 12 structured archival source schemas (`cemetery`, `education`, `enumerated`, `immigration`, `land`, `manuscripts`, `military`, `orgs`, `other`, `probate`, `publications`, `vital`).
* **SQLite Persistence, Managers & Cross-Reference Graphs (Tasks 501–503):** Implemented transactional SQLite sessions, schema migrations, row mappers (`db`), collection managers with cycle detection and soft-delete tombstoning (`entity`), repositories (`repository`), URN/vocabulary governance (`manager`), and bidirectional cross-reference resolvers (`EntityXRef`, `MediaXRef`, `FactParticipantXRef`).