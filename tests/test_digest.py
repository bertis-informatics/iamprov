"""Check the shared metadata digest rules for provenance records."""

from copy import deepcopy

import pytest

from iamprov._digest import metadata_digest


def test_metadata_digest() -> None:
    record = {
        "origin": "package",
        "module": "example",
        "qualname": "estimate_β",
        "package": "example",
        "version": "1.0",
    }

    # SHA-256 of the compact, key-sorted UTF-8 JSON, computed with shasum -a 256.
    expected = "15fdda0eb5b6858b2cbacffd3f36e1a91861f07f4b025cea6056bded02196088"
    assert metadata_digest(record) == expected


def test_metadata_key_order() -> None:
    first = {"thread": {}, "numpy_errors": {"divide": "warn", "over": "raise"}}
    second = {"numpy_errors": {"over": "raise", "divide": "warn"}, "thread": {}}

    assert metadata_digest(first) == metadata_digest(second)


def test_only_top_level_id_is_excluded() -> None:
    metadata = {"parameter_annotations": {"id": {"cv": ["MS:1001484"]}}}
    record = {"id": "a" * 64, **metadata}
    original = deepcopy(record)

    digest = metadata_digest(record)

    assert record == original
    assert digest == metadata_digest(metadata)
    assert digest == metadata_digest({**record, "id": "b" * 64})
    assert digest != metadata_digest({"parameter_annotations": {}})


def test_metadata_list_order_and_duplicates() -> None:
    digest = metadata_digest({"gpus": ["A", "B", "B"]})

    assert digest != metadata_digest({"gpus": ["B", "B", "A"]})
    assert digest != metadata_digest({"gpus": ["A", "B"]})


def test_metadata_string_spelling() -> None:
    values = ("4", "04", " 4 ")
    assert len({metadata_digest({"thread": {"OMP_NUM_THREADS": v}}) for v in values}) == 3
    assert metadata_digest({"qualname": "é"}) != metadata_digest({"qualname": "e\u0301"})


@pytest.mark.parametrize("value", [float("nan"), float("inf"), float("-inf")])
def test_nonfinite_metadata(value: float) -> None:
    with pytest.raises(ValueError):
        metadata_digest({"memory_bytes": value})
