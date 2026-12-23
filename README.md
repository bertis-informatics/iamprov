# iamprov

Python package for recording and validating provenance in AnnData and MuData workflows.
The package is in early development. The recording and validation APIs are still under design.

## Development

Use Python 3.12 and [uv](https://docs.astral.sh/uv/). Run the following commands from
the repository root. The default environment includes an editable installation of
iamprov, AnnData and the development tools.

```sh
uv sync --locked
uv run --locked python -c "import iamprov; print(iamprov.__version__)"
```

For work on both dataset adapters and the LinkML schema, install the `mudata` extra
and the `schema` development group together.

```sh
uv sync --locked --extra mudata --group schema
```

Use just `--extra mudata` for MuData support or `--group schema` for LinkML tooling.
The `docs` and `benchmark` groups are also optional.

## Provenance schema

[iamprov.yaml](src/iamprov/schema/iamprov.yaml) is the LinkML entry point for a
decoded history. Its version follows the package's major and minor components.
The [example](tests/fixtures/provenance.json) shows a file reader returning an
AnnData object followed by two in-place calls to the same normalization function.
Data hashing is disabled, so both updates reuse the previous state with
`unverified` continuity. Follow `head` to find the last output.

Check the schema modules, the example and the model tests with Python 3.12.
These commands use the optional `schema` group and require no MuData installation.

```sh
uv run --locked --group schema linkml validate src/iamprov/schema/*.yaml
uv run --locked --group schema linkml validate -s src/iamprov/schema/iamprov.yaml tests/fixtures/provenance.json
uv run --locked --group schema pytest tests/test_schema.py
```

The tests generate JSON Schema in memory with parameter subclasses enabled and
implicit nulls disabled. They read JSON directly because the LinkML CLI may drop
empty maps or literal nulls. See the [validation notes](docs/schema.md) for the
checks that require additional validation.

## Checks

```sh
uv run --locked pytest
uv run --locked ruff check .
uv run --locked ruff format --check .
uv run --locked mypy
```

## Build

Build the source distribution and wheel in `dist/`. With a single wheel in that
directory, run the package checks against it in an isolated environment.

```sh
uv build
uv run --isolated --no-project --with dist/iamprov-*.whl --with pytest pytest tests/test_package.py
```

To install directly from a local checkout with pip, use `pip install .` or
`pip install '.[mudata]'`.
