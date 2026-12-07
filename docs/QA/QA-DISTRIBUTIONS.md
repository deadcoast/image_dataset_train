# Inspect image geometry and caption lengths

Open **Snapshot report → Image geometry and caption lengths** in a new QA report.
Choose all snapshot occurrences, included images, the train or validation split,
or the selected pilot. These populations overlap; their totals must not be added.
Exact-byte aliases count as separate source-path occurrences. The distinct source
hash count is shown separately and does not replace the measurement denominator.

Create a report through the existing command:

```powershell
dataset qa --run '.\data\exports\<export-id>' --json
dataset review-ui --run '.\data\runs\<qa-id>'
```

The same measurements appear in the saved `report.html` and in the JSON summary.
Group reports are also supported; supply their normal configuration and caption
run when needed. No new model inference or extra image decoding is introduced by
distribution aggregation.

## Read the measurements

| Measurement | Meaning |
| --- | --- |
| Short and long side | The smaller and larger recorded dimension, in pixels. |
| Pixel area | Recorded width multiplied by height, in square pixels. |
| Aspect ratio | Width divided by height: below one is portrait, above one is landscape. |
| Caption characters | Unicode code points in the normalized effective caption; these are not bytes, visible glyphs or model tokens. |
| Caption words | Nonempty whitespace-separated pieces, using Python's `str.split()`; punctuation remains attached. |

Group QA uses the EXIF-oriented source-display dimensions already captured for
its preview. Export QA uses the published image's dimensions. Both are measured
before thumbnail scaling. The report states which input it describes; it does
not mix original and published-image measurements or refresh them from live media.

Every metric shows available, unavailable and invalid counts. They sum to that
population's occurrence count. Statistics and bins use **available observations
only**. An observed empty caption contributes zero characters and words and is
counted explicitly; it still fails the existing training-caption requirement.
A missing or failed observation contributes no length, rather than a guessed zero.
Missing or invalid geometry does not discard an independently available caption.

The median is the middle sorted value, or the mean of the two middle values for
an even count. P95 uses nearest rank: the `ceil(0.95 × available)`th sorted value.
An empty measurement population has no minimum, median, P95 or maximum.

Expandable details show fixed bins. Each range includes its lower endpoint and
excludes its upper endpoint; the last range has no upper limit. Bin counts sum to
the available count. Integer measurements are limited to exact browser-safe
integers; ratios and fractional medians use finite binary64 values.

## Open an example without losing your place

Each metric lists up to five smallest and five largest recorded examples, ordered
by value and then source path and image identity. These are descriptive extremes,
not automatically defective images or statistical outlier judgments. The limit
is explicit, and the examples do not enumerate every matching occurrence.

Open an example to inspect it in the existing image view. The temporary queue
preserves your ordinary filters and saved browsing preferences. Use its return
button to restore your previous image and view. Unsaved corrections, judgments
or workflow edits keep navigation locked until you save or reload the edited form.
Opening examples does not save a review, change a caption or choose a new split.

## Saved evidence and older reports

New summaries bind the selected input identity, recorded entry measurements,
population membership and exact example identities. Reading a saved report checks
supported summaries against their saved entries without reopening source media.
Capturing input control and metadata artifacts uses the existing 64 MiB limit
per artifact; this is separate from the configured image file and decode limits.
The report remains usable with original media offline; this does not establish
that the current source directory is ready for a new export.

Older reports without these summaries show measurements as unavailable. An
unsupported future summary is also unavailable to this viewer. Neither path
reconstructs measurements in the browser. Create a new QA report when fresh
observations are needed; existing reports remain intact.

Geometry and caption length describe dataset composition. They do not establish
caption accuracy, training quality or human acceptance.
