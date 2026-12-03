<!--Path: src/gda/repository/publications/README.md-->
# Package Documentation (src/gda/repository/publications)

## Architectural Role
Architectural subsystem package.

## Quality Gate & Verification Status
- **Quality Gate:** >= 95.0% Statement & Branch Coverage
- **Verification Suite:** `tests/test_publications/`
- **Operational Invariant:** In-memory verification, hermetic test isolation, zero warnings.

## Module Inventory & Descriptions
| Module | Version | Canonical Description |
| :--- | :--- | :--- |
| `collection.py` | `1.0.0+build.4` | In-memory collections for Publications archival source records. |
| `repository.py` | `1.0.0+build.3` | SQLite repositories for Publications archival source records. |

## Public Exports & Consumption Contract
Exports: `NewspaperClipCollection`, `NewspaperClipRepository`, `PeriodicalArticleCollection`, `PeriodicalArticleRepository`, `PublicationCollection`, `PublicationRepository`.

---
Generated dynamically by `gen_desk_tools.readme_gen` (`gdrm`).
<!-- gdrm-hash: be4b659688ec5004 -->
