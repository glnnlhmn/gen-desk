<!--Path: src/gen_desk/model/source/cemetery/README.md-->
# Package Documentation (src/gen_desk/model/source/cemetery)

## Architectural Role
Cemetery marker, monument, plot ledger, and grave survey domain models.

## Quality Gate & Verification Status
- **Quality Gate:** >= 95.0% Statement & Branch Coverage
- **Verification Suite:** `tests/test_gen_desk/test_model/test_source/test_cemetery/`
- **Operational Invariant:** In-memory verification, hermetic test isolation, zero warnings.

## Module Inventory & Descriptions

| Module        | Version         | Canonical Description                                                                   |
| :------------ | :-------------- | :-------------------------------------------------------------------------------------- |
| `marker.py`   | `1.1.1+build.1` | Cemetery marker, headstone, monument, mausoleum crypt, and memorial inscription models. |
| `registry.py` | `1.1.1+build.1` | Cemetery plot ledger, sexton book, and grave survey registry domain models.             |

## Public Exports & Consumption Contract
Exports: `CemeteryMarkerRecord`, `CemeteryPlotEntry`, `CemeteryRegistryRecord`, `MarkerInterment`, `RegistryInterment`.

---
Generated dynamically by `gen_desk_tools.readme_gen` (`gd-readme`).
<!-- gdrm-hash: da628e5a63ff0220 -->
