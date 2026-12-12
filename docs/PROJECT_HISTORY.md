<!-- Path: docs/PROJECT_HISTORY.md -->
# Why I Built `gen-desk`: Engineering a Genealogical Research Database and Governing AI Development

Most genealogy platforms are built around a single organizing metaphor: a tidy family tree branching backward from a known starting person. That works well once relationships are already proven, but it breaks down during exploratory historical research—when the real questions live across an entire neighborhood, congregation, regiment, or census enumeration district rather than inside one household.

`gen-desk` started as a practical solution to that gap and evolved into a full Python domain framework, relational persistence engine, and AI-governed engineering workflow. Written for technical recruiters, hiring managers, and technical project managers, this history captures how a database-design mindset and structured AI guardrails shaped the system.

---

## 1. The Spark: Moving from Household Trees to Whole-District FAN Research

The project began while using Gemini to transcribe historical census pages from `.jpg` images into structured `.json` records. Initially, the goal was modest: create a lightweight helper to extract clean transcripts and copy-paste them into Ancestry.com.

Working through real records quickly exposed a structural limitation. Ancestry.com is effective at storing confirmed lineages, but it is not designed for exploratory **FAN (Friends, Associates, Neighbors)** investigation across an entire enumerated district. Real genealogical questions cut sideways across records rather than strictly up and down a pedigree:

* Did two great-great-grandparents live within a few households of each other as children?
* Did seemingly unrelated families in the same county attend the same church or witness each other's legal filings?
* Was a great-great-grandfather drafted during the Civil War—and if drafted, did he hire a substitute?
* When a family member was enumerated twice in the same census because households were canvassed on different days, how do we preserve both primary assertions while resolving them to the same underlying person?

The long-term goal is uncovering hidden kinship networks—discovering how multiple "unrelated" neighbors, witnesses, and associates across an enumeration district turn out to be cousins once every household, fact, and citation is indexed in a queryable graph.

---

## 2. Outgrowing AI Chat Limits with Database Design

Attempting to hold and query district-scale transcriptions inside conversational AI sessions ran into two hard walls:

1. **Context and token limits:** Whole-district JSON datasets rapidly outgrew single-session windows.
2. **Schema drift across sessions:** Without an external programmatic contract, an AI assistant given similar prompts on different days would subtly alter field names, nesting structures, or identifier formats.

Approaching the problem from a **database design background** turned that friction into an engineering quest. Moving the system into Python, Pydantic, and SQLite made it possible to enforce strict schemas, deterministic identifiers (`AtomID`), and relational integrity outside the LLM's context window:

* **Frozen Copy-on-Write Domain Models:** Core entities (`Individual`, `Family`, `Fact`, `Location`, `Organization`, `Site`) and 12 archival source schemas are immutable Pydantic models with `AuditStamp` provenance and in-place soft-delete tombstoning (`is_deprecated`, `superseded_by`), ensuring historical evidence is never silently overwritten.
* **Decoupled Core and Same-Volume Atomic I/O:** Pure in-memory primitives (`gen_desk.core`) are strictly separated from filesystem mutations (`gen_desk.io`), which stage temporary files in the target directory with `os.fsync()` and timestamped Safe Backups to protect data on Windows and Google Drive-synced volumes.
* **Bidirectional Cross-Reference Graphs:** Dedicated edge models and in-memory resolvers (`EntityXRef`, `MediaXRef`, `FactParticipantXRef`) link individuals, families, secondary witnesses/participants, media assets, and evidentiary citations without introducing circular dependencies between domain layers.

---

## 3. Separating the Ecosystem: `gen_desk`, `gen_desk_admin`, and `gen_desk_tools`

What originally started under a single roof as the *Genealogy Digital Archive* (`gda`) naturally separated into three distinct architectural responsibilities as the codebase scaled past 70 subpackages:

| Concern | Implementation | Role in the Ecosystem |
| :--- | :--- | :--- |
| **`gen_desk`** | `src/gen_desk/` | The core genealogical domain framework, frozen entity/source models, SQLite persistence layer, managers, and analytical engines. |
| **`gen_desk_admin`** | `src/system/` & `src/cli/` | Workspace setup, database provisioning, Git hook installation, and operational administration utilities (following the same extraction trajectory as `gen-desk-tools`). |
| **`gen_desk_tools`** | [`gen-desk-tools`](https://github.com/glnnlhmn/gen-desk-tools) | Standalone developer quality-control, backup, structure, README generation, and telemetry CLI suite (`gd-metrics`, `gd-radon`, `gd-readme`, `gd-backup`, `gd-import`). |

Extracting `gen-desk-tools` into its own repository (`pre-gdt-migration`) was a pivotal turning point. Instead of mixing developer QA tooling with genealogical domain code, `gen-desk-tools` became an external control plane governed by `gen_desk_tools.toml`—vital for verifying that AI-generated code in `gen-desk` never drifts in cyclomatic complexity, static typing, layer boundaries, or test coverage.

---

## 4. Governing AI: From Monolithic Gems to Process-Driven Skills

Early AI-assisted development relied on heavily detailed Gemini Gems packed with static rules, naming lists, and snapshot directory trees. As the project grew, static knowledge prompts became brittle: every architectural refactor risked stale prompt instructions fighting current code.

As Gemini Skills matured, the governance model shifted from telling AI **what static facts to memorize** to defining **how workflows execute**:

* **Dynamic workspace context over static snapshots:** Rather than hardcoding directory trees inside prompts, live repository structure reports (`gd-struct`) and coverage-gap extracts (`gd-gaps`) are supplied as current resource files at task time.
* **Process-first guardrails:** Reusable skills encode repeatable workflows—Line-1 routing headers for safe file intake (`gd-import` / `gsi`), mirror-parity test conventions, Google-style docstrings, and AST-synced subpackage documentation (`gd-readme`)—so generated modules pass Ruff, Mypy, Radon (`CC <= 10`), and branch coverage gates on the first pass.
* **Human architectural oversight:** AI accelerates model scaffolding, test generation, and refactoring, while database schema invariants, cross-reference semantics, and milestone scope remain under explicit human review.

---

## 5. Looking Ahead Beyond `v1.1.1`

With `v1.1.1` solidifying the `gen_desk` package namespace, test suite parity, and automated quality gates, the foundation is ready for full-district census ingestion and relational FAN analysis—resolving duplicate enumerations across canvassing days and tracing how seemingly unrelated neighbors connect across generations.