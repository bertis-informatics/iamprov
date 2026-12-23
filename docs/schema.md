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

## Validation boundaries

The LinkML model defines fields, types, cardinalities and conditional presence.
The tests exercise the model using LinkML's JSON Schema generator. In LinkML
1.12.1, declaring map cardinalities in `slot_usage` keeps presence checks on
`modalities`, `mutated` and `values` from imposing an array type on these maps.

The generated schema alone does not enforce all requirements.

- **Decoded structure (#18).** Require internal record IDs even when LinkML
  accepts a key alone. Reject alternate compact forms, null map entries and
  repeated local keys inside embedded objects. Check reference syntax, normalized
  distribution keys, absolute source paths, valid timestamps and finite durations.
- **References and lineage.** Match collection keys to internal IDs and resolve
  each reference in the correct collection, including nested entity parameters.
  Check output uniqueness, producing calls, the head and cycles separately.
  A `mismatch_entity_id` is a comparison and creates no derivation edge.
- **Content verification.** Validate digest length against its data policy and
  recompute metadata or data digests separately. A structurally valid history
  cannot establish that the current dataset still matches its recorded state.
