# Understand preparation progress

Preparation and resume now report measured work as it happens:

```powershell
dataset prepare 'D:\Images' --captions existing --workspace 'D:\Prepared'
dataset resume 'D:\Prepared'
```

Progress goes to standard error. The final result stays on standard output, so
`--json` still produces one JSON document. Status and dry-run commands remain
read-only observations and do not execute preparation to produce progress.

## Read the units

- **Inventory files** include images, captions and other discovered entries.
  The total is unknown while the directory is being scanned.
- **Similarity images** distinguish inspected inputs from successful hashes.
  Produced candidate pairs are counted separately.
- **Tagging** distinguishes verified image occurrences, cached scores, inference
  and duplicate score reuse. Cached and inferred counts refer to unique image
  contents; they must not be added to occurrence counts as if all were new images.
  Inference counts successful model results before cache publication. If a cache
  write then fails, this live count can exceed the number of persisted scores;
  resume measures its own cached and inferred work separately.
- **Export pairs** count an image and caption after both have been written.
  Payload bytes measure successfully written image/caption contents, including
  conversions. They exclude other snapshot files, allocation overhead and unknown
  partial writes. Bytes can advance before a complete pair exists.

Unknown totals stay unknown. Groups, policy, model setup and QA may remain
indeterminate until their checked output is available. Progress does not estimate
time remaining or turn a count into a percentage without a measured total.

Small and empty operations still emit initial and terminal observations. The
terminal display combines rapid intermediate updates while preserving the first
changed count and the final observed counts.

## Completion and recovery

Finishing a work loop is separate from publishing and verifying its output. A
stage is reported complete only after its durable checkpoint succeeds. A job that
needs review, fails or is cancelled is not reported as fully prepared.

Resume identifies verified reused output and recovered published output. Those
events describe receipt verification, not newly processed images or copied bytes.
Fresh attempts begin their own counters; retained earlier work is not added again.
Existing recovery guidance and exact job selection remain authoritative.

## Observe progress from Python

```python
from image_dataset_train.preparation import prepare_directory

events = []
result = prepare_directory(
    config,
    workspace,
    captions="existing",
    progress=lambda message: None,
    on_progress=events.append,
)
```

`resume_preparation` accepts the same optional `on_progress` callback. Existing
string callbacks remain compatible; inventory's existing integer callback remains
an integer callback. Structured observations do not parse those messages.

Events have `schema_version`, an invocation ID and increasing sequence, job and
attempt identity, stage, scope, event, disposition, metric, unit, completed count
and optional total. Scopes separate preparation, stage checkpoints and measured
work. Message events retain provider, fallback and model-fetch notices with null
measurement fields. Events are detached values; changing a received event does
not change the job or later events.

Observers are best-effort: a regular exception disables that structured observer
for the invocation without failing preparation. `KeyboardInterrupt` still
requests cancellation. A notification after durable completion cannot rewrite
that completed job as failed or cancelled. Progress is a live observation, not a
durable receipt or human acceptance record.

Continue with [preparation readiness](PREPARATION-READINESS.md),
[recovery](RECOVERY.md) or [storage inventory](STORAGE-INVENTORY.md).
