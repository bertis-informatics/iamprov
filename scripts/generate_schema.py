"""Generate the runtime schema from the LinkML model without importing iamprov."""

import argparse
from pathlib import Path

from linkml.generators.jsonschemagen import JsonSchemaGenerator

SCHEMA_DIR = Path(__file__).resolve().parents[1] / "src" / "iamprov" / "schema"
OUTPUT = SCHEMA_DIR / "iamprov.schema.json"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--check", action="store_true", help="Fail if the packaged schema is stale."
    )
    args = parser.parse_args()
    generator = JsonSchemaGenerator(
        str(SCHEMA_DIR / "iamprov.yaml"),
        include_range_class_descendants=True,
        include_null=False,
        indent=2,
    )
    content = generator.serialize().encode("utf-8")
    if args.check:
        if not OUTPUT.is_file() or OUTPUT.read_bytes() != content:
            raise SystemExit(
                "Stale schema. Run uv run --locked --group schema python scripts/generate_schema.py"
            )
    else:
        OUTPUT.write_bytes(content)


if __name__ == "__main__":
    main()
