"""Check input Entity resolution with hashing disabled."""

from anndata import AnnData

from iamprov._entity import create_entity
from iamprov._lineage import resolve_input_entities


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
