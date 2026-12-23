### Changed

- \[SDK\] String enum values, such as `models.ShapeType("rectangle")`, are now strings.
  They can be compared with plain strings, used as dictionary keys, and serialized to JSON
  (<https://github.com/cvat-ai/cvat/pull/10594>)

- \[SDK\] String enum values are now immutable: assigning to `value` raises an error.
  To change an enum field of a model, assign to the field itself, e.g. `shape.type = "mask"`
  (<https://github.com/cvat-ai/cvat/pull/10594>)

### Removed

- \[SDK\] String enum classes no longer inherit from `ModelSimple` and no longer have
  the `get()` and `to_str()` methods, access by key (`enum["value"]`), and constructor arguments
  starting with an underscore, such as `_check_type`.
  Enum values pickled with previous SDK versions cannot be loaded
  (<https://github.com/cvat-ai/cvat/pull/10594>)
