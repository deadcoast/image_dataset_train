# Immutable configuration and reproducible preparation

Validated configuration keeps its nested caption rules immutable. Tag lists,
forced phrases and subset-rule collections are stored as tuples. Per-tag
thresholds use a read-only mapping over a private copy. Editing an input list,
dictionary or nested rule after construction cannot change the validated settings.

This protects preparation checkpoints and caption identities from changes through
shared references. Existing TOML syntax, validation, tag order, duplicate values
and caption normalization remain supported. Saved JSON continues to contain
ordinary arrays and objects, with the same deterministic rule/settings hashes.

## Constructing and changing settings

Construct settings from normal Python lists and dictionaries or load the existing
TOML configuration. To change a validated settings value, construct a new one or
use `dataclasses.replace`; its constructor validation runs again. Existing settings
remain unchanged if construction fails. Compose those settings into a new `Config`
when changing the complete preparation configuration.
`Config` requires its validation, tagging, caption and export sections to be their
corresponding settings objects. Raw tables still enter through the TOML or saved-job
readers, which construct and validate those objects.

```python
from dataclasses import replace
from image_dataset_train.config import CaptionConfig, config_values

original = CaptionConfig(force_tags=["painted portrait"])
changed = replace(original, force_tags=["charcoal portrait"])
saved = config_values(changed)
```

`config_values` returns a detached dictionary/list tree for explicit serialization.
Paths remain `Path` values until the owning serializer converts them. The
preparation, tagging and saved-caption readers use this boundary to preserve their
existing artifact formats. Mutating the returned tree does not mutate the source
configuration. Use this helper instead of `dataclasses.asdict` for configuration
objects containing read-only mappings.

## Scope

This is ordinary Python API immutability, not protection against deliberate
reflection or `object.__setattr__`. It does not change dataset membership,
threshold policy, saved review attribution or human acceptance. Historical valid
jobs and caption rules retain their recorded interpretation; no data migration,
model download or inference is required to read them.
