<!--Path: src/gda/repository/enumerated/README.md-->
# Package Documentation (src/gda/repository/enumerated)

## Architectural Role
Architectural subsystem package.

## Quality Gate & Verification Status
- **Quality Gate:** >= 95.0% Statement & Branch Coverage
- **Verification Suite:** `tests/test_enumerated/`
- **Operational Invariant:** In-memory verification, hermetic test isolation, zero warnings.

## Module Inventory & Descriptions
| Module | Version | Canonical Description |
| :--- | :--- | :--- |
| `collection.py` | `1.0.0+build.6` | In-memory collections for Enumerated archival source records. |
| `repository.py` | `1.0.0+build.2` | SQLite repositories for Enumerated archival source records. |

## Public Exports & Consumption Contract
Exports: `DirectoryRollCollection`, `DirectoryRollRepository`, `PopulationScheduleCollection`, `PopulationScheduleRepository`, `SupplementalScheduleCollection`, `SupplementalScheduleRepository`, `TaxAssessmentCollection`, `TaxAssessmentRepository`.

---
Generated dynamically by `gen_desk_tools.readme_gen` (`gdrm`).
<!-- gdrm-hash: 7536c545309f81ac -->
