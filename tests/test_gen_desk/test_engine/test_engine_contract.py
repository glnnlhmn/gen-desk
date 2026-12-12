"""Path: tests/test_gen_desk/test_engine/test_engine_contract.py

Package facade, PEP 440 stub hygiene, and shared resolver primitive contract tests.
"""

from __future__ import annotations

import ast
import importlib
import re
from pathlib import Path

import pytest

import gen_desk.engine as engine_pkg
from gen_desk.engine import FactParticipantResolver, IndividualFamilyResolver, MediaXRefResolver
from gen_desk.engine._base_resolver import discard_from_set_bucket, prune_list_bucket

__version__ = "1.0.1+build.1"

_PEP440_BUILD_RE = re.compile(r"^\d+\.\d+\.\d+\+build\.\d+$")

_BATCH8_MODULES: tuple[str, ...] = (
    "src/gen_desk/engine/__init__.py",
    "src/gen_desk/engine/_base_resolver.py",
    "src/gen_desk/engine/resolver.py",
    "src/gen_desk/engine/fact_resolver.py",
    "src/gen_desk/engine/media_resolver.py",
    "src/gen_desk/engine/kinship/__init__.py",
    "src/gen_desk/engine/plausibility/__init__.py",
    "src/gen_desk/manager/__init__.py",
    "src/gen_desk/manager/referencer/__init__.py",
    "src/gen_desk/manager/vocab/__init__.py",
)

_STUB_PACKAGES: tuple[str, ...] = (
    "gen_desk.engine.kinship",
    "gen_desk.engine.plausibility",
    "gen_desk.manager",
    "gen_desk.manager.referencer",
    "gen_desk.manager.vocab",
)


# ==============================================================================
# GROUP 1: Smoke & Primary Entrypoints
# Note: High-level package facade importability and export surface verification.
# ==============================================================================


@pytest.mark.smoke
def test_engine_facade_exports_all_three_resolvers() -> None:
    """Verify gda.engine exports all three active resolver classes."""
    assert engine_pkg.__all__ == [
        "FactParticipantResolver",
        "IndividualFamilyResolver",
        "MediaXRefResolver",
    ]
    assert engine_pkg.FactParticipantResolver is FactParticipantResolver
    assert engine_pkg.IndividualFamilyResolver is IndividualFamilyResolver
    assert engine_pkg.MediaXRefResolver is MediaXRefResolver


# ==============================================================================
# GROUP 2: Core Logic & Happy Paths
# Note: Shared bucket pruning primitives when removing items from active buckets.
# ==============================================================================


@pytest.mark.unit
def test_discard_from_set_bucket_removes_last_and_retains_remaining() -> None:
    """Verify set bucket drops empty keys and retains non-empty keys."""
    buckets: dict[str, set[str]] = {"k1": {"a"}, "k2": {"b", "c"}}

    discard_from_set_bucket(buckets, "k1", "a")
    discard_from_set_bucket(buckets, "k2", "b")

    assert "k1" not in buckets
    assert buckets["k2"] == {"c"}


@pytest.mark.unit
def test_prune_list_bucket_removes_empty_and_retains_matches() -> None:
    """Verify list bucket drops empty keys and keeps non-matching items."""
    buckets: dict[str, list[int]] = {"k1": [1, 1], "k2": [1, 2]}

    prune_list_bucket(buckets, "k1", lambda x: x == 1)
    prune_list_bucket(buckets, "k2", lambda x: x == 1)

    assert "k1" not in buckets
    assert buckets["k2"] == [2]


# ==============================================================================
# GROUP 3: Edge Cases & Boundary Conditions
# Note: No-op guard paths when target bucket keys are absent from mappings.
# ==============================================================================


@pytest.mark.regression
def test_bucket_pruning_missing_keys_are_safe_noops() -> None:
    """Verify set and list bucket helpers safely ignore absent keys."""
    set_map: dict[str, set[str]] = {"present": {"x"}}
    list_map: dict[str, list[int]] = {"present": [10]}

    discard_from_set_bucket(set_map, "missing", "x")
    prune_list_bucket(list_map, "missing", lambda _: True)

    assert set_map == {"present": {"x"}}
    assert list_map == {"present": [10]}


# ==============================================================================
# GROUP 6: Integrity & Invariants
# Note: Workspace-wide Path routing headers, PEP 440 versions, and stub __all__.
# ==============================================================================


@pytest.mark.integrity
@pytest.mark.parametrize("rel_path", _BATCH8_MODULES)
def test_batch8_modules_have_canonical_path_header_and_pep440_version(rel_path: str) -> None:
    """Verify every Batch 8 module declares a Line-1 Path header and PEP 440 version."""
    repo_root = Path(__file__).resolve().parents[3]
    source_path = repo_root / rel_path
    text = source_path.read_text(encoding="utf-8")
    tree = ast.parse(text)

    docstring = ast.get_docstring(tree)
    assert docstring is not None
    assert docstring.splitlines()[0].strip() == f"Path: {rel_path}"

    version_val: str | None = None
    for node in tree.body:
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name) and target.id == "__version__":
                    assert isinstance(node.value, ast.Constant)
                    assert isinstance(node.value.value, str)
                    version_val = node.value.value

    assert version_val is not None
    assert _PEP440_BUILD_RE.match(version_val)


@pytest.mark.integrity
@pytest.mark.parametrize("module_name", _STUB_PACKAGES)
def test_batch8_stub_packages_declare_empty_all(module_name: str) -> None:
    """Verify scaffold stub packages import cleanly with explicit empty __all__."""
    mod = importlib.import_module(module_name)
    assert getattr(mod, "__all__", None) == []
