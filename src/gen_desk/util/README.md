<!--Path: src/gen_desk/util/README.md-->
# Package Documentation (src/gen_desk/util)

## Architectural Role
Public utility facade for the GDA domain framework.

## Quality Gate & Verification Status
- **Quality Gate:** >= 95.0% Statement & Branch Coverage
- **Verification Suite:** `tests/test_gen_desk/test_util/`
- **Operational Invariant:** In-memory verification, hermetic test isolation, zero warnings.

## Subpackages
- **[id/](id/README.md)**: Identifier mechanics package for SmartID (smart) and UUIDv4 (source) primitives.

## Module Inventory & Descriptions

| Module         | Version         | Canonical Description                                                             |
| :------------- | :-------------- | :-------------------------------------------------------------------------------- |
| `phonetics.py` | `1.1.1+build.1` | Pure stateless historical phonetic encoding algorithms for genealogical indexing. |
| `text.py`      | `1.1.1+build.1` | Pure stateless text normalization, deduplication, and slugging utilities.         |

## Public Exports & Consumption Contract
Exports: `clean_string`, `clean_unique_strings`, `normalize_ascii`, `phonetic_nysiis`, `phonetic_soundex`, `slugify`, `smart`, `source`.

---
Generated dynamically by `gen_desk_tools.readme_gen` (`gd-readme`).
<!-- gdrm-hash: b3b8cee53fd8dee8 -->
