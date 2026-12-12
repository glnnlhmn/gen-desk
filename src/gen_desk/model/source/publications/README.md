<!--Path: src/gen_desk/model/source/publications/README.md-->
# Package Documentation (src/gen_desk/model/source/publications)

## Architectural Role
Serial publications, newspaper clippings, periodicals, and published history models.

## Quality Gate & Verification Status
- **Quality Gate:** >= 95.0% Statement & Branch Coverage
- **Verification Suite:** `tests/test_gen_desk/test_model/test_source/test_publications/`
- **Operational Invariant:** In-memory verification, hermetic test isolation, zero warnings.

## Module Inventory & Descriptions

| Module           | Version         | Canonical Description                                                                    |
| :--------------- | :-------------- | :--------------------------------------------------------------------------------------- |
| `newspaper.py`   | `1.1.1+build.1` | Newspaper article, obituary, vital notice, and clipping domain models.                   |
| `periodical.py`  | `1.1.1+build.1` | Periodical article, school yearbook, commencement program, and published history models. |
| `publication.py` | `1.1.1+build.1` | Master serial, newspaper, periodical, and monograph publication source container models. |

## Public Exports & Consumption Contract
Exports: `NewspaperClipRecord`, `PeriodicalArticleRecord`, `Publication`, `PublicationEntry`.

---
Generated dynamically by `gen_desk_tools.readme_gen` (`gd-readme`).
<!-- gdrm-hash: 9072b43d96bbb91d -->
