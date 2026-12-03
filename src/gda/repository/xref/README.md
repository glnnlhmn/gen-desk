<!--Path: src/gda/repository/xref/README.md-->
# Package Documentation (src/gda/repository/xref)

## Architectural Role
Architectural subsystem package.

## Quality Gate & Verification Status
- **Quality Gate:** >= 95.0% Statement & Branch Coverage
- **Verification Suite:** `tests/test_xref/`
- **Operational Invariant:** In-memory verification, hermetic test isolation, zero warnings.

## Module Inventory & Descriptions
| Module | Version | Canonical Description |
| :--- | :--- | :--- |
| `_base.py` | `1.0.0+build.1` | Abstract in-memory collection base class for compound-keyed Cross-Reference models. |
| `collection.py` | `1.0.0+build.3` | In-memory collections for Cross-Reference (gda.model.xref) bridge and index models. |
| `repository.py` | `1.0.0+build.2` | SQLite repositories for Cross-Reference (gda.model.xref) index models. |

## Public Exports & Consumption Contract
Exports: `BaseXRefCollection`, `FactParticipantXRefCollection`, `FactParticipantXRefRepository`, `IndividualFamilyXRefCollection`, `IndividualFamilyXRefRepository`, `IndividualOrganizationXRefCollection`, `IndividualOrganizationXRefRepository`, `IndividualSourceXRefCollection`, `IndividualSourceXRefRepository`, `IndividualSurnameXRefCollection`, `IndividualSurnameXRefRepository`, `LocationXRefCollection`, `LocationXRefRepository`, `MediaXRefCollection`, `MediaXRefRepository`, `SiteXRefCollection`, `SiteXRefRepository`, `SurnameXRefCollection`, `SurnameXRefRepository`.

---
Generated dynamically by `gen_desk_tools.readme_gen` (`gdrm`).
<!-- gdrm-hash: 81baffc0b08817ce -->
