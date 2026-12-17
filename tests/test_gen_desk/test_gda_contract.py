"""Path: tests/test_gen_desk/test_gda_contract.py

Authoritative top-level package contract test suite for src/gen_desk/__init__.py.

Operational Role:
    1:1 verification suite for src/gen_desk/__init__.py. Validates that the root
    gen_desk package exposes all 9 architectural subpackages (core, db, engine,
    entity, io, manager, model, repository, util) in sorted __all__ order with
    valid PEP 440 X.X.X+build.# versioning (>= build 1) and sorted subpackage
    __all__ manifests.
"""

from __future__ import annotations

import re

import pytest

import gen_desk

__version__ = "1.1.1+build.2"

AUTHORITATIVE_GDA_SUBPACKAGES = [
    "core",
    "db",
    "engine",
    "entity",
    "io",
    "manager",
    "model",
    "repository",
    "util",
]

_PEP440_BUILD_RE = re.compile(r"^\d+\.\d+\.\d+\+build\.(\d+)$")


@pytest.mark.unit
@pytest.mark.smoke
@pytest.mark.integrity
def test_gda_root_package_exports_and_subpackage_contracts() -> None:
    """Verify gen_desk.__all__ is sorted and all 9 architectural subpackages resolve cleanly."""
    assert gen_desk.__all__ == AUTHORITATIVE_GDA_SUBPACKAGES
    assert gen_desk.__all__ == sorted(gen_desk.__all__)
    assert hasattr(gen_desk, "__version__")
    root_match = _PEP440_BUILD_RE.match(gen_desk.__version__)
    assert root_match is not None and int(root_match.group(1)) >= 1

    for subpkg_name in AUTHORITATIVE_GDA_SUBPACKAGES:
        subpkg = getattr(gen_desk, subpkg_name, None)
        assert subpkg is not None, f"Missing subpackage on gen_desk: {subpkg_name}"
        assert hasattr(subpkg, "__all__"), f"gen_desk.{subpkg_name} missing __all__"
        assert subpkg.__all__ == sorted(subpkg.__all__), (
            f"gen_desk.{subpkg_name}.__all__ is not sorted alphabetically"
        )
        assert hasattr(subpkg, "__version__")
        sub_match = _PEP440_BUILD_RE.match(subpkg.__version__)
        assert sub_match is not None, (
            f"gen_desk.{subpkg_name}.__version__ does not match X.X.X+build.#: "
            f"{subpkg.__version__!r}"
        )
        assert int(sub_match.group(1)) >= 1
