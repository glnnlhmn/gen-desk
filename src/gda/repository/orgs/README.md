<!--Path: src/gda/repository/orgs/README.md-->
# Package Documentation (src/gda/repository/orgs)

## Architectural Role
Architectural subsystem package.

## Quality Gate & Verification Status
- **Quality Gate:** >= 95.0% Statement & Branch Coverage
- **Verification Suite:** `tests/test_orgs/`
- **Operational Invariant:** In-memory verification, hermetic test isolation, zero warnings.

## Module Inventory & Descriptions
| Module | Version | Canonical Description |
| :--- | :--- | :--- |
| `collection.py` | `1.0.0+build.3` | In-memory collections for Organization archival source records. |
| `repository.py` | `1.0.0+build.2` | SQLite repositories for Organization archival source records. |

## Public Exports & Consumption Contract
Exports: `OrganizationMembershipCollection`, `OrganizationMembershipRepository`, `OrganizationRosterCollection`, `OrganizationRosterRepository`.

---
Generated dynamically by `gen_desk_tools.readme_gen` (`gdrm`).
<!-- gdrm-hash: d9591f47198858c3 -->
