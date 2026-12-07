# Compare the recorded context of two dataset snapshots

Use the existing comparison command to distinguish changed images or captions
from changed processing context:

```powershell
dataset snapshot-compare --before '.\exports\first' --after '.\exports\second'
dataset snapshot-compare --before '.\exports\first' --after '.\exports\second' --output '.\comparisons' --json
```

Select two group snapshots or two exports from the same recorded source. The
default command is read-only and needs no configuration. `--output` publishes a
new portable receipt. Alternatively, `--publish --config <file>` uses the
configuration's runs directory; it does not supply comparison semantics.
Differences are successful results, with exit code zero.

## Read the two kinds of change

The existing occurrence counters and `changed` flag describe recorded images,
captions, annotations, decisions, groups, splits and published media. A separate
`provenance` section describes the captured context. Identical occurrence counts
or caption text can coexist with changed model, rule or runtime evidence.

| Context | What is compared |
| --- | --- |
| Selected source occurrences | Sorted source-path and image-hash membership, including aliases. |
| Selected source contents | The distinct recorded source-image hashes. |
| Saved review revision | The recorded review revision number. |
| Saved review records | Canonical saved image and pair records, including stale or nonmember records, excluding revision/history and external run locations. |
| Selected caption model | Recorded model identity, revision and artifact hashes. |
| Recorded inference context | Recorded runtime versions, providers/options, preprocessing, device/fallback and batch size. |
| Saved caption rules | Complete supported rule metadata, default threshold and checked rule identity. |
| Snapshot publisher implementation | The validated recorded application version and payload identity that published the selected snapshot. |

Each row shows **equal**, **changed**, **unavailable** or **inapplicable**, with
evidence and reasons for each side. Missing or unsupported evidence cannot prove
equality or change. An explicitly selected dependency appearing or disappearing
can be a recorded change; a missing historical field is not proof of its absence.
There is no overall equivalent-processing, recommended-winner or quality verdict.

New invocation IDs, timestamps, measured durations and storage locations do not
alone change these semantic comparisons. Exact selected paths and metadata
checksums remain attached as evidence. Review revision and review-record changes
are separate: equal revision numbers do not establish equal saved records.

## Understand the scope and gaps

Source membership describes the selected snapshot, not a fresh audit of the
entire source directory. Export comparison verifies the exported payload during
capture; it does not reopen original source images or sidecars. Group comparisons
retain their existing saved-override scope and do not invent effective captions
or training splits.

Ordinary groups select no caption run, so their model/runtime/rule contexts are
inapplicable. A prepared group may record a caption dependency without archiving
its metadata; that context is unavailable and the external location is not
followed. Export context uses its archived caption metadata even when particular
images use sidecars or overrides. It describes the selected dependency, not a
claim that the model supplied every effective caption.

Recaptioning retains the recorded original inference context while changing
caption rules. A provider record does not prove new inference or physical GPU
execution. Publisher implementation is a separate context. Caption-rule checks
validate recorded structure, defaults and digest without inventing the original
label vocabulary; existing label-aware consumers retain their vocabulary checks.
The command shows the effective general threshold separately from the recorded
rule override and saved default. Incomplete evidence does not establish an
effective threshold.

## Keep comparisons portable

New comparison payloads use schema 2. Their receipt keeps the existing run
envelope with an explicit comparison version and archives the raw metadata and
manifests used to derive the result. Reading that receipt checks hashes and
reconstructs its normalized records and context without original inputs, current
configuration, source media, models or inference. No training images or model
weights are copied into the receipt.

Historical schema-1 receipts retain their original result and replay behavior.
They do not gain context from today's state. Missing historical context is
unavailable; malformed supported records are errors rather than guessed defaults.
Input metadata capture uses the existing 64 MiB limit per control artifact.

Receipt checks establish consistency of captured evidence, not external
authentication or fresh verification of unarchived training media. These
comparisons do not edit datasets, transfer acceptance or establish training quality.
