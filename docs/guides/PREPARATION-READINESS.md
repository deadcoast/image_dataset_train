# Check a directory before preparation

Use the same preparation command with `--dryrun` to inspect its inputs and show
the next commands:

```powershell
dataset prepare 'D:\images\collection' --workspace 'D:\datasets\collection' --dryrun
```

For a directory whose existing captions should supply the dataset:

```powershell
dataset prepare 'D:\images\collection' --workspace 'D:\datasets\collection' --captions existing --offline --dryrun
```

Preview reads the selected source, relevant saved reviews, local model artifacts
and destination metadata. It creates no job, registration, log, cache, directory
or access-test file, and performs no download, inference or repair. Custom paths
and settings from `--config` are respected alongside the normal command overrides.

## Read the result

- **No known blocker:** the inspected prerequisites have no known blocker.
- **Action needed:** a concrete prerequisite blocks this request, such as a
  missing offline model, damaged model artifacts, an obstructed destination or
  an explicitly included image without a usable caption.
- **Unknown:** a required observation could not be established. The result names
  the affected path or evidence instead of treating it as missing or valid.

Warnings can accompany any result. A missing model in online mode is a download
requirement. In offline mode it is a blocker. A locally verified bundle means its
identity, metadata, labels and recorded hashes agree; preview does not initialize
the model or check whether the selected device can run it. Existing-caption mode
does not require model assets.

Caption findings follow preparation's existing inclusion policy. An unreviewed
image with no usable caption can be excluded while other images remain usable.
An explicit saved include with an unavailable caption needs attention. Saved
excludes need no caption, and current source-bound caption overrides are honored.
Missing sidecars in model mode normally require caption generation. The eventual
generated text, duplicate/group decisions and final export remain later checks.

Existing workspace metadata is checked against the selected source and settings.
A matching job is useful evidence, but its stage artifacts and resume eligibility
are still verified during execution. Preview never silently adds `--new`.

## Storage and destinations

The report separates measured source-image bytes, the three selected local model
artifacts, a one-copy image reference and unknown working/output requirements.
The copy reference is an estimate component, not a total requirement or a safe
upper bound. Final export size depends on exclusions, conversion and metadata.

Destination roles retain their individual paths and access needs. Shared verified
volumes have one free-space observation, so their capacity is not counted twice.
Missing roots are inspected through an existing ancestor without creating them.
Unknown volume or permission evidence stays unknown. Write-access observations
are advisory, particularly for Windows ACLs; execution checks the actual writes.

## Run the next command

Preview provides commands to repeat the check and execute the same request. Paths
with spaces, apostrophes and Unicode use the appropriate shell quoting. Options,
configuration paths, offline mode and explicit `--new` intent are preserved.
When an offline model is missing, a separately labeled online alternative may be
shown; choosing it allows normal preparation to download and run the model.

Add `--json` for the original preview fields plus a versioned `readiness` object.
Its command items contain authoritative `argv` tokens and separate `powershell`
and `posix` renderings. A successful inspection exits **0**, including a preview
that identifies blockers. Invalid arguments or a failed mandatory source
inspection exit **2**. Programs should inspect `readiness.status` and `findings`.

The Python `preview_preparation` API accepts explicit workspace and preparation
options. Arbitrary in-memory configurations have no exact CLI representation,
so the service reports commands unavailable; the CLI supplies commands from its
actual parsed request.

Every observation is a snapshot. Preparation revalidates sources, models, saved
state and outputs when it runs. Human dataset acceptance remains separate.

Continue with [directory preparation](PREPARATION.md),
[recovery](RECOVERY.md) or [configuration](IMMUTABLE-CONFIGURATION.md).
