<!--Path: src/gen_desk/repository/orgs/README.md-->
# Package Documentation (src/gen_desk/repository/orgs)

## Architectural Role
SQLite repositories and in-memory collections for Organization archival sources.

## Quality Gate & Verification Status
- **Quality Gate:** >= 95.0% Statement & Branch Coverage
- **Verification Suite:** `tests/test_gen_desk/test_repository/test_orgs/`
- **Operational Invariant:** In-memory verification, hermetic test isolation, zero warnings.

## Module Inventory & Descriptions

| Module          | Version         | Canonical Description                                           |
| :-------------- | :-------------- | :-------------------------------------------------------------- |
| `collection.py` | `1.1.1+build.1` | In-memory collections for Organization archival source records. |
| `repository.py` | `1.1.1+build.1` | SQLite repositories for Organization archival source records.   |

## Public Exports & Consumption Contract
Exports: `OrganizationMembershipCollection`, `OrganizationMembershipRepository`, `OrganizationRosterCollection`, `OrganizationRosterRepository`.

---
Generated dynamically by `gen_desk_tools.readme_gen` (`gd-readme`).
<!-- gdrm-hash: d087ed1df61063d9 -->
