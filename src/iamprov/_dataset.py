"""Identify datasets and read their current structure for Entity records."""

from __future__ import annotations

from collections.abc import Iterable, Iterator
from typing import Literal, NotRequired, TypedDict, TypeGuard

import numpy as np
from anndata import AnnData
from scipy.sparse import issparse

_DATASET_TYPES: tuple[type[AnnData | MuData], ...] = (AnnData,)

try:
    from mudata import MuData
except ModuleNotFoundError as exc:
    if exc.name != "mudata":
        raise
else:
    _DATASET_TYPES += (MuData,)


class DatasetMetadata(TypedDict):
    type: Literal["AnnData", "MuData"]
    shape: list[int]
    modalities: NotRequired[dict[str, dict[str, list[int]]]]


def is_dataset(value: object) -> TypeGuard[AnnData | MuData]:
    """Return whether the value is a supported dataset."""
    return isinstance(value, _DATASET_TYPES)


def get_dataset_metadata(dataset: object) -> DatasetMetadata:
    """Read dimensions in [n_obs, n_vars] order without synchronizing modalities."""
    if not is_dataset(dataset):
        raise TypeError(f"Expected AnnData or MuData, got {type(dataset).__name__}")

    if isinstance(dataset, AnnData):
        return {"type": "AnnData", "shape": list(dataset.shape)}

    return {
        "type": "MuData",
        "shape": list(dataset.shape),
        "modalities": {
            name: {"shape": list(modality.shape)} for name, modality in dataset.mod.items()
        },
    }


def iter_datasets(value: object, ancestors: tuple[int, ...] = ()) -> Iterator[object]:
    """Visit each container once per search. Yield datasets in encounter order."""
    return _iter_datasets(value, dict.fromkeys(ancestors))


def _iter_datasets(value: object, visited: dict[int, object]) -> Iterator[object]:
    if id(value) in visited:
        return
    if is_dataset(value):
        yield value
        return

    children: Iterable[object]
    if isinstance(value, dict) and not issparse(value):
        children = value.values()
    elif isinstance(value, (list, tuple)):
        children = value
    elif isinstance(value, np.ndarray) and value.dtype.hasobject:
        children = value.flat
    elif isinstance(value, np.void) and value.dtype.hasobject and value.dtype.names:
        children = (value[key] for key in value.dtype.names)
    else:
        return

    # Keep temporary NumPy row views alive so later rows cannot reuse their IDs.
    visited[id(value)] = value
    for child in children:
        yield from _iter_datasets(child, visited)
