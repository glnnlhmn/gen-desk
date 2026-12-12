<!--Path: src/gda/core/config/README.md-->
# Package Documentation (src/gda/core/config)

## Architectural Role
Public configuration interface for GDA Core components.

## Quality Gate & Verification Status
- **Quality Gate:** >= 95.0% Statement & Branch Coverage
- **Verification Suite:** `tests/test_gda/test_core/test_config/`
- **Operational Invariant:** In-memory verification, hermetic test isolation, zero warnings.

## Module Inventory & Descriptions

| Module      | Version         | Canonical Description                                                           |
| :---------- | :-------------- | :------------------------------------------------------------------------------ |
| `app.py`    | `1.0.1+build.1` | Root application configuration container and layered loader entry points.       |
| `loader.py` | `1.0.1+build.2` | Stateless TOML, environment-variable, and override loaders for GDA Core config. |
| `models.py` | `1.0.1+build.1` | Immutable Pydantic configuration schemas for GDA Core subsystems.               |

## Public Exports & Consumption Contract
Exports: `AppConfig`, `DatabaseConfig`, `ImmutableBaseModel`, `LoggingConfig`.

---
Generated dynamically by `gen_desk_tools.readme_gen` (`gd-readme`).
<!-- gdrm-hash: a40a021333bb3634 -->
