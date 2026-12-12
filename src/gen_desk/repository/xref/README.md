<!--Path: src/gen_desk/repository/xref/README.md-->
# Package Documentation (src/gen_desk/repository/xref)

## Architectural Role
SQLite repositories and in-memory collections for Cross-Reference (gen_desk.model.xref)

## Quality Gate & Verification Status
- **Quality Gate:** >= 95.0% Statement & Branch Coverage
- **Verification Suite:** `tests/test_gen_desk/test_repository/test_xref/`
- **Operational Invariant:** In-memory verification, hermetic test isolation, zero warnings.

## Module Inventory & Descriptions

| Module          | Version         | Canonical Description                                                                    |
| :-------------- | :-------------- | :--------------------------------------------------------------------------------------- |
| `_base.py`      | `1.1.1+build.1` | Abstract in-memory collection base class for compound-keyed Cross-Reference models.      |
| `collection.py` | `1.1.1+build.1` | In-memory collections for Cross-Reference (gen_desk.model.xref) bridge and index models. |
| `repository.py` | `1.1.1+build.1` | SQLite repositories for Cross-Reference (gen_desk.model.xref) index models.              |

## Public Exports & Consumption Contract
Exports: `BaseXRefCollection`, `FactParticipantXRefCollection`, `FactParticipantXRefRepository`, `IndividualFamilyXRefCollection`, `IndividualFamilyXRefRepository`, `IndividualOrganizationXRefCollection`, `IndividualOrganizationXRefRepository`, `IndividualSourceXRefCollection`, `IndividualSourceXRefRepository`, `IndividualSurnameXRefCollection`, `IndividualSurnameXRefRepository`, `LocationXRefCollection`, `LocationXRefRepository`, `MediaXRefCollection`, `MediaXRefRepository`, `SiteXRefCollection`, `SiteXRefRepository`, `SurnameXRefCollection`, `SurnameXRefRepository`.

---
Generated dynamically by `gen_desk_tools.readme_gen` (`gd-readme`).
<!-- gdrm-hash: c2e74aeee071d5fb -->
