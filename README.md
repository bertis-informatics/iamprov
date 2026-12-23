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
