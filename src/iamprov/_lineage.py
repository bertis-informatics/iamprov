"""Resolve input states for a single activity call with hashing disabled."""

from collections.abc import Iterable, Mapping
from typing import Literal, TypedDict

from ._dataset import is_dataset
from ._entity import Entity, create_entity


class EntityReference(TypedDict):
    entity_id: str
    continuity: Literal["initial", "unverified"]


def resolve_input_entities(
    datasets: Iterable[object],
    prior_heads: Mapping[int, str] | None = None,
) -> tuple[dict[str, Entity], dict[int, EntityReference]]:
    """Return new records by UUID and input references by id(dataset).

    Supply prior heads by id(dataset) for inputs with recorded history.
    Object IDs are local to this call and never enter the provenance records.
    """
    heads = prior_heads or {}
    unique = {id(dataset): dataset for dataset in datasets}
    entities: dict[str, Entity] = {}
    references: dict[int, EntityReference] = {}

    for object_id, dataset in unique.items():
        if not is_dataset(dataset):
            raise TypeError(f"Expected AnnData or MuData, got {type(dataset).__name__}")

        head = heads.get(object_id)
        if head is None:
            entity = create_entity(dataset)
            entities[entity["id"]] = entity
            references[object_id] = {"entity_id": entity["id"], "continuity": "initial"}
        else:
            references[object_id] = {"entity_id": head, "continuity": "unverified"}

    return entities, references
