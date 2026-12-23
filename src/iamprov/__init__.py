"""Provenance recording and validation for AnnData and MuData workflows."""

from importlib.metadata import version as _version

from .serialization import decode_history, decode_record, encode_history
from .validation import validate_structure

__all__ = ["decode_history", "decode_record", "encode_history", "validate_structure"]
__version__ = _version("iamprov")
