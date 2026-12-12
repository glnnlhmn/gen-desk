<!--Path: src/gen_desk/repository/publications/README.md-->
# Package Documentation (src/gen_desk/repository/publications)

## Architectural Role
SQLite repositories and in-memory collections for Publications archival source records.

## Quality Gate & Verification Status
- **Quality Gate:** >= 95.0% Statement & Branch Coverage
- **Verification Suite:** `tests/test_gen_desk/test_repository/test_publications/`
- **Operational Invariant:** In-memory verification, hermetic test isolation, zero warnings.

## Module Inventory & Descriptions

| Module          | Version         | Canonical Description                                           |
| :-------------- | :-------------- | :-------------------------------------------------------------- |
| `collection.py` | `1.1.1+build.1` | In-memory collections for Publications archival source records. |
| `repository.py` | `1.1.1+build.1` | SQLite repositories for Publications archival source records.   |

## Public Exports & Consumption Contract
Exports: `NewspaperClipCollection`, `NewspaperClipRepository`, `PeriodicalArticleCollection`, `PeriodicalArticleRepository`, `PublicationCollection`, `PublicationRepository`.

---
Generated dynamically by `gen_desk_tools.readme_gen` (`gd-readme`).
<!-- gdrm-hash: b866075113d2a4c0 -->
