"""Reproducible corpus and benchmark support."""

from .manifest import CorpusEntry, CorpusManifest, load_manifest
from .mutations import controlled_triangle_cases

__all__ = [
    "CorpusEntry",
    "CorpusManifest",
    "controlled_triangle_cases",
    "load_manifest",
]
