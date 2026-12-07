# Compare and choose a dataset split

`dataset split-preview` compares a small set of deterministic split choices before
you publish a new export. The default choice stays first. Each choice shows its
image-count and category objectives, coverage, recorded search work and limits.
The preview does not recommend a winner or establish dataset acceptance.

## From a prepared directory

Create a comparison file outside the source and saved job directories:

```powershell
dataset split-preview --workspace '.\prepared' --candidate 42 8 32 --output '.\split-options.json'
```

The three candidate values are **seed, search passes, and swap representatives
per side**. Repeat `--candidate` to compare additional choices. The saved job's
default seed and standard budget are included automatically. `--job` can select
one exact historical job; otherwise the preview resolves the current job.

The output supplies an export command for each saved choice. Run the command for
the choice you want. It includes the exact job, candidate identity and preview
file checksum. Selection creates a separate export; the saved preparation job,
its settings and its existing outputs remain intact. It does not change that
job's completion status.

The preview checks the owned policy checkpoint and saved configuration without
taking a workspace lock. Export rechecks this evidence and the source inventory
under the workspace lock. Changed selected evidence requires a new preview. A
newer current-job pointer alone does not invalidate an explicitly selected
historical job with unchanged ownership and evidence.

## From reviewed groups

```powershell
dataset split-preview --groups '.\runs\reviewed-groups' --config '.\pipeline.toml' --candidate 42 8 32 --output '.\split-options.json'
```

Use the generated command to select and export. The equivalent explicit form is:

```powershell
dataset export --groups '.\runs\reviewed-groups' --config '.\pipeline.toml' --split-preview '.\split-options.json' --candidate '<candidate ID>' --expected-preview-sha256 '<file SHA256>'
```

All three selection arguments are required together. The current base export and
validation settings must still match the preview. Selection adopts the chosen
seed and budget; any explicitly supplied export override must agree with that
choice. `--output` can choose a separate export destination.

## Bounds and evidence

- At most eight unique candidates, including the default. Extras have stable
  ordering by seed and budget; duplicate specifications do not repeat work.
- Each candidate allows 1–32 passes and 1–64 swap representatives per side.
- The comparison checks conservative aggregate limits before running search:
  two million candidate delta evaluations and 100 million reviewed-feature terms.
  These bound search work; initialization, sorting and filesystem reads are
  outside those counters. They do not guarantee elapsed time or memory use.
- Without `--output`, preview is read-only. An explicit output creates one new
  inspection file in an existing allowed directory and refuses to replace an
  existing file. `--json` provides structured output.

Preview checks frozen metadata, groups and annotations. It does not read original
images, sidecars, mutable review stores or model caches, and can run while source
media are offline. `source_revalidated: false` records that boundary. An actual
export still requires and validates its source images and captions.

The new export uses the selected saved assignments directly. It archives the
preview and selection evidence, allowing `dataset verify-export --run <export>`
to verify the result without the original preview or source directories. Older
exports retain their existing verification path. Content hashes bind the selected
bytes; they do not authenticate a producer or prove that a search was optimal.

See [split diagnostics](SPLIT-DIAGNOSTICS.md) for objective definitions and the
distinction between missing annotations, indivisible groups and search limits.
