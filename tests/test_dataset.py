"""Check dataset identification and structural metadata extraction."""

import pytest
from anndata import AnnData

from iamprov._dataset import get_dataset_metadata, is_dataset


def test_anndata_metadata() -> None:
    data = AnnData(shape=(3, 4))

    assert is_dataset(data)
    assert get_dataset_metadata(data) == {
        "type": "AnnData",
        "shape": [3, 4],
    }


def test_mudata_metadata() -> None:
    mudata = pytest.importorskip("mudata")
    peptide = AnnData(shape=(3, 4))
    peptide.obs_names = ["a", "b", "c"]
    protein = AnnData(shape=(2, 3))
    protein.obs_names = ["b", "d"]
    protein.var_names = ["p1", "p2", "p3"]
    data = mudata.MuData({"peptide": peptide, "protein": protein})

    assert is_dataset(data)
    assert get_dataset_metadata(data) == {
        "type": "MuData",
        "shape": [4, 7],
        "modalities": {
            "peptide": {"shape": [3, 4]},
            "protein": {"shape": [2, 3]},
        },
    }


def test_unsupported_object() -> None:
    value = object()
    assert not is_dataset(value)
    with pytest.raises(TypeError):
        get_dataset_metadata(value)
