"""Check Entity record creation for AnnData and MuData."""

from typing import Any
from uuid import UUID

import numpy as np
import pytest
from anndata import AnnData

from iamprov import validate_structure
from iamprov._entity import create_entity


def test_entity_schema(history: dict[str, Any]) -> None:
    mudata = pytest.importorskip("mudata")
    data = mudata.MuData({"peptide": AnnData(shape=(3, 4))})
    parent = create_entity(data)
    modality = create_entity(data.mod["peptide"])

    assert parent["type"] == "MuData"
    assert parent["modalities"] == {"peptide": {"shape": [3, 4]}}
    assert modality["type"] == "AnnData"
    assert "modalities" not in modality
    for entity in (parent, modality):
        assert entity["shape"] == [3, 4]
        assert entity["hash"] == {"status": "disabled"}
        assert "mismatch_entity_id" not in entity
        history["entities"][entity["id"]] = entity
    validate_structure(history)


def test_distinct_entity_ids() -> None:
    data = AnnData(np.ones((2, 3)))
    ids = [UUID(create_entity(dataset)["id"]) for dataset in (data, data.copy(), data)]

    assert all(identifier.version == 4 for identifier in ids)
    assert len(set(ids)) == 3
