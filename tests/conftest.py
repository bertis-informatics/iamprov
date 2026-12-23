import json
from pathlib import Path
from typing import Any

import pytest


@pytest.fixture
def history() -> dict[str, Any]:
    example = Path(__file__).parent / "fixtures" / "provenance.json"
    data = json.loads(example.read_text(encoding="utf-8"))
    assert isinstance(data, dict)
    return data
