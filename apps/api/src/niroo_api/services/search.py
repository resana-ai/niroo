"""Searching names and titles in the database, over every row and not only over a loaded page."""

from typing import Any

from sqlalchemy import ColumnElement, and_, false, func
from sqlalchemy.orm import InstrumentedAttribute

from niroo_domain.text import SEARCH_FROM, SEARCH_TO, search_key

type Text = ColumnElement[Any] | InstrumentedAttribute[Any]


def folded(text: Text) -> ColumnElement[str]:
    return func.translate(func.lower(text), SEARCH_FROM, SEARCH_TO)


def matches(text: Text, asked: str) -> ColumnElement[bool] | None:
    """Every word of the question is somewhere in the text; None when nothing is asked."""
    words = [key for word in asked.split() if (key := search_key(word))]
    if not words:
        return false() if asked.strip() else None
    where = folded(text)
    return and_(*(where.contains(word, autoescape=True) for word in words))
