"""Create Entity records for AnnData and MuData states."""

from uuid import uuid4

from ._dataset import DatasetMetadata, get_dataset_metadata


class Entity(DatasetMetadata):
    id: str
    hash: dict[str, str]


def create_entity(dataset: object) -> Entity:
    """Capture a new state with a fresh ID, even for a previously seen object."""
    metadata = get_dataset_metadata(dataset)
    if "modalities" in metadata and not metadata["modalities"]:
        raise ValueError("A MuData entity requires at least one modality")
    return {"id": str(uuid4()), **metadata, "hash": {"status": "disabled"}}
