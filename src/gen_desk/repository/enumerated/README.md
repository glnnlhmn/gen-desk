<!--Path: src/gda/repository/enumerated/README.md-->
# Package Documentation (src/gda/repository/enumerated)

## Architectural Role
SQLite repositories and in-memory collections for Enumerated archival source records.

## Quality Gate & Verification Status
- **Quality Gate:** >= 95.0% Statement & Branch Coverage
- **Verification Suite:** `tests/test_gda/test_repository/test_enumerated/`
- **Operational Invariant:** In-memory verification, hermetic test isolation, zero warnings.

## Module Inventory & Descriptions

| Module          | Version         | Canonical Description                                         |
| :-------------- | :-------------- | :------------------------------------------------------------ |
| `collection.py` | `1.0.1+build.1` | In-memory collections for Enumerated archival source records. |
| `repository.py` | `1.0.1+build.1` | SQLite repositories for Enumerated archival source records.   |

## Public Exports & Consumption Contract
Exports: `DirectoryRollCollection`, `DirectoryRollRepository`, `PopulationScheduleCollection`, `PopulationScheduleRepository`, `SupplementalScheduleCollection`, `SupplementalScheduleRepository`, `TaxAssessmentCollection`, `TaxAssessmentRepository`.

---
Generated dynamically by `gen_desk_tools.readme_gen` (`gd-readme`).
<!-- gdrm-hash: cb452f9363d3a56c -->
