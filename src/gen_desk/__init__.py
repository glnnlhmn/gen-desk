"""Path: src/gen_desk/__init__.py

Top-level package facade for the Genealogy Digital Archive (GDA) domain framework.

Operational Role:
    Exposes all 9 authoritative architectural subpackages (core, db, engine,
    entity, io, manager, model, repository, util) in alphabetically sorted
    __all__ order with PEP 440 build versioning.
"""

from __future__ import annotations

from gen_desk import (
    core,
    db,
    engine,
    entity,
    io,
    manager,
    model,
    repository,
    util,
)

__version__ = "1.1.1+build.2"

__all__ = [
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
