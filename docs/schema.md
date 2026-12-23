# Reading a provenance history

The [LinkML schema](../src/iamprov/schema/iamprov.yaml) describes decoded records.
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

| LinkML declaration | Decoded representation |
| --- | --- |
| `identifier: true` on a record's `id` | Keep the ID both as the collection key and inside the record. |
| `inlined: false` on a reference | Store the referenced record's ID. For example, `head` is an Entity ID. |
| `key: true` on an embedded object | Use the local key once, in the surrounding map. Keep the value as an object even when it has only one field. |
| `ParameterMap.extra_slots` | Each string key names a parameter. List children use their positions. Neither needs an ID. |

For example, `mutated` stores `{"adata": {"entity_id": "…"}}`. The name
`adata` identifies the argument within one call. The Entity ID identifies the
resulting state within the history.

The `parameters`, `packages` and `thread` maps are required even when empty.
Omit unavailable optional fields. A literal parameter always has a `value`,
which may be JSON null. Treat all nested data inside a literal as opaque.
Only descend into parameters with `kind: collection` when looking for input states.

## Serialization

`encode_history` returns a new dictionary with the original `head` and
`schema_version` strings. Each collection maps IDs to JSON strings.
`decode_history` returns decoded dictionaries. `decode_record(stored, collection, record_id)`
looks up a single record and leaves all other entries unread. Missing collections
and IDs raise `KeyError`. Invalid JSON or a non-object record raises `ValueError`
with the collection and ID.

The codec accepts already represented JSON data. It rejects non-string dictionary
keys, tuples and non-finite numbers to avoid losing information. Neither encoding
nor decoding generates IDs, computes digests or validates the full structure.

## Validation boundaries

The LinkML model defines fields, types, cardinalities and conditional presence.
The [generator](../scripts/generate_schema.py) converts the model to JSON Schema
Draft 2019-09 for use by the installed package. In LinkML
1.12.1, declaring map cardinalities in `slot_usage` keeps presence checks on
`modalities`, `mutated` and `values` from imposing an array type on these maps.

The generator requires internal record IDs, restricts the syntax of references
and map keys, and excludes compact forms or repeated keys in embedded objects.
It selects the parameter subclass by `kind`, including inside collections.

`validate_structure` checks a decoded history against the packaged schema.
It also checks JSON compatibility, finite numbers, calendar timestamps and
absolute POSIX or Windows paths without opening any source files. It returns
`None` on success and raises `ValueError` with a path on failure. The tests read
JSON directly to preserve empty maps and explicit nulls that the LinkML CLI
may drop.

Two checks remain outside structural validation.
- **References and lineage.** Match collection keys to internal IDs and resolve
  each reference in the correct collection, including nested entity parameters.
  Check output uniqueness, producing calls, the head and cycles separately.
  A `mismatch_entity_id` is a comparison and creates no derivation edge.
- **Content verification.** Validate digest length against its data policy and
  recompute metadata or data digests separately. A structurally valid history
  cannot establish that the current dataset still matches its recorded state.
