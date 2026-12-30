"""Resolve input and output states for a single activity call with hashing disabled."""

from collections.abc import Iterable, Mapping
from typing import Literal, TypedDict

from ._dataset import is_dataset, iter_datasets
from ._entity import Entity, create_entity


class EntityReference(TypedDict):
    entity_id: str
    continuity: Literal["initial", "unverified"]


class MutationResult(TypedDict):
    entity_id: str


class Outputs(TypedDict, total=False):
    returned: list[str]
    mutated: dict[str, MutationResult]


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


def resolve_output_entities(
    result: object,
    mutation_targets: Mapping[str, object] | None = None,
) -> tuple[dict[str, Entity], Outputs]:
    """Capture one fresh state per distinct dataset after a successful call.

    Supply declared mutation targets by argument name. An empty role map means
    the call has no outputs to record.
    """
    targets = mutation_targets or {}
    returned = {id(dataset): dataset for dataset in iter_datasets(result)}
    datasets = returned.copy()
    for name, dataset in targets.items():
        if not is_dataset(dataset):
            raise TypeError(f"Mutation target {name!r} must be an AnnData or MuData object")
        datasets[id(dataset)] = dataset

    by_object = {key: create_entity(dataset) for key, dataset in datasets.items()}
    outputs: Outputs = {}
    if returned:
        outputs["returned"] = [by_object[key]["id"] for key in returned]
    if targets:
        outputs["mutated"] = {
            name: {"entity_id": by_object[id(dataset)]["id"]} for name, dataset in targets.items()
        }
    return {entity["id"]: entity for entity in by_object.values()}, outputs
