<!--Path: src/gda/manager/README.md-->
# Package Documentation (src/gda/manager)

## Architectural Role
Domain governance, reference resolution, and controlled vocabulary management.

## Quality Gate & Verification Status
- **Quality Gate:** >= 95.0% Statement & Branch Coverage
- **Verification Suite:** `tests/test_gda/test_manager/`
- **Operational Invariant:** In-memory verification, hermetic test isolation, zero warnings.

## Subpackages
- **[referencer/](referencer/README.md)**: Canonical URN minting, URI resolution, and colloquial geographic mapping.
- **[vocab/](vocab/README.md)**: Controlled vocabulary token governance, taxonomy indexing, and drift detection.

## Public Exports & Consumption Contract
Modules export public interfaces explicitly declared in `__all__`.

---
Generated dynamically by `gen_desk_tools.readme_gen` (`gd-readme`).
<!-- gdrm-hash: ad2ed219ab4feaf0 -->
