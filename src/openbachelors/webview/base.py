"""The kind of an official web page."""
from dataclasses import dataclass

from fastapi import APIRouter

from ..registry import Entry


@dataclass(frozen=True, kw_only=True)
class WebPage(Entry):
    """An official page; the id is its path, which the client asks us for instead of the official host."""

    # Heading of our own page, shown when the official one can neither be loaded nor is cached
    title: str
    # The API the scripts of the page call, mounted with it
    router: APIRouter
