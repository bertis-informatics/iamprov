"""Check input and output Entity resolution with hashing disabled."""

import pytest
from anndata import AnnData

from iamprov._entity import create_entity
from iamprov._lineage import resolve_input_entities, resolve_output_entities


def test_initial_input_entity() -> None:
    data = AnnData(shape=(3, 4))

    entities, references = resolve_input_entities([data])

    (entity_id,) = entities
    assert entities[entity_id]["id"] == entity_id
    assert entities[entity_id]["shape"] == [3, 4]
    assert references == {id(data): {"entity_id": entity_id, "continuity": "initial"}}


def test_reuse_prior_head() -> None:
    data = AnnData(shape=(3, 4))
    head = create_entity(data)["id"]

    entities, references = resolve_input_entities([data], prior_heads={id(data): head})

    assert entities == {}
    assert references == {id(data): {"entity_id": head, "continuity": "unverified"}}


def test_input_object_identity() -> None:
    first = AnnData(shape=(3, 4))
    second = AnnData(shape=(3, 4))

    entities, references = resolve_input_entities([first, second, first])

    assert references.keys() == {id(first), id(second)}
    assert len(entities) == 2
    first_id = references[id(first)]["entity_id"]
    second_id = references[id(second)]["entity_id"]
    assert entities.keys() == {first_id, second_id}


@pytest.mark.parametrize("dataset_type", ["AnnData", "MuData"], ids=["anndata", "mudata"])
def test_returned_dataset(dataset_type: str) -> None:
    data = AnnData(shape=(3, 4))
    if dataset_type == "MuData":
        data = pytest.importorskip("mudata").MuData({"peptide": data})

    entities, outputs = resolve_output_entities(data)

    (entity_id,) = entities
    assert entities[entity_id]["id"] == entity_id
    assert entities[entity_id]["type"] == dataset_type
    assert outputs == {"returned": [entity_id]}


def test_nested_returned_datasets() -> None:
    mudata = pytest.importorskip("mudata")
    first = AnnData(shape=(3, 4))
    second = mudata.MuData({"peptide": AnnData(shape=(2, 3))})
    result = (None, {"samples": [first, "label", second]}, first)

    entities, outputs = resolve_output_entities(result)

    assert "mutated" not in outputs
    assert entities.keys() == set(outputs["returned"])
    assert [entities[key]["type"] for key in outputs["returned"]] == ["AnnData", "MuData"]


def test_returned_input_and_copy() -> None:
    data = AnnData(shape=(3, 4))
    input_id = create_entity(data)["id"]

    entities, outputs = resolve_output_entities((data, data.copy()))

    original_id, copy_id = outputs["returned"]
    assert original_id != copy_id
    assert entities.keys() == {original_id, copy_id}
    assert input_id not in entities


def test_mutation_target_without_return() -> None:
    data = AnnData(shape=(3, 4))
    input_id = create_entity(data)["id"]

    entities, outputs = resolve_output_entities(None, mutation_targets={"adata": data})

    (output_id,) = entities
    assert output_id != input_id
    assert outputs == {"mutated": {"adata": {"entity_id": output_id}}}

    with pytest.raises(TypeError, match="adata"):
        resolve_output_entities(None, mutation_targets={"adata": [data]})


def test_shared_output_roles() -> None:
    data = AnnData(shape=(3, 4))

    entities, outputs = resolve_output_entities(
        data, mutation_targets={"left": data, "right": data}
    )

    (output_id,) = entities
    assert outputs == {
        "returned": [output_id],
        "mutated": {"left": {"entity_id": output_id}, "right": {"entity_id": output_id}},
    }


def test_no_output_entities() -> None:
    entities, outputs = resolve_output_entities({"count": 3})

    assert entities == {}
    assert outputs == {}
