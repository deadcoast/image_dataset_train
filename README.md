# Trainime

Train an SDXL LoRA from an image directory, or prepare a portable dataset for
another trainer. Source images and existing captions stay unchanged.

## Create an image

Open [train.cmd](train.cmd). A local run with a `create.json` profile opens
on **Create** with its chosen checkpoint and example scene. For any other
trained run, select it in **Training & history** and click **Create**.

1. Select a scene or write your own. The profile adds the character cues.
2. Click **Generate**. **Random** varies the seed. **Use shown** repeats the
   seed of the image on screen. Opening **History** restores a saved image.
3. **Fine detail** saves the standard render first, then uses the same LoRA
   to render at 1.5× resolution. Turn it off for a faster pass. **View** lets
   you compare the two versions or another saved result, including a draggable
   divider and synchronized detail views.

Images and settings stay in the run's `creations` folder, separate from
training inputs. An exact repeat can reopen a saved render without loading
the GPU. The Create renderer skips the optional pixel watermark and records
the generator in the saved settings. **Compare & advanced settings** opens
the original base-versus-LoRA and checkpoint tools.

## Ruth references

Open **Ruth references** to search the local copy by outfit, pose or detail.
The starting selection contains ten Morph B images from Extra Time, Blooming
Confidence, Rain Check and Side Pocket. Extra Time supplies the face and
forward step. The six T1 body references still await creator selection.
**Creator approved** narrows the list to approved looks. Self-reviewed
looks are available for visual comparison only.

- **Compare to sample** shows a saved example beside the reference. Load a
  different result from **History** to check it against the same reference.
- **Use in Create** fills an editable scene with that frame's hair, clothes
  and pose. Generation uses the prompt and the selected LoRA. The database
  image stays available for comparison.
- **Include look in training** adds or removes all its views. **Train on …**
  opens setup for a separate LoRA with the activation word `ruth-warbux`.
  The initial ten images default to 300 steps with face and outdoor walking
  previews every 100 steps. All selected views go into training. No views
  are automatically held out. The studio backgrounds get less weight.

The app reads its own copy under `data/characters/ruth`. **Refresh copy**
checks the sibling `ruth_warbux` folder on demand. For a fresh checkout,
run `python -B scripts/ruth_library.py "C:\github\ruth_warbux"` once before
opening Trainime. Import reads the selected manifests and verifies the PNGs.
It skips superseded rotations, drafts and other body types.

## Train from a folder

1. Double-click [train.cmd](train.cmd) on Windows. Open **Training & history**
   and choose **Train from a folder**.
2. Choose **Character**, **Style** or **Concept**. The prompt word defaults
   to a shared caption identifier or the LoRA name. **Advanced settings**
   lets you change the base model or step count.
3. If you want to make changes first, check **Review images and captions
   before training**. The review opens on flagged images when present.
   Edits and exclusions affect only this run's copies.
4. Click **Start training**. Trainime checks quality and duplicates, reuses
   existing captions and runs the tagger when captions are missing.
   Character training sets aside conflicting hair colors and repeated views,
   adds closer crops when full-body shots dominate and reduces the influence
   of repeated plain white backgrounds. Include different settings in your
   source images to teach the model more variety.
5. Open **Training previews** to see the same scenes at each checkpoint.
   **Quick run** is on by default in the launcher. It trains for up to 750
   steps at 768 px and evaluates the live samples without a second rendering
   pass. Turn it off for the longer run and automatic base-versus-checkpoint grid.
   When available, the character suggestion uses recurring tags from the
   local tagger. Check the face, hair and scene yourself before exporting.
6. Click **Export LoRA**, choose a checkpoint and save the file in ComfyUI's
   `models\loras` folder. Use the same base checkpoint and prompt word.

Dropping an image folder directly onto [train.cmd](train.cmd) starts training
immediately with the Character defaults.

### Improve a run without starting over

- **Refine dataset** copies the training images and captions from a completed
  run into a separate run. It skips scanning, automatic captioning, splitting
  and cropping. **Review a copy** pauses before training. In the review window,
  **Choose images** shows thumbnails and lets you filter by filename or caption.
  Removing an original removes its crops too. **Edit tags in bulk** changes
  whole comma-separated tags across included images.
- **Add full-body references** brings additional originals into the copy. Check
  their captions before training. For alternate hairstyles you can lower the
  weight of the top 18% of those images. This assumes a standing figure near
  the top of the frame.
- **Start from** defaults to the base model. Choosing an existing checkpoint
  starts a separate run with those LoRA weights and a fresh optimizer. The
  default is 180 additional steps. Step numbers in that run count new steps.
- **Compare with saved test** reuses the baseline checkpoint and base images
  from an earlier grid. Choose the new checkpoint, the test and the previous
  checkpoint. Select a single prompt and seed to retry a failure. Both use
  strength 1.0 and the saved prompts, seeds, model and generation settings.
  **View results** reopens saved grids without using the GPU.
- In **Compare → Show settings**, place the cursor on a scene and choose
  **Full-body presets**. **Medium pair** creates two rows with the same scene.
  Both request a small bust. Natural uses a straighter waist and slimmer legs.
  Soft adds fullness at the waist, hips and thighs. Walking uses a milder
  thigh cue to keep the side profile in range. Choose one build to change
  individual features, or **All five builds** to compare the full range.
  These are prompt cues. They cannot set anatomical measurements exactly.
  The five builds default to softer contours. The checkbox for muscle and
  bulk exclusions adds terms to the shared negative prompt when applied.
  **Walking** asks for the leading heel and trailing toes to meet the ground
  and adds a contact shadow. It offers six base-only steps for the entire
  grid. Check **Feet + floor** or **Torso + hips** to compare the same area
  on each image. Reopening a saved grid keeps its exact settings.
- When a LoRA keeps changing the pose, try **Advanced settings → Base-only
  steps**. With 6 of 28 steps the base model sets the initial composition,
  then the LoRA runs at your chosen strength for the remaining 22. Use 0 for
  the usual full-strength comparison. More base-only steps can weaken likeness.

**Training data** shows the images and captions used in a run. **Files &
tools** opens the training previews, weights and run folder. To reuse an
existing export, open **Prepared datasets** and choose **Train from export**.
The **Keep captions** preset preserves the original framing and captions.

The window uses Python 3.12 or later with Tk and the installed `dataset` CLI.
It finds runs in this project's `data\training` and Trainime's training folder.
Runs started in the window go into new folders under `data\training`.

## Compare a trained LoRA

Choose a saved comparison and click **View results** to open it without running
the GPU. For a new comparison, choose **Test one LoRA** for a before and after
pair or **Compare versions** for a grid. **Show settings** opens the controls
when viewing saved results.

1. Choose the final LoRA or an intermediate checkpoint. The base model comes
   from that run. Click its filename to locate a moved SDXL epsilon checkpoint.
2. Edit the prompt and use **Advanced settings** for the negative prompt.
   The starter prompt includes the run's
   trigger when available. Both sides receive exactly the same text.
3. Choose a seed, resolution, steps, guidance and LoRA weight. Leave the seed
   unchanged to compare strengths. **Generate pair** renders the base first,
   then applies the LoRA using a copy of the same initial noise.
4. Compare side by side, use **Slide divider**, or drag in **Actual size** to pan
   both originals together. **Esc** covers the prompts and images.

**Privacy.** Generation runs locally. Saving is on by default. **Open files**
shows the two full-resolution PNGs and `settings.json`, including both prompts,
under the selected run's `comparisons` folder. Uncheck **Save images and prompts
locally** before generating to keep a preview in memory. **Save pair** can
keep it later. Closing or replacing an unsaved preview discards it.

The launcher needs Pillow. Inference uses the local AI Toolkit Python environment,
an NVIDIA GPU and the cached SDXL base configuration and tokenizers. Set
`TRAINIME_INFERENCE_PYTHON` to use another compatible interpreter. Each pair
or grid loads the model once in a separate process that releases GPU memory on exit.

### Compare prompts, seeds, checkpoints and strengths

1. Click **Compare versions** and then **Change checkpoints & strength**.
   Select versions from this run or another run under the same training folder
   using the same base model. Strength 1.0 applies the full LoRA. Choose values
   between 0.01 and 2.0 to test weaker or stronger effects.
2. Enter one complete prompt per line and separate seeds with commas or spaces.
   **Edit list** gives you a larger editor and an optional field for adding tags
   to every prompt. **Apply set** puts the complete text back in the main editor.
   To test what the LoRA learned, first try the trigger without appearance tags.
   Then repeat the same scenes and seeds with the character traits included.
3. The **Generate** button shows the total image count. Each prompt and seed gets
   its own base image and the selected LoRA variants. The size, sampler, steps,
   CFG and negative prompt are shared. The noise sequence restarts from the same
   seed for each matched image. The limit is 64 LoRA images, plus the bases.
4. Choose **Inspect pair** and move through the tests to compare two versions
   with matched prompts and seeds. **Prompt details** shows the exact text and
   model. Use its copy buttons for the prompt, negative prompt and seed.
   **Tools** lets you load a reference, pin the left image or swap axes.
5. **Reuse right image** brings the selected version, prompt, seed, sampler,
   strength and its matching base image into **Base vs LoRA**.

Saved grids live in the run's `grids` folder. Each includes a labeled
`grid.png`, the full-resolution originals and `settings.json` with all prompts.
Uncheck **Save images and prompts locally** for an in-memory grid. Use
**Save grid** to keep it later. Local reference images stay out of the export.

New comparisons default to Euler a. Older history entries retain Euler.
An optional local `grids/starter.json` can supply editable defaults for one
training run. Its `prompts` and `seeds` arrays and `settings` object follow
the saved grid format, with a single `strength` in `settings`. The first
prompt and seed initialize Pair. Starter text is visible when Compare opens.

## Train from the command line

The Windows launcher defaults to the local MIVIM AI Toolkit installation and
`models\NoobAI-XL-v1.1.safetensors` in this checkout. To start immediately
with character preparation and previews, run the first command below.

```powershell
.\train.cmd 'D:\images\collection' --character --name character --trigger mycharacter --steps 2000
dataset train --run 'D:\datasets\export' --base-model 'D:\models\base.safetensors' --output 'D:\training\first-run'
```

Use `--preset style` or `--preset concept` in place of `--character` to train
other subjects. Add `--quick` for the short run, or use `--refine-run PATH`
instead of a source folder and preset to reuse the previous training pairs.
Add `--captions existing
--offline` to use existing captions and cached model components. The second
command takes a published export directory containing `train.toml`. It verifies
the export and copies only training pairs into the new run. Validation stays out
of training. Each run gets a separate folder and prints its final LoRA path.

Install the CLI with [install.cmd](install.cmd). Training also requires an
NVIDIA GPU with BF16 support, a local SDXL epsilon checkpoint and a working
[AI Toolkit](https://github.com/ostris/ai-toolkit) training environment. Use
`--toolkit PATH` for another installation containing `run.py` and `.venv`.
The installer does not download these training resources.

The default run trains a rank-16 LoRA for 2,000 steps, saving every 250 steps.
On Windows, look under `%LOCALAPPDATA%\trainime\training` or specify a new
`--output` folder. The final file is `weights\<name>\<name>.safetensors`.
The run's `training.json` preserves the settings for AI Toolkit.

## Prepare a dataset without training

```powershell
dataset prepare 'D:\images\collection' --workspace 'D:\datasets\collection'
```

The command inspects the collection, reuses or downloads the pinned local tagger,
preserves saved caption corrections, resolves technical eligibility and publishes
verified image/caption pairs. The default WD tagger is intended for anime-style
images. To prepare a collection using its existing captions without downloading
or running a model, add `--captions existing --offline`.

The result prints the export, SQLite catalog and QA report locations. Each nonempty
split also contains ImageFolder-compatible `metadata.jsonl`; the complete export
can move to another computer without its original source directory.

```powershell
dataset prepare 'D:\images\collection' --workspace 'D:\datasets\collection' --dryrun
dataset status 'D:\datasets\collection' --verify
dataset resume 'D:\datasets\collection'
```

Preview explains caption/model blockers, destination constraints and storage
evidence, then prints the exact next commands. It performs no writes, downloads
or inference. See [preparation readiness](docs/guides/PREPARATION-READINESS.md). Resume checks
saved stage inputs and outputs before reusing them. Saved review changes use
`resume --refresh-reviews`; changed source files or settings use a new `prepare
... --new` job. Earlier attempts and outputs remain available. Commands work
outside this checkout without a `config.toml`.

Automatic exclusions and conservative similarity split constraints carry their
policy reasons. They preserve every source file and remain separate from semantic
label judgments and human acceptance. Review conflicts produce a report and a
specific continuation command. See [directory preparation](docs/evidence/PREPARATION.md),
[catalog queries](docs/modules/DATASET-CATALOG.md) and [recovery](docs/modules/RECOVERY.md).

Preparation remembers the workspace in a local collection list. Find it later or
give an older workspace a convenient name:

```powershell
dataset collections
dataset collections add 'D:\datasets\collection' --name artwork
dataset status --collection artwork --verify
dataset runs --collection artwork --stage qa
```

The list only contains registered workspaces. Run records show their source,
stage and identity with commands for the selected report. Recovery status retains
failed and superseded attempts; generated resume commands name the expected job.
See [collection navigation](docs/COLLECTIONS.md).

Inspect models, caches, snapshots and recovery copies with `dataset storage`.
It reports measured and unknown storage, shared ownership and protected evidence
without changing files. Add `--collection artwork` to focus the output or
`--content-hashes` for a deeper content comparison. See
[storage inventory](docs/STORAGE-INVENTORY.md).

Preparation and resume report measured files, images, pairs and payload bytes on
stderr while keeping stdout JSON clean. Cached scores, inference and verified
reused outputs remain distinct. See [preparation progress](docs/PREPARATION-PROGRESS.md).

The reviewer offers copy controls for dataset paths and exact review/import
commands, with PowerShell and POSIX choices and a manual-copy fallback. Terminal
commands use the host shell. See [copy actions](docs/COPY-ACTIONS.md).

QA split coverage explains the saved balance objective, search stopping reason
and indivisible-group limits without changing assignments. See
[split diagnostics](docs/SPLIT-DIAGNOSTICS.md).

Use `dataset split-preview` to compare bounded seed/search choices, then explicitly
select one for a new export. Prepared directories use their saved job settings;
published exports keep their assignments. See [split candidates](docs/SPLIT-CANDIDATES.md).

New QA reports also summarize recorded image geometry and caption lengths, with
explicit missing observations and links to the smallest and largest examples.
Inspect them in **Snapshot report** without losing your image filters or draft
edits. See [QA distributions](docs/QA-DISTRIBUTIONS.md).

To find retained caption backups and repair history:

```powershell
dataset recovery --source 'D:\images\collection'
dataset recovery show <full-receipt-id>
```

The [recovery browser](docs/RECOVERY-BROWSER.md) shows affected paths and exact
continuation commands. Listing works with source images offline and keeps saved
history separate from current integrity. Caption restore checks the selected
receipt before writing; collision retry retains its existing source-wide scope.

## Review and compare prepared datasets

Freeze representative membership before judging model labels, preserve assistant
or human attribution, and inspect effective captions against their exported images.
The [label reviewer](docs/LABEL-EVALUATION.md) supports a reproducible probability
sample of all source content, including images excluded from training. The
[QA reviewer](docs/QA.md) records caption judgments separately from model predictions.
Its [caption comparison](docs/CAPTION-COMPARISON.md) shows the saved override,
sidecar and pinned draft together, with the effective keep/replace/clear outcome
before a correction is saved.
Use [draft rule explanations](docs/CAPTION-EXPLANATIONS.md) to see why a tag was
selected or omitted, inspect subset predicates and trace forced phrases from saved
scores without rerunning inference.
The [recovery controls](docs/REVIEWER-RECOVERY.md) explain empty queues and retry
unavailable previews or saved form reads while preserving unrelated unsaved work.
[Saved browsing](docs/REVIEW-PREFERENCES.md) restores image filters and image/pair
positions when you reopen the same report, and keeps named filter views.
[Full-resolution pair inspection](docs/PAIR-INSPECTION.md) adds fit/100%, zoom,
pan and optional synchronized views while preserving relationship drafts.
[Qualification navigation](docs/QUALIFICATION-NAVIGATION.md) opens the exact
outstanding pilot images, trainer receipts and saved snapshot changes.
[Pair keyboard review](docs/PAIR-REVIEW.md) adds guarded navigation and save-and-next,
with explicit conflict and queue-reload recovery.
[Relationship conflict explanations](docs/RELATIONSHIP-CONFLICTS.md) show the exact
connecting path and let you inspect saved judgments before making a correction.
[Judgment integrity](docs/REVIEW-INTEGRITY.md) keeps persisted state, history and
attribution consistent. Label shortcuts obey the same eligibility checks as Save;
unavailable images can be retried without losing edits.
[Model selection and saved rules](.agents/MODEL-RULE-CONTRACT.md) bind configured
inference to the requested bundle and interpret saved scores using their checked
recorded thresholds, with explicit mismatch and historical-evidence recovery.
[Artifact snapshot checks](docs/ARTIFACT-SNAPSHOTS.md) keep catalog results and
trainer status tied to verified bytes, with recovery after detected changes.
The [publication recovery guide](docs/PUBLICATION-RECOVERY.md) covers reconnecting
after a failed status check while preserving settings and durable job outputs.

After saving corrections and publishing an updated export, compare the exact inputs:

```powershell
dataset snapshot-compare --before 'D:\datasets\old-export' --after 'D:\datasets\new-export'
```

The verified report shows caption edits, membership, grouping and split changes.
See [snapshot comparison](docs/SNAPSHOT-COMPARISON.md) to retain a portable receipt.
Comparisons also separate recorded source, review, model, inference, caption-rule
and publisher context from occurrence changes. Missing historical evidence stays
unavailable. See [rerun comparability](docs/RERUN-COMPARABILITY.md).

## Source-side caption actions

**`trainime` is the directory-action workflow.** It tags missing source sidecars
or backs up and removes paired captions. The menu is:

```text
[1] Tag Image Directory
[2] Remove Tags
[3] Help
[0] Settings
```

Select an action, enter the image directory if one is not already set, and answer
`Preview only? --dryrun [y/N]:`. Enter applies the action; `y` previews it. There
are no model, threshold, batching, or export menus in this workflow.

- **Tag:** includes subfolders; writes missing `.txt` captions beside images and
  keeps existing captions. The model is downloaded automatically on first use.
- **Remove:** backs up and removes `.txt` captions paired with images, including
  manual captions. Unrelated text files and images remain. The result prints the
  backup directory, which mirrors the original caption paths.
- **Settings:** save a default directory or set a session directory. The session
  directory takes priority and disappears on exit. A path entered during an action
  is remembered for that session only. Blank clears a setting.
- **Help:** `3` shows keys and commands. `q` exits; Ctrl+C cancels an action and
  returns Home. Tab completes paths; quoted Explorer paths work.

**Install:** double-click [install.cmd](install.cmd), or run:

```powershell
.\install.cmd
```

The installer handles Python, dependencies, the `trainime` command, and PATH. It
checks imports and actual ONNX execution before completing installation. Open a
new terminal and run `trainime`; the installer also prints a direct launch command
for the current terminal. Running the installer again updates or repairs the app.

**If something breaks:**

```powershell
trainime doctor --fix
trainime logs
```

Doctor repairs missing dependencies, damaged application files, saved settings,
and model/score caches. Damaged settings and cache files are preserved in recovery.
If the command cannot start, run `install.cmd` again. Failed installs and operations
print a specific recovery action and the log path. See
[installation and recovery](docs/INSTALLATION.md). The
[durable JSON write contract](docs/DURABLE-JSON.md) explains how metadata,
review and settings writes preserve prior data and report retained temporary files.
Validated settings retain immutable nested rules; see
[configuration and reproducibility](docs/IMMUTABLE-CONFIGURATION.md) for changing
settings and preserving saved identities.

Direct commands use the same pipeline, with no prompts:

```powershell
trainime tag 'D:\images\anime' --dryrun
trainime tag 'D:\images\anime'
trainime remove 'D:\images\anime' --dryrun
trainime remove 'D:\images\anime'
```

Omit the path to use the saved default. `--dryrun` performs inspection only: no
model download, inference, caption changes, or report/cache writes. It reports
eligible files; it cannot predict the model's tags. To retag existing captions,
use Remove Tags, then Tag Image Directory.

**Apply detected repairs with `--fix`, or select a repair by number.**

```powershell
trainime tag 'D:\images\anime' --fix --dryrun
trainime tag 'D:\images\anime' --fix
trainime tag 'D:\images\anime' --fix 1
```

Bare `--fix` discovers and applies applicable registered repairs. Numbers such as
`1` or `001` select `tf001`; error codes such as `te001` select their mapped fixes.
Comma-separated or repeated selectors can choose multiple registered fixes.
Unknown numbers are rejected before changes. The menu offers the available fixes
only when an error occurs; no extra normal-path menus are added.

The current directory repair is `[tf001]` for same-stem collision `[te001]`.
It gives colliding images unique stems, then continues tagging. For example,
`art.jpg` and `art.png` become `art-jpg.jpg` and
`art-png.png`; occupied stems get a numeric suffix. Ambiguous captions are copied
and verified in recovery before leaving the image directory, then each renamed
image receives its own generated caption. Unambiguous manual captions stay intact.
For this error the conditional menu prompt is `Apply tf001? --fix [y/N]:`.

For renaming without tagging: `trainime fix 'D:\images\anime'`, or
`trainime doctor --path 'D:\images\anime' --fix tf001`. All accept `--dryrun`.
Completed repairs do nothing on repeat runs; interrupted repairs resume from
their saved plans. See [the repair contract](docs/TRAINIME.md#tagging-error-repairs).

A preview reports eligibility, not completed tagging:

```text
--dryrun found 166 images that can be serviced for tags.
170 images scanned   ·   166 eligible   ·   4 already tagged (kept)
No files changed. No tags generated.
```

`can` and eligible counts are green. Commands and navigation are cyan; skipped
items are amber and failures red. The preview prints the exact command to apply
the action. Narrow terminals use stacked counts; redirected output and `NO_COLOR`
remain readable without color.

Settings, models, score cache, reports, and removed captions live under
`%LOCALAPPDATA%\trainime` on Windows. `TRAINIME_HOME` overrides that directory.
The image directory must be separate from this application-data tree. The command
works outside this repository and does not depend on a local `config.toml`.

**Current implementation:** interactive workflows, inventory, validation, exact
duplicates, pHash pair proposals, durable human decisions and caption overrides,
related-image group snapshots, local WD tagging, score caching, caption regeneration,
and reports.
Group-aware training exports and independent snapshot verification are implemented.

## Two command workflows

`trainime` and `dataset` are separate interfaces with different outputs:

| Command | Purpose | Output and source effects |
| --- | --- | --- |
| `dataset prepare <directory>` | Prepare an image directory with useful defaults. | Preserves sources; publishes attributed preparation decisions, verified training pairs, a portable catalog and QA in a durable workspace. |
| `dataset train <directory> --base-model <checkpoint>` | Train an SDXL LoRA locally. | Writes private training pairs, configuration and weights. Use `--run <export>` instead of a directory to reuse a prepared dataset. |
| `dataset status <workspace>`, `dataset resume <workspace>` | Inspect or continue a preparation job. | `--verify` checks completed artifacts; `--verify-cache` loads the local model to check reusable scores without inference. Resume checks source identity and reuses verified stages. |
| `dataset catalog-info`, `dataset catalog-query` | Inspect and filter portable training metadata. | Reads checked catalog/metadata/provenance without requiring the original images. Full media checks remain `verify-export`. |
| `trainime tag <directory>` | Interactive or direct directory tagging. | Writes only missing `.txt` sidecars beside source images; existing captions are kept. Uses app data under `%LOCALAPPDATA%\trainime` on Windows. |
| `trainime remove <directory>` | Remove paired captions after backup. | Backs up and removes source `.txt` sidecars; images and unrelated files remain. |
| `dataset restore-captions --receipt <removal-report>` | Recover backed-up source captions. | Restores verified missing captions without overwriting newer files; preserves conflicts and records the attempt. Supports read-only preview. |
| `dataset scan` | Technical intake inventory. | Read-only; publishes an inventory under the configured `paths.runs`. |
| `dataset similarity --inventory <inventory-run>` | Find visually similar pair candidates. | Read-only; publishes `images.jsonl` and unreviewed `pairs.jsonl` under `paths.runs`. Pairs require explicit review and do not remove or group images. |
| `dataset similarity-evaluate --run <similarity-run>` | Measure thresholds against saved related/distinct judgments. | Writes an evaluation and replayable pair evidence under `paths.runs`; reads saved hashes without changing sources, reviews, or the proposal radius. |
| `dataset review --run <similarity-run>` | List pairs; use `--images` to list images. Save decisions with `--pair`, `--link`, or `--image`. | Reads by default. Edits persist under `paths.reviews`, bound to source paths and hashes; source images and captions remain unchanged. |
| `dataset review-history list\|show\|restore --collection <name>` | Inspect earlier image/pair edits and preview restoring a selected revision. | [Restore](docs/REVIEW-HISTORY.md) requires explicit apply with matching preview/revision guards; it appends history and leaves sources, exports and acceptance intact. |
| `dataset review-history changes --collection <name>` | Explain saved image/pair changes since the selected report. | [Snapshot changes](docs/REVIEW-CHANGES.md) validates captured history, separates net changes from history-only advancement and provides publication navigation without writing. |
| `dataset review-batch --collection <name> --images-file <selection.json> ...` | Preview explicit label, subset or inclusion changes for every selected image. | [Bulk review](.agents/BULK-REVIEW.md) applies one guarded atomic batch with actor/reason and per-image history; it preserves captions and published artifacts. |
| `dataset groups --run <similarity-run>` | Publish the current related-image groups and review state. | Writes a new snapshot under `paths.runs`, retaining every eligible occurrence and its decisions. Does not split, copy, or export images. |
| `dataset export --groups <groups-run>` | Split whole groups and select reviewed captions. | Copies included images and captions to a new verified snapshot under `paths.exports`; preserves source files. Optional `--captions <tagging-run>` supplies missing drafts. |
| `dataset verify-export --run <export-run>` | Recheck a published export. | Read-only; verifies pairs, hashes, membership, and split consistency without the source collection. |
| `dataset qa --run <groups-or-export-run>` | Inspect captions, content/rating distributions, top tags, provenance, and split coverage. | Writes a new local browser report, image previews, and reproducible pilot selection under `paths.runs`; `--json` prints the snapshot summary; source files and review state stay unchanged. |
| `dataset qa-list --run <qa-run>` | Filter and page through QA findings in the terminal. | Reads the saved report and prints commands for the matching review records. |
| `dataset review-ui --run <qa-run>` | Review images and related pairs, assess the pilot, and publish from a local browser. | Saves decisions and judgments under `paths.reviews`; publishes new groups/QA under `paths.runs` and verified exports under `paths.exports`; preserves source files. |
| `dataset assessment --run <qa-run>` | Inspect recorded pilot results. | Reads progress, critical-label errors, reviewer notes, and the explicit pilot conclusion. |
| `dataset label-pilot`, `label-ui`, `label-review`, `label-refresh`, `tag-evaluate` | Review critical labels and compare models. | Supports explicit frozen membership, image-first atomic judgments and optional model comparison; retains reviewer attribution, exposure history and group-disjoint evaluation. See [label evaluation](docs/LABEL-EVALUATION.md). |
| `dataset trainer-setup` | Prepare the pinned CPU dataset-loader runtime. | Downloads into `.cache/trainer`; keeps tagging dependencies separate. |
| `dataset trainer-check --run <export-run>` | Import pairs with the pinned sd-scripts loader. | Writes a qualification receipt under `paths.runs`; checks captions, repeats, buckets, and CPU tensors without model training. |
| `dataset trainer-status --run <export-run>` | Inspect the current import result and receipt history. | Reads export-bound receipts under `paths.runs`; the reviewer's Training import tab shows the same evidence and loader logs. |
| `dataset tag --inventory <inventory-run>` | Local WD inference. | Writes score vectors and caption drafts to a new run under `paths.runs`; source images and captions are not changed. |
| `dataset recaption --run <tagging-run>` | Reapply caption rules to saved scores. | Writes a new draft run; does not load the model or infer again. |

`dataset prepare` composes the technical stages below with an explicit automatic
preparation policy. Individual commands retain the stricter reviewed-export path:

```text
source images + existing captions
  -> dataset scan -> inventory
       |-> dataset similarity -> pair proposals
       |-> dataset tag -> scores + caption drafts -> dataset recaption

pair proposals -> dataset review -> dataset groups
caption drafts -> human inspection -> dataset review --image ... --caption ...
  -> dataset qa -> dataset review-ui -> image/pair corrections + pilot assessment
                                  -> Publish -> new groups + QA or verified export + QA
  -> dataset export -> verified train/validation pairs
  -> dataset train --run <export> --base-model <checkpoint> -> LoRA weights
  -> dataset qa -> inspect frozen export captions and split coverage
  -> dataset trainer-check -> CPU import receipt
```

The similarity command defaults to a maximum Hamming distance of 8 for its
64-bit pHash. This is a candidate-generation threshold, not a calibrated duplicate
rule. It applies a documented orientation, white-padding, grayscale, and resize
policy and records a stable pair ID, both source hashes, hash version, Pillow
version, and inventory hash. Each source is rechecked against its inventory hash
when read; stop external writers to the collection while a stage runs. Review the
image pairs before recording semantic grouping or near-duplicate exclusion decisions.
Automatic preparation can keep unresolved candidates in the same split without
asserting that they depict the same content.
Similarity and tagging each consume the inventory; neither consumes the other's
output. Exact-byte aliases remain in that inventory and are skipped during pHash
proposal generation. Reports and CLI summaries distinguish these aliases from
ineligible images. See [similarity commands and artifacts](docs/SIMILARITY.md).
Use [review commands](docs/REVIEW.md) to record related/distinct pairs, manually
link artwork missed by pHash, include/exclude images, and preserve caption overrides.
Review also supports explicit labels and one semantic subset per image. Export
balances these annotations across whole groups and reports rare/missing categories;
`--split-strategy size` retains image-count-only allocation.
Use [pilot QA](docs/QA.md) to navigate captions, annotations, groups, and split
coverage in a local browser report or the terminal before and after export.
Grouping joins exact-byte aliases and review-confirmed related pairs; it never
selects a keeper or deletes a variant. [Export](docs/EXPORT.md) applies manual
overrides, then source captions, then optional model drafts. It copies included
images into whole-group splits and writes separate Kohya configurations.
Pinned trainer import has generated-fixture CPU evidence; each export can receive
its own `trainer-check` receipt. Draft regeneration stays independent of review overrides.

- [PLAN.md](docs/PLAN.md): review of the rough notes, pipeline design, acceptance criteria.
- [docs/IDENTIFIED.md](docs/IDENTIFIED.md): current review findings and stable source IDs.
- [docs/SHELVED.md](docs/SHELVED.md): findings ordered by PLAN milestones; source for the next TODO tasks.
- [TODO.md](TODO.md): active unfinished requirements and acceptance work.
- [docs/COMPLETED.md](docs/COMPLETED.md): completed steps and dated verification evidence.
- [docs/TAGGING.md](docs/TAGGING.md): model research, tagging commands, and qualification limits.
- [docs/SIMILARITY.md](docs/SIMILARITY.md): pHash proposal policy, artifacts, and evidence.
- [docs/REVIEW.md](docs/REVIEW.md): persistent decisions, caption overrides, and group snapshots.
- [docs/EXPORT.md](docs/EXPORT.md): split/export commands, caption precedence, and verification.
- [docs/TRAINIME.md](docs/TRAINIME.md): workflow design, preservation, recovery, and evidence.
- [docs/INSTALLATION.md](docs/INSTALLATION.md): installer, error logs, doctor, and repair behavior.
- [TAGGING-METHODS.md](docs/TAGGING-METHODS.md): original notes and example snippets.

## Technical stage commands

Use the existing `uv` installation. The project selects Python 3.12 and keeps its
environment and package cache inside the repository.

```powershell
uv sync --locked --cache-dir .cache/uv
uv run --locked --cache-dir .cache/uv dataset scan --source 'D:\images\anime'
```

Or put images in `data/00_inbox` and run:

```powershell
uv run --locked --cache-dir .cache/uv dataset scan
```

`config.toml` contains the implemented settings. Configured paths resolve relative
to that file. `--source` and `--runs` overrides resolve relative to the current
directory. Source and report directories must be separate trees.

The scan reads every regular file, hashes its complete contents, verifies and
decodes supported images, and records existing `.txt` sidecars. It does not copy,
move, rename, convert, or overwrite images or captions. Symlinks and Windows
junctions within the source are recorded without following them.

Supported image extensions: PNG, JPG/JPEG, WebP, BMP, TIF/TIFF. Animated or
multi-page images are rejected for this still-image pipeline. Other file types
remain on disk and appear in the inventory as skipped.

Each invocation creates a new report directory:

```text
data/runs/<run-id>/
  manifest.jsonl   # one row per discovered file/link, paths relative to source
  summary.json    # counts for this invocation only
  run.json        # source, config, versions, completion status, manifest hash
```

Decisions describe intake only:

| Decision | Meaning |
| --- | --- |
| `candidate` | Decodes and meets the configured intake preferences. Further stages remain. |
| `review` | Resolution, transparency, color profile, image mode, or sidecar needs attention. |
| `duplicate` | Byte-identical to the recorded keeper; neither file is changed. |
| `rejected` | Empty, unreadable, multi-frame, or over a decode/file limit. |
| `skipped` | Non-image file, existing sidecar, or link. |
| `error` | File could not be read or changed during inspection. |

The minimum short side of 768 is a provisional review preference. Images below it
are retained. Long sides over 4096 are also flagged, not resized. The separate
50-million-pixel and 256 MiB limits prevent attempting unreasonable decodes.
Pillow's own decoder limits still apply.

Exact duplicates use complete SHA256 hashes. The lexicographically first relative
path is the representative of identical bytes. Conflicting existing sidecars are
flagged. The separate similarity stage proposes near-duplicates for review. Same-stem images such as
`picture.jpg` and `picture.png` are flagged because `picture.txt` is ambiguous.

The manifest is deterministic for unchanged inputs, configuration, and runtime;
run IDs and timestamps are intentionally different. A scan is not a locked
filesystem snapshot: stop other writers while scanning. A later stage must
recheck source hashes before consuming files.

`dataset scan` exit codes: `0` means the inventory completed, even if images were rejected;
`1` means it completed with file access/change errors; `2` means a configuration,
directory access, or publication failure. No inventory result means training-ready.

## Development

Run the affected cases first. For example, the folder-to-LoRA command uses
generated pairs and a stand-in trainer for focused tests.

```powershell
uv run --locked --extra tag-cpu pytest tests/test_training.py --basetemp .cache/pytest-training
```

Reserve the full checks below for integration and release work.

```powershell
uv run --locked --extra tag-cpu --cache-dir .cache/uv ruff check .
uv run --locked --extra tag-cpu --cache-dir .cache/uv ruff format --check .
uv run --locked --extra tag-cpu --cache-dir .cache/uv pytest --basetemp .cache/pytest-local
uv build --cache-dir .cache/uv
```

Tests use generated fixtures and small ONNX graphs; no pretrained model or GPU
is needed for the automated suite. Intake does not require tagging extras.
The selected collection has representative assistant image/caption review and a
355-pair pinned CPU trainer import, recorded in
[the completion log](docs/complete/COMPLETED.md#representative-assistant-review-070).
Larger collections, general model accuracy, human dataset acceptance and other
trainer targets remain outside that qualification.
