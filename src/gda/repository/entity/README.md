<!--Path: src/gda/repository/entity/README.md-->
# Package Documentation (src/gda/repository/entity)

## Architectural Role
Architectural subsystem package.

## Quality Gate & Verification Status
- **Quality Gate:** >= 95.0% Statement & Branch Coverage
- **Verification Suite:** `tests/test_entity/`
- **Operational Invariant:** In-memory verification, hermetic test isolation, zero warnings.

## Module Inventory & Descriptions
| Module | Version | Canonical Description |
| :--- | :--- | :--- |
| `repository.py` | `1.0.0+build.2` | SQLite repositories for the 6 core GDA entities (gda.model.entity). |

## Public Exports & Consumption Contract
Exports: `FactRepository`, `FamilyRepository`, `IndividualRepository`, `LocationRepository`, `OrganizationRepository`, `SiteRepository`.

---
Generated dynamically by `gen_desk_tools.readme_gen` (`gdrm`).
<!-- gdrm-hash: 85f753812a6644f8 -->
