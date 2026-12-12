<!--Path: src/gen_desk/repository/immigration/README.md-->
# Package Documentation (src/gen_desk/repository/immigration)

## Architectural Role
SQLite repositories and in-memory collections for Immigration archival source records.

## Quality Gate & Verification Status
- **Quality Gate:** >= 95.0% Statement & Branch Coverage
- **Verification Suite:** `tests/test_gen_desk/test_repository/test_immigration/`
- **Operational Invariant:** In-memory verification, hermetic test isolation, zero warnings.

## Module Inventory & Descriptions

| Module          | Version         | Canonical Description                                          |
| :-------------- | :-------------- | :------------------------------------------------------------- |
| `collection.py` | `1.1.1+build.1` | In-memory collections for Immigration archival source records. |
| `repository.py` | `1.1.1+build.1` | SQLite repositories for Immigration archival source records.   |

## Public Exports & Consumption Contract
Exports: `ImmigrationManifestCollection`, `ImmigrationManifestRepository`, `NaturalizationCollection`, `NaturalizationRepository`.

---
Generated dynamically by `gen_desk_tools.readme_gen` (`gd-readme`).
<!-- gdrm-hash: ce9aa25fe9448189 -->
