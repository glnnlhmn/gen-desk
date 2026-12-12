<!-- Path: README.md -->

# Gen-Desk (`gen-desk`)

[![CI Quality Gates](https://github.com/glnnlhmn/gen-desk/actions/workflows/ci.yml/badge.svg)](https://github.com/glnnlhmn/gen-desk/actions/workflows/ci.yml)

Modular Python 3.13 genealogical domain framework, persistence engine, and local repository CLI suite (`src/gen_desk/`, `src/system/`, `src/cli/`), governed by [`gen-desk-tools`](https://github.com/glnnlhmn/gen-desk-tools).

---

## Architecture Overview

`gen-desk` enforces a strict bottom-up dependency progression across three workspace packages:

| Package                                                  | Tier / Role               | Responsibilities                                                                                                                                     |
|:---------------------------------------------------------|:--------------------------|:-----------------------------------------------------------------------------------------------------------------------------------------------------|
| `src/gen_desk/core`                                      | Tier 0 (Foundation)       | Config loading, constants, dates, enums, error taxonomy, hashes, introspection, logging, and type guards                                             |
| `src/gen_desk/util` & `io`                               | Tier 1 (Primitives & I/O) | Smart/source ID minting, phonetics, text normalization, same-volume atomic writes, and Safe Backups                                                  |
| `src/gen_desk/model`                                     | Tiers 2–3 (Domain Models) | Value atoms, base mixins, core entities (`Individual`, `Family`, `Fact`, `Location`, `Organization`, `Site`), archival sources, and cross-references |
| `src/gen_desk/db`                                        | Tier 4 (Persistence)      | SQLite session management, schema migrations, and bidirectional row mappers                                                                          |
| `src/gen_desk/entity`, `repository`, `engine`, `manager` | Tier 5+ (Services)        | Entity collection managers, repositories, kinship/plausibility engines, and URN/vocabulary governance                                                |
| `src/system/`                                            | Plumbing                  | Git hooks, hook installers, backup management, and coverage-gap extraction                                                                           |
| `src/cli/`                                               | Entrypoints               | Operational CLI orchestrators and output formatters                                                                                                  |

---

## Quick Start

Install in editable mode and run the local verification suite:

```bash
pip install --no-build-isolation --no-deps -e .
ruff format --check src tests
ruff check src tests
mypy src tests
pytest --cov=gen_desk --cov=system --cov=cli --cov-branch --cov-fail-under=95
```

---

## Package Index

Subpackage guides under `src/gen_desk/` are maintained via `gd-readme`:

| Package                                         | Role                                                                           |
|:------------------------------------------------|:-------------------------------------------------------------------------------|
| [gen_desk](src/gen_desk/README.md)              | Top-level genealogical framework overview and public export contract           |
| [core](src/gen_desk/core/README.md)             | Domain-agnostic config, errors, logging, introspection, and type utilities     |
| [db](src/gen_desk/db/README.md)                 | SQLite persistence, schema migrations, and entity row mappers                  |
| [engine](src/gen_desk/engine/README.md)         | Kinship graph traversal, cross-reference resolvers, and plausibility engines   |
| [entity](src/gen_desk/entity/README.md)         | Domain entity collection managers, validation services, and lifecycle gateways |
| [io](src/gen_desk/io/README.md)                 | Atomic staging, Safe Backups, and UTF-8 JSON/text persistence                  |
| [manager](src/gen_desk/manager/README.md)       | Reference URN resolution and controlled vocabulary governance                  |
| [model](src/gen_desk/model/README.md)           | Value atoms, core domain entities, archival sources, and cross-reference edges |
| [repository](src/gen_desk/repository/README.md) | Unified persistence repositories and in-memory query collections               |
| [util](src/gen_desk/util/README.md)             | Smart/source ID generation, phonetics, and text normalization                  |

---

## Quality Gates

Automated checks enforced locally and in GitHub Actions CI:

| Gate                            | Requirement                                                                             |
|:--------------------------------|:----------------------------------------------------------------------------------------|
| **Statement & Branch Coverage** | **>= 95.00%** across `gen_desk`, `system`, and `cli` (`100.00%` target on core modules) |
| **Cyclomatic Complexity**       | **0 Grade C+ blocks** (`CC <= 10` via Radon)                                            |
| **Documentation Density**       | **>= 20%** combined comments and docstrings relative to SLOC                            |
| **Lint & Formatting**           | **0 errors** (`ruff check` and `ruff format --check`, line length 100)                  |
| **Static Type Safety**          | **0 errors** (`mypy src tests`)                                                         |