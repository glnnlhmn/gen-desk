<!--Path: src/gen_desk/io/README.md-->
# Package Documentation (src/gen_desk/io)

## Architectural Role
Genealogy Digital Archive I/O and persistence infrastructure.

## Quality Gate & Verification Status
- **Quality Gate:** >= 95.0% Statement & Branch Coverage
- **Verification Suite:** `tests/test_gen_desk/test_io/`
- **Operational Invariant:** In-memory verification, hermetic test isolation, zero warnings.

## Module Inventory & Descriptions

| Module      | Version         | Canonical Description                                                 |
| :---------- | :-------------- | :-------------------------------------------------------------------- |
| `atomic.py` | `1.1.1+build.1` | Same-directory atomic file staging and replacement engine.            |
| `backup.py` | `1.1.1+build.1` | Safe Backup Protocol and snapshot lifecycle manager.                  |
| `errors.py` | `1.1.1+build.1` | Canonical I/O error hierarchy and specialized persistence exceptions. |
| `json.py`   | `1.1.1+build.1` | Deterministic JSON serialization and atomic persistence engine.       |
| `text.py`   | `1.1.1+build.1` | Normalized UTF-8 text and Markdown atomic persistence engine.         |

## Public Exports & Consumption Contract
Exports: `AtomicWriteError`, `AtomicWriter`, `BackupError`, `DirectoryCreationError`, `FileLockError`, `FileReadError`, `GDABackupManager`, `GDAIOError`, `GDAJsonIO`, `GDATextIO`, `SerializationError`, `atomic_write`, `atomic_write_bytes`, `atomic_write_stream`, `atomic_write_text`.

---
Generated dynamically by `gen_desk_tools.readme_gen` (`gd-readme`).
<!-- gdrm-hash: 8e08de27cb6fa767 -->
