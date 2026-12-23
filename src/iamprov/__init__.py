"""Provenance validation for AnnData and MuData workflows."""

from importlib.metadata import version as _version

from .validation import validate_structure

__all__ = ["validate_structure"]
__version__ = _version("iamprov")
