<!--Path: src/gen_desk/repository/entity/README.md-->
# Package Documentation (src/gen_desk/repository/entity)

## Architectural Role
SQLite repositories for the 6 core GDA entities (Location, Site, Organization,

## Quality Gate & Verification Status
- **Quality Gate:** >= 95.0% Statement & Branch Coverage
- **Verification Suite:** `tests/test_gen_desk/test_repository/test_entity/`
- **Operational Invariant:** In-memory verification, hermetic test isolation, zero warnings.

## Module Inventory & Descriptions

| Module          | Version         | Canonical Description                                                    |
| :-------------- | :-------------- | :----------------------------------------------------------------------- |
| `repository.py` | `1.1.1+build.1` | SQLite repositories for the 6 core GDA entities (gen_desk.model.entity). |

## Public Exports & Consumption Contract
Exports: `FactRepository`, `FamilyRepository`, `IndividualRepository`, `LocationRepository`, `OrganizationRepository`, `SiteRepository`.

---
Generated dynamically by `gen_desk_tools.readme_gen` (`gd-readme`).
<!-- gdrm-hash: 8d4d7105e1590bbc -->
