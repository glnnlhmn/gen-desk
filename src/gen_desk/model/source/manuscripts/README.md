<!--Path: src/gda/model/source/manuscripts/README.md-->
# Package Documentation (src/gda/model/source/manuscripts)

## Architectural Role
Family Bible vital registers, manuscript collections, correspondence, diaries, and narratives.

## Quality Gate & Verification Status
- **Quality Gate:** >= 95.0% Statement & Branch Coverage
- **Verification Suite:** `tests/test_gda/test_model/test_source/test_manuscripts/`
- **Operational Invariant:** In-memory verification, hermetic test isolation, zero warnings.

## Module Inventory & Descriptions

| Module         | Version         | Canonical Description                                                                               |
| :------------- | :-------------- | :-------------------------------------------------------------------------------------------------- |
| `bible.py`     | `1.0.1+build.1` | Family Bible vital registers and genealogical inscriptions.                                         |
| `narrative.py` | `1.0.1+build.1` | Manuscript collections, personal correspondence, diaries, memoirs, depositions, and oral histories. |

## Public Exports & Consumption Contract
Exports: `BibleRegisterEntry`, `FamilyBibleRecord`, `NarrativeManuscriptRecord`.

---
Generated dynamically by `gen_desk_tools.readme_gen` (`gd-readme`).
<!-- gdrm-hash: 69f8c0126a59ef06 -->
