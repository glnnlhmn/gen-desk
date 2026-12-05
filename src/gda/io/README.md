<!--Path: src/gda/io/README.md-->
# I/O, Safe Backup & Persistence Infrastructure (src/gda/io)

## Architectural Role
Governs physical filesystem interactions, line-ending preserving UTF-8 file access, deterministic JSON serialization, atomic temporary staging, and automated pre-execution Safe Backups.

## Quality Gate & Verification Status
- **Quality Gate:** 100.00% Statement & Branch Coverage
- **Verification Suite:** `tests/test_gda/test_io/`
- **Operational Invariant:** In-memory verification, hermetic test isolation, zero warnings.

## Module Inventory & Descriptions

| Module      | Version         | Canonical Description                                                 |
| :---------- | :-------------- | :-------------------------------------------------------------------- |
| `atomic.py` | `1.0.1+build.1` | Same-directory atomic file staging and replacement engine.            |
| `backup.py` | `1.0.1+build.1` | Safe Backup Protocol and snapshot lifecycle manager.                  |
| `errors.py` | `1.0.1+build.1` | Canonical I/O error hierarchy and specialized persistence exceptions. |
| `json.py`   | `1.0.1+build.1` | Deterministic JSON serialization and atomic persistence engine.       |
| `text.py`   | `1.0.1+build.1` | Normalized UTF-8 text and Markdown atomic persistence engine.         |

## Public Exports & Consumption Contract
Exports: `AtomicWriteError`, `AtomicWriter`, `BackupError`, `DirectoryCreationError`, `FileLockError`, `FileReadError`, `GDABackupManager`, `GDAIOError`, `GDAJsonIO`, `GDATextIO`, `SerializationError`, `atomic_write`, `atomic_write_bytes`, `atomic_write_stream`, `atomic_write_text`.

---
Generated dynamically by `gen_desk_tools.readme_gen` (`gdrm`).
<!-- gdrm-hash: 877cccde502a1a13 -->
