"""Calculate record IDs for normalized provenance metadata."""

import json
from collections.abc import Mapping
from hashlib import sha256


def metadata_digest(record: Mapping[str, object]) -> str:
    """Return the SHA-256 ID of a normalized Function, Environment or Runtime."""
    payload = {key: value for key, value in record.items() if key != "id"}
    encoded = json.dumps(
        payload,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    ).encode("utf-8")
    return sha256(encoded).hexdigest()
