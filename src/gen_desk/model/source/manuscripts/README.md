<!--Path: src/gen_desk/model/source/manuscripts/README.md-->
# Package Documentation (src/gen_desk/model/source/manuscripts)

## Architectural Role
Family Bible vital registers, manuscript collections, correspondence, diaries, and narratives.

## Quality Gate & Verification Status
- **Quality Gate:** >= 95.0% Statement & Branch Coverage
- **Verification Suite:** `tests/test_gen_desk/test_model/test_source/test_manuscripts/`
- **Operational Invariant:** In-memory verification, hermetic test isolation, zero warnings.

## Module Inventory & Descriptions

| Module         | Version         | Canonical Description                                                                               |
| :------------- | :-------------- | :-------------------------------------------------------------------------------------------------- |
| `bible.py`     | `1.1.1+build.1` | Family Bible vital registers and genealogical inscriptions.                                         |
| `narrative.py` | `1.1.1+build.1` | Manuscript collections, personal correspondence, diaries, memoirs, depositions, and oral histories. |

## Public Exports & Consumption Contract
Exports: `BibleRegisterEntry`, `FamilyBibleRecord`, `NarrativeManuscriptRecord`.

---
Generated dynamically by `gen_desk_tools.readme_gen` (`gd-readme`).
<!-- gdrm-hash: a5025e51f7d72377 -->
