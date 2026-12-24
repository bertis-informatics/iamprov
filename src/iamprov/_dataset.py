"""Identify datasets and read their current structure for Entity records."""

from __future__ import annotations

from typing import Literal, NotRequired, TypedDict, TypeGuard

from anndata import AnnData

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
