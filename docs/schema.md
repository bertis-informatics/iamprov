# Reading a provenance history

The [LinkML schema](../src/iamprov/schema/iamprov.yaml) describes provenance records.
Each history has a schema version, one head and five nonempty collections. In the
[example](../tests/fixtures/provenance.json), the two calls to `normalize` share a
Function, Environment and Runtime. Each call has its own Activity and output Entity.

The example uses fictional data and a sample package inventory. The custom
Function's source digest covers the following text, including the final LF.

```python
@pv.activity(cv="MS:1001484", mutates=["adata"])
@pv.parameter("method", value_cv={"quantile": "MS:1001863", "vsn": "MS:1002211"})
def normalize(adata, method):
    adata.X = transform(adata.X, method)
```

## Records and keys

| LinkML declaration | Representation |
| --- | --- |
| `identifier: true` on a record's `id` | The collection key identifies the record. The internal `id` may be omitted. |
| `inlined: false` on a reference | Store the referenced record's ID. For example, `head` is an Entity ID. |
| `key: true` on an embedded object | A local key identifies the entry within its map. LinkML allows a compact value for some one-field objects. |
| `ParameterMap.extra_slots` | Each string key names a parameter. List children use their positions. Neither needs an ID. |

For example, `mutated` accepts both `{"adata": {"entity_id": "E2"}}` and
`{"adata": "E2"}`. In both forms, `adata` names the argument and `E2` refers
to its state after the call.

The `parameters`, `packages` and `thread` maps are required even when empty.
Omit unavailable optional fields. A literal parameter always has a `value`,
which may be JSON null. Treat all nested data inside a literal as opaque.
Only descend into parameters with `kind: collection` when looking for input states.

## Metadata IDs

Function, Environment and Runtime records use the same [metadata digest rules](https://github.com/bertis-informatics/iamprov/issues/11#user-content-iamprov-metadata)
even when data hashing is disabled. Pass a normalized record to
`iamprov._digest.metadata_digest()` to compute its ID. The helper excludes only
the top-level `id`, sorts object keys recursively and hashes compact UTF-8 JSON
with SHA-256. Each record builder determines which fields to include and how
to order lists before calling the helper.

## Converting bound arguments

The decorator binds the arguments of the outermost call, resolves each input
dataset once and converts the bound arguments to a dictionary for
`Activity.parameters`. You can inspect the result with the internal functions
below.

```python
from inspect import signature

from anndata import AnnData

from iamprov._activity import _bind_arguments
from iamprov._dataset import iter_datasets
from iamprov._lineage import resolve_input_entities
from iamprov._parameter import serialize_parameters


def normalize(adata, method="quantile"): ...


adata = AnnData(shape=(3, 4))
arguments = _bind_arguments(signature(normalize), adata)
entities, references = resolve_input_entities(iter_datasets(arguments))
parameters = serialize_parameters(arguments, entities=references)
print(parameters)
```

The decorator currently supplies no prior heads, so each distinct dataset
starts with `initial` continuity. To reuse an existing head, pass
`prior_heads={id(adata): head}` to `resolve_input_entities()`. With hashing
disabled, this gives the input `unverified` continuity. Python object IDs are
lookup keys for this call only. Repeated roles share the same entity ID and
continuity, including inside collections. A missing reference in
`serialize_parameters()` raises `ValueError` with the argument path.

In literals and collections, string keys keep their text and integer keys
become decimal strings. For example, `{1: adata}` records the entity under
`"1"`. If two keys such as `1` and `"1"` map to the same name, the decorator
raises `ValueError` before calling the function. Other key types, including
`bool`, produce a `non_string_keys` summary for ordinary dictionaries. A
collection with unsupported keys raises `ValueError` to preserve input lineage.

Pass `files` to `serialize_parameters()` by argument name and `hashes` by path.
The wrapped function and hash paths use the original keys. For example, use
`("inputs", 2)` for a summary under the integer key `2`.
A path string stays a literal unless declared in `files`. Omitted hash results
default to `{"status": "disabled"}`.

The [conversion rules](https://github.com/bertis-informatics/iamprov/issues/10#user-content-iamprov-serialization)
limit each eligible literal to 10 KiB of compact UTF-8 JSON. The converter
measures the value alone and keeps the result as Python data. Once the value
is known to exceed the limit, conversion stops with `size_limit_exceeded`.
For example, in `[np.zeros(5120), np.inf]` the array alone exceeds the limit.
Reversing the order gives `non_json_serializable` because conversion reaches
the infinity first.

## Creating an Activity

After a successful outermost call, the internal `create_activity()` helper
combines the parameter map from `serialize_parameters()` with the roles from
`resolve_output_entities()`. Supply the Function, Environment and Runtime IDs,
UTC timestamps and independently measured execution duration. Each call with
outputs gets a fresh UUIDv4. With data hashing disabled, `hash_duration_seconds`
is `0.0`. The helper returns `None` when there are no output roles.

The decorator does not yet collect these metadata IDs or store Activity records.

## Validation and limitations

The LinkML model defines fields, types, cardinalities and conditional presence.
The [generator](../scripts/generate_schema.py) converts the model to JSON Schema
Draft 2019-09 for use by the installed package. In LinkML
1.12.1, declaring map cardinalities in `slot_usage` keeps presence checks on
`modalities`, `mutated` and `values` from imposing an array type on these maps.

The package ships the generator's output unchanged. `validate_structure` checks
JSON compatibility and applies that schema. It returns `None` on success and
raises `ValueError` with a path on failure.

- **IDs and references.** Explicit record IDs must match their UUIDv4 or SHA-256
  patterns. Map keys and references such as `head` and `function_id` are strings.
  The schema does not compare IDs with keys, resolve references or check lineage.
- **Parameters.** LinkML generates `anyOf` for the six parameter classes.
  Each class constrains its own `kind`. If several alternatives fail, the error
  may point to the enclosing parameter.
- **Timestamps.** The UTC pattern requires six fractional digits. Impossible
  calendar dates and times can still match.
- **Paths.** The schema accepts any string for `AbsolutePath`, including relative
  paths. The recorder is responsible for supplying absolute source paths.
- **Content.** Structural validation does not compute digests or establish that
  the current dataset still matches its recorded state.
