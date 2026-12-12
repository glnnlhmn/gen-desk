<!--Path: src/gen_desk/repository/education/README.md-->
# Package Documentation (src/gen_desk/repository/education)

## Architectural Role
SQLite repository and in-memory collection for Education archival source records.

## Quality Gate & Verification Status
- **Quality Gate:** >= 95.0% Statement & Branch Coverage
- **Verification Suite:** `tests/test_gen_desk/test_repository/test_education/`
- **Operational Invariant:** In-memory verification, hermetic test isolation, zero warnings.

## Module Inventory & Descriptions

| Module          | Version         | Canonical Description                                       |
| :-------------- | :-------------- | :---------------------------------------------------------- |
| `collection.py` | `1.1.1+build.1` | In-memory collection for Education archival source records. |
| `repository.py` | `1.1.1+build.1` | SQLite repository for Education archival source records.    |

## Public Exports & Consumption Contract
Exports: `AcademicCredentialCollection`, `AcademicCredentialRepository`.

---
Generated dynamically by `gen_desk_tools.readme_gen` (`gd-readme`).
<!-- gdrm-hash: 55e0c76f8f2dadb2 -->
