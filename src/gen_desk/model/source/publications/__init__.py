"""Path: src/gen_desk/model/source/publications/__init__.py

Serial publications, newspaper clippings, periodicals, and published history models.

Operational Role:
    Exports Publication, NewspaperClipRecord, PeriodicalArticleRecord, and
    PublicationEntry domain models.
"""

from __future__ import annotations

from gen_desk.model.source.publications.newspaper import NewspaperClipRecord
from gen_desk.model.source.publications.periodical import PeriodicalArticleRecord, PublicationEntry
from gen_desk.model.source.publications.publication import Publication

__version__ = "1.0.1+build.1"

__all__ = [
    "NewspaperClipRecord",  # gda.model.source.publications.newspaper
    "PeriodicalArticleRecord",  # gda.model.source.publications.periodical
    "Publication",  # gda.model.source.publications.publication
    "PublicationEntry",  # gda.model.source.publications.periodical
]
