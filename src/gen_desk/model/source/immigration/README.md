<!--Path: src/gen_desk/model/source/immigration/README.md-->
# Package Documentation (src/gen_desk/model/source/immigration)

## Architectural Role
Historical ship passenger arrival manifests, border crossings, and naturalization models.

## Quality Gate & Verification Status
- **Quality Gate:** >= 95.0% Statement & Branch Coverage
- **Verification Suite:** `tests/test_gen_desk/test_model/test_source/test_immigration/`
- **Operational Invariant:** In-memory verification, hermetic test isolation, zero warnings.

## Module Inventory & Descriptions

| Module              | Version         | Canonical Description                                                                         |
| :------------------ | :-------------- | :-------------------------------------------------------------------------------------------- |
| `manifest.py`       | `1.1.1+build.1` | Historical ship passenger arrival manifests, customs lists, border crossings, and crew lists. |
| `naturalization.py` | `1.1.1+build.1` | Historical naturalization declarations of intention, petitions, oaths, and certificates.      |

## Public Exports & Consumption Contract
Exports: `ImmigrationManifestRecord`, `ManifestPassenger`, `NaturalizationRecord`, `NaturalizationWitness`.

---
Generated dynamically by `gen_desk_tools.readme_gen` (`gd-readme`).
<!-- gdrm-hash: dca0360116bdeab9 -->
