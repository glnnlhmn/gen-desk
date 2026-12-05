<!--Path: src/gda/util/README.md-->
# Identifier Mechanics, Text Sanitization & Phonetics (src/gda/util)

## Architectural Role
Pure Tier-0 utility facade uniting SmartID and UUIDv4 identifier mechanics (id), display/token text cleaning, deduplication, ASCII transliteration, and slugging (text), and historical phonetic encodings (phonetics: Soundex, NYSIIS).

## Quality Gate & Verification Status
- **Quality Gate:** 100.00% Statement & Branch Coverage
- **Verification Suite:** `tests/test_gda/test_util/`
- **Operational Invariant:** In-memory verification, hermetic test isolation, zero warnings.

## Subpackages
- **[id/](id/README.md)**: Identifier mechanics package for SmartID (smart) and UUIDv4 (source) primitives.

## Module Inventory & Descriptions

| Module         | Version          | Canonical Description                                                             |
| :------------- | :--------------- | :-------------------------------------------------------------------------------- |
| `phonetics.py` | `1.0.0+build.2`  | Pure stateless historical phonetic encoding algorithms for genealogical indexing. |
| `text.py`      | `1.0.0+build.22` | Pure stateless text normalization, deduplication, and slugging utilities.         |

## Public Exports & Consumption Contract
Exports: `clean_string`, `clean_unique_strings`, `normalize_ascii`, `phonetic_nysiis`, `phonetic_soundex`, `slugify`, `smart`, `source`.

---
Generated dynamically by `gen_desk_tools.readme_gen` (`gdrm`).
<!-- gdrm-hash: 8d946bc0471e0e69 -->
