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
