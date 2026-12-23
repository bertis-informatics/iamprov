"""Generate the runtime schema from the LinkML model without importing iamprov."""

import argparse
import json
from pathlib import Path
from typing import Any

from jsonschema import Draft201909Validator
from linkml.generators.jsonschemagen import JsonSchemaGenerator

SCHEMA_DIR = Path(__file__).resolve().parents[1] / "src" / "iamprov" / "schema"
OUTPUT = SCHEMA_DIR / "iamprov.schema.json"


def generate() -> dict[str, Any]:
    generator = JsonSchemaGenerator(
        str(SCHEMA_DIR / "iamprov.yaml"),
        include_range_class_descendants=False,
        include_null=False,
    )
    model = generator.schemaview
    raw = json.loads(generator.serialize())
    # LinkML also emits compact dictionary variants with optional identifiers.
    # iamprov always stores complete records and uses only the enclosing key for local names.
    defs = {k: v for k, v in raw["$defs"].items() if not k.endswith("__identifier_optional")}
    formats = {"Timestamp": "date-time", "AbsolutePath": "absolute-path"}
    for name in model.all_classes():
        fields = defs[name].get("properties", {})
        for slot in model.class_induced_slots(name):
            if slot.key:
                del fields[slot.name]
                defs[name]["required"].remove(slot.name)
                continue
            if slot.range in formats:
                fields[slot.name]["format"] = formats[slot.range]
            if slot.range not in model.all_classes():
                continue
            key = model.get_identifier_slot(slot.range, use_key=True)
            if key is None:
                continue
            field = fields[slot.name]
            pattern = model.induced_type(key.range).pattern
            if slot.inlined and slot.multivalued and not slot.inlined_as_list:
                field["additionalProperties"] = {"$ref": f"#/$defs/{slot.range}"}
                if pattern:
                    field["propertyNames"] = {"pattern": pattern}
            elif not slot.inlined and pattern:
                # LinkML emits references as plain strings, even for constrained IDs.
                target = field["items"] if slot.multivalued else field
                target["pattern"] = pattern

    # Dispatch on kind so errors identify the failing child, even in nested collections.
    parameter = defs["Parameter"]
    del parameter["additionalProperties"]
    parameter["allOf"] = [
        {
            "if": {
                "properties": {"kind": {"const": model.induced_slot("kind", child).equals_string}}
            },
            "then": {"$ref": f"#/$defs/{child}"},
        }
        for child in sorted(model.class_children("Parameter"))
    ]

    schema = {
        "$schema": raw["$schema"],
        "$id": raw["$id"],
        "version": raw["version"],
        "$ref": "#/$defs/Provenance",
        "$defs": defs,
    }
    Draft201909Validator.check_schema(schema)
    return schema


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--check", action="store_true", help="Fail if the packaged schema is stale."
    )
    args = parser.parse_args()
    content = (json.dumps(generate(), indent=2, ensure_ascii=False, sort_keys=True) + "\n").encode()
    if args.check:
        if not OUTPUT.is_file() or OUTPUT.read_bytes() != content:
            raise SystemExit(
                "Stale schema. Run uv run --locked --group schema python scripts/generate_schema.py"
            )
    else:
        OUTPUT.write_bytes(content)


if __name__ == "__main__":
    main()
