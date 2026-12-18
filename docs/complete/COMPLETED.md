# Completed work and verification log

<!--
WORKFLOW_UTILIZED: "MIVIM.spec":"COMPLETE"
WORKFLOW_CYCLE: dataset-preparation-2026-10-11
WORKFLOW_UPSTREAM: ../TODO.md
WORKFLOW_NEXT: SHELVED.md
-->

Extracted from the project TODO on **2026-11-09**. Original milestone dates,
versions, completed checklist items, verification results, evidence locations and
qualification limits are retained. Refer to [TODO.md](../TODO.md) for unfinished
work and [PLAN.md](PLAN.md) for the governing design and milestone order.

This is a historical completion log, not a claim that every milestone's collection
acceptance is complete. Earlier limitations describe the evidence available at that
milestone; later entries may supersede them. Generated fixtures, model execution,
trainer import and human acceptance remain distinct. Evidence paths in code spans
are relative to the repository root unless an absolute location is specified.

## Local SDXL LoRA training — 0.36.0 — 2026-12-18

Installed [dataset train](../../README.md#train-a-lora) and added the Windows
drop target. Four focused tests passed. A separate local AI Toolkit run on the
RTX 5090 used 105 training pairs and held out five after removing one duplicate.
The final Safetensors file recorded step 2,000 and 2,166 finite tensors.
The installed CLI generated matching training settings. No image-quality
judgment was made. [TM01](../todo/SHELVED.md#tm01) returned to the queue.

<a id="rerun-comparability-0350"></a>

## Explain frozen processing context across reruns — 0.35.0 — 2026-11-15

Completed **CF15** in the existing NF06 selected-snapshot comparison. Eight
separate contexts explain captured source occurrences, unique source contents,
saved review revision and records, selected caption model, original inference
runtime, saved caption rules and the snapshot publisher implementation. Each
context distinguishes equal, changed, unavailable and inapplicable evidence.
Equal totals and different invocation IDs do not establish equivalent processing
or a proven semantic change. See [rerun comparability](RERUN-COMPARABILITY.md).

Existing occurrence counters, caption/annotation/group/media/split differences
and their occurrence-only changed flag retain their meanings. New schema-2
receipts carry the exact supporting metadata needed for offline reconstruction;
historical five-artifact schema-1 receipts replay without enrichment. Captured
control bytes and their nested identities are reconciled, and observations are
rechecked before return/publication. This verifies internal evidence consistency,
not authenticity or unarchived media. No original source scan, current model,
configuration, score-cache read, split search or inference is introduced.

The bounded supporting enabler adds metadata-only validation through the shared
saved-caption rule contract, because exports omit the original vocabulary.
Recorded grammar, defaults and digests remain checked; vocabulary is explicitly
unvalidated in that path. Existing label-aware validation and its error ordering
remain intact. Deferred numerical imports keep this read-only path usable in the
base installation. Broader SC06 remains queued.

The existing command displays exact before/after identities and the eight context
statuses separately from occurrence changes. JSON preserves the service result;
differences remain successful data. No universal comparable/winner verdict or
new browser surface is added.

### Original scheduled tasks, completed

- [x] **CF15 — compare frozen processing provenance.** Extend the existing
  same-kind group/export comparison with source-content identity, review
  revision and recorded model/runtime/caption-rule context from each selected
  snapshot. Distinguish equal, changed, unavailable and inapplicable evidence
  explicitly. Equal totals, changed run IDs or missing fields must not imply
  equivalent processing or a proven change. Use captured provenance without
  reopening source media, rerunning models or consulting current configuration.
- [x] **CF15 — explain comparability in the existing comparison workflow.**
  Present the bounded provenance comparison with the existing occurrence-level
  differences and saved before/after identities. Preserve the NF06 command and
  portable receipt workflow, exact selected snapshots and source-offline replay.
  Historical receipts retain their original meaning and show unavailable
  provenance rather than acquiring measurements from current state. No automatic
  winner, dataset edits, retraining or acceptance transfer is included.
- [x] **Qualify and archive the bounded batch.** Independently exercise same
  counts with changed bytes/review/model/runtime/rules, unchanged semantic
  provenance across different run IDs, missing historical fields and same-kind
  scope rejection. Verify captured provenance and checksums, tamper rejection,
  historical replay, source-preserving comparison and installed command output.
  Archive the original tasks and replenish TODO in PLAN order. CF13 remains
  conditional on a concrete evaluated constraint need; TM01/TM02, SC05, SC06,
  broader QOL15 and SC08 remain queued. Human acceptance stays separate.


### Verification and preserved evidence

The complete receipt is .cache/rerun-comparability-20261115-final/result.json. Short
evidence filenames below are relative to that phase directory. The frozen runtime
payload is cc81cba07b24282428127e07cbea343ab33746bf88cabb97aeed4852aa28353a. before.json, baseline.json and before/
preserve the qualified, uncommitted 0.34.0 baseline independently of Git HEAD
e3a16eb33d5469fe7cef5e56a7a24e8c20861384. Prior phases and failed attempts remain evidence.

The entire first CF15 qualification remains in the sibling directory
.cache/rerun-comparability-20261115. Assistant review of actual terminal output
found a real presentation defect: the concise caption-rule summary labeled the
saved fallback default as the general threshold even when the selected rule
overrode it. Its completed package/source checks and interrupted full regression
are superseded, not a successful final regression. qualification-interrupted.json
records the stop; qualified-inputs.json and qualified-inputs/ preserve all 190
original frozen inputs. This final sibling uses fresh source, installed, base,
terminal and complete-regression evidence for the corrected runtime.

The original phase also retains admission-preflight-01.json: four malformed
supported schema/locator records were accepted by provisional validation.
Strict admission corrected that defect; admission-preflight-02.json passed all
six cases. Both scripts, timings and raw outputs survive. Export verification
now uses the initial captured metadata; the real A→B→A regression and independent
probe verify that a later manifest reread cannot change what was checked.

Original focused evidence remains unchanged. core-compatibility-01.xml rejected
a source mismatch with changed wording; compatible wording was restored and all
19 cases in that module reran. cli-focused-02.xml exposed a fixture mistake:
reason-only review calls are intentionally read-only. Explicit decisions corrected
the fixture without weakening its assertions or changing that production behavior.

The earlier phase-only source-seal helper initially used the wrong root for
generated golden paths. Its seal_source_review_before_golden_path.py and
source-seal-path-correction.json preserve the helper and describe the direct
failed tool call, for which no standalone timing log was produced. The corrected
helper sealed the old candidate's independent-review.json. That helper-path
correction changed no runtime, golden or application test. Final receipts bind
both the superseded evidence and fresh qualification separately.

During the fresh full regression, root observed host CPU at 98% and raised only
the command-verified owned pytest process from Normal to AboveNormal priority.
scheduler-observation.json records the exact process, command and observation;
no unrelated process or system setting was changed. Qualification timings are
observations of this run, not controlled performance benchmarks.

- Full source regression: **2468 passed, 19 skipped** in
  full-suite.xml against qualification-start.json, including
  **103 CF15 comparison cases**. Final lint, formatting and exact
  collection pass; focused core/CLI receipts retain their distinct scope.
- Installed qualification passes **220 CLI command checks** and
  **8 grouped snapshot_comparability checks**.
  Source, wheel, installed runtime and final source archive agree; current tests
  and guides are included. Independent focused probes also execute in the base
  installation without optional ML dependencies.
- **107 independent generated assertions** pass.
  The legacy goldens preserve **30 exact 0.34 comparison cases**
  including **8 historical portable receipts**, and
  **23 exact label-aware saved-rule cases**. Source-offline
  replay, malformed/contradictory context rejection and source/installed/base
  behavior bind their scripts, observed implementation identities and receipts.
- terminal-review.json records assistant review of actual command text/JSON,
  selected identities, explicit availability and historical presentation.
  This CLI-only batch does not claim new rendered-browser qualification.
- Read-only source and installed inspections preserve
  **399 source files** and
  **14 protected review/report records**,
  configured model files, saved scores and existing export. Assessment revision
  63 and review revision 109
  remain unchanged; existing assistant judgments retain their attribution.

Selected occurrence hashes describe captured membership, not current source
readiness. Review-record scope includes all saved records, including nonmembers;
revision identity is reported separately. A selected model dependency does not
prove that every effective caption came from that model. Recorded inference
context retained through recaptioning does not establish a new inference or GPU
execution. Generated checks do not establish publisher-model quality, training
or human acceptance. No hosted CI, commit or push is claimed.

### Workflow handoff

CF15 is complete. All 109 finding IDs, original priorities, task bodies and earlier
completion history survive. The next bounded TODO batch is **TM01 collection
benchmark**, using explicit workloads and existing invocation/count/cache/
environment/metrics evidence. TM02 remains separate; CF13 still requires a
concrete evaluated constraint need. SC05, broader SC06/QOL15/SC08 and later scaling
proposals remain queued. All eight existing M4 and dependent M5/M6 acceptance
bodies remain unchanged. No replacement IDENTIFIED cycle has begun.

<a id="qa-distributions-0340"></a>

## Recorded geometry and caption distributions — 0.34.0 — 2026-11-15

Completed **CF14** within the existing cycle. New QA snapshots record six
geometry and caption-length metrics for the snapshot, included, train, validation
and pilot populations. These are overlapping source-occurrence populations;
unique-content counts are context, not distribution denominators. Each metric
records fixed half-open bins, available/unavailable/invalid counts, minimum,
median, nearest-rank p95, maximum and bounded exact-identity examples.
See [QA distributions](QA-DISTRIBUTIONS.md).

Measurements reuse existing EXIF-oriented QA geometry before thumbnail scaling:
source-display geometry for group reports and published-image geometry for export
reports. Caption observations distinguish known empty text from unavailable or
invalid evidence, count Unicode code points and whitespace-separated words, and
retain unchanged training-caption validation. Pure aggregation performs no
filesystem access or extra decoding. Saved summaries are reconciled against
captured entries and input identity; historical reports remain unavailable.

The existing Snapshot report presents saved measurements and descriptive extremes.
Exact outlier navigation uses a temporary image queue and an explicit return,
preserving ordinary filters, image selection, browsing preferences and qualification
queue state. Dirty/busy guards protect drafts and late navigation cannot replace
the current selection. These examples are not statistical defects or judgments.

### Original scheduled tasks, completed

- [x] **CF14 — aggregate recorded geometry and caption lengths.** Extend shared
  QA summaries with deterministic image resolution/aspect-ratio and caption
  character/word distributions for clearly named snapshot populations. State
  units, bin/summary definitions and denominators; distinguish unavailable
  dimensions/captions from valid zero or empty values. Use already recorded
  evidence without extra full-resolution decoding or changes to source images,
  captions, reviews or split assignments. Tokenizer-specific analysis is excluded.
- [x] **CF14 — make distributions actionable in the existing report.** Present
  concise summaries and stable links to the exact relevant images/outliers,
  preserving selected snapshot identity, existing filters, navigation and dirty
  drafts. Show older reports with missing summaries as unavailable rather than
  inventing current measurements. Keep technical composition evidence separate
  from training quality and dataset acceptance.
- [x] **Qualify and archive the bounded batch.** Independently calculate expected
  distributions for empty/missing values, overlapping populations, extreme
  aspect ratios, Unicode text and long captions; verify stable denominators and
  outlier identities. Exercise source, installed CLI and rendered desktop/narrow
  report behavior, historical reports and source-preserving publication. Archive
  the original tasks and replenish TODO in PLAN order. CF13, CF15, TM01/TM02,
  SC05, SC06, broader QOL15 and SC08 remain queued. New tokenizer, automatic
  caption/image corrections and human acceptance claims are excluded.


### Verification and preserved evidence

The complete receipt is `.cache/qa-distributions-20261115/result.json`. Short
evidence filenames below are relative to that phase directory. The frozen runtime
payload is `f142b5f32036a5b99cdfdac4a9aa6867a2229acaaf0b941671824cad6a34a82f`. `before.json`, `baseline.json` and
`before/` preserve the qualified, uncommitted 0.33.0 starting state independently
of Git HEAD `e3a16eb33d5469fe7cef5e56a7a24e8c20861384`. Earlier phases and their failed attempts remain
historical evidence.

Preserved CF14 findings and attempts remain attributable to their actual scope:

- Independent finite-ratio arithmetic exposed an adjacent-subnormal median
  rounding error in the provisional overflow-avoidance formula. The retained
  extreme-source-provisional-01 result records two passing cases and the one
  failed midpoint. Core now uses the conventional finite sum/2 and an
  overflow-safe fallback only when needed, with a persistent regression.
  Corrected provisional and final source/installed/base probes pass all three
  extreme-median cases. This was a runtime correction, not a harness failure.
- Source review identified that a known-empty sidecar retained the legacy
  caption_origin=missing while its explicit observation correctly named the
  sidecar. The caption details now display the observation's provenance, with
  a dedicated UI regression; historical fallback and training-caption validation
  remain unchanged. Input metadata and artifact capture/recheck also ensure
  measurements retain the identity actually observed before publication.
- The first browser preview could not import Playwright from the project
  environment; the isolated browser-tool environment supplied that dependency.
  The second expected the position text "1 / 1" while the existing UI said
  "1 of 1 matching images". Both harness attempts and logs remain preserved;
  correcting the harness produced the passing third preview.
- The first successful final browser pass retained screenshots while some
  previews were still loading and did not display the right-hand narrow
  statistics columns. Its receipt survives as browser-result-first-pass.json
  with all original PNGs/logs. The browser-final-02 run strengthens the same frozen
  runtime's evidence by checking the exact loaded preview identity and capturing
  the horizontally scrolled statistics at 390px. The canonical receipt records
  ten grouped browser checks and eleven screenshots, including static navigation
  with the original source unavailable. This refined the evidence, not runtime.
- The retained first UI lint run preceded formatting and import cleanup. The first
  isolated workflow rehearsal lacked ignored historical evidence targets in its baseline
  copy; the corrected rehearsal verified those links at their original existing
  paths without copying user data. The final UI checks and document rehearsal
  pass; no tracked workflow documents were changed by the rehearsal.
- During full regression, measured host CPU contention prompted an AboveNormal
  priority for the verified owned pytest process only. scheduler-observation.json
  records the command and change; no tests, runtime inputs or unrelated processes
  were changed. Its elapsed time is an observed execution, not a benchmark.

These generated/source/installed/browser checks remain assistant evidence.
They do not alter existing dataset judgments or grant human acceptance.

- Full source regression: **2365 passed, 19 skipped** in
  `full-suite.xml`, with one successful complete execution against
  `qualification-start.json`. Final lint, formatting and exact collection pass.
  This includes **113 CF14 distribution cases**; focused
  receipts retain their separate core/UI and compatibility scope.
- Installed qualification passes **213 CLI command checks** and
  **5 grouped `qa_distributions` checks**. Source,
  wheel, installed runtime and final source archive agree; current tests and guides
  are included. The independent focused probes also run in the base installation
  without optional ML dependencies.
- **174 independent generated assertions** pass.
  `independent-caption-golden.json` preserves **23 exact 0.33
  caption resolver cases**. Independent population, bin, quantile, Unicode,
  missing/invalid, identity and historical replay checks bind their scripts,
  observed runtime identities and receipts.
- Rendered browser qualification passes **10 grouped browser checks**
  in `browser-result.json`. **214 generated fixture files**
  remain unchanged. `visual-review.json` and `independent-visual-review.json`
  record assistant inspection of desktop/narrow summaries, exact examples and
  unavailable historical evidence.
- Read-only actual source and installed inspections preserve
  **399 source files** and
  **14 protected review/report records**,
  configured model files, saved scores and existing export. Assessment revision
  63 and review revision 109
  remain unchanged. Existing assistant judgments retain their attribution.

Caption words are whitespace-separated words, not tokenizer tokens. Recorded
dimensions and caption lengths describe the selected snapshot, not training
quality. Missing observations do not establish empty captions or zero dimensions;
descriptive extremes are bounded examples, not an exhaustive defect list. No
source images, captions, reviewed decisions or split assignments are corrected.
Generated-model execution in retained package checks does not establish publisher
model quality, training or human acceptance. No hosted CI, commit or push is
claimed. Existing M4 human review and dependent M5/M6 acceptance remain open.

### Workflow handoff

CF14 is completed. All 109 finding IDs, original priorities, task bodies and
earlier completion history survive. The next bounded TODO batch is **CF15 rerun
comparability**, using frozen source/review/model/runtime/caption-rule provenance
in the existing selected-snapshot comparison. CF13 still requires a concrete
evaluated constraint need; TM01/TM02, SC05, SC06, broader QOL15 and SC08 remain
queued. No replacement IDENTIFIED cycle has begun. Human acceptance remains separate.

<a id="split-candidates-0330"></a>

## Bounded split candidates and explicit export selection — 0.33.0 — 2026-11-14

Completed **CF12** within the existing cycle. Read-only comparison includes the
current/default assignment and a deterministic bounded set of explicit seed/search
budget alternatives. Each candidate records exact settings, assignments, objective,
coverage, measured search work and termination. Explicit selection binds the raw
preview checksum, content IDs, checked group snapshot, settings and saved plan;
the new export consumes selected assignments without rerunning the search.
Existing published exports remain unchanged. See [split candidates](SPLIT-CANDIDATES.md).

Prepared selection derives an exact saved job under its existing workspace lock,
checks completed owned checkpoints and current source inventory, and publishes a
new independent export outside job-owned trees. It preserves job/checkpoint and
registry state. Explicit historical jobs remain usable when the same-source
current-job pointer advances; changed selected evidence remains stale. Archived
selection evidence supports source-offline verification without reopening the
original preview/job or requiring its historical implementation to be current.

### Original scheduled tasks, completed

- [x] **CF12 — compare a bounded set of deterministic split candidates.** Add
  a read-only preview against one checked group snapshot and frozen export
  settings, with a small explicit set of seeds/search budgets and enforced
  work bounds. Report each candidate's exact settings, assignments, objective
  values, coverage, termination and limits using the CF11 definitions. Include
  the current/default candidate and stable ordering; show tradeoffs without an
  automatic winner or a global-optimality claim. Preview must not publish an
  export or mutate reviews, source images or an existing export.
- [x] **CF12 — freeze an explicitly chosen candidate for a new export.** Make
  selection an explicit action tied to the checked source snapshot, resolved
  settings and assignment hashes. Reject stale, mismatched or changed evidence;
  preserve group indivisibility and replay of older exports. The export must use
  the selected assignments and retain selection provenance rather than silently
  rerun a different search or reshuffle a published export. Keep selection
  separate from dataset acceptance and from new reviewed assignment constraints.
- [x] **Qualify and archive the bounded batch.** Verify deterministic candidate
  ordering, actual work bounds, independent tiny-fixture objective comparisons,
  selection hashes, stale evidence rejection, untouched published exports and
  old-export replay. Exercise source and installed CLI preview/selection and
  any changed rendered presentation; archive the original tasks and replenish
  TODO in PLAN order. CF13, TM01/TM02, SC05, SC06, broader QOL15 and SC08 remain
  queued. Larger search redesigns, automatic candidate adoption and training
  quality or human acceptance claims are excluded.


### Verification and preserved evidence

The complete receipt is `.cache/split-candidates-20261114/result.json`. Short
evidence filenames below are relative to that phase directory. The frozen runtime
payload is `f96f8e4f7070dd5b6cf6707704245fd203ef18a6e1fb07fa5f0bd8cfc0d507c1`. `before.json`, `baseline.json` and
`before/` preserve the already qualified, uncommitted 0.32.0 starting state
independently of Git HEAD `e3a16eb33d5469fe7cef5e56a7a24e8c20861384`. Prior phase failures and their
superseding qualification remain historical evidence.

Pre-freeze review tightened complete candidate-plan/balance validation and pure
archived preparation settings/options/TOML/checkpoint reconciliation. These are
consistency checks, not replay or authentication of historical search. The retained
`core-compatibility-01` failure identified schema2 incorrectly accepting the
standard budget; schema2 now requires an explicitly nondefault budget and the
unchanged CF11 compatibility module passes.

Retained `cli-focused-01` showed that a destination already known to exist could
leave unnecessary pending evidence. An early existence rejection now avoids that
work; the shared exclusive link still protects the race after this check and
preserves genuinely uncertain publication evidence. `core-focused-01` separately
retains a Windows test assumption that a released lock file remains present, and
an implementation-identity rejection while source edits were still in progress.
The lock fixture and subsequent stable-input runs correct those harness issues.
`boundaries-provisional-01` retains an independent harness assertion expecting
the words “same file” where the correct writer note says the names may share
“one file”; its original script, log and actual hard-link fixture survive.
The corrected independent probes pass. Earlier passing 480-check source receipts
remain provisional to the final schema/budget correction; four fresh source
probes bind the frozen runtime with 484 passing independent checks. Authoring
style failures and successful preflight/browser rehearsals also remain evidence;
they are not substituted for final frozen execution.

The first full-suite attempt reported a failure in the existing
`test_preview_post_requires_the_session_origin` after 216 cases. Its exact isolated
rerun passed without source changes. The full attempt was interrupted after 751
reported cases to retrieve the failure details, but process termination occurred
before pytest flushed its traceback or JUnit report. `full-suite-interrupted.json`
binds the retained logs and states that the cause is unestablished. No transport
race or regression diagnosis is claimed. The final complete run uses the same
frozen source and assertions, a fresh temporary tree, immediate failure reporting
and first-failure stop; it is recorded separately as `full-suite-final`.

- Full source regression: **2252 passed, 19 skipped** in
  `full-suite-final.xml`, with one successful complete execution against
  `qualification-start.json`. Final lint, formatting and exact collection pass.
  This includes **89 CF12 candidate/CLI cases**; additional
  shared-writer and existing split/export/preparation compatibility checks remain
  separately attributable in the focused receipts and full regression.
- Installed qualification passes **209 CLI command checks** and
  **8 grouped `split_candidates` checks**. Source,
  wheel, installed runtime and final source archive agree; current tests and
  guides are included in the archive. New selected and historical export replay
  pass, including generated prepared-job and source-offline cases.
- **484 independent generated assertions** pass.
  `independent-legacy-golden.json` preserves **104 complete 0.32
  default plans**, including schema1 diagnostics. Independent tiny-fixture
  objectives, actual work bounds, stale/tampered evidence and explicit selection
  probes remain separate from search-optimality or human-acceptance claims.
  Source and installed probes bind their scripts, identities and receipts.
- Rendered browser qualification passes **11 grouped browser checks**
  in `browser-result.json`. **190 generated fixture files**
  remain unchanged. `visual-review.json` and `independent-visual-review.json`
  record assistant inspection of recorded budget wording and historical evidence.
- Read-only actual source and installed inspections preserve
  **399 source files** and
  **14 protected review/report records**,
  configured model files, saved scores and existing export. Assessment revision
  63 and review revision 109
  remain unchanged. Existing assistant judgments retain their attribution.

The default allocator and full-budget schema1 output remain compatible; reduced
budgets record schema2. Admission limits bound candidate delta evaluations and
reviewed-feature terms, not elapsed time, memory or all initialization/read work.
Metadata-only preview does not establish live-source readiness. Content hashes
bind integrity, not producer signatures or proof of historical search execution.
Explicit preview output uses shared synchronized staging and exclusive hard-link
publication with no overwrite fallback; uncertain publication retains evidence.
There is no directory-fsync or power-loss guarantee. No automatic winner, global
optimum, new reviewed assignment constraints or silent published reshuffle is
claimed. Generated-model execution in retained package checks does not establish
publisher-model quality, training or human acceptance. No hosted CI, commit or
push is claimed. Existing M4 human review and dependent M5/M6 acceptance remain open.

### Workflow handoff

CF12 is completed. All 109 finding IDs, original priorities, task bodies and
earlier completion history survive. The next bounded TODO batch is **CF14 QA
distributions**, using recorded image geometry and caption character/word lengths,
explicit missing values and stable outlier navigation. CF13 still requires a
concrete evaluated constraint need; CF15, TM01/TM02, SC05, SC06, broader QOL15 and
SC08 remain queued. No replacement IDENTIFIED cycle has begun. Human acceptance
remains separate.

<a id="split-diagnostics-0320"></a>

## Split objective and search diagnostics — 0.32.0 — 2026-11-14

Completed **CF11** within the existing cycle. Additive split diagnostics explain
the existing lexicographic image-count/category objective, starting and ending
values, actual inspected work, accepted changes and bounded termination. Saved
assignments, algorithm identity, legacy plan fields and balance output remain
unchanged. The report distinguishes reviewed-empty and missing annotations,
zero validation targets and indivisible single-group strata. Recorded export
diagnostics stay tied to saved settings; older snapshots remain verifiable and
explicitly report unavailable historical diagnostics. See
[split diagnostics](SPLIT-DIAGNOSTICS.md) for the qualified contract.

### Original scheduled tasks, completed

- [x] **CF11 — record the existing split objective and search outcome.** Add
  explicit image-ratio and normalized category objective definitions, starting
  and ending values, actual improvement counts, termination reason and configured
  search budgets to split diagnostics. Distinguish unattempted semantic search,
  no improving candidate within the inspected neighborhood and a reached budget.
  Preserve existing assignments, seed/tie behavior, public fields, algorithm
  identity and replay of older published exports; do not claim global optimality.
- [x] **CF11 — explain structural balance limits on the existing report path.**
  Surface the recorded diagnostics and impossible single-group strata alongside
  current balance information, distinguishing missing annotations, zero targets
  and indivisible groups from heuristic limitations. Keep diagnostics tied to
  the selected snapshot and its saved settings. Do not reshuffle a published
  export or imply that measured balance grants training or dataset acceptance.
- [x] **Qualify and archive the bounded batch.** Preserve golden assignments
  across strategies/seeds, missing annotations, zero ratios and single groups.
  Independently calculate tiny-fixture objective values and termination/budget
  counters; distinguish the bounded heuristic from an exhaustive oracle. Verify
  source, installed CLI and rendered report presentation with old snapshots,
  then archive the original tasks and replenish TODO in PLAN order. CF12/CF13,
  TM01/TM02, SC05, SC06, broader QOL15 and SC08 remain queued. Search expansion,
  new assignment constraints and automatic export replacement are excluded.


### Verification and preserved evidence

The complete receipt is `.cache/split-diagnostics-20261114-r2/result.json`. Short
evidence filenames below are relative to that phase directory. The frozen runtime
payload is `c094df712c0d985b5573fbd3908634a7e42c80e19d5f837494a55aa6396220ec`. `before.json`, `baseline.json` and
`before/` preserve the already qualified, uncommitted 0.31.0 starting state
independently of Git HEAD `e3a16eb33d5469fe7cef5e56a7a24e8c20861384`. Earlier failed qualification runs
and composed regression records remain historical evidence.

The first 0.32 candidate is preserved separately in
`.cache/split-diagnostics-20261114/`. Independent adversarial review found a real
verifier defect: impossible multi-pass work totals could pass recorded-accounting
checks. `accounting-expanded-original.json` reproduces twelve impossible records against
that installed candidate. Its full regression was interrupted and its passing
package/browser receipts remain superseded evidence, not final qualification.
`qualification-interruption.json` and `frozen-attempt-01/` preserve that identity.
The corrected verifier checks elementary effort bounds, selected-count parity,
signature limits and terminal measurements without replaying search. This r2
phase reruns full qualification; search and published assignments do not change.

The original phase also retains separate harness failures: `smoke-preflight-01`
expected an unchanged generated QA catalog, `browser-preview-01` expected different
zero-validation wording, and `base-install` started before its generated storage
fixture existed. The r2 base worker runs after its fixture is ready.
`ui-focused-01` retains a Windows argument-length fixture transport failure and an
existing fixture's replacement permission error before feature execution. Fresh
focused runs pass; no application retry was added. These harness corrections
remain distinct from the runtime verifier defect.

- Full source regression: **2154 passed, 19 skipped** in
  `full-suite.xml`, with one successful complete execution against
  `qualification-start.json`. Final lint, formatting and exact collection pass.
  This includes **76 new CF11 cases** covering diagnostic accounting,
  legacy replay and the report/controller behavior.
- Installed qualification passes **197 CLI command checks** and
  **6 grouped `split_diagnostics` checks**. Source,
  wheel, installed runtime and final source archive agree; current tests and
  guides are included in the archive. New and historical export replay pass.
- **536 independent generated assertions** pass.
  `independent-legacy-golden.json` preserves all legacy output fields across 102
  cases, with 99 independent tiny exhaustive objective oracles. The local-minimum
  counterexample distinguishes bounded termination from global optimality;
  separate controls verify 32 accepted changes and 64-versus-65 signature limits.
  Source and installed probes bind their scripts, source identities and receipts.
- Rendered browser qualification passes **10 grouped browser checks**
  in `browser-result.json`. **149 generated fixture files**
  remain unchanged. `visual-review.json` and `independent-visual-review.json`
  record assistant inspection of the rendered report and its narrow layout.
- Read-only actual source and installed inspections preserve
  **399 source files** and
  **14 protected review/report records**,
  configured model files, saved scores and existing export. Assessment revision
  63 and review revision 109
  remain unchanged. Existing assistant judgments retain their attribution.

No improving candidate means only the inspected bounded neighborhood; the pass
budget can stop before such a terminal scan. Whole-group target feasibility is
not evaluated. Generated-model execution in retained package checks does not
establish publisher-model quality, training or human acceptance. No hosted CI,
commit or push is claimed. Existing M4 human review and dependent M5/M6 acceptance
remain open.

### Workflow handoff

CF11 is completed. All 109 finding IDs, original priorities, task bodies and
earlier completion history survive. The next bounded TODO batch is **CF12 split
candidates**, providing bounded deterministic comparison and explicit selection
for a new export while preserving published assignments. CF13, TM01/TM02, SC05,
SC06, broader QOL15 and SC08 remain queued. No replacement IDENTIFIED cycle has
begun. Human acceptance remains separate.

<a id="copy-actions-0310"></a>

## Exact copyable paths and commands — 0.31.0 — 2026-11-14

Completed **QOL13** within the existing cycle. Shared command values retain exact
argv and explicit environment together with PowerShell and POSIX forms, while
legacy public command fields remain available. Native CLI text uses the host
shell. Existing checked run, export, report and CLI actions gain consistent copy
controls with truthful clipboard success, unavailable states and a selectable
manual fallback. Copying does not execute the command or change selected evidence.
See [copy actions](COPY-ACTIONS.md) for the qualified shell and UI contract.

### Original scheduled tasks, completed

- [x] **QOL13 — unify copyable command values without weakening exact selection.**
  Reuse a shared command representation carrying argv, environment, PowerShell
  and POSIX forms. Preserve existing public command fields and exact source,
  workspace, job, report, receipt and hash selectors. Native CLI text should
  select the host shell while structured output retains both forms. Keep
  environment overrides explicit and prevent quoting from changing token values.
- [x] **QOL13 — provide copy actions for existing dataset paths and commands.**
  Add consistent copy controls to existing run, export, report and CLI-equivalent
  actions on the report/workflow surface. Derive labels and copied values from
  the same checked action data. Preserve unavailable/stale states and drafts;
  report clipboard success or failure truthfully and keep a usable manual-copy
  fallback. Copying must not execute commands, select a different job or mutate
  source, review, recovery or training evidence.
- [x] **Qualify and archive the bounded batch.** Verify spaces, apostrophes,
  Unicode, shell metacharacters and environment scope, exact argv and installed
  CLI output. Exercise rendered copy success/failure/fallback, keyboard access,
  stale/unavailable actions and draft preservation. Keep source/review/recovery
  evidence and human acceptance separate; archive the original tasks and
  replenish TODO in PLAN order. CF11, TM01/TM02, SC05, SC06, broader QOL15 and
  SC08 remain queued. Cleanup, automatic execution and new implicit run-selection
  policy are excluded.


### Verification and preserved evidence

The complete receipt is `.cache/copy-actions-20261114/result.json`. Short evidence
filenames below are relative to that phase directory. The frozen runtime payload
is `02e27ffaa8daf9fc6074a1ee065e90d6d51c2d29315fc4aebbe98c22fd589979`. `before.json`, `baseline.json` and `before/`
preserve the already qualified, uncommitted 0.30.0 starting state independently
of Git HEAD `e3a16eb33d5469fe7cef5e56a7a24e8c20861384`. Prior failed runs and earlier composed regression
records remain historical evidence; this phase does not rewrite their outcomes.

Native diagnostics exposed Windows PowerShell 5 argument loss for empty/quoted
values and whitespace followed by a trailing backslash, plus an early fallback
working-directory mismatch. The corrected native launcher preserves these
arguments, selected filesystem directory and relative executable lookup while
keeping environment overrides inside the child. Failed native probe receipts
remain alongside the passing source and installed replays. Browser preflights
01–05 corrected harness invocation/navigation/fixture/locator/request assertions;
preflight 06 detected a changing implementation during development. Those
rehearsals are retained separately from runtime defects and the final frozen run.
Independent harness attempts also preserve their preview-schema and virtualenv
path-separator setup corrections without attributing them to application code.

- Full source regression: **2078 passed, 19 skipped** in
  `full-suite.xml`, with one successful complete execution against
  `qualification-start.json`. Final lint, formatting and exact collection pass.
- Installed qualification passes **192 CLI command checks** and
  **7 grouped `copy_actions` checks**. Source, wheel,
  installed runtime and final source archive agree; current tests and guides
  are included in the archive.
- **36 independent generated assertions** pass.
  Exact shell argv/environment, native compatibility and command selectors are
  qualified separately from rendered browser clipboard, keyboard and draft
  behavior. The independent source/installed reviews bind their scripts and
  actual receipts; unsupported behavior is not presented as verified.
- Rendered browser qualification passes **10 grouped browser checks**
  in `browser-result.json`, including real Chrome clipboard write/readback,
  keyboard access and injected denial, missing clipboard, stale callback and
  unavailable-action behavior. **83 generated fixture files** remain
  unchanged. `visual-review.json` and `independent-visual-review.json` record
  assistant inspection of desktop and 390px manual-copy presentation.
- Read-only actual source and installed inspections preserve
  **399 source files** and
  **14 protected review/report records**,
  configured model files, saved scores and existing export. Assessment revision
  63 and review revision 109
  remain unchanged. Existing assistant judgments retain their attribution.

Copy controls preserve pending drafts and checked identities; late clipboard
completion cannot claim a changed selection was copied. Shell environment
overrides remain command-scoped. Generated model execution in retained package
checks does not establish publisher-model quality, training or human acceptance.
No hosted CI, commit or push is claimed. Existing M4 human review and dependent
M5/M6 acceptance remain open.

### Workflow handoff

QOL13 is completed. All 109 finding IDs, original priorities, task bodies and
earlier completion history survive. The next bounded TODO batch is **CF11 split
diagnostics**, exposing existing objective and search limits without changing
assignments. CF12/CF13, TM01/TM02, SC05, SC06, broader QOL15 and SC08 remain queued;
new search/constraints and automatic export replacement remain excluded. No
replacement IDENTIFIED cycle has begun. Human acceptance remains separate.

<a id="preparation-progress-0300"></a>

## Meaningful preparation progress — 0.30.0 — 2026-11-14

Completed **QOL12** within the existing cycle. Preparation reports structured
progress with exact job/stage/attempt context, truthful units and optional totals.
Small jobs receive useful initial, changed and terminal observations. Existing
string callback behavior remains supported, and machine-readable stdout retains
the final result separately from progress.

Measured work remains distinct from durable stage completion, verified reuse,
recovered publications and retained earlier attempts. Cached and inferred unique
contents remain distinct from verified image occurrences. Unknown totals remain
unknown; progress does not grant acceptance or an elapsed-time guarantee.
Live inference counts include validated model results before cache publication;
a later cache-write failure does not erase that work. Existing saved-score
summary semantics remain compatible and each retry measures its own work.
See [preparation progress](PREPARATION-PROGRESS.md) for the public contract.

### Original scheduled tasks, completed

- [x] **QOL12 — expose structured preparation progress with truthful units.**
  Preserve useful existing callbacks and counters while adding consistent stage,
  unit, completed and optional total observations at preparation boundaries.
  Report measured images, copied bytes, produced pairs or checked receipts only
  where the executing operation establishes those units. Keep unknown totals
  unknown and label indeterminate stages; do not infer work from elapsed time
  or advertise an unsupported completion-time guarantee.
- [x] **QOL12 — preserve meaningful progress through small jobs and recovery.**
  Emit useful initial, changed and terminal observations even below existing
  periodic thresholds. Distinguish cached, inferred and verified work and current
  attempts from retained earlier work. Interrupted, failed and resumed operations
  must not double-count progress or claim a completed stage prematurely. Keep
  progress separate from machine-readable stdout JSON and preserve existing
  error, cancellation, command-selection and recovery behavior.
- [x] **Qualify and archive the bounded batch.** Exercise empty, small and
  multi-stage generated jobs, cache reuse, partial failures, interruption and
  resume. Check structured events against actual operations, final counters,
  optional totals, stdout JSON purity and installed-package behavior. Preserve
  source/review/recovery evidence and human acceptance, archive the original
  tasks and replenish TODO in PLAN order. QOL13 copy controls, SC05 typed records,
  SC06 readers, QOL15 accessibility and SC08 extraction remain queued. Broader
  performance redesign, cleanup and model-quality acceptance stay separate.


### Verification and preserved evidence

The complete receipt is `.cache/preparation-progress-20261114/result.json`.
Short qualification filenames below are relative to that phase directory.
The frozen runtime payload is `235219441fbdb2746338ee7c92dbe1b97d5e24442f2f67919d8673039c5eb24d`. The starting
checkout already contained the qualified, uncommitted 0.29.0 delivery;
`before.json`, `baseline.json` and `before/` preserve that state independently of
Git HEAD `e3a16eb33d5469fe7cef5e56a7a24e8c20861384`. Prior failures and completed-feature evidence remain
historical records; the previous storage phase's composed regression is not
relabeled as a single successful execution.

- Composed source regression: **2020 passed, 19 skipped**,
  with exact case provenance in `regression-composition.json` and
  `regression-composed.xml`. This is an aggregate of two executions, not a single
  clean full-suite run. The original execution retains
  **2019 passed,
  1 failed,
  19 skipped** in `full-suite.xml`.
  Its existing reporting test used a narrow scan proxy that rejected the new
  optional `on_progress` keyword. A test-only proxy-forwarding correction keeps
  every original assertion, followed by a complete
  **2-case reporting module rerun**.
  That rerun replaces exactly the original reporting case IDs; all other cases,
  runtime and smoke inputs remain unchanged. `qualification-start.json` retains
  the original manifest and `qualification-final.json` records only that test
  change. Final lint, formatting and exact collection checks pass.
  `independent-installed-review-final.json` reconciles the test-only change while
  preserving the original installed execution and audit.
  The new progress module's **42 passed,
  0 skipped** remain from the retained full-suite execution.
- Installed qualification passes **185 CLI command checks**, existing HTTP
  contracts and **8 grouped `preparation_progress` checks**.
  Source, wheel, installed runtime and final source archive agree; current tests
  and guides are included in the archive.
- **10 independent generated assertions** pass.
  Generated small/empty jobs, measured counters, interrupted/resumed attempts,
  durable terminal ordering, reuse and machine-readable stream boundaries are
  distinguished from actual model, platform and human acceptance evidence.
- Read-only actual source and installed inspections preserve
  **399 source files** and
  **14 protected review/report records**,
  configured model files, saved scores and existing export. Assessment revision
  63 and review revision 109
  remain unchanged. Existing assistant judgments retain their attribution.

Progress observations do not change preparation policy, run selection, recovery
ownership or source data. Installed smoke executes a tiny generated ONNX model;
that execution does not establish publisher-model quality, training or human
acceptance. No hosted CI, commit or push is claimed. Existing
M4 human review and dependent M5/M6 acceptance remain open.

### Workflow handoff

QOL12 is completed. All 109 finding IDs, original priorities, task bodies and
earlier completion history survive. The next bounded TODO batch is **QOL13
copyable actions**, sharing exact argv/environment and shell forms while adding
copy controls to existing checked paths and commands. CF11, TM01/TM02, SC05,
SC06, broader QOL15 and SC08 remain queued; automatic execution, implicit latest
selection and cleanup remain excluded. No replacement IDENTIFIED cycle has begun.

<a id="storage-inventory-0290"></a>

## Storage inventory and retention evidence — 0.29.0 — 2026-11-14

Completed **NF14** in the existing cycle. `dataset storage` inspects explicitly
registered workspaces and known application-owned roots, with separate ownership,
reference, integrity and protection evidence. Source directories and linked
targets are excluded from traversal. Missing, unreadable, malformed and changing
metadata remain visible uncertainty; incomplete reference coverage cannot certify
an unreferenced artifact. Historical jobs and retained attempts contribute their
own evidence instead of being replaced by only the current job's references.

Accounting separates path-logical bytes, distinct physical files, supported
allocated-byte observations and optional unique-content measurements. Shared
roots and hard links retain aliases; independent copies retain their physical
storage even when their content hashes match. Unsupported allocation and partial
observations remain unknown. Metadata-only inventory cannot certify payload
integrity or a verified orphan. Backups, pending work, unverified artifacts and
uncertain ownership remain protected; orphan candidates are a narrowly qualified
in-scope observation, never permission to delete or a reclaimed-space estimate.
See [storage inventory](STORAGE-INVENTORY.md) for the CLI and measurement contract.

### Original scheduled tasks, completed

- [x] **NF14 — inventory explicitly owned storage without side effects.** Add a
  read-only inventory over explicitly registered workspaces and application-owned
  roots, reporting models, caches, snapshots, backups and pending runs by ownership
  and reference evidence. Reuse checked job, artifact and recovery readers;
  preserve missing, malformed, unreadable and changing evidence as uncertainty.
  Do not discover unrelated image directories, fetch models, run inference,
  repair artifacts, create jobs or mutate registration, logs, caches or settings.
- [x] **NF14 — distinguish storage accounting from retention decisions.**
  Deduplicate shared paths/content using defensible identities and distinguish
  logical, allocated and unknown bytes without overstating reclaimed capacity.
  Equal content hashes do not reduce allocated-byte totals for independent copies;
  metadata-only inventory cannot certify payload integrity or a verified orphan.
  Explain referenced, uncertain and orphan-candidate classifications; protect
  backups, unverified artifacts and concurrent work. Expose exact paths and
  relevant evidence through consistent JSON/text commands. No cleanup, deletion,
  backup expiry or automatic retention operation belongs to this batch.
- [x] **Qualify and archive the bounded batch.** Exercise shared caches/roots,
  missing or unreadable roots, linked paths, malformed references, concurrent
  jobs and changing artifacts on generated fixtures. Verify deterministic
  accounting, conservative unknown/reference classifications, preserved source
  and application-root bytes and installed-package behavior. Preserve human
  acceptance, archive the original tasks and replenish TODO in PLAN order.
  QOL12 progress, QOL13 copy controls, SC05 typed records, SC06 readers, QOL15
  accessibility and SC08 extraction remain queued; cleanup requires its own
  separately planned explicit operation.


### Verification and preserved evidence

The complete receipt is `.cache/storage-inventory-20261114/result.json`.
Short qualification filenames below are relative to
`.cache/storage-inventory-20261114/`; repository source paths retain their normal
meaning. The frozen 0.29.0 runtime payload is `c82d91f1b0e005df55065673e0a01c9bdca1abf5495f2c200afac66b9cead228`.
The starting checkout already contained the qualified, uncommitted 0.28.0 delivery;
`before.json`, `baseline.json` and `before/` preserve that state independently of
Git HEAD `e3a16eb33d5469fe7cef5e56a7a24e8c20861384`. Prior completion entries, superseded probes and
failed qualification attempts remain historical evidence in their receipts.

- Composed source regression: **1978 passed, 19 skipped**,
  with exact case provenance in `regression-composition.json` and
  `regression-composed.xml`. This is an aggregate of two executions, not a single
  clean full-suite run. The original full suite retained
  **1977 passed,
  1 failed,
  19 skipped** in `full-suite.xml`.
  Its readiness repeatability assertion compared live free-disk observations;
  deterministic reproduction isolated that changing observation with no writes.
  A localized test-only disk-usage fixture correction was followed by a complete
  **67-case readiness module rerun**.
  That rerun replaces exactly the original module's case IDs; all other cases,
  runtime and smoke inputs remain unchanged. `qualification-start.json` retains
  the original manifest and `qualification-final.json` records only that test
  change. Final lint, formatting and exact collection checks pass. The initial
  independent installed audit is retained; `independent-installed-review-final.json`
  reconciles the test-only change without claiming another application execution.
- New storage cases: **54 passed,
  3 skipped**. Native symlink cases preserve the host's unavailable
  symlink privilege as skips; independent native Windows junction and hard-link
  probes qualify the supported filesystem boundaries separately.
- The installed wheel passes **183 CLI command checks**, existing HTTP
  contracts and **7 grouped `storage_inventory` checks**.
  Generated fixtures cover owned scope, references, shared accounting, unknown
  evidence and preservation. Source, wheel, installed runtime and final source
  archive agree; the archive includes current tests and guides.
- **8 independent generated assertions** pass.
  Independent source, installed and final-document reviews remain separate from
  implementation tests. Prior readiness, durable-write and immutable-settings
  qualification remain covered by full regression and installed checks.
- A separate base installation passes storage checks with optional machine-learning
  packages absent, recorded in `base-install/result.json`. The explicitly selected
  collection is inventoried through a phase-owned registry in both source and
  installed code (`actual-storage-source.json`, `actual-storage-installed.json`),
  preserving actual registrations and source/review/recovery evidence. Inventory
  itself does not open source image payloads or initialize inference.
- Read-only source and installed inspections preserve
  **399 source files** and
  **14 protected review/report records**,
  configured model files, saved scores and the existing export. Assessment revision
  63 and review revision 109
  remain unchanged. Existing assistant judgments retain their attribution.

Storage inspection performs no cleanup, deletion, backup expiry, repair, fetch,
inference, registration, job execution or logging. Source paths are identity
locators, not image trees to inspect. Accounting and reference observations can
become stale; recorded status and lock files do not establish process liveness.
Unsupported platform allocation remains unknown. Generated and installed checks
do not establish safe cleanup, model quality, training or human acceptance.
Existing M4 human acceptance and dependent M5/M6 tasks remain separately open;
no commit, push or hosted CI run is claimed.

### Workflow handoff

NF14 is completed. All 109 finding IDs, original priorities and earlier completion
entries survive. The next bounded TODO batch is **QOL12 meaningful progress**, an
M1-origin source enabler for preparation and recovery clarity. Add truthful
structured stage/unit/completed/optional-total observations, useful small-job
terminal events and distinct cached/inferred/verified accounting. Preserve
interrupted/resumed behavior and stdout JSON purity. QOL13 copy controls, SC05
typed records, SC06 readers, QOL15 accessibility and SC08 extraction remain queued.
Cleanup and broader performance redesign remain separate.
No replacement IDENTIFIED cycle has begun.

<a id="preparation-readiness-0280"></a>

## Preparation readiness preview — 0.28.0 — 2026-11-14

Completed **DP03** in the existing cycle. `prepare --dryrun` now explains the
selected source, current captions and saved review intent, pinned local model
artifacts, workspace binding and destination constraints before preparation.
Existing preview fields and saved preparation option identities remain compatible.
Model inspection checks recorded local artifacts without loading an inference
runtime. Missing, malformed, unavailable and unknown observations remain distinct.
Shared eligibility rules preserve execution's caption/size/decision precedence.

Storage distinguishes measured source and selected model bytes from a limited
image-copy reference estimate and unknown working/export requirements. Shared
volume observations are deduplicated where identity can be established; access
and free-space observations remain advisory. There is no required-capacity sum,
write probe or completion guarantee. CLI JSON and text preserve exact parsed
paths and options in the existing argv and shell-command representation.
See [preparation readiness](PREPARATION-READINESS.md) for scope and examples.

### Original scheduled tasks, completed

- [x] **DP03 — explain preparation readiness without side effects.** Extend the
  existing read-only preview with source and existing-caption blockers, selected
  pinned model readiness and destination constraints. Distinguish missing,
  malformed, unavailable and unknown evidence. Preserve existing preview fields,
  explicit source/workspace/model selection and the requested captions mode.
  Do not fetch a model, initialize inference, repair files, create a job, register
  a workspace, or mutate logs, caches, settings or review records during preview.
- [x] **DP03 — report bounded storage evidence and exact next actions.** Describe
  measured source/model bytes, defensible preparation estimates and unknown
  storage requirements separately, including assumptions and custom/shared roots.
  Observe destination availability without creating a write probe or implying a
  future capacity or permission guarantee. Supply actionable blockers and exact
  next commands using the existing argv representation, retaining selected paths,
  options and shell quoting. Keep execution-time validation authoritative.
- [x] **Qualify and archive the bounded batch.** Exercise unavailable/corrupt
  models, missing or ambiguous existing captions, custom/shared paths, unavailable
  destinations and measured/estimated/unknown storage on generated fixtures.
  Verify source/application-root byte preservation, JSON/text CLI parity and
  installed-package behavior; preview must remain read-only when a check fails.
  Preserve human acceptance, archive the original tasks and replenish TODO in
  PLAN order. Broader NF14 storage inventory/cleanup, QOL12 progress, QOL13 copy
  controls, SC05 typed records, SC06 readers, QOL15 accessibility and SC08 extraction
  remain queued.


### Verification and preserved evidence

The complete receipt is `.cache/readiness-preview-20261114/result.json`.
Short qualification filenames below are relative to
`.cache/readiness-preview-20261114/`; repository source paths retain their normal
meaning. The frozen 0.28.0 runtime payload is `e479528c507103e363f603b6cf4e4babeec5de8bd44f168acff4460906ecaae9`.
The starting checkout already contained the qualified, uncommitted 0.27.0 delivery;
`before.json`, `baseline.json` and `before/` preserve that state independently of
Git HEAD `e3a16eb33d5469fe7cef5e56a7a24e8c20861384`. Earlier completion entries, superseded attempts
and any failed qualification probes remain historical evidence in their receipts.
Initial harness-construction and shell-escaping failures remain separate from
passing qualification. The provisional independent home-variable probe is retained
as superseded; final source and installed probes use the actual `TRAINIME_HOME`
isolation boundary. These corrections required no runtime change.

- Full source regression: **1924 passed, 16 skipped**,
  counted from JUnit and matched to collection. Lint and formatting checks pass.
  Runtime, tests and installed smoke inputs remain bound to the frozen manifest.
- The installed wheel passes **172 CLI command checks**, existing HTTP
  contracts and **8 grouped
  `preparation_readiness` checks**. Generated fixtures exercise readiness, exact
  commands and source/application-root preservation. Source, wheel, installed
  runtime and final source archive agree; current tests and guides are included.
- **6 independent generated assertions** pass.
  Independent source, installed and final-document reviews remain separate from
  implementation tests. Existing durable writes and immutable configuration
  qualification continue through the full regression and installed smoke.
  No new rendered UI or physical hardware qualification is claimed.
- Read-only source and installed inspections preserve
  **399 source files** and
  **14 protected review/report records**,
  configured model files, saved scores and the existing export. Assessment revision
  63 and review revision 109
  remain unchanged. Existing assistant judgments retain their attribution.
- The explicitly selected collection was also previewed through both source and
  installed code in existing-caption and offline-model modes, recorded separately
  in `actual-preview-source.json` and `actual-preview-installed.json`. Stable
  readiness facts agree and source/application-root bytes remain unchanged;
  reported free capacity remains a point-in-time observation.

Preview performs no fetch, inference, repair, publication, job creation,
registration, logging, cache mutation or permission changes. Observations can
become stale; execution-time source, model, saved-job and artifact checks remain
authoritative. Generated and installed checks establish neither model quality,
training readiness nor human dataset acceptance. Actual inspection performed no
inference, publication, trainer run or acceptance. Existing M4 human acceptance
and dependent M5/M6 tasks remain separately open; no commit, push or hosted CI
run is claimed.

### Workflow handoff

DP03 is completed. All 109 finding IDs, original priorities and earlier completion
entries survive. The next bounded TODO batch is **NF14 storage inventory**, an
M1-origin source enabler for directory-to-dataset storage and recovery clarity.
Inspect explicitly registered workspaces and application-owned roots read-only;
distinguish ownership, references, logical/allocated/unknown bytes and protect
backups, unverified artifacts and concurrent work. Cleanup and retention mutation
are outside this batch. QOL12 progress, QOL13 copy controls, SC05 typed records,
SC06 readers, QOL15 accessibility and SC08 extraction remain queued.
No replacement IDENTIFIED cycle has begun.

<a id="immutable-configuration-0270"></a>

## Immutable validated configuration — 0.27.0 — 2026-11-14

Completed **SC12** in the existing cycle. Validated caption settings now own
immutable tag/phrase collections, copied read-only threshold mappings and nested
subset-rule values. Changing constructor inputs after construction cannot change
an existing validated configuration. The root configuration rejects incorrectly
typed nested settings; constructing or replacing a settings value retains its
validation. Source-path and unrelated schema policy remain unchanged.

One explicit `config_values` serializer returns a detached dictionary/list tree
with the established field order, scalar types and Path values. Preparation
checkpoints/TOML, rule identities, saved caption rules and tagging publication use
that boundary. Caption and explanation responses retain ordinary mutable JSON
arrays detached from the settings. Existing TOML syntax, historical job/rule
interpretation, tag ordering, normalization and deterministic hashes survive.
The shared durable JSON writer and caller transaction ownership remain in place.
See [immutable configuration](IMMUTABLE-CONFIGURATION.md) for the API contract.

### Original scheduled tasks, completed

- [x] **SC12 — retain immutable validated configuration values.** Normalize
  mutable collections and nested rules into immutable values or defensive
  representations, so input aliases and direct or nested mutation cannot alter
  an existing validated configuration. Preserve accepted TOML/configuration
  syntax, validation behavior and values used by preparation, tagging, captions
  and export. Keep new settings and unrelated schema changes out of this batch.
- [x] **SC12 — preserve explicit serialization and recorded identities.** Route
  configuration consumers and checkpoint/TOML serializers through compatible
  conversions for immutable values. Preserve saved job/configuration roundtrips,
  deterministic settings hashes and interpretation of valid historical rules;
  constructing a changed configuration must produce a separately validated value.
  Retain caller transaction ownership and the shared durable JSON writer.
- [x] **Qualify and archive the bounded batch.** Exercise caller aliasing,
  direct/nested mutation, accepted and rejected values, TOML/job roundtrips and
  deterministic settings hashes on generated fixtures. Verify representative
  preparation/caption/export consumers and installed-package behavior. Preserve
  source/evidence bytes and human acceptance, archive the original tasks and
  replenish TODO in PLAN order. Broader SC05 typed records, SC06 schema-reader
  work, QOL15 accessibility and SC08 extraction remain queued.


### Verification and preserved evidence

The complete receipt is `.cache/immutable-config-20261114/result.json`.
Short qualification filenames below are relative to
`.cache/immutable-config-20261114/`; repository source paths retain their normal
meaning. The frozen 0.27.0 runtime payload is `ce2aa3320763e5624dba5527b06d1f0f5f2072d055b136c92d8aa839300844eb`.
The starting checkout already contained the qualified, uncommitted 0.26.0 delivery;
`before.json`, `baseline.json` and `before/` preserve that state independently of
Git HEAD `e3a16eb33d5469fe7cef5e56a7a24e8c20861384`. Earlier completion entries, development attempts
and superseded probe receipts remain historical evidence.
`tests-result.json` retains an initial focused harness failure
(233 passed, 1 failed): the test treated
nested trace-detail objects as direct arrays. Its correction checks the actual
required/forbidden/expected arrays; no runtime change was made for that failure.
Earlier pre-root-guard tests and probe receipts remain separate from the final
qualified configuration contract.

- Full source regression: **1857 passed, 16 skipped**,
  counted from JUnit and matched to collection. Lint and formatting checks pass.
  Runtime, tests and installed smoke inputs remain bound to the frozen manifest.
- The installed wheel passes **160 CLI command checks**, existing HTTP
  contracts and **9 grouped
  `immutable_configuration` checks**.
  Generated fixtures exercise input aliases, direct/nested mutation, validated
  replacements, detached serialization, TOML/job roundtrips, saved-rule replay and
  representative preparation/caption/export consumers. Source, wheel, installed
  runtime and final source archive agree; the archive includes current tests and guides.
- **9 independent generated assertions** pass.
  The preserved 0.26.0 source supplies golden settings/rule hashes, exact TOML
  bytes, caption/trace output and saved-rule interpretation. They match the final
  implementation. The independent source, installed and final-document reviews
  remain separate from the implementation tests. No new rendered UI claim is added.
- Read-only source and installed inspections preserve
  **399 source files** and
  **14 protected review/report records**,
  configured model files, saved scores and the existing export. Assessment revision
  63 and review revision 109
  remain unchanged. No actual inference, publication, trainer run or acceptance
  was performed; existing assistant judgments retain their attribution.

This is ordinary Python API immutability with local source, generated-fixture and
installed-package qualification. Deliberate reflection or `object.__setattr__`
can bypass ordinary frozen Python objects and is outside this contract. Hosted
CI, additional native platforms, model quality and human dataset acceptance require
their own evidence. Existing M4 human acceptance and dependent M5/M6 tasks remain
separately open; no commit, push or hosted run is claimed.

### Workflow handoff

SC12 is completed. All 109 finding IDs, original priorities and earlier completion
entries survive. The next bounded TODO batch is **DP03 readiness preview**, an
M1-origin source enabler for directory-to-dataset clarity and current M4 review.
It is a read-only check of the chosen source, captions, model and destinations,
with bounded storage evidence and exact next commands. Broader NF14 storage
inventory/cleanup, QOL12 progress, QOL13 copy actions, SC05 typed records, SC06
readers, QOL15 accessibility and SC08 extraction remain queued.
No replacement IDENTIFIED cycle has begun.

<a id="durable-json-0260"></a>

## Durable JSON writes — 0.26.0 — 2026-11-14

Completed **SC04** in the existing cycle. Model metadata, operations, review,
settings and other existing atomic-JSON callers now share one dependency-light
implementation. UTF-8 encoding, sorted keys, indentation, accepted JSON values
and the final LF are preserved. The legacy import locations remain compatible;
they no longer carry separate writer implementations.

The writer creates its own temporary file beside the destination, flushes and
synchronizes its completed contents, closes it and then replaces the destination.
Failures preserve the original exception. Failures before replacement preserve
the previous destination; cleanup is limited to the invocation's owned temporary
file and descriptor. If cleanup cannot finish, the failure identifies the retained
temporary path. Once replacement begins, a caught exception reports an unconfirmed
outcome and leaves the pending pathname untouched: replacement may have succeeded,
and another invocation may have reused that name. Inspect the target and pending
path before retrying; no rollback or automatic retry is performed.
Caller locks, revision checks and transaction ownership remain with
their operations. See [durable JSON writes](DURABLE-JSON.md) for the contract.

### Original scheduled tasks, completed

- [x] **SC04 — use one durable atomic JSON primitive.** Reconcile the two writers
  and route production callers through one dependency-light implementation.
  Preserve existing JSON encoding, ordering, trailing newline and accepted value
  semantics, destination replacement and operation metadata. Retain necessary
  import compatibility without leaving a second implementation. Keep SC12's
  immutable-configuration contract separate and queued.
- [x] **SC04 — make write failures recoverable.** Define temporary-file ownership,
  cleanup and error context for serialization, write, flush, synchronization and
  replacement failures. Preserve the previous destination on a failed publication,
  retain the original failure when cleanup also fails, and identify any retained
  temporary file without treating it as a completed operation. Use bounded local
  recovery; do not overwrite unrelated artifacts or imply power-loss durability.
- [x] **Qualify and archive the bounded batch.** Inject the failure stages above
  into generated fixtures and verify destination bytes, owned temporary-file
  cleanup or explicitly reported retention, successful retry and deterministic
  serialization. Exercise representative model/operation and review/settings
  callers plus installed-package behavior. Preserve source/evidence bytes and
  human acceptance, archive the original tasks and replenish TODO in PLAN order.
  SC12, broader QOL15 accessibility work and SC08 service extraction remain queued.


### Verification and preserved evidence

The complete receipt is `.cache/durable-json-20261114/result.json`.
The frozen 0.26.0 runtime payload is `04a7d146fc060b7379cd4f9f18da7b3934ee063cc41cdc84777345ed49c0719d`.
The starting checkout already contained the qualified, uncommitted 0.25.0 delivery;
`before.json`, `baseline.json` and `before/` preserve that state independently of
Git HEAD `e3a16eb33d5469fe7cef5e56a7a24e8c20861384`. Previous completion entries and failed runs remain
historical evidence. This phase retains its own failed development attempts and
their subsequent corrections. In particular, `candidate-01/` preserves the first
candidate and intentionally stopped regression, while `post-replace-interruption.json`
records the independent reproduction that prompted the conservative replacement
boundary correction. The final independent boundary checks preserve both the
published destination and a foreign file reusing the former pending name.

Another full-suite attempt stopped during fixture setup with `WinError 5` at
replacement of `job.json`; its cause is not established. The
`full-suite-attempt-02/manifest.json` binds its four logs and ten retained fixture
files. The pending JSON recorded `running`, while the caller's subsequent write
to the same destination succeeded and recorded `failed`. This failed attempt
remains separate from the final passing regression below.

A subsequent complete run reported 1798 passes, 16 skips and one failure in a
legacy review-history assertion that expected replacement errors to remove the
pending file. `test-contract-transition/` preserves that run, its original test
manifest and the previously installed audit. Only `tests/test_review_history.py`
was corrected to verify conservative retention, unchanged saved state and an
explicit retry. `test-contract-transition.json` binds the exact test-only change
and unchanged runtime, smoke, package metadata and lockfile. The installed
qualification is reused for those identical bytes; the final source regression
uses the revised test manifest and the final source archive includes that test.

- Full source regression: **1799 passed, 16 skipped**,
  counted from JUnit and matched to collection. Lint and formatting checks pass.
  Runtime, tests and installed smoke inputs remain bound to the frozen manifest.
- The installed wheel passes **160 CLI command checks**, existing HTTP
  contracts and **12 grouped `durable_json` checks**.
  Generated probes cover writer failures, destination preservation, bounded cleanup/retention,
  deterministic serialization, retry and representative production callers.
  Installed resources match the source; final wheel/source-archive parity includes
  current tests and guides. Generated writes are confined to isolated fixtures.
- **15 independent generated assertions** pass,
  with a separate source and installed evidence review. The shared writer preserves
  existing callers' exception and serialized-artifact contracts. No rendered UI
  claim is added for this storage implementation change.
- Read-only source and installed inspections preserve
  **399 source files** and
  **14 protected review/report records**,
  configured model files, saved scores and the existing export. Assessment revision
  63 and review revision 109
  remain unchanged. No actual inference, publication, trainer run or acceptance
  was performed; existing assistant judgments retain their attribution.

This is local source, generated-fault and installed-package qualification.
File synchronization and same-directory replacement do not establish power-loss
durability, parent-directory synchronization or concurrent-writer coordination.
Hosted CI, other native platforms, model quality and human dataset acceptance
require their own evidence. The batch does not claim a commit, push or hosted run.
Existing M4 human acceptance and dependent M5/M6 tasks remain separately open.

### Workflow handoff

SC04 is completed. All 109 finding IDs, original priorities and earlier completion
entries survive. The next bounded TODO batch is **SC12 immutable configuration**,
an M1-origin source enabler for reproducible preparation and current M4 review.
It prevents caller aliases and nested mutation from altering validated settings,
while preserving explicit serialization and saved identities. Broader SC05 typed
records, SC06 reader work, QOL15 accessibility and SC08 extraction remain queued.
No replacement IDENTIFIED cycle has begun.

<a id="qualification-navigation-0250"></a>

## Qualification navigation — 0.25.0 — 2026-11-14

Completed **QOL19** in the existing cycle. Outstanding pilot work and qualification
issues now lead to their exact evidence through the existing image reviewer,
training receipt selector and publication/change views. Navigation is read-only;
it does not save an assessment, start an import or publish a new snapshot.

Pilot queues retain the selected report and exact image/path/content identities,
with separate unassessed and needs-attention states and human, assistant and legacy
attribution. Target reads bind the assessed state; stale or unavailable targets
remain explicit instead of silently opening another image. Receipt and change
actions retain their export, trainer pin, receipt or report/review identity and
reuse the existing detailed evidence. Dirty edits, pending reads and late replies
cannot silently replace a current editor or navigation target. See
[qualification navigation](QUALIFICATION-NAVIGATION.md).

### Original scheduled tasks, completed

- [x] **QOL19 — navigate exact pilot work from its summary.** Add deliberate
  navigation from unassessed and needs-attention pilot counts to the corresponding
  images in the selected QA snapshot. Bind each target to its report, pilot
  membership, content identity and current assessment state; keep unassessed,
  needs-changes/rejected and reviewer-kind evidence distinct. Reuse the image
  reviewer and its filters without interpreting assistant judgments as human
  acceptance or changing a judgment merely by opening it.
- [x] **QOL19 — connect qualification issues to existing evidence views.** Provide
  direct actions for the relevant failed/current trainer receipt and changed
  snapshot using existing receipt, publication/change and image-review controls.
  Retain exact export/receipt/pin and report/review identity; explain missing,
  historical or stale targets instead of silently selecting another artifact.
  Preserve dirty edits, pending requests and predictable keyboard focus. Do not
  start an import, publish, repair, overwrite a judgment or create a parallel
  qualification dashboard as a side effect of navigation.
- [x] **Qualify and archive the bounded batch.** Verify mixed human/assistant and
  legacy attribution, empty queues, missing/stale targets, differing snapshots
  with shared source names, delayed replies and dirty/busy guards. Exercise
  installed and rendered navigation to exact pilot members, receipts and changes;
  check source/evidence preservation and keyboard recovery. Keep human acceptance
  separate, archive the original tasks and replenish TODO in PLAN order. Broader
  QOL15 accessibility work and SC08 service extraction remain queued.


### Verification and preserved evidence

The complete receipt is `.cache/qualification-navigation-20261114/result.json`.
The frozen 0.25.0 runtime payload is `c9866c8458a99124a617ab7c10416f8ece6aa19a8fdff21203e286f684316eb5`.
The starting checkout already contained the qualified, uncommitted 0.24.0 delivery;
`before.json`, `baseline.json` and `before/` preserve that state independently of
Git HEAD `e3a16eb33d5469fe7cef5e56a7a24e8c20861384`. Earlier failed runs and qualification limits remain
in their historical entries; the new phase retains its own development attempts.

- Full source regression: **1746 passed, 16 skipped**,
  counted from JUnit and matched to collection. Lint and formatting checks pass.
  The runtime, tests and installed smoke script remain bound to the frozen inputs.
- The installed wheel passes **160 CLI command checks** and its HTTP
  contracts. Qualification navigation specifically records
  **17 read-only HTTP requests**, including exact target
  identity and stale/unavailable recovery. Installed resources match the source;
  final wheel/source-archive parity includes current tests and guides.
- The **67 navigation contract/controller cases** and
  **26 independent generated probes** pass.
  Installed browser navigation, draft preservation and recovery checks pass.
  Screenshot capture did not succeed; no pixel-layout review is claimed.
  `browser-qualification.json` records the actual interactions and their limits.
  Generated qualification judgments are assistant fixture evidence, separate from
  actual collection records and human acceptance.
- Read-only source and installed inspections preserve
  **399 source files** and
  **14 protected review/report records**,
  configured model files, saved scores and the existing export. Assessment revision
  63 and review revision 109
  remain unchanged. No actual inference, publication, trainer run or acceptance
  was performed.

This is local source/installed/browser functional qualification. Hosted CI,
physical-device qualification, model quality and human dataset acceptance require
their own evidence. The batch does not claim a commit, push or hosted rerun.
Existing M4 human acceptance and dependent M5/M6 tasks remain open and separately
attributed; assistant assessments never satisfy the human requirement.

The first owned browser helper stopped on a Windows `PermissionError` while
reading its control file. The failed attempt, original helper and request histories
remain in `browser-attempt-01/`; it is not a passing receipt. A resumed helper
reused the same generated fixture, preserved the earlier ledgers and completed
the remaining checks. `browser-resume-server-result.json` records that recovery.
The application runtime remained frozen throughout this phase-only repair.

### Workflow handoff

QOL19 is completed. All 109 finding IDs, original priorities and earlier completion
entries survive. The next bounded TODO batch is **SC04 durable JSON writes**, an
M1-origin source enabler for reliable preparation and current M4 review. It unifies
the existing writers and qualifies failure preservation and cleanup. SC12's
immutable-configuration work, broader QOL15 accessibility and SC08 service
extraction remain queued. No replacement IDENTIFIED cycle has begun.

<a id="pair-inspection-0240"></a>

## Full-resolution pair inspection — 0.24.0 — 2026-11-13

Completed **QOL05** in the existing cycle. Live pairs now expose checked native-size
image responses bound to each exact source path and SHA-256. Full-resolution
delivery decodes original source bytes into orientation-correct RGBA PNGs in
memory, retaining spatial resolution and alpha under configured byte/pixel limits.
Exact aliases retain separate path identities. Missing, changed, undecodable or
multi-frame content is rejected; a published QA/export image is never substituted
for an unavailable original. Legacy bounded JPEG previews remain supported.

Pair inspection provides per-side Fit and 100% views, zoom/pan, whole-image context
maps, Fit both images and optional synchronization. At 100%, one decoded image
pixel maps to one browser CSS pixel; this is not an original-file, high-bit-depth
or colorimetric-fidelity claim. Synchronized manual views share scale and normalized
center, bounded independently per side; Fit uses each side's viewport. Local
keyboard inspection preserves pair navigation/save shortcuts outside the viewport.
Resize, delayed loads and retry retain the correct image identity, view and draft;
selecting another pair resets its views. Inspection does not save a judgment or
write a derivative. See [pair inspection](PAIR-INSPECTION.md),
[pair review](PAIR-REVIEW.md) and [relationship recovery](RELATIONSHIP-CONFLICTS.md).

### Original scheduled tasks, completed

- [x] **QOL05 — provide source-bound full-resolution pair pixels.** Add the bounded
  pair-image delivery needed for true original-pixel inspection, binding each side
  to its selected source path and content hash. Preserve exact aliases, decode
  limits, orientation and transparency. Reject missing, changed or undecodable
  source content with retryable feedback; do not substitute a published QA image
  or write source files, derivatives, judgments or history during inspection.
- [x] **QOL05 — add usable pair zoom and pan.** Provide per-side fit and actual-pixel
  inspection, zoom/pan and optional synchronization, with a clear whole-image reset
  and context. Preserve dirty edits, pair/revision identity, keyboard save/navigation
  and conflict recovery. Handle delayed image loads and failed retries without
  showing another pair's pixels; make pointer and keyboard controls and focus
  predictable across different image dimensions and narrow windows. Broader QOL15
  accessibility work and SC08 service extraction remain queued.
- [x] **Qualify and archive the bounded batch.** Verify differing sizes/aspect
  ratios, exact aliases, orientation/transparency, source drift, missing/decode
  failures, retry and stale image responses. Exercise installed image delivery and
  rendered pointer/keyboard zoom, pan, synchronization and reset while retaining
  drafts and existing review recovery. Keep source/evidence preservation and human
  acceptance separate, archive the original tasks and replenish TODO in PLAN order.


### Verification and preserved evidence

The complete receipt is `.cache/pair-inspection-20261113/result.json`. The frozen
0.24.0 runtime payload is `d110be34678094c146eff22f16b63fbfc5bc7b6844e069ba8b9c40046c9da5f4`.
The starting checkout already contained the qualified, uncommitted 0.23.0 delivery;
`before.json`, `baseline.json` and `before/` preserve that state independently of
Git HEAD `e3a16eb33d5469fe7cef5e56a7a24e8c20861384`.

Candidate 01 was superseded after the installed browser exposed native focus loss
when a focused Retry control was disabled. The localized correction transfers
focus to the stable viewport before retry disables its control, and when a focused
zoom control becomes disabled at a zoom limit; it preserves any later user focus.
The original **154 frozen inputs** survive in `candidate-01/`,
bound by `qualification-candidate-01.json`. Its full suite was intentionally
interrupted before completion and is **not a passing regression receipt**.
`candidate-01-disposition.json` retains the incomplete browser findings and original
logs. Only the corrected payload's fresh full-suite, `build-02` and `package-02`
receipts and its `installed-02` environment qualify this completion.

- Full source regression: **1679 passed, 16 skipped**,
  counted from JUnit, with explicit UTF-8 and a fresh short repository-local
  temporary root. Lint and formatting checks pass. Runtime, tests and the installed
  smoke script remain bound to the qualified source snapshot.
- The installed wheel passes **160 CLI command checks** plus its HTTP
  contracts. QOL05 specifically records **24 read-only HTTP
  requests**, checking native dimensions and decoded pixels, orientation/alpha,
  exact aliases, request/byte/pixel guards, source drift, unavailable content and
  retry. Source/artifact/review/home bytes and the fixture's review revision remain
  unchanged. Installed resources match the source; final wheel/source archive
  parity includes current tests and guides.
- Installed browser inspection, focus and recovery checks pass.
  Screenshot capture did not succeed; no pixel-layout review is claimed.
  `browser-qualification.json` records the actual interactions and limits. All
  qualification data belongs to generated assistant fixtures, separate from actual
  collection evidence and human acceptance.
- The **30 native-image/HTTP cases**, **32 complete-controller
  inspection cases** and **30 independent generated
  probes** pass. Independent review covers source/pixel identity, decode bounds,
  view synchronization, draft preservation and stale-response recovery. Baseline
  failures and corrected harness invocations remain in the phase logs; only final
  successful receipts qualify the delivery.
- Read-only source and installed inspections preserve
  **399 source files** and
  **14 protected review/report records**,
  configured model files, saved scores and the existing export. Assessment revision
  63 and review revision 109
  remain unchanged. No actual inference, publication, trainer run or acceptance was
  performed. Browser view changes and isolated browsing preferences are not review
  judgments; no source derivative or review-history write is implicit in inspection.

This is local source/installed/browser functional qualification, not hosted CI
success, a global installation, physical-device or high-bit-depth display
qualification, model-quality qualification or human dataset acceptance. Prior
failed runs and hosted-CI limitations remain in their historical entries. This
batch does not claim a commit, push or hosted rerun. Original M4 acceptance and
dependent M5/M6 tasks remain open and separately attributed.

### Workflow handoff

QOL05 is completed. All 109 finding IDs and earlier completion entries survive.
The next bounded TODO batch is **QOL19 qualification navigation**, an M6-origin
source enabler for current M4 review: reach exact outstanding pilot images,
relevant receipts and changed-snapshot evidence through
existing review surfaces, preserving identity, edits and acceptance attribution.
Broader QOL15 accessibility and SC08 service extraction remain queued. No
replacement IDENTIFIED cycle has begun.

<a id="relationship-conflicts-0230"></a>

## Relationship-conflict explanations — 0.23.0 — 2026-11-13

Completed **CF03** in the existing cycle. Rejected relationship judgments now name
the disputed distinct pair and a deterministic shortest connecting exact-byte or
related path, including full source paths/content hashes and attempted, saved or
inventory origin. The witness records its inventory and review revision; it does
not claim a fresh reread of every intermediate source file. Existing graph
semantics, inactive records, revision checks and rejection without evidence writes
remain intact.

CLI text/JSON, the review API and guarded history restoration expose the same
explanation; stale revision rejection remains separate. Pair review preserves the
rejected draft, focuses recovery feedback and shows the exact conflict. Explicit
discard-and-inspect actions read a saved edge and replace the draft only after a
successful identity-checked comparison. Failed reads preserve edits and explanation;
exact-only conflicts offer no fabricated editable edge. No decision is changed
automatically. See [relationship conflict recovery](RELATIONSHIP-CONFLICTS.md) and
[pair review](PAIR-REVIEW.md).

### Original scheduled tasks, completed

- [x] **CF03 — explain the exact relationship conflict.** Return a deterministic
  witness naming the disputed distinct pair and the connecting exact-byte or
  related path, with source paths and content identities. Distinguish the attempted
  relationship from saved edges. Preserve existing graph semantics, revision
  checks, historical inactive records and rejection without writes.
- [x] **CF03 — surface actionable conflict recovery.** Present the witness through
  existing CLI/API and pair-review feedback so the reviewer can locate a saved
  relationship to reconsider, or identify an exact-byte identity conflict with no
  editable relationship edge. Keep unsaved edits and keyboard recovery usable;
  never automatically clear, reset or change a judgment. Broader SC08 relation-service
  extraction remains queued unless a bounded prerequisite is explicitly scheduled.
- [x] **Qualify and archive the bounded batch.** Verify direct and multi-hop
  contradictions, exact aliases, competing paths, stale content and revisions,
  deterministic output and unchanged evidence on rejection. Exercise installed CLI
  and rendered pair recovery on generated fixtures; keep human acceptance separate,
  archive the original tasks and replenish TODO in PLAN order.


### Verification and preserved evidence

The complete receipt is `.cache/relationship-conflicts-20261113/result.json`. The
frozen 0.23.0 runtime payload is `5a413316633c4c45c6806217a7f8ed06c733b9a8095d4fd256b3df805c211e2e`.
The starting checkout already contained the qualified, uncommitted 0.22.0 delivery;
`before.json`, `baseline.json` and `before/` preserve it independently of Git HEAD
`e3a16eb33d5469fe7cef5e56a7a24e8c20861384`.

- Full source regression: **1617 passed, 16 skipped**,
  counted from JUnit, with explicit UTF-8 and a fresh short repository-local
  temporary root. Lint and formatting checks pass. Runtime, tests and the installed
  smoke script remain bound to the qualified source snapshot.
- The installed wheel passes **160 CLI command checks** plus its HTTP
  contracts. CF03 specifically records **10 HTTP requests**,
  deterministic graph rejection, CLI text/JSON, stale revision/content guards,
  protected bytes and guarded restore rejection. Installed resources match the
  source; final wheel/source archive parity includes current tests and guides.
- Installed browser DOM, keyboard/pointer, focus and conflict-recovery checks pass.
  Screenshot capture did not succeed; no pixel-layout review is claimed.
  `browser-qualification.json` records the actual observations and limits. All
  qualification judgments belong to generated assistant fixtures, separate from
  actual collection evidence and human acceptance.
- The **21 complete-controller conflict cases** and
  **13 independent generated probes** pass.
  Independent review also checks graph semantics, witness identity/origin binding,
  draft preservation and saved-edge recovery. Baseline failures, failed harness
  invocations and lint corrections remain retained in the phase logs; only the
  final successful receipts qualify the delivery.
- Read-only source and installed inspections preserve
  **399 source files** and
  **14 protected review/report records**,
  configured model files, saved scores and the existing export. Assessment revision
  63 and review revision 109
  remain unchanged. No actual inference, publication, trainer run or acceptance was
  performed. Existing coordination lockfiles and ordinary CLI diagnostic logs may
  be created during rejected operations; preservation claims concern source,
  published artifacts and review/history evidence bytes.

This is local source/installed/rendered functional qualification, not hosted CI
success, a global installation, model-quality qualification or human dataset
acceptance. The prior hosted CI failure and local setup fix remain recorded in
0.21.0; this batch does not claim a commit, push or hosted rerun. Original M4
acceptance and dependent M5/M6 tasks remain open and separately attributed.

### Workflow handoff

CF03 is completed. All 109 finding IDs and earlier completion entries survive.
The next bounded TODO batch is **QOL05 pair inspection**, an M2-origin source enabler
for M4 review: checked full-resolution pair delivery, fit/actual-pixel zoom/pan and
optional synchronization while preserving review identity and edits. It precedes
QOL19 qualification navigation in PLAN order. Broader QOL15 accessibility and SC08
service extraction remain queued. No replacement IDENTIFIED cycle has begun.

<a id="pair-keyboard-0220"></a>

## Pair-review keyboard actions and focus — 0.22.0 — 2026-11-13

Completed **QOL04** and the **localized QOL15 pair-review focus contract** in the
existing cycle. Previous/next pair controls and discoverable J/K, arrow, S and N
shortcuts share guarded actions with ordinary Save and Save and next. Typing,
modifiers, composition, repeat, pending work and invalid targets suppress shortcuts;
unsaved edits prevent navigation. Existing image and label shortcuts remain intact.

Save and next binds the successor to the current filtered order and review revision,
including the 20-item page boundary and removal of a saved pair from its filter.
Failed saves retain edits. Successful saves followed by read failures are explicitly
reported as saved, with read-only recovery. Changed revisions or missing successor
identities stop automatic advancement. Manual comparisons retain ordinary Save.
Pair navigation and error/retry paths deliberately manage focus and status feedback.
See [pair review](PAIR-REVIEW.md) for controls and recovery boundaries.

### Original scheduled tasks, completed

- [x] **QOL04 — pair-review keyboard and save-and-next actions.** Add discoverable
  keyboard navigation and explicit save-and-next for the current pair queue.
  Reuse the same eligibility checks for buttons, form submission and shortcuts;
  suppress shortcuts while typing and during loading/saving or an invalid target.
  Advance only after a successful save, handling the last item and changed filters
  without silently skipping or duplicating decisions. Preserve existing image and
  label shortcuts and unsaved pair edits.
- [x] **QOL04 + localized QOL15 — predictable pair focus and feedback.** Make the
  new pair actions and shortcut help keyboard reachable, label their purpose, and
  retain or move focus deliberately after save, navigation, failure and retry.
  Announce the actual outcome without falsely reporting a save after a conflict or
  failed queue reload. Limit this batch to the pair flow; broader QOL15 accessibility
  audit and other-panel focus work remain queued.
- [x] **Qualify and archive the bounded batch.** Test keyboard/button eligibility,
  dirty forms, stale replies, conflicts, save failure and first/last/filtered queue
  navigation. Verify the installed rendered pair workflow by keyboard and pointer,
  including focus recovery and preserved evidence. Record source, installed and
  visual limits separately from full accessibility or human acceptance; archive
  results in COMPLETED and replenish TODO in PLAN order.


### Verification and preserved evidence

The complete receipt is `.cache/pair-keyboard-20261113/result.json`. The frozen
0.22.0 runtime payload is `13165cdc998bd6522e645d1a78200942f61af4f86a2a3273a6d569b329a2ebed`.
The starting checkout already contained the qualified, uncommitted 0.21.0 delivery;
`before.json`, `baseline.json` and `before/` preserve that state independently of
Git HEAD `e3a16eb33d5469fe7cef5e56a7a24e8c20861384`.

- Full source regression: **1581 passed, 16 skipped**;
  exact collection is checked against JUnit, with explicit UTF-8 and a fresh short
  repository-local temporary root. Lint and formatting checks pass. Qualification
  freezes runtime, tests and the installed smoke script.
- The installed wheel passes **154 CLI command checks** and the generated
  pair HTTP contract, including 21 pairs, page boundaries, guarded saves, stale
  revisions, invalid reasons and preserved history. Installed resources match the
  source; final wheel/source archive parity also covers current tests and guides.
- Installed browser DOM, keyboard/pointer, focus and fault-recovery checks pass.
  All three screenshot attempts failed; **no pixel-layout review is claimed**.
  `browser-qualification.json` records observations and limits. Five generated UI
  judgments and one concurrent test edit remain separate from actual collection
  or human judgments; the unchanged save adds no history.
- The 24 focused controller cases and 18 independent probes pass. Independent
  review found and verified fixes for same-revision saves and stale cross-page
  navigation. `independent-review.json` retains the failed cases and final evidence.
  The first full-suite attempt was stopped after 35.9 seconds to correct the new
  test harness's formatting and line lengths; the final run uses a fresh root.
  Prior logs, fixture corrections and the interruption receipt remain preserved.
- Read-only source and installed inspections preserve **399 source files** and
  **14 protected review/report records**, configured model files, saved scores and
  the existing export. Assessment revision 63 and review revision 109 are unchanged.
  No actual inference, publication, trainer run or acceptance was performed.

Broader QOL15 accessibility, screen-reader and other-panel focus work remain queued.
This is local source/installed/rendered functional qualification, not hosted CI success, a
global installation, model-quality qualification or human dataset acceptance.
The prior hosted CI failure and local setup fix remain recorded in 0.21.0; this
batch does not claim a commit, push or hosted rerun. Original M4 acceptance and
dependent M5/M6 tasks remain open and separately attributed.

### Workflow handoff

QOL04 is completed; QOL15 returns to queued for its broader remainder. All 109
finding IDs and earlier completion entries survive. The next bounded TODO batch is
**CF03 relationship-conflict witnesses**, a source-backed M2-origin enabler for M4
review. It precedes wider pair inspection and qualification navigation in the
existing source priority order. SC08 broader service extraction stays queued.
No replacement IDENTIFIED cycle has begun.

<a id="publication-reconnect-0210"></a>

## Publication reconnect and response ordering — 0.21.0 — 2026-11-13

Completed **QOL21** and the **localized SC15 publication request contract** in the
existing cycle. Refresh review status sits outside the disabled mutation fieldset.
Initial-load, polling and submission failures leave an explicit read-only reconnect
route; local draft settings and last displayed output links remain available.
Saved job settings restore only before local edits, including edits made before a
first successful load. Whole-page reloads still discard unsaved browser form edits.

Publication-local request generations and owned timers reject stale successes and
errors across load, start and poll. A separate pending-submission guard prevents a
newer read from enabling another write. An overlapping submit settles through a
fresh read-only reconciliation; reconnect never retries a POST. Existing durable
attempt identity, revision conflicts, backend locks and stage reuse are unchanged.
See [publication recovery](PUBLICATION-RECOVERY.md) for the same-address reconnect
boundary and opening the new address after a normal reviewer restart.

### Original scheduled tasks, completed

- [x] **QOL21 — keep publication reconnect reachable.** Keep explicit refresh or
  reconnect available independently of disabled publication mutation controls.
  Recover after failed initial load, polling failure and a restored local server;
  preserve unsaved settings, job identity, output links and actionable diagnostics.
  Reconnecting must not start or duplicate a publication.
- [x] **QOL21 + localized SC15 — order publication responses.** Fence overlapping
  load/start/poll responses and timers so a delayed success or error cannot replace
  newer readiness, settings or job state. Preserve backend locking, exact revision
  conflicts and existing restart/resume semantics. Limit shared request handling
  to this publication flow; broader SC15 panel abstraction remains queued.
- [x] **Qualify and archive the bounded batch.** Reproduce the retained controller
  failures, then test delayed/reordered success and error responses, repeated
  reconnect, saved settings and durable job restoration. Verify installed browser
  offline/restored-server flow and source/evidence preservation. Run focused/full
  regressions and relevant installed checks, record exact identity and limits in
  COMPLETED, reconcile QOL21 and the bounded SC15 portion, then replenish TODO.


### Scoped CI qualification enabler — SC19

The prior 0.20.0 hosted run `43330254583` reached pytest on Windows and Linux but
both jobs failed fixture setup: fresh checkouts had no `.cache` parent for the
configured `--basetemp .cache/pytest-ci`. No application assertions ran in that
failed hosted test step. The workflow now explicitly creates the parent in a Bash
setup step before pytest. `prior-hosted-ci-failure.json` retains both job failures;
`ci-qualification.json` records the reproduced missing-parent failure, successful
fresh-directory setup/test and final actionlint validation. This is local workflow
qualification; hosted success for 0.21.0 is not established. SC19 retains its
completed source-support scope. The prior 0.20.0 completion entry's pending hosted
result remains dated history, superseded by this subsequently observed failure.

### Verification and preservation

Evidence is retained in `.cache/publication-reconnect-20261112/`:

- `before.json` preserves the baseline at Git HEAD
  `e3a16eb33d5469fe7cef5e56a7a24e8c20861384`. Baseline controller/markup probes
  reproduce ten failures, including older readiness/job replies, expired timers,
  stale errors, initial saved-setting overwrite and refresh unlocking a pending
  submission. The completed-POST output URL case is included in
  `independent-baseline-03.json`; earlier baseline receipts remain intact.
  Preserved passing behaviors and original failure logs remain intact.
- Focused full-controller and backend regressions passed. Independent final probes
  passed all 12 cases. These execute the real JavaScript with
  generated DOM/deferred requests; browser evidence is recorded separately below.
- Final frozen full suite: **1557 passed, 16 skipped**, no
  failures/errors. Ruff and formatting passed for source, tests and scripts.
  `qualification-start.json` pins runtime, tests and the installed smoke script;
  runtime payload `5579bb919c4b460882deff02fdd40113ab2a5d5c90355e7435d3f69d7cf73aa4` covers **81 files**.
- Qualification preserves earlier failures: the broad focused run passed 68 tests
  with one Windows access-denied fixture setup error; that exact case passed on a
  fresh shorter path without code changes. The first full invocation was stopped
  after another fixture setup error. The next stopped at 253 passed / 3 skipped
  with one Unicode fixture failure because its child interpreter lacked UTF-8
  mode. `caption-fixture-encoding.json` proves the unchanged exact case fails
  with default Windows encoding and passes with `-X utf8`, matching CI's UTF-8
  environment. The final full invocation above uses explicit child UTF-8 mode;
  initial logs and the failed JUnit report remain preserved separately.
- Isolated installed **0.21.0** passed **154 CLI command checks** plus the
  targeted publication HTTP/resource checks recorded under
  `installed-01/result.json`. Generated two-image publication checks cover exact
  revision conflict, concurrent start rejection, read-only reconnect, late-stage
  failure, durable restart/settings/output restoration, explicit stage reuse and
  completed-request idempotence. Source/report/review evidence is preserved;
  generated publication attempts and outputs are separately recorded mutations.
  Byte snapshots exclude only the exact active publication synchronization lock
  file, whose held Windows handle cannot be read; evidence files are included.
- `browser-qualification.json` records the installed rendered publication flow,
  initial failure/reconnect, preserved unsaved settings, a real local server
  outage during polling, restored durable job/output links and repeated reconnect
  without another publication. Captured desktop header and initial-failure controls
  were visually inspected; blank scrolled captures and a later capture failure
  limit broader layout claims. The
  phase-only harness retains the same origin/session for the open-page outage;
  normal reviewer restarts may print a new address. Owned server/workers stopped.
  Temporary unmarked tabs remain subject to tool-managed turn-end cleanup; a
  failed verification-navigation error page could not be acquired for explicit
  closure. Clicking the actual application output link subsequently succeeded.
- `actual-baseline.json`, `actual-source.json` and `actual-installed.json` retain
  read-only checks of the selected collection: **399 source files / 564,441,065
  bytes**, **14 protected records**, model files, saved scores and the existing
  export remain unchanged. Assessment revision **63**, review revision **109**
  and assistant attribution survive. No actual publication, inference, import,
  new judgment or human acceptance was performed.
- `package-parity.json` binds final source/wheel/sdist/installed bytes and included
  documentation. `document-validation.json` checks all 109 IDs, task bodies,
  completion history and local links. `result.json` binds the final evidence.

This is source, generated-fixture, installed-command and bounded rendered-browser
qualification. It does not establish a full accessibility audit, general platform
qualification, new trainer/model results or human dataset acceptance. M4 acceptance
and dependent M5/M6 acceptance stay open; no new IDENTIFIED cycle has begun.

QOL21 is completed. SC15 returns to queued for its broader abstraction remainder,
with the publication-specific portion linked here. TODO next schedules **QOL04 +
localized QOL15** pair keyboard/focus work in PLAN order; that batch remains
unimplemented and broader QOL15 accessibility work remains queued.

<a id="artifact-coherence-0200"></a>

## Artifact snapshot coherence — 0.20.0 — 2026-11-12

Completed **CF22** in the existing cycle. Catalog summaries derive parsed values
and identity from the same captured metadata. Catalog verification and queries use
the captured SQLite payload, with all referenced metadata and standalone membership
checked again before return. Collection discovery retains checked job/binding/config
context and excludes changed dependent entries with explicit retry diagnostics.
Unaffected rows and historical/current distinctions remain available.

Trainer status checks captured export metadata, manifest, referenced metadata,
media and membership before reporting current qualification. Receipt metadata,
result and log are interpreted from one checked read set; detected changes or
incomplete discovery cannot retain an earlier current pass. Changed exports clear
the verification result. The reviewer pins artifact links to the inspected receipt
metadata digest, including after another refresh or a same-ID replacement. Legacy
valid receipts, historical failures, other pins, relocation and source-offline reads
remain supported. Inspection does not repair or rewrite evidence.

See [artifact snapshots and recovery](ARTIFACT-SNAPSHOTS.md). These checks detect
observed drift; they do not lock outside writers or guarantee future immutability.
General reader extraction (SC02), schema-reader work (SC06) and measured query
optimization (TM21) remain queued. No trainer/model adoption or acceptance change
was made.

### Original scheduled tasks, completed

- [x] **CF22 — return coherent catalog snapshots.** Derive parsed metadata and
  reported identity from the same captured bytes. Verify referenced artifacts
  against that snapshot and reject detected drift before returning catalog/query
  results. Preserve valid relocated exports and source-offline inspection. Do not
  rely on timestamps alone or require the whole SC02 reader-layer refactor.
- [x] **CF22 — bind trainer status to verified receipt/export snapshots.** Prevent
  an earlier passed receipt from appearing current after its receipt, manifest or
  export metadata changes during inspection. Preserve historical receipt identity,
  current versus historical distinctions and explicit stale/invalid diagnostics.
  Keep inspection read-only and avoid rewriting receipts or inferring acceptance.
- [x] **Qualify and archive the bounded batch.** Reproduce the retained deterministic
  read races, then verify metadata/manifest/receipt changes, same-ID rewrites,
  valid relocation, offline reads and unchanged artifact bytes. Run focused/full
  regression, installed catalog/trainer-status commands and affected status views.
  Record exact implementation identity, failures and qualification limits in
  COMPLETED, then reconcile CF22 and promote the next bounded candidate.


### Scoped push-qualification enabler — SC19

The requested baseline push exposed an existing workflow admission error before
any hosted jobs started: `.github/workflows/ci.yml` line 23, column 22 reported
`Unrecognized named-value: 'runner'` for the job-level `runner.temp` expression.
The correction sets `TRAINIME_HOME` in a Bash setup step from `$RUNNER_TEMP`,
writing the value to `$GITHUB_ENV` for later steps. This preserves isolated
application data on both configured runners without changing the frozen Python
payload. The original three CF22 task bodies above remain unchanged.

`ci-qualification.json` retains the rejected hosted run and official actionlint
validation of the corrected workflow. This is local workflow validation, not a
hosted Windows/Linux test pass. The hosted run for the final push remains pending.
SC19 retains its completed source-support state with this scoped correction;
no platform or human acceptance is inferred.

### Verification and retained evidence

Evidence root: `.cache/artifact-coherence-20261112/`.

- The completed 0.19.0 baseline was committed and pushed to `origin/main` as
  `a8d525f3ea82d9194c22f6e496a130637f9f3cbe` before CF22 development; the remote
  SHA matched. `baseline-git.json` records that handoff. The new source and workflow
  changes are a separate delivery.
- `independent-baseline-probe.json` reproduces four races against preserved 0.19.0:
  mixed catalog metadata/identity, late query drift, a trainer pass after export
  drift despite an expected QA hash, and a same-ID receipt replacement inheriting
  an earlier pass. Original bytes were restored. Eight initial failing catalog
  regressions are retained in `catalog-before-fix.*`; focused/final review evidence
  retains later corrections rather than erasing initial results.
- `independent-current-probe-02.json` retained a later failure: a receipt rewritten
  during the expensive final export verification could still appear passed. The
  final receipt fence now follows that export check, with controlling metadata
  checked after its payloads. `independent-current-probe-03.json` passes that race
  and all eight other independent cases; these probes preserve generated bytes.
- `catalog-final-focused.*` records **70 passed, 1 skipped**. That process had
  already loaded the collection module before the last narrow fence-order change.
  `catalog-final-order.*` separately passes all three final ordering/receipt cases,
  including the added regression. `catalog-contract.json` preserves this exact
  boundary; the full suite below runs against the final frozen source and tests.
- Final full regression: **1541 passed, 16 skipped**, with no
  failures or errors (`full-suite.xml`, `full-suite-timing.json`). Focused catalog,
  trainer, HTTP and deterministic race checks passed. Ruff and formatting checks
  passed for source, tests and scripts. `qualification-start.json` pins the exact
  source/test/smoke inputs used by final qualification.
- Isolated installed **0.20.0** qualification passed **154 command checks**
  (`installed-01/result.json`). `artifact-snapshot-coherence.json` checks catalog
  inspection/query on a relocated Unicode export and standalone index, with the
  original source offline; generated trainer receipt pass/failure/stale/invalid
  states; pinned artifact-link rejection; and recovery after exact restoration.
  Export/catalog/report/receipt bytes were preserved. Generated receipts are
  explicitly fixtures: no new trainer execution or import qualification is claimed.
- `browser-qualification.json` records live installed Training import controls,
  same-ID receipt replacement, export-drift rejection and restored status. Human
  acceptance remains false. Screenshot inspection also checked the affected Training import view.
  Owned tabs and servers were closed and generated artifacts were restored.
- `actual-source.json` and `actual-installed.json` record read-only inspection of
  the already selected collection: **399 source files / 564,441,065 bytes**, **14
  protected records**, model and saved-score files remain unchanged. Assessment
  revision **63** and review revision **109** remain intact. Existing export,
  catalog and trainer receipts were inspected without running inference/import or
  changing dataset acceptance. The checked export's **729
  files** remain unchanged and **3 catalog rows**
  were queried. Existing trainer evidence reports `passed`
  across **1 receipt(s)**. This checks existing
  evidence and does not establish a new trainer execution.
- Runtime payload `6fb884c880f747e3b7ad83462faa1fa228da75b254a9996e5fe27d72a3c6de2e`
  (**81 runtime files**). `package-parity.json` binds final
  source/wheel/sdist/installed bytes, tests, documentation and command ledgers.
  `document-validation.json` checks all 109 queue IDs, task bodies, history and
  local links. The phase `result.json` binds final evidence and qualification limits.

This delivery establishes source, generated-fixture, installed-command and browser
behavior within the recorded scope. It does not establish new model accuracy,
training/GPU results or human dataset acceptance. Required M4 acceptance and its
M5/M6 dependencies stay open; no new IDENTIFIED cycle has begun.

CF22 is completed in SHELVED. TODO now schedules **QOL21 + localized SC15**
publication reconnect/response ordering in PLAN order; that next batch remains
unimplemented. Only the localized SC15 publication portion is active; broader
frontend request abstraction remains queued within that row.

<a id="model-rule-contract-0190"></a>

## Configured model identity and saved-rule contract — 0.19.0 — 2026-11-12

Completed **CF24** and the scheduled **bounded SC06 saved-caption rule contract**
in the existing cycle. Configured fetch reuse, tagging, preparation/resume, cache
inspection and managed recovery verify requested model, repository and resolved
full revision before inference or default selection. Existing artifact hash checks
remain. Generic inspection and explicit custom revisions remain available; frozen
completed checkpoints can be verified without a local model when their retained
evidence is sufficient. Recovery retains rejected bundle bytes before replacement.

One checked resolver now supplies recorded caption rules to label evaluation,
model comparison and caption explanations. It validates complete current fields,
nested rules, canonical types/values, vocabulary, default threshold and recomputed
digest. Missing historical evidence and unsupported versions are explicitly
unavailable; malformed present evidence rejects. It never substitutes current model
settings or defaults. Raw score > cutoff behavior, caption policy, offline evidence,
assistant filtering and calibration/held-out separation remain intact. Rejection
precedes evaluation publication and comparison-exposure writes.

Use [model selection and saved rules](MODEL-RULE-CONTRACT.md) for operating and
recovery behavior. Identity binding is not publisher authentication or model-quality
acceptance. The broader SC06 central schema/legacy-reader proposal remains queued,
including stricter typing at export-only `caption_analysis_version` readers; this
batch preserves that existing contract and does not add it to scored-run metadata.

### Original scheduled tasks, now completed within their bounded scope

- [x] **CF24 — bind configured model selection to the verified bundle.** Before
  fetch reuse, tagging, preparation/resume, cache inspection or model-recovery
  success, verify the requested model, repository and resolved full revision
  against the loaded bundle. Preserve generic artifact inspection and existing
  artifact/file checksum checks. Reject mismatches before inference or threshold
  selection; retain mismatched artifacts through existing recovery mechanisms.
  Verify each mismatch, matching/custom-revision reuse, resume rejection,
  inspection without writes, preserved recovery backups and a generated ONNX
  execution. Give synthetic fixtures an explicit identity contract.
- [x] **SC06 — unify the bounded saved-caption rule contract.** Reuse one checked
  resolver in label evaluation, model comparison and caption explanations.
  Validate supported version, complete recorded rules, saved default threshold,
  canonical values, vocabulary and recomputed rule digest. Missing historical
  evidence must be explicitly unavailable or produce a precise operation failure;
  malformed present evidence must reject. Never substitute current defaults or
  load the current model to interpret saved scores. Preserve valid offline
  artifacts, caption semantics, human/assistant filtering and calibration/held-out
  separation. Verify missing versus malformed fields, unsupported versions,
  digest mismatch, threshold boundaries and consumer parity.
- [x] **Qualify and archive the bounded batch.** Run focused regressions, the full
  suite, installed CLI/recovery checks and the affected rendered comparison flow.
  Preserve source/model/evaluation artifacts and prior evidence. Record exact
  implementation identity, retained failures and qualification limits. Close
  CF24 after delivery; record only the saved-rule portion under SC06, leaving its
  broader schema/legacy-reader proposal explicitly queued within that row.


Dependencies and limits retained: completed CF21/CF23, existing bundle checks,
score readers and saved-rule replay. No general schema rewrite, model adoption,
threshold change or human reattribution was performed. Synthetic ONNX fixtures
now declare the configured model identity while retaining generated bytes and
their actual hashes; production validation has no fixture bypass.

### Verification and retained evidence

Evidence root: `.cache/model-rule-contract-20261112/`.

- Final regression coverage: **1473 passed, 16 skipped**,
  matched by exact test identity to the final collection. `regression-coverage.json`
  retains full-run counts and the complete CLI fixture rerun. Ten setup errors in
  the initial full invocation came from an older synthetic checkpoint that omitted
  model identity. The corrected fixture's **20 tests passed**; runtime source did
  not change. This is reconciled full-plus-focused coverage, not a claim that the
  initial full invocation exited cleanly.
- CF24 focused/regression checks: **128 passed** (`cf24-contract.json`). Final
  saved-rule checks: **230 passed** (`saved-rules-focused-final.*`). Independent
  caption UI entrypoints: **18 passed**. Ruff and format checks pass across source,
  tests and scripts (`ruff-final-*`, `format-final-*`).
- Independent review corrected two saved-rule error-classification edges before
  final qualification: unsupported future grammar and malformed present vocabulary
  combined with missing identity. Both fixes have regressions and independent
  reprobes. Initial evidence is retained in `retained-findings.md` and the focused
  logs; `independent-review.md` records the final bounded review.
- `installed-01/result.json`: isolated installed **0.19.0** qualification passed
  **145 command checks**, with generated ONNX interruption/resume and the existing
  recovery flows. New `model-binding-contract.json` checks model/repository/revision
  mismatches through read-only CLI cache inspection, generic inspection and exact
  backup preservation in managed recovery. Its injected fetch uses generated bytes;
  no publisher model was downloaded.
- `saved-rule-contract.json`: valid installed evaluation/comparison/explanation,
  missing rules, null rules, wrong digest and unsupported version were exercised.
  Invalid runs publish no evaluation and append no exposure. Exact fixture metadata
  and judgment bytes are restored; valid comparison succeeds afterward.
- `browser-qualification.json`: actual installed browser controls showed score
  **0.5 / cutoff 0.5 → Absent**, and **0.5 / cutoff 0.25 → Present**. A valid first
  model followed by an invalid second digest displayed the error without changing
  judgment bytes, attribution, revision or exposure. Reopening the verified runs
  succeeded without duplicate exposure. All generated judgments/viewers are
  assistant-attributed. Accessibility/DOM observations verify this functional flow;
  repeated screenshot-tool timeouts prevented a fresh pixel-layout review. Browser
  HTML/JavaScript was unchanged. Owned tabs and servers were closed.
- `actual-source.json` and `actual-installed.json`: read-only inspection preserved
  **399 source files / 564,441,065 bytes**, **14 protected records**, the selected
  model's three bundle files and **782 saved-run files**. Its existing saved rules
  and one saved caption explanation pass. Assessment revision **63**, review
  revision **109** and three label workspaces remain intact; human acceptance is
  false. No inference or actual-collection writes occurred.
- Runtime payload:
  `0eb1c6c19ecb48749180c3658df591a33d69f66a824947934c4f488885007a18`
  (**81 runtime files**). `qualification-start.json` preserves the initial frozen
  inputs; `qualification-final.json` records the one corrected test fixture.
  `package-parity.json` binds final source/wheel/sdist/installed bytes, all **62 test
  files**, documentation and command ledgers. `document-validation.json` checks
  workflow IDs, preserved task bodies, prior completion history and local links.

This qualifies source, generated fixtures, installed commands and live-browser
functional behavior. It does not establish a new visual layout review, physical
GPU/platform qualification, real-image model accuracy or human dataset acceptance.
No global installation, commit or release was performed.

CF24 is completed in SHELVED. SC06 returns to queued with this saved-rule delivery
linked and its broader remainder explicit. TODO now schedules **CF22** artifact
snapshot coherence in PLAN order; it is not implemented by this delivery. Required
M4 human acceptance and M5/M6 acceptance remain separate and open. No new IDENTIFIED
cycle has begun.

<a id="review-integrity-0180"></a>

## Judgment integrity and label-save recovery — 0.18.0 — 2026-11-12

Completed the scheduled **CF21/CF23** source batch in the existing cycle.
Assessment, correction-review and label records now receive strict shape,
attribution and history/current-state checks on reads and locked writes. A shared
pure replay validator aligns ordinary review edits with history/batch operations.
Invalid JSON, malformed actors/exposures/revisions and replay divergence fail
without rewriting the original evidence. Valid legacy unknown attribution,
record-carried attribution, restore/batch/clear semantics and offline reads remain
supported. Assessment membership stays bound to exact report/pilot identities.

The label reviewer uses one eligibility predicate for click, form submit,
Ctrl+Enter and Save + next. Empty filters hide the old image editor; pending,
failed or stale image requests cannot enable a save. Image retry preserves drafts;
Show all images restores a valid queue; conflict/reload failures retain unsaved
input until an explicit saved-label reload. The existing assistant/API judgment
contract remains available. See [the operating guide](REVIEW-INTEGRITY.md).

### Original scheduled tasks, now completed

- [x] **CF21 — validate persisted judgments consistently before use or mutation.**
  Validate and replay assessment current state/conclusion against history, check
  exact report/pilot image identities and supported record shapes, and use the
  same complete review-state validation for ordinary edits as history/batch
  operations. Close the label workspace's schema/revision, clear-event actor and
  exposure-validation gaps. Validate again under the existing write lock before
  appending. Keep legacy missing attribution explicitly `unknown`, retain valid
  historical event semantics and distinguish an absent legacy actor field from a
  present malformed actor. Preserve valid attribution carried by the record when
  an old event lacks a separate actor; do not downgrade it to unknown. Preserve
  invalid files unchanged with an
  actionable diagnosis; never silently repair or reattribute evidence.
- [x] **CF23 — enforce one label-save eligibility rule.** Route button clicks,
  form submission, save-next and Ctrl+Enter through the same current-selection,
  visible-membership, preview-ready and not-busy checks. Empty filters and failed
  or pending previews must not submit a hidden/stale image. Fence late image
  load/error events to their selection, preserve unsaved input during recoverable
  failures, and provide a usable return to a valid queue. Keep the existing
  nonbrowser judgment API and explicit assistant/human attribution contract.
- [x] **Qualify and archive the bounded delivery.** Add meaningful regressions
  for current/history divergence, malformed/legacy events, attribution, lock-time
  changes, absent-versus-malformed actors and rejected-write byte preservation.
  Exercise each label save path,
  delayed image events, empty-filter recovery and conflict retry. Inspect the
  rendered label and assessment/review journeys; run focused/full checks and
  installed-resource/command qualification appropriate to the actual changes.
  Record exact results, retained failures, implementation identity and limits in
  COMPLETED, then reconcile these two queue states. Do not reuse past test totals
  as evidence for the new implementation.


Dependencies and boundary retained: existing review-history replay and store
locking, frozen QA/label selections, and controller/browser harnesses. This is not
a database migration or general persistence rewrite. SC05/SC06/SC15 broader scope
is not completed by this batch.

### Verification and retained evidence

Evidence root: `.cache/review-integrity-20261112/`.

- Final regression coverage: **1356 passed, 16 skipped**
  across the full run and the final four-file focused run, matched against the
  final collected test identities. `regression-coverage.json` records the exact
  per-test reconciliation, source hashes and retained failures. The initial full
  run's fixture-construction failure is superseded by the corrected focused run;
  it is not presented as a clean full-suite invocation. The focused rerun also
  covers tests added after the full run collected.
- Ruff check and format check passed across source, tests and scripts
  (`ruff-*`, `format-*`). JavaScript controller syntax and the 12 actual-controller
  tests passed, including delayed callbacks, every save entry, empty membership,
  reload failure, revision conflict and draft preservation.
- `package-01-*` and `installed-01/result.json`: isolated installed **0.18.0**
  candidate passed existing command/recovery qualification and **17 new HTTP
  integrity requests**. Corrupt stores reject both reads and saves with damaged
  bytes preserved; exact restoration works; a programmatic assistant save,
  stale-revision rejection and correct retry succeed. Existing commands and
  HTTP checks are retained in their ledgers, not borrowed from earlier versions.
- `browser-qualification.json`: installed rendered desktop label and assessment/
  correction journeys passed on generated fixtures. Ctrl+Enter, empty-filter
  recovery, unavailable-image retry with a retained draft, two-tab conflict,
  explicit reload, Save + next and restored record diagnostics were observed.
  Browser-generated judgments are all assistant judgments. Delayed image races
  are controller-test evidence rather than manually timed browser evidence.
- `actual-source.json` and `actual-installed.json`: read-only compatibility with
  the selected collection preserved **399 source files, 564,441,065 bytes and
  14 protected records**. Assessment revision **63**, review revision **109** and
  all three label workspaces remain intact; human acceptance remains false.
- Runtime payload:
  `73f310a47d18778dc78a963a972b5c3fa57279c304f364cb90025e2801414a67`
  (**80 runtime files**). `package-parity.json` binds the final wheel, source
  archive, installed candidate, runtime/test sources and current documentation.
  `document-validation.json` checks workflow IDs, task preservation and links.
- Prior Windows temp-root permission failures, assessment/review test-fixture
  construction failures, the initial installed-path assertion and browser receipt
  assembly correction remain in logs and `retained-harness-failures.md`.
  They were corrected at the harness boundary; damaged application evidence was
  never automatically repaired or reattributed.

Qualification is source, generated-fixture, installed-command and rendered desktop
evidence. Full-history ordinary reads now cost O(history); no larger-scale
performance claim is made. This does not establish new model accuracy, GPU/native
device qualification, human review or M4–M6 dataset acceptance. Existing collection
files and acceptance records were not changed. No global install, commit or release
was performed.

CF21/CF23 are completed in SHELVED. TODO now schedules **CF24 + bounded SC06**
model-binding/saved-rule correctness in PLAN order; that implementation remains
unfinished. SC06's broader schema-reader proposal remains queued within its row.
M4 human acceptance is still the next required dataset acceptance. No new
IDENTIFIED cycle is opened.

<a id="workflow-source-reconciliation-20261112"></a>

## Source and backlog reconciliation — 2026-11-12

Completed the user's requested MIVIM review/planning task against the current
**0.17.0 working tree**, without changing runtime source, tests, package settings,
actual collection data or saved acceptance records. This is planning completion,
not implementation of the new findings or closure of the open cycle.

- Reconciled all **102 existing finding IDs**, preserving their actions,
  completion evidence, proposal conditions and original priorities; added
  **CF21–CF24, QOL21, TM21 and DP03**, for **109** queue entries.
- Refined the remaining scope of partially delivered candidates and added exact
  source observations, dependencies and verification boundaries in the
  [comprehensive source review](SOURCE-REVIEW-2026-11-12.md).
- Promoted only **CF21/CF23** into the next [TODO batch](../TODO.md#review-evidence-integrity).
  All eight prior unfinished TODO task bodies remain; M4–M6 human acceptance
  remains separately attributed and open. PLAN and IDENTIFIED received an
  in-cycle addendum, not a replacement review cycle.
- Retained generated fixtures/probes for persisted-judgment validation, label
  save eligibility, publication response ordering, metadata snapshot races,
  requested-model binding, saved-rule validation, configuration aliasing and
  atomic-write failure behavior. Performance proposals remain unmeasured. An
  unsuccessful malformed-receipt hypothesis and initial harness mistakes are
  retained as such rather than reported as application defects.
- Three independent subsystem reviews checked the final contracts. Two wording
  refinements were applied: absent versus malformed legacy actors, and explicit
  saved-rule version/digest handling without current-default reconstruction.

Evidence: `.cache/workflow-source-review-20261112/` contains before documents,
source hashes, subsystem audit notes, probe scripts/results and
`document-validation.json`. Document checks cover ID/state/link consistency,
retained task/action text and unchanged runtime/test/package inputs. No full
application suite, installed run, real browser, physical GPU/platform, model
quality or human acceptance check was rerun for this documentation task.

Return to [TODO](../TODO.md#review-evidence-integrity) for source development, then
archive actual delivery evidence and replenish from [SHELVED](SHELVED.md#current-source-priorities)
in PLAN order. The runtime payload remains
`73de3c746b8f06d06d5f29bd62bc9b20eff37fd58d27641ab1fd3932c1d720f1`.

<a id="review-preferences-0170"></a>

## Saved review filters and resume — 0.17.0, 2026-11-12

The promoted **QOL07** M4 batch is complete. The existing reviewer now keeps named
image-filter views and image/pair resume positions separately from corrections,
assessments and dataset acceptance. See [the guide](REVIEW-PREFERENCES.md) and
[qualification receipt](../.cache/review-preferences-20261112/result.json).
Required M4–M6 human acceptance remains open.

### Original promoted TODO tasks — completed

### Active continuation — recover review browsing

<!-- WORKFLOW_TASK_GROUP: review-preferences; SOURCES: QOL07; MILESTONE: M4 -->

Recover the exact report's image filters and last queue position across reviewer
relaunches, with named filter combinations. Depends on the existing immutable QA
identity and reviewer; browsing preferences remain separate from review decisions.

- [x] Implement bounded, atomic per-report browsing preferences outside source,
  report and review records. Preserve concurrent edits and invalid stored evidence;
  preference failures must not prevent reviewing the dataset.
- [x] Add named image-filter views and restore image/pair queue positions through
  the existing reviewer, including changing server ports. Honor explicit image
  links, preserve unsaved forms and provide clear preference retry/reset actions.
- [x] Verify restart/isolation, stale responses, invalid preferences, concurrent
  sessions and offline sources through core, HTTP, installed-package and rendered
  checks. Preserve original images/judgments and keep human acceptance open.

### Delivered behavior

Live preferences use a bounded application-data record keyed by canonical report
location and metadata hash. Atomic revision checks protect concurrent writers;
invalid stored evidence is preserved and preference failures leave review usable.
Saved filters, named views and the image position survive a different server port.
An explicit image fragment wins when opening the report URL. Dirty forms and stale
responses cannot silently replace current navigation or unfinished judgments.

Pair resume looks for its exact identity within the saved 20-row page. A changed
queue shows an explicit fallback and retains the old checkpoint until a user
selects a pair; it does not search all pages. Clear saved resume retains filters,
named views and the current on-screen forms. Standalone reports use content-based,
origin-dependent browser storage with best-effort cross-tab conflict detection;
identical copies under the same origin may share that browsing state.

### Verification

- Frozen complete suite: **1216 passed, 16 skipped**,
  zero failures/errors. All **56 test-source files** and **79
  runtime files** match the qualification freeze and tested wheel.
- Isolated installed-package qualification retained **120 existing command checks
  + 17 caption-explanation command checks**, and added **24 preference HTTP checks**.
  Different-port restart, report isolation, stale and invalid updates, source-offline
  reads, corrupt-store recovery and bounded preference-only writes passed.
- Browser interaction and layout evidence is linked through the qualification
  receipt. Screenshot availability and appearance qualification are recorded in the browser receipt.
  Assistant operational checks do not establish human usability acceptance.
- Read-only actual-report inspection preserved **399 source files** and **14
  protected records**, without creating a preference record or adding judgments.
  Source images, report artifacts, correction history and assessments stay unchanged.
- Closure preserves **102 source IDs**, **8 original TODO task bodies**, these exact
  **3 promoted task bodies**, and all prior completion history. Earlier interrupted
  or failing diagnostic evidence remains retained. Final source-archive document
  parity and the independent postclosure audit follow this workflow update.

Evidence is retained under `.cache/review-preferences-20261112/`. Source relocation
(NF09/CF19), broader model/training qualification and M4–M6 human acceptance remain
separate. This delivery does not start another IDENTIFIED cycle or imply a global
installation, commit, push or hosted-CI result.

<a id="caption-explanations-0160"></a>

## Saved caption rule explanations — 0.16.0, 2026-11-12

The promoted **TM09** M4 core-feature batch is complete. Exact image/tag inspection
now explains a saved model draft from its verified scores and frozen rules, without
inference, changing captions or recording judgments. See
[the guide](CAPTION-EXPLANATIONS.md) and
[qualification receipt](../.cache/caption-explanations-20261112/result.json).
Required M4–M6 human acceptance remains separate and open.

### Original promoted TODO tasks — completed

### Active continuation — explain saved caption rules

<!-- WORKFLOW_TASK_GROUP: caption-explanations; SOURCES: TM09; MILESTONE: M4 -->

Explain the saved draft for an exact image using verified saved scores and frozen
rules, so directory-preparation users can diagnose caption omissions and subset
proposals without inference or changing reviews. Depends on existing scored runs
and the delivered QOL09 comparison; it does not schedule source relocation.

- [x] Implement a reusable read-only explanation for selected, omitted, near-threshold
  and rating tags, exact threshold sources, subset predicates and literal additions.
  Replay the pinned caption rules against checked scores; reject inconsistent
  evidence and make unsupported historical versions explicitly unavailable.
- [x] Expose exact image/tag inspection through a configuration-independent command
  and the existing reviewer. Support prepared-workspace selection and offline source
  images; keep draft explanations distinct from overrides and effective captions.
- [x] Verify rule boundaries, corrupted/stale evidence, aliases, unavailable drafts,
  browser selection fences and preserved unsaved work. Qualify installed commands
  and read-only selected-collection examples; preserve source bytes, judgments and
  historical artifacts, with human acceptance separately open.

### Delivered behavior

The shared caption engine supplies a derived trace while preserving prior caption
outputs. It explains strict threshold comparisons and cutoff sources, explicit
drops, disabled character tags, rating-only evidence and inclusive near-threshold
margins. Every subset predicate uses observed raw tags, including caption-omitted
tags; expected-tag findings and overlapping matches remain visible. Literal
trigger/forced phrases and case-insensitive duplicate handling retain their origins.

`dataset caption-explain` uses an exact saved run or a checked prepared workspace,
collection and optional historical job. It supports relevant-tag pages and explicit
raw tag selection without current configuration, source images, model loading or
network access. Verified manifests remain authoritative over loose editable draft
text. Inconsistent evidence is rejected; unsupported or incomplete historical rules
are explicitly unavailable instead of replayed with current defaults.

The existing caption-comparison pane exposes lazy **Explain draft rules** inspection,
exact-tag search, bounded pages and separate subset/phrase details. Exact report,
image and captured-export bindings are checked. Missing original scores remain
unavailable even when an export retained caption text. Request and page fences
preserve unsaved corrections, assessments and other forms. The explanation describes
the saved draft; it does not establish the effective override, exported caption,
image truth, subset acceptance or model quality.

### Verification

- Final frozen-source suite: **1113 passed, 16 platform skips**,
  zero failures/errors, from `pytest-fresh.xml` with a fresh bytecode cache.
  Whole-repository Ruff check, format and JavaScript syntax checks passed.
  All **53 test-source files** match the freeze; exact skips and timings are retained.
- Isolated installed-wheel qualification: **120 existing command checks + 17 caption
  explanation command checks**. All **77 runtime files** match source, tested wheel,
  installed package and qualification source archive. Generated checks cover offline
  sources, exact current/historical job selection, aliases, requested/relevant tags,
  Unicode output, unavailable/corrupt evidence and missing optional score support.
- Independent frozen qualification: **108 passed** (88 core/related and 20 CLI),
  plus **1,024 deterministic differential cases** matching the previous caption
  engine's outputs. Review findings and their fixes remain in the independent receipt.
- Browser interaction records cover **12 observations**: relevant pages, exact-tag
  Enter activation, threshold equality, subset/phrase origins, unknown-tag recovery,
  preserved unsaved fields, offline sources and alias navigation. At a **390px**
  viewport the document measured **375px**; desktop geometry was checked at
  **1280px**, without horizontal document overflow. Both screenshot APIs timed out:
  **no screenshots or pixel-appearance acceptance are claimed**. DOM interaction and
  geometry evidence do not establish human usability or dataset acceptance.
- The installed package inspected **3 deterministic actual saved drafts through the
  core and the same 3 through report sessions**, plus **1 exact current-job CLI
  inspection**. These were read-only diagnostic explanations, not new image judgments
  or caption acceptance. All **399 source files / 564,441,065 bytes** and **14 protected
  records** retain their hashes; all **39 generated browser-fixture files** are
  restored unchanged. No source or historical artifact was rewritten.
- The first full-suite process was stopped after inherited pytest bytecode exposed
  an old checkout in `co_filename`. The stopped process, failed diagnostic recheck,
  pre-fix test failures and investigation receipts remain retained. Fresh-cache
  diagnostics passed, and only the complete fresh-cache suite supplies the final
  count above. This environmental failure did not require changing frozen source.
  The single offending cache entry was preserved and regenerated; the ordinary
  diagnostic test command also passes from the current checkout.
- This closure preserves **102 source IDs**, **8 prior TODO task bodies**, the exact
  **3 promoted task bodies**, and all earlier completion history. The coordinating
  agent rebuilds and checks the final source archive after this document closure;
  the tested wheel and runtime bytes remain frozen.

Evidence is retained under `.cache/caption-explanations-20261112/`, including the
fresh-suite JUnit/timings, package qualification, actual inspections, browser
observations/preservation, independent contract review and workflow audit.
NF09/CF19 relocation and M4–M6 human acceptance remain open. No new IDENTIFIED cycle,
global installation, training/model-quality qualification, hosted CI, commit or push
is implied by this delivery.

<a id="reviewer-recovery-0150"></a>

## Reviewer recovery — 0.15.0, 2026-11-12

The promoted **QOL08** M4 operational batch is complete. Empty queues and failed
reads now explain their state and offer relevant recovery controls. The existing
correction and assessment forms can recover after initial read failures without
reopening the page. See [the guide](REVIEWER-RECOVERY.md) and
[qualification receipt](../.cache/reviewer-recovery-20261111/result.json).
Required M4–M6 human acceptance remains separate and open.

### Original promoted TODO tasks — completed

### Active continuation — actionable reviewer empty states and recovery

<!-- WORKFLOW_TASK_GROUP: reviewer-recovery; SOURCES: QOL08; MILESTONE: M4 -->

Make the existing reviewer explain empty and unavailable states and provide direct,
read-only recovery actions. Build on QOL09's observed offline correction-form issue;
preserve exact selection, unsaved work, source checks and separate human acceptance.

- [x] Distinguish a report with no images from an image queue emptied by filters,
  and distinguish no unresolved pairs from no saved/proposed pairs or a failed
  pair load. Offer direct reset, all-pairs, snapshot or manual-comparison navigation
  only when applicable; do not imply empty queues establish dataset acceptance.
- [x] Show actionable missing/failed image and pair previews with bounded explicit
  retry and existing full-image access where applicable. Retrying a preview must
  preserve unsaved correction, assessment and pair fields and retain image identity.
- [x] Keep correction/assessment reload available after initial reads fail; allow
  recovery after source restoration without reopening the page. Fence late replies,
  prevent overlapping reload/save races and retain revision/reason checks. Only an
  explicit form reload may replace its unsaved values; recovery must not save data.
- [x] Verify no-data/filtered/pair/preview states, offline-to-online recovery,
  stale responses and preserved unsaved work. Retain rendered desktop/narrow,
  installed-resource and read-only actual evidence, original workflow tasks and
  source/judgment hashes; leave M4–M6 human acceptance separate.

### Delivered behavior

The reviewer distinguishes no report images, filters with no matches, no unresolved
pairs, no indexed/saved pairs and failed pair reads. Context-specific actions reset
filters, show all pairs, open the snapshot summary or reach manual comparison.
Empty queues never establish dataset acceptance; failed reads clear stale targets.

Preview failures expose explicit retry and existing full-image access where
applicable. A retry requests the same recorded image once and preserves unsaved
correction, assessment and pair fields. Browser inspection found that decoded-image
reuse could hide a changed or unavailable file even with `Cache-Control: no-store`.
Initial loads and retries now use fresh page/request identities, with stale-response
guards and the loaded image node reused rather than a second unguarded request.

Correction and assessment reload controls remain available after initial failure.
Successful explicit reload replaces only that form's unsaved values; failed reload
preserves its edits and revision baseline. Preview retry never reloads saved values.
Reload/save serialization and selection fences prevent late replies from replacing
newer forms. Existing reason, revision and source-content checks remain unchanged.
Recovery performs no save, inference, publication, source relocation or acceptance.

### Verification

- Final frozen-source suite: **987 passed, 16 platform skips**,
  zero failures/errors. Ruff check and format passed. All **50 test-source files**
  match the amended freeze; exact skips, UTF-8 logs and timings are retained.
- Isolated installed wheel: **120 command checks**, **21 recovery HTTP GETs**, and
  the existing **2 caption core inspections / 16 caption HTTP requests**. All
  **74 runtime files** match source, wheel, installation and source archive.
- Independent controller probes check empty/failed states, dirty-field preservation,
  overlapping requests, stale replies and fresh media request identities. The first
  qualification was superseded after the browser exposed decoded-image caching;
  its full-suite process was interrupted before completion. Earlier artifacts and
  that incomplete log remain under `first-qualification/`; they are not reported as
  a failing source-test result or used as the final freeze's qualification.
- Desktop/narrow browser interaction checks cover populated, all-pairs-reviewed,
  no-pair and legitimate zero-image reports, filter recovery, preview failures and
  source restoration. DOM, accessibility-tree, geometry and functional evidence are
  retained. Screenshot capture was unavailable: **no pixel-appearance acceptance is
  claimed**. This does not establish human usability or dataset acceptance.
- Installed actual read-only inspection covers the **355-image report**, **6 saved
  correction reads**, all/unreviewed pair queues (**96 / 46**)
  and existing assessments at correction revision **109**. Writes, directory
  creation and mutation entry points are guarded. No judgments or corrections change.
- All **399 original files / 564,441,065 bytes** and
  **14 protected records** retain their hashes. The 62-image assistant assessment
  remains revision 63, `human_accepted=false`. Generated faults restore all **95**
  fixture files, including hashes and modification times.
- The archive preserves all **159** prior paths and adds exactly the recovery guide
  and regression-test module (**161** files total). Final archive checks bind the
  completed documents, manifests and frozen tests; the final wheel must remain
  byte-identical to the isolated tested wheel.

### Handoff and limits

QOL08 closes the initial offline-form recovery limitation recorded in 0.14.0.
Retries use existing identities and original paths; they do not repair corrupt
source files, relocate a source, regenerate previews or add filter persistence.
A changed historical report can still require reopening it. Human acceptance,
broader relocation and storage changes retain their separate PLAN scope.

No model/GPU/trainer qualification, hosted CI, global installation update, commit
or push is claimed. The PLAN remains open for independently attributed M4 human
acceptance and later M5/M6 requirements. Continue eligible SHELVED work in PLAN
order; do not begin a new IDENTIFIED cycle before required acceptance is complete.

<a id="caption-comparison-0140"></a>

## Caption comparison — 0.14.0, 2026-11-11

The promoted **QOL09** M4 operational batch is complete. The image correction editor
shows the saved override, recorded source sidecar and pinned draft, with effective
keep/replace/remove outcomes before saving. See [the guide](CAPTION-COMPARISON.md)
and [qualification receipt](../.cache/caption-comparison-20261111/result.json).
Required M4–M6 human acceptance remains separate and open.

### Original promoted TODO tasks — completed

### Active continuation — compare caption candidates before correction

<!-- WORKFLOW_TASK_GROUP: caption-comparison; SOURCES: QOL09; MILESTONE: M4 -->

Compare the saved override, source sidecar and report-bound draft in the existing
image correction editor before saving. Reuse authoritative caption precedence;
preserve historical snapshots, source bytes and separately attributed acceptance.

- [x] Add one read-only caption comparison core bound to the exact QA image,
  input provenance and current review revision. Reuse override/sidecar/draft
  resolution; validate available captured or source evidence and distinguish
  absent, invalid and unavailable candidates without searching for a newer draft.
- [x] Explain the effective caption and keep/replace/clear outcomes, including
  literal phrase changes and full candidate text. Label frozen evidence and
  historical snapshot text accurately; do not claim derivative-specific export
  output, source-image validation, inference or semantic correctness.
- [x] Integrate a compact accessible comparison into the existing correction
  form. Preserve unsaved captions, labels, subsets and assessments on refresh or
  late responses; retain existing reason/revision guards and separate publication.
  Comparison requests must not save reviews or modify source sidecars/drafts.
- [x] Qualify group/export provenance, precedence and invalid evidence, aliases,
  offline inspection, read races, unsaved form state and desktop/narrow behavior.
  Retain installed-package/resource and actual read-only evidence, preserve the
  original workflow tasks, and leave M4–M6 human acceptance separate.

### Delivered behavior

One read-only comparison core binds the selected QA image, exact input provenance,
captured review history and current revision. It reuses export caption precedence
and whitespace normalization. Export reports use captured sidecar/draft evidence;
group reports inspect exact recorded sidecars and the pinned draft manifest. Group
draft-run metadata is checked against current recorded bindings, not described as
a captured digest when that digest was never recorded. No newer tagging run is chosen.

Candidate states distinguish present, absent, invalid and unavailable evidence.
Invalid or unavailable winning evidence does not silently fall through. A valid
override can remain effective while lower candidates report errors. Captions and
new snapshot/draft artifact reads are bounded at 1 MiB and 64 MiB respectively;
existing selected-inventory and whole-JSON review-history loading remains unchanged.
Read consistency checks cover changed, missing and unavailable evidence.

The existing correction form displays full candidate text with expandable provenance,
effective text beside the caption input and a bounded literal phrase comparison.
Changes count comma-separated phrase occurrences, not semantic meaning. Historical
snapshot text remains distinct from current and proposed text. Late responses and
revision changes cannot silently advance the save baseline or overwrite unsaved
captions, labels, subsets or assessments. Existing reason/revision guards and separate
publication remain in effect. Comparison reads neither open source image payloads
nor save corrections, create directories, run inference or publish output.

### Verification

- Frozen-source suite: **981 passed, 16 platform skips**,
  zero failures/errors. Ruff check and format passed; exact skips, logs and timings
  are retained. The full run uses UTF-8 in both runner and pytest processes.
- Isolated installed wheel: **120 command checks**, plus **2 caption core inspections
  and 16 HTTP requests**. All **74 runtime files** match source, wheel, installation
  and source archive. Checks cover candidate precedence, normalization, alias identity,
  read-only requests, invalid actions, offline group/export evidence and packaged UI.
- Independent generated-fixture probes cover exact lineage, strict histories,
  missing/corrupt evidence, malformed drafts, read races, metadata-only inspection
  and the distinct normalization/derivative boundary. An initial smoke exercise had
  a test-only tuple-versus-JSON-list comparison error; that failed evidence is retained,
  and the corrected smoke exercise and installed qualification passed.
- Rendered desktop and 390-pixel narrow checks verify accessible full captions,
  provenance wrapping, adjacent effective preview, preserved unsaved fields, stale
  save rejection, explicit reload, clear/replacement saves, exact aliases, source-offline
  evidence and changed-report failure/recovery. Generated-fixture corrections advance
  revision 11 to 14 while the report remains historical. Final frozen runtime and
  earlier iteration checks are distinguished in the rendered receipt.
- Installed read-only inspection of **3 actual images / 4 comparisons** at current
  and captured revision **109** matches frozen export source captions. The selection
  includes draft and override evidence and an image with derivative caption adjustment.
  The selected actual report has no sidecars; sidecar cases use generated fixtures.
  Actual review bytes and mtime remain unchanged; writes, directories, source-image
  reads and mutation entry points are guarded. No new judgments are recorded.
- All **399 original files / 564,441,065 bytes** and
  **14 protected records** retain their hashes.
  The 62-caption assistant assessment remains revision 63, `human_accepted=false`;
  earlier pilot judgments, exports and correction history are preserved.
- The archive retains all **155** prior paths and adds exactly
  four feature/test/guide files (**159** total). Final package
  checks bind completed documents, manifests and frozen tests; the final wheel must
  remain byte-identical to the isolated tested wheel.

### Handoff and limits

QOL09 is complete. These are source-caption choices, not derivative-specific export
predictions, semantic quality acceptance or proof that publication will succeed.
Existing offline correction-form recovery can require reopening the page after the
source returns; comparison refresh preserves form state and does not restore save
controls. This observed pre-existing limitation is recorded under queued QOL08.
NF09/CF19 relocation and whole-JSON history scaling remain separate work.

No model/GPU/trainer qualification, hosted CI, normal installation update, commit or
push is claimed. The PLAN stays open for independently attributed M4 human acceptance
and subsequent M5/M6 requirements. Continue eligible SHELVED work in PLAN order;
do not begin another IDENTIFIED cycle before required PLAN acceptance is complete.

<a id="review-changes-0130"></a>

## Review snapshot changes — 0.13.0, 2026-11-11

The scheduled **QOL10** M4 source-support batch is complete. The CLI and existing
Publish pane explain exact saved review differences before publication. See the
[review-changes guide](REVIEW-CHANGES.md) and [qualification receipt](../.cache/review-changes-20261111/result.json).
Required M4–M6 human acceptance remains separate and open.

### Original promoted TODO tasks — completed

### Active continuation — changes since a published review snapshot

<!-- WORKFLOW_TASK_GROUP: review-changes; SOURCES: QOL10; MILESTONE: M4 -->

Explain which saved corrections differ from an exact QA report and connect that
explanation to existing publication actions. Preserve the report, source files,
review history and separately attributed assessments.

- [x] Validate the report/input/captured-review lineage and compare its frozen
  records with current validated review state. Distinguish no change, history-only
  advancement and net image/pair changes; reject missing, truncated, divergent or
  inconsistent evidence rather than inferring continuity from revision numbers.
- [x] Expose exact changed identities and fields with bounded pages, report
  membership and selected-inventory compatibility. Use metadata only; distinguish
  saved-record changes from actual caption/export effects or live-source validity.
- [x] Connect one shared inspection core to `review-history changes` and the existing
  reviewer Publish pane. Resolve only explicit reports or the selected job's checked
  QA checkpoint, preserve request/selection identity, show the inspected revision,
  and provide existing guarded publication navigation without automatic writes.
- [x] Qualify group/export reports, restored-to-original and bulk history, missing
  or changed lineage, offline inspection, UI refresh and pagination, installed
  commands and rendered desktop/narrow behavior. Retain actual read-only evidence
  and original tasks; leave M4–M6 human acceptance separate.

### Delivered behavior

`dataset review-history changes` compares current saved reviews with an exact QA
report's captured group/export review evidence. Collection/workspace selectors use
the recorded completed QA checkpoint, or an explicit report; explicit run/config
selection requires a report. Bounded metadata checks bind checkpoint ownership,
input identity and declared artifacts without opening preview or source media.
Both histories use strict shared replay validation, including restoration and batch
events. The captured history must be an exact prefix of current history.

Results distinguish unchanged records, history-only advancement and net record
changes. Exact image/pair identities, before/after fields, full counts, report
membership and inventory compatibility are paged. A comparison identity binds
subsequent CLI pages. These are record differences, not predicted caption/export
effects or live-source validation. Unavailable or divergent evidence is an error.

The Publish pane refreshes after saved corrections, rejects late responses and
restarts pagination if inspected evidence changes. Bounded scrolling and collapsed
details keep publication controls accessible. Refresh preserves unsaved publication
settings; report changes after page opening require reopening. Inspection itself
does not save, publish, lock, repair, transfer acceptance or create directories.

### Verification

- Frozen-source suite: **922 passed, 16 platform skips**,
  zero failures/errors; Ruff check and format passed. Exact skips and logs are retained.
  An initial runner omitted the required UTF-8 mode and failed a Unicode recovery
  fixture; that failed run and reproduction remain recorded. Correcting the runner
  resolved the fixture without source changes; the final suite uses UTF-8 throughout.
- Isolated installed wheel: **120 command checks**, with
  **73 runtime files** identical across source, wheel, installation and source archive.
  New checks cover checked and explicit reports, group/export evidence, changes,
  assistant restoration to history-only, fresh unchanged snapshots, offline source,
  stale page identity and preservation of inspected files.
- Independent generated fixtures cover strict lineage, missing digests, truncated
  and divergent history, out-of-report records, batch/pair changes, portability,
  metadata-only reads and read races. Review corrected default checkpoint selection
  that unnecessarily read preview assets; dedicated coverage now guards that boundary.
- Rendered desktop and 390-pixel narrow checks verify filtered/paged differences,
  stale-page recovery, correction refresh, preserved unsaved settings, unavailable
  evidence and publication to a fresh unchanged report. A long expanded list found
  during visual review was replaced with bounded scrolling and disclosure controls.
  This is assistant interface qualification, not human usability acceptance.
- Installed read-only inspection of actual job `20261110T030017203730Z-0f3c5fa8` finds **unchanged**
  records at captured/current revision **109**, both for its exact QA checkpoint
  and the later explicitly selected corrected QA report. Actual review bytes and
  mtime remain unchanged, with write/live-source validation entry points guarded;
  the independent explicit-report probe also forbids source-media opens.
- All **399 original files / 564,441,065 bytes** and
  **14 protected records** retain their hashes.
  The 62-caption assistant assessment remains revision 63, `human_accepted=false`;
  earlier pilot judgments, exports and correction history are preserved.
- The archive retains all **150** prior paths and adds exactly
  five feature/test/guide files (**155** total). Final package
  checks bind the completed documents, manifests and frozen tests; the final wheel
  must remain byte-identical to the isolated tested wheel.

### Handoff and limits

QOL10 is complete for review-record comparison and existing publication navigation.
QOL09 caption comparison, NF09/CF19 relocation and whole-JSON history scaling remain
queued. No model/GPU/trainer qualification, hosted CI, normal installation update,
commit or push is claimed. The PLAN stays open for independently attributed M4 human
acceptance and subsequent M5/M6 requirements; continue eligible SHELVED work without
starting another IDENTIFIED cycle prematurely.

<a id="bulk-review-0120"></a>

## Reviewed bulk annotation — 0.12.0, 2026-11-11

The scheduled **NF11/QOL06** M4 source-support batch is complete. Exact image
membership, full previews and one atomic attributed batch improve review throughput.
See [bulk-review commands](BULK-REVIEW.md) and the
[qualification receipt](../.cache/bulk-review-20261111/result.json).
This CLI delivery preserves the separate M4–M6 human acceptance requirements.

### Original promoted TODO tasks — completed

### Active continuation — reviewed bulk annotation

<!-- WORKFLOW_TASK_GROUP: bulk-review; SOURCES: NF11,QOL06; MILESTONE: M4 -->

Improve correction throughput for an explicit finite image selection. Preview every
selected path/hash and its before/after state independently of filters; keep source
images, captions, published artifacts and human assessments unchanged.

- [x] Add validated bulk label/subset/inclusion changes for exact image paths, with
  complete visible membership, canonical operations and a read-only preview bound
  to current review bytes/revision and selected artifact context. Reject duplicate,
  missing, invalid or ineligible targets; do not infer selection or accept model tags.
- [x] Apply the inspected changes atomically under the existing review lock after
  revalidating all selected source identities and graph consistency. Record one
  attributed batch with contiguous per-image history revisions, preserving unrelated
  fields and prior events; retain individual history inspection/restoration and
  reject stale, malformed, linked, conflicting or partially writable work.
- [x] Expose cohesive preview/apply CLI commands for registered collections,
  preparation workspaces and explicit runs, sharing selection/continuation contracts
  with review history. Show every selected member and exact changes, provide guarded
  continuation commands, and keep publication and acceptance separate from editing.
- [x] Qualify atomic success/failure, operation semantics, no-op behavior, source
  and selection drift, history compatibility, package commands and actual read-only
  preview. Preserve existing source/judgment evidence and archive original task
  bodies without completing M4–M6 human acceptance.

### Delivered behavior

`dataset review-batch` previews by default. Registered collection, preparation
workspace and explicit run/configuration selectors use shared contracts with
`review-history`. Supply repeated exact image paths or a bounded UTF-8 JSON path
list. Every selected path/hash, current/proposed record and changed/unchanged count
is visible independently of filters. Labels, subsets and inclusion decisions are
explicit reviewed values; there is no model-tag acceptance or bulk caption edit.

Apply requires the current revision, exact preview identity, reason and actor kind.
The preview binds operations, complete membership, review bytes/revision, artifact
context and CLI selection; selection files also bind their exact bytes. Under the
shared writer lock, apply rechecks these identities and all selected source files,
including unchanged members, then validates group consistency before one atomic
publication. Failure cannot partially save image changes. True no-ops retain the
revision and history; explicit reviewed-empty states remain distinct from absence.

Changed images receive contiguous history revisions linked by one batch identity.
The complete membership descriptor is stored once; subsequent events carry compact
references. History validation checks the batch's membership, operations, ordering
and reconstructed state. Original events and unrelated caption/annotation fields
survive. Individual batch members can be restored through review history, and
ordinary later edits remain compatible. Publication remains a separate continuation;
guidance failure cannot misreport a committed batch as failed.

### Verification

- Final frozen-source suite: **848 passed, 13 skipped**,
  zero failures/errors. Ruff check/format passed. Exact platform skip reasons and
  commands remain in the receipt; unavailable host capabilities are not qualified.
- Isolated installed package: **102 command checks** and
  **72 payload files** matching source, wheel, archive and installation. Twelve new
  bulk commands exercise complete membership, atomic apply, stale-preview rejection,
  unchanged batches, changed no-op sources, selection-file drift, per-image history
  restoration, offline preview and duplicate rejection. Ordinary later edits and
  source/export/caption preservation are checked in the generated fixture.
- Focused source tests and independent generated-fixture review cover complete or
  rejected publication, reviewed-empty semantics, malformed provenance, source and
  selection drift, lock contention and compatibility with existing review history.
  Independent injection exposed a source-replacement window between hash checking
  and file-state capture. Pre/post-verification identity checks close that window;
  the exact failed probe and its successful rejection after the fix are both retained.
- Installed read-only preview of **two explicitly selected actual images** succeeds
  against job `20261110T030017203730Z-0f3c5fa8` at correction revision **109**. Write and live-source
  validation entry points were guarded. The diagnostic preview reports
  **0 changed members**; apply was not invoked and no new
  actual judgments were saved.
- All **399 original files / 564,441,065 bytes** and
  **14 protected records** retain their hashes.
  The 62-caption assessment remains revision 63 with assistant attribution and
  `human_accepted=false`. Earlier pilot judgments, exports and revision-109 history
  remain unchanged.
- The archive retains all **144** previous paths and adds
  exactly the six feature/test/guide files (**150** total).
  Final package qualification checks the completed documentation and manifests;
  its wheel must be byte-identical to the isolated tested wheel.

### Handoff and limits

NF11/QOL06 is complete for CLI batch review with visible explicit membership.
No graphical bulk controls or bulk undo are claimed. History uses the existing
whole-JSON store; this is not completion of SC10/TM18 scaling work. NF09/CF19 source
relocation remains queued. Source images, sidecars, published artifacts and report
assessments are unchanged by editing. This batch adds no real-model/GPU/trainer
qualification, hosted CI, normal installation update, commit or push.

The next required PLAN acceptance remains the independently attributed M4 human
conclusion, followed by M5/M6 acceptance. The PLAN stays open; continue eligible
source support through SHELVED without starting another IDENTIFIED cycle.

<a id="review-history-0110"></a>

## Review history and guarded restoration — 0.11.0, 2026-11-11

The scheduled **NF10** M4 operational enabler is complete. This adds a CLI history
viewer and explicit correction recovery within the existing PLAN; human acceptance
remains separate. See [review-history commands](REVIEW-HISTORY.md) and the
[qualification receipt](../.cache/review-history-20261111/result.json).

### Original promoted TODO tasks — completed

### Active continuation — review history and guarded restoration

<!-- WORKFLOW_TASK_GROUP: review-history; SOURCES: NF10; MILESTONE: M4 -->

Make saved image/pair corrections recoverable through the existing review store.
This is operational review support; pilot assessments and human acceptance remain
separate. Original images, sidecars, published exports and prior history stay intact.

- [x] Add read-only, validated image/pair history with bounded result pages, exact
  event identity and before/after changes. Preserve unattributed legacy events and
  distinguish the initial absence of a decision from explicitly reviewed emptiness.
- [x] Preview restoration of a selected revision's before or after state. Apply only
  with a matching preview identity and current revision, verify affected source
  identities and group consistency under the review lock, and append an attributed
  restore event. Replace/remove the exact target record without merging later fields
  or changing unrelated reviews; reject stale, malformed, linked or conflicting work.
- [x] Expose history and preview/apply through a cohesive CLI with named-collection,
  workspace and explicit-run selection. Bind collection selection to its job and
  configuration, retain offline read-only history, and print exact continuation
  commands. Keep source relocation, bulk edits and acceptance records outside scope.
- [x] Qualify image/caption/annotation and pair/evaluation restoration, first-edit
  removal, restoring a restore, concurrency/conflict/source failures, immutable prior
  artifacts, isolated installed commands and read-only actual history inspection.
  Archive evidence and original task bodies without completing M4–M6 human acceptance.

### Delivered behavior

`dataset review-history list|show|restore` accepts a registered collection,
preparation workspace, or explicit similarity run/configuration. Lists show exact
image/pair identities, revisions, actor/reason and before/after changes with bounded
result pages. Show distinguishes the historical edit from the current restoration
preview. Legacy actors remain unknown. Historical content that no longer matches
the selected inventory or pair policy cannot be restored to new content.

Restore defaults to a read-only preview. Its checksum binds current review bytes,
revision, selected event, target state and artifact context; CLI selection also
binds registry/job/configuration identity. Explicit apply rechecks selection under
the existing writer lock, verifies affected source bytes and graph consistency,
and atomically appends an attributed restore event. It replaces the complete
selected record or removes it when restoring before a first edit. Later fields
cannot survive through merging, and restoring a restore uses the same contract.
Unchanged targets do not append a duplicate revision. Existing normal edits remain
compatible with the new event history.

History sequence, typed records, identity continuity, restore provenance and
replayed current-state equality are checked before trusting a target. Duplicate
JSON keys and nonfinite values are rejected. Read-only operations create no locks,
logs, directories or reports; rejected selections do not trigger repairs. Failures
in post-save continuation guidance remain separate from an already committed
revision. Existing exports and assessments are immutable; continuation commands
respect the preparation implementation guard and point to refresh or a new job.

### Verification

- Final-source suite: **790 passed, 13 skipped**, with
  zero failures/errors. Exact commands, timings and platform limitations remain
  in the receipt; skipped filesystem capabilities are not treated as qualified.
- Isolated installed package: **90 command checks** and
  **69 payload files** matching the source, wheel,
  source archive and installation. Thirteen added history commands cover exact
  caption/annotation and pair/evaluation restoration, stale-plan rejection,
  first-edit removal, reversing a restore and offline reads/previews. Fixture
  restoration events are explicitly assistant; source/export bytes are preserved.
- Focused tests cover source/context/store drift, history corruption, graph
  conflicts, atomic failure, shared locking, selection changes, ordinary subsequent
  edits, malformed data, source links and post-commit guidance failures. Independent
  review identified an identity-switch risk within a pair key and a misleading
  post-commit failure response; focused regressions verified both fixes before
  final qualification.
- Installed read-only inspection of the selected collection reads all **109**
  historical correction events (**57 image, 52 pair**) and previews selected image
  and pair states. Legacy actor metadata remains **unknown for all 109 events**;
  historical reasons are retained without inventing attribution. The correction
  store's bytes and mtime remain unchanged. Writes and live source-validation entry
  points were guarded during these inspections; no restoration was applied.
- All **399 original files / 564,441,065 bytes**,
  **14 protected records**, and frozen source payloads
  retain their hashes. The additional protected record is the actual revision-109
  correction store. Separately, the 62-caption assessment stays at revision 63 with
  assistant attribution and `human_accepted=false`; prior pilots and exports remain.

Supporting development runs, review findings and their limits remain retained in
the phase directory. They are not substituted for the final frozen-source suite
or isolated installed-package evidence.

The first package build was deliberately stopped after 318 seconds while the
backend traversed ignored cache/model/test trees. Its failed exit and logs are
retained. Enabling `skip-excluded-dirs` completed the rebuilt archive in
3.86 seconds with the runtime payload unchanged.
Archive coverage checks preserve all 139 prior paths and
add exactly five NF10 files (144 total); ignored operational
trees remain excluded. This is measured build evidence, not a general performance
benchmark or completion of the separate storage/scaling proposals.

### Handoff and limits

NF10 is complete for CLI history viewing and guarded recovery. No new graphical
panel is claimed. Pagination bounds responses, not the existing whole-JSON store's
memory or replay cost; SC10/TM18 scaling proposals remain separate. NF09/CF19 source
relocation and bulk edits remain queued. This batch performs no user-collection
restore, new real-model inference, GPU/trainer qualification, hosted CI, normal
installation update, commit or push.

The next required PLAN acceptance remains M4 human review, followed by M5/M6
dataset and user conclusions. This operational feature neither supplies those
judgments nor opens a new IDENTIFIED cycle. Follow SHELVED's promotion rules for
the next eligible bounded continuation.

<a id="cache-readiness-0100"></a>

## Verified inference-cache readiness — 0.10.0, 2026-11-10

This completes **CF17's live-cache remainder**, following the preparation,
publication and receipt-navigation work recorded below. The
[qualification receipt](../.cache/cache-readiness-20261110/result.json) retains
source identity, test/package results, actual collection inspection and limits.
Use [the preparation guide](PREPARATION.md#check-cached-inference-progress).

### Original promoted TODO tasks — completed

### Active continuation — verified inference-cache readiness

<!-- WORKFLOW_TASK_GROUP: cache-readiness; SOURCES: CF17 -->

Finish CF17's cache-progress support for preparation jobs using an explicit
inspection. Exact cache identity requires the active ONNX providers and options;
the requested check may load the locally retained model and initialize its session.
It performs no image inference, downloads, cache repair or source/application writes.

- [x] Add bounded, identity-checked score-cache reads shared with inference, with
  separate valid, missing and invalid entries; preserve corrupt files and reject
  linked or oversized archives without scanning unrelated namespaces.
- [x] Add `dataset status --verify-cache` for the selected preparation job. Validate
  its inventory and model binding, determine the actual current-session namespace,
  and report eligible occurrences, unique contents and current cached progress.
  Check current source membership/bytes separately; unavailable prerequisites must
  remain explicit rather than becoming zero hits or a claim of resumability.
- [x] Keep cache inspection separate from completed artifact integrity, current
  versus historical jobs, implementation compatibility and human acceptance. Existing
  caption-only jobs need no model/session; default status and artifact verification
  remain offline-safe. Provide exact-job continuation guidance without auto-resume.
- [x] Qualify interrupted inference and verified cache reuse on generated ONNX
  fixtures, corrupt/missing cache entries, source/model/provider changes, read-only
  actual collection inspection and installed commands. Archive task bodies, evidence
  and limits while preserving prior reviews and the open human acceptance tasks.

### Delivered behavior

`dataset status --verify-cache` verifies the selected job's inventory and local
model binding, then initializes its configured ONNX session to observe the exact
provider/options namespace. It checks only expected eligible content, separating
image occurrences, unique vectors, valid/missing/invalid cache entries and source
availability. Compressed inputs, expanded members and NPY allocation headers are
bounded before loading; inference uses the same checksum/identity validator.
Corrupt entries remain untouched. The check performs no predictions, downloads,
cache repair or application-artifact writes.

Whole-source membership and bytes, including caption sidecars, are checked
separately from stored vectors. Current and historical job selection, application
compatibility and completed artifacts retain their independent meaning. Completed
tagging and verified recoverable publications do not depend on live cache/model
availability for continuation. Missing entries alone are normal remaining work.
Ordinary status and `--verify` remain offline-safe; existing-caption checks do not
load the optional model runtime. Diagnostics show bounded corrupt paths and exact
job commands without resuming or selecting another job.

### Verification

- Final-source suite: **743 passed, 12 platform skips**,
  zero failures/errors; exact commands, durations and skip reasons are retained.
- Isolated installed package: **77 command checks** and
  **67 payload files** matching source, wheel, source
  archive and installation. Generated ONNX interruption leaves a valid cached
  vector; resume reuses one vector, infers one and reuses one exact-byte alias.
  Corruption, offline sources and missing optional runtime remain separate checks.
- Generated source tests cover changed providers/options/preprocessing, changed
  model/source/inventory, oversized and deceptive arrays, unavailable prerequisites,
  historical jobs, and publication recovery after checkpoint failure. No GPU
  execution is implied by synthetic provider identity changes.
- Installed read-only inspection of the actual selected `pilot-dir` verifies
  **396 eligible occurrences** and
  **381 unique contents**: cache counts
  **381 valid, 0 missing,
  0 invalid** under the observed current runtime.
  Completed artifacts verify; the older job remains separately identified and no
  resume is attempted. Prediction, download and cache publication entry points were
  guarded, and inspected cache bytes/mtimes remained unchanged.
- All **399 original files / 564441065 bytes** and
  **13 protected records** retain their hashes.
  The 62-caption assessment remains revision 63 with assistant attribution and
  `human_accepted=false`. Earlier pilot labels, representative judgments, review
  revisions, exports and trainer receipts remain intact.

Development failures are retained rather than erased: an initial test command
named a nonexistent doctor test, the default Windows pytest temp root was denied,
and the first new smoke helper omitted its required validation configuration.
Corrected fresh-local tests and the final installed run supersede those attempts.
An independent review reproduced a false new-job recommendation after tagging
publication/checkpoint interruption; the final regression verifies recovery without
new inference. Supporting focused evidence is not relabeled as final-suite evidence.

### Handoff and limits

CF17 is complete within its recorded preparation/publication/repair-recovery scope.
No user-collection repair, new real-model inference, GPU qualification, hosted CI,
global installation change, commit or push occurred. Cache inspection establishes
current reuse evidence, not model accuracy, a guarantee about later runtime state,
or human acceptance. M4 human review remains the next required PLAN acceptance,
followed by M5/M6 dataset and user conclusions. Optional proposals retain their
SHELVED conditions; the next eligible support batch must be promoted with its IDs.
No new IDENTIFIED cycle is opened.

<a id="recovery-browser-090"></a>

## Recovery receipt navigation and guarded restoration — 0.9.0, 2026-11-10

The scheduled operational continuation completes **QOL18** and **CF17's recovery
receipt-navigation portion**. The live inference-cache progress remainder of CF17
stays queued. This uses the existing PLAN and source findings, without opening a
new IDENTIFIED cycle or recording human acceptance. The [qualification receipt](../.cache/recovery-browser-20261110/result.json)
retains executable identity, test/package evidence, preservation checks and limits.
See the [recovery browser guide](RECOVERY-BROWSER.md) and [recovery contract](RECOVERY.md).

### Original promoted TODO tasks — completed

### Active continuation — recovery receipt navigation

<!-- WORKFLOW_TASK_GROUP: recovery-browser; SOURCES: QOL18,CF17 -->

Continue the authorized directory usability/recovery phase with QOL18 and the
receipt-navigation portion of CF17. Existing removal, restore, collision and package
repair receipts provide the inputs. Human acceptance stays separate; NF10's review
history viewer is not collision undo and is not part of this batch.

- [x] Deliver QOL18's read-only recovery operation browser over known application
  receipt locations, showing affected paths, retained recovery locations and saved
  status. Support exact source/kind/status filtering, offline sources and isolated
  errors for malformed or unavailable records without modifying receipts or backups.
- [x] Bind selected receipts to exact path and metadata identity; show checked,
  copyable continuation commands. Caption restore must reject stale selected
  receipts. Collision retry must explicitly retain its existing whole-source scope;
  package recovery must use current installation diagnosis, never historical targets.
- [x] Connect diagnosis and operation results to recovery navigation without new
  Home choices. Keep list/show reachable without optional/native dependencies,
  nonmutating even on errors, and separate saved history from current integrity.
- [x] Qualify interrupted/conflicting/legacy receipts, multiple repair kinds,
  offline reads, malformed peers, identity changes and installed command journeys;
  archive this batch's evidence and preserve existing human acceptance and history.

### Delivered behavior

`dataset recovery` lists known application-owned removal, restoration, collision
and package-repair receipts. Source, kind and saved-status filters help locate an
operation without searching image trees. Missing or malformed metadata appears as
an isolated error while valid peers remain visible. Listings expose recorded paths,
backup locations and progress; source images can be offline. Neither listing nor
`show` opens workers, hashes source or backup contents, creates logs/locks, or repairs
journals. Saved `running` and failed states remain historical evidence, not claims
of liveness, current damage or artifact integrity.

`dataset recovery show <full-id>` selects an exact path-and-metadata identity.
Removal IDs also bind the dependent plan. Selection is rechecked before returning
commands; shortened IDs, stale records and changed plans reject. Shell examples
preserve spaces, Unicode and alternate application homes, with structured argument
arrays and environment settings available in JSON.

Removal actions reuse the existing preview and explicit restoration commands with
`--expected-sha256` and `--expected-plan-sha256`. The selected receipt and plan are
checked before changes and reloaded under the source lock. Existing journal, backup,
source-image and no-clobber checks still govern restoration. Legacy receipts do not
gain missing image evidence from browsing. Invalid selected previews return locally
without creating error logs, captions, locks or operation reports.

Collision actions deliberately offer the registered source-wide tf001 preview;
they do not imply selected-receipt execution, filename undo or automatic assignment
of ambiguous captions. Package actions inspect the current installation through
`trainime doctor --dryrun`, never execute a historical wheel or installation target.
Restoration receipts point back to the original removal and are not an undo action.
QOL18's original NF10 cross-reference is retained as historical wording; NF10 is the
separate review-history viewer and is not delivered by this receipt browser.

Both installed and module launchers route navigation before optional UI/native
imports. Diagnosis distinguishes recovery history from current package health;
unreadable history is a separate warning. Removal and collision summaries print
copyable navigation back to their recorded home and source. The four-choice
Trainime Home menu and existing repair dispatch remain unchanged.

### Verification

- Full final-source suite: **684 passed, 8 skipped**, zero
  failures or errors. Skips and exact command timing remain in the qualification
  receipt; platform skips do not qualify unavailable filesystem behavior.
- Isolated installed 0.9.0 package: **70 command checks**;
  **66 executable/resource payload files** match the
  source, wheel, source archive and isolated installation. This is installed
  generated-fixture evidence, not qualification of the user's normal installation.
- Recovery journeys exercise real generated removal/restore receipts, selected
  receipt and plan guards, source-wide collision preview and retained ambiguous
  captions, current-installation package guidance, offline mixed history and
  malformed peers. Missing UI, image, lock and native dependencies do not prevent
  read-only navigation. Previews and rejected selections preserve fixture bytes.
- Focused tests retain legacy, partial/interrupted, conflict, traversal/link,
  metadata-change and error-path cases. Browser reads do not substitute for explicit
  restoration verification or independent source-preservation checks.

The initial CLI development test's Unicode fixture failure is retained in
`.cache/recovery-cli-090-tests-initial.xml`; its fixture was corrected and the final
suite supersedes that development result. Earlier focused passes are supporting
evidence, not relabeled as full final-source qualification. Historical receipts and
earlier 0.6/0.7/0.8 evidence remain intact.

### Workflow handoff and limits

QOL18 is complete. CF17's preparation inspection and recovery receipt navigation
are delivered; its live inference-cache progress remainder remains queued. No
automatic cleanup, collision undo, new model inference, GPU qualification, hosted
CI run, global installation change, commit or push is claimed. All repairs in the
new execution checks target generated fixtures; no actual user collection repair
or new human judgment is performed by this batch.

The next required PLAN acceptance remains CF07/M4 human review, followed by CF08/M5
dataset acceptance and CF10/M6 user conclusion. Existing assistant judgments remain
assistant evidence. Further candidates retain their source IDs and scheduling
conditions in SHELVED; follow its TODO promotion handoff while PLAN stays open.

<a id="collection-navigation-recovery-080"></a>

## Saved collections, exact selection and recovery inspection — 0.8.0, 2026-11-09

The user-directed operational batch completes **NF07** and **QOL14** for explicitly
registered preparation collections and delivers the scheduled **CF17** preparation
recovery portion. Human acceptance remains independently recorded in M4–M6. Broader
repair browsing and live inference-cache inspection were not silently included.
The [qualification receipt](../.cache/collection-recovery-20261109/result.json)
links source identity, actual collection checks, test/build evidence and limits.
See [collection commands](COLLECTIONS.md) and [recovery](RECOVERY.md).

### Original promoted TODO tasks — completed

### Active continuation — saved collections and actionable recovery

<!-- WORKFLOW_TASK_GROUP: collection-recovery; SOURCES: NF07,QOL14,CF17 -->

The user authorizes the next directory-to-dataset usability/recovery batch while
human acceptance stays separate. PLAN's operational addendum permits this work.

- [x] Deliver NF07's local catalog of explicitly registered preparation workspaces:
  persist stable collection identity and optional names, list only registered
  roots, and expose current reviews, jobs, run/export/receipt metadata with errors
  isolated per entry. Listing must be read-only and work with source images offline.
- [x] Complete QOL14 selection by collection and exact job/run identity, with
  source/stage/status/date filters and usable commands. Detect stale selections,
  reject ambiguous names and never silently choose another collection or job.
- [x] Complete bounded CF17 preparation recovery visibility: show ordered stage
  state, retained current/prior attempts and pending outputs; distinguish verified
  reuse, retry, review refresh and manual artifact inspection. Fix deterministic
  retry loops and preserve every retained artifact. Publication inspection must
  not instantiate recovery workers or mutate their journals.
- [x] Verify generated failure/recovery journeys, multi-collection isolation,
  offline/read-only listing, stale selection rejection and installed commands;
  reconcile this batch into COMPLETED and retain the existing human acceptance.

### Delivered behavior

CLI preparation remembers a validated workspace, including a retained interrupted
job, without changing its preparation outcome if registration fails. Preview never
registers anything. `dataset collections` lists only explicit registrations;
`collections add <workspace> --name artwork` names an older workspace. Registration
uses stable workspace/source identity, an atomic locked registry and unique names.
Unregistering removes only the navigation entry, preserving all application data.

`collections show` presents compact job history and guarded continuation commands.
`dataset runs --collection artwork` filters by source-bound collection, stage,
recorded status and inclusive UTC dates. Exact record IDs bind canonical artifact
path and metadata checksum, with the source checked against the selected collection.
Malformed/missing records are isolated rather than hiding valid peers. Current
review revision is separate from snapshot revision; trainer receipts are associated
with exact export metadata/manifest identities, and stale same-path receipts remain
distinct. Listing works while original images are offline and never instantiates
reviewer/publication workers, scans source image trees or repairs journals.

`collections review` verifies the chosen QA record, source, payloads and compatible
configuration/write roots before opening the existing loopback reviewer. Generated
commands carry exact identities and shell quoting. Metadata-only listing and saved
status remain distinct from artifact verification, process liveness and human
acceptance. The four-choice Trainime Home menu is unchanged.

`dataset status` now shows ordered stages, failed/uncheckpointed work, current and
superseded attempt paths, pending outputs and per-stage integrity. `--verify`
retains healthy checks when another stage is invalid. Verified partial score vectors
are described as retained evidence; runtime cache reuse is checked during resume.
Similarity artifact checks use frozen inputs without requiring the original source.
Resume retains its separate live-source checks.

`status --job <id>` inspects a historical job without rebinding the workspace.
`resume --job <id>` checks that the exact job is still current under the workspace
lock; named collections additionally recheck source identity there. Ambiguous or
malformed published candidates require inspection rather than repeated retries.
Failure replies preserve the original error, exit status, saved stages and usable
commands even if logging, registry storage or the registry module is unavailable.
Cancellation still exits 130; catalog failure does not invalidate a completed export.

### Verification

- Full frozen-source suite: **630 passed, 7 skipped**, zero failures/errors.
  Platform skips remain explicit. Ruff lint/format and diff checks pass.
- Isolated installed 0.8.0 package: **59 command checks**,
  with **64 source/wheel/installed payload files** matched. The installed loopback
  reviewer handoff serves the selected fixture QA through the new command, with
  HTTP checks and controlled shutdown. These checks are not human usability acceptance.
- Generated recovery cases cover interrupted publication before/after checkpoint,
  ambiguous/malformed outputs, partial tagging evidence, source drift, stale job
  selection, historical inspection, corrupted checkpoints, unavailable logging and
  registry, cancellation, linked/traversing paths and offline read-only behavior.
- Actual selected collection: seven CLI navigation/status commands using an isolated registry find
  **3 jobs and 33 source-bound runs**, no catalog errors, review revision **109** and
  the exact corrected **62-image QA** record. Current and historical jobs both pass
  full artifact verification for **355 pairs**. The current export has one exactly
  bound existing pinned trainer receipt. No new trainer execution is claimed.
- All **13 protected artifact/review records**, the current binding and all **399
  original files / 564,441,065 bytes** remain unchanged. Hashing source files was a
  separate preservation check; catalog commands themselves do not scan originals.
  The 512 and earlier 400 assistant judgments and their histories are untouched.

Retained unsuccessful attempts are distinguished from qualification: two development
tests hit the executable-identity guard during concurrent source edits, and their
summaries/per-file drift proof remain. An initial full run was deliberately stopped
after independent review found unavailable error logging could hide recovery output;
the fix and regressions precede the final passing suite. A navigation harness's
incorrect `qa.json` assumption was corrected to the public QA reader, with its
failure retained. No application test was weakened to hide these outcomes.

### Workflow handoff and limits

NF07/QOL14 are complete for registered preparation workspaces. CF17's scheduled
preparation inspection is complete; its broader recovery candidates remain queued
with this partial-delivery evidence. QOL18's standalone removal/collision receipt
browser is still a separate proposal. No automatic cleanup, new caption inference,
human judgment, global installation, hosted CI execution, commit or push occurred.

The next required PLAN acceptance remains M4 human review, followed by M5/M6 dataset
acceptance. Optional source proposals retain their original IDs and conditions.
Keep using the SHELVED → TODO → COMPLETED handoff; no new IDENTIFIED cycle begins.

<a id="representative-assistant-review-070"></a>

## Representative assistant review and verified correction comparison — 0.7.0, 2026-11-09

The authorized representative continuation is complete. Source IDs: **NF05,
CF04, CF05, CF06, NF02, CF07, CF08, CF10 and NF06**. M3 measurement/comparison and
diagnostic threshold fitting close for the explicitly authorized assistant scope;
no fitted threshold or quality winner is adopted. M4–M6 human dataset acceptance
remains open. The original M3 findings require measured review, not a newly invented
human-label gate; the existing M4/M6 human conclusion is preserved.

The [review record](../data/reviews/representative/20261109/full-source/REVIEW.md)
contains the sampling method, observations and limits. The
[qualification receipt](../.cache/representative-review-20261109/result.json)
links exact artifacts, tests and retained attempts.

### Completed continuation tasks

### Active continuation — representative assistant review

<!-- WORKFLOW_TASK_GROUP: representative-assistant-review; SOURCES: NF05,CF04,CF05,CF06,CF07,CF08,CF10 -->

The user explicitly authorizes representative image/caption review as assistant
judgments. Preserve that attribution throughout sampling, assessments, corrections
and evaluation; it supplies no human acceptance conclusion.

- [x] Complete NF05 probability-sampling support and freeze a model-independent
  sample of all readable source content, including training-excluded images.
  Record the complete frame, separate selection/partition seeds, exact inclusion
  probability, aliases, verified grouping and earlier-review overlap before
  inspecting images or predictions. Preserve the earlier prepared-only draft.
- [x] Review original images for critical-label presence, then inspect effective
  training captions against their derivatives. Record every judgment and rationale
  as assistant evidence; preserve ambiguity and the original review history.
- [x] Complete the CF07 assessment attribution gap: persist reviewer kind, keep
  assistant/legacy judgments distinct from human acceptance, and support explicit
  pilot membership in QA so label and caption reviews share the frozen population.
- [x] Evaluate saved model scores on the reviewed population with group-disjoint
  partitions, assess caption/subset policy, save justified corrections, and publish
  verified updated QA/export/import evidence without adopting unsupported thresholds.
- [x] Reconcile this evidence with M3–M6 and promote the next necessary SHELVED
  source task from actual review findings before implementing it.

### Active enabler — verified snapshot comparison

<!-- WORKFLOW_TASK_GROUP: representative-correction-diff; SOURCES: NF06 -->

The representative review found caption errors, differently captioned exact aliases
and related families needing regrouping. NF06 is promoted to make the resulting
training-input changes inspectable before accepting the corrected export.

- [x] Add a reusable CLI/API comparison of verified group or export snapshots,
  retaining occurrence and content identities, added/removed members, caption and
  annotation changes, group merges/splits and exported split moves. Reject
  incompatible sources and tampered inputs; report unavailable group-caption or
  split information explicitly rather than inferring it.
- [x] Verify meaningful same/different/tampered snapshot cases and use the command
  on this review's original and corrected exports. Preserve both immutable inputs.

### Completed original milestone tasks

Original task bodies are retained below. Their earlier evidence descriptions
describe the starting state; the measured 0.7.0 evidence follows. Completion
of review tasks here means assistant review, not human acceptance.

#### M3 — representative measurement and diagnostic calibration

- [x] Expand per-label precision/recall, composition-error and actual anime-caption
  review to a representative sample across the selected collection. Current label
  evidence covers five images with 20 labels and 24 disagreement-selected images
  with 8 labels; both samples are diagnostic, not representative.
- [x] Calibrate thresholds from reviewed evidence and check them on held-out images.

#### M4 — assistant caption and policy review

- [x] Review nonempty pilot captions against their images and correct inaccurate
  or missing critical labels.
- [x] Assess configured subset rules, composition/conflict findings and caption
  policy for suitability on the representative pilot.
- [x] Verify the corrected pilot retains manual overrides and makes disagreements,
  exclusions and accepted subset decisions visible.

#### M5 — corrected publication and actual import

- [x] Publish an export from the representative reviewed M2–M4 inputs and verify
  membership, nonempty captions, unique filenames and absence of group/byte leakage
  or unresolved blocking decisions.
- [x] Run the pinned trainer import on that export and check actual caption,
  repeat and bucket behavior; retain its export-bound receipt.

### Preserved original task wording and disposition

The earlier root TODO also used the exact task bodies below. Their later evidence
was retained in prose and expanded task lists; this restores the original wording
without enlarging the recorded qualification.

Completed at the [bounded M2 checkpoint](#m2-selected-pilot-similarity-evaluation):

- [x] Select a representative local pilot and review positive/negative anime artwork pairs, including known related variants outside the proposal radius.
- [x] Evaluate saved judgments to calibrate the pHash threshold and measure false-match/missed-match behavior; verify that unique variants are preserved.
- [x] Measure similarity time, disk use and throughput at the intended collection size, retaining the input identities, settings and results.

Completed as bounded assistant measurement here and pinned CPU execution in the
[same-pilot comparison](#m3-same-pilot-wd-model-comparison):

- [x] Measure per-label precision/recall, composition errors and actual anime caption accuracy on the selected collection.
- [x] Measure tagging throughput and memory use on that collection.
- [x] Qualify other selectable WD weights before making local quality claims for them; published benchmarks are not collection acceptance.

These results concern the selected mixed collection, eight measured labels, actual
caption observations and the three pinned CPU model runs. They do not establish
general caption accuracy, a model winner or physical GPU execution. The original
conditional physical-CUDA task is preserved in TODO and remains untriggered.

### Sampling, judgments and calibration

NF05 now supports a reproducible hash-ranked probability sample of the entire
verified source-content frame. It records all aliases, an exact inclusion fraction,
selection and partition seeds, frame checksum and separately verified grouping.
Reading replays the draw; refreshing preserves the frame, membership and judgment
history while updating group partitions. Training exclusion does not remove an
original from this sampling population. Explicit QA membership and its reason
survive reviewer publication; missing/excluded selected members fail rather than
silently redrawing.

The final frame contains **381 unique images / 396 source occurrences**. A frozen
64-content draw has 68 aliases and inclusion probability **64/381**. Selection seed
is `20261110`; partition seed is `20261011`. A prepared-only 354-content draft was
superseded before any visual/prediction review and retained. Ten selected contents
overlap the previous 50-image pilot; other prior diagnostic/caption exposure is not
exhaustively catalogued. This is representative sampling of this selected mixed
collection, not proof of general model accuracy or a pristine unseen holdout.

All **512 judgments** are explicitly assistant: **140 present, 317 absent and
55 uncertain**, across eight critical labels. Original images were inspected
before their scores/captions. The original 50-image/400-judgment history and its
two audit revisions remain unchanged. Four reviewed family links yield 53 sampled
groups, 46 calibration images and 18 held-out images. Uncertainty is excluded from
confusion/fitting counts; human-only evaluation excludes all 512 assistant entries.

Three saved CPU model runs are evaluated on identical membership. All saved general
baselines are 0.35, including EVA02; this is a common-cutoff comparison. Fitted
held-out `solo` F1 regresses 0.857→0.769 for SwinV2 and 0.800→0.769 for EVA02;
ViT-Large `gloves` regresses 1.000→0.800. There is only one held-out positive for
`from_behind` and two for `gloves`. No configuration threshold changes follow.
Per-label precision, recall, denominators and proposed cutoffs remain in the
immutable evaluation and review summary.

### Caption corrections and attribution

The 64 selected originals correspond to **62 exported occurrences / 61 unique
contents**. Three excluded-only originals remain not applicable, without replacement.
All 62 effective captions were checked against the actual derivatives; exact byte
or decoded-pixel equivalence connects unchanged derivatives to inspected originals.
The first assessment records 16 accepted and 46 needing changes. These include
unsupported specificity and missing useful content, not 46 hallucinations.

Saved **46 caption overrides**, four related-family links and two explicit
previously automatic exact-alias exclusions through existing review APIs. The
collection review revision advances 57→109; all nine older overrides and history
prefixes remain. The final export retains 54 overrides; the remaining saved override
belongs to an excluded tiny image. Generic empty trigger/forced phrases/subset
rules remain appropriate to this mixed collection; no anime-only profile or human
semantic subset was invented. Original source membership and all **399 file bytes
and sizes** are unchanged.

CF07 now requires explicit reviewer kind on new assessment saves. Legacy missing
kinds remain unknown; reviewer display names never imply attribution. Human
acceptance requires every pilot member and the conclusion to be accepted by a
human. The corrected report has **62/62 assistant-accepted captions**, an explicitly
assistant conclusion and `human_accepted=false`, at assessment revision 63. Original
needs-changes assessment remains bound to the original report. Critical-label truth
is stored separately in the 512-entry workspace, not inferred from caption checks.

### Corrected export and NF06 comparison

The 0.7.0 preparation job completes all seven stages in **131.17 seconds**, reusing
saved model vectors. Verified resume takes **5.88 seconds** and reuses all stages.
The corrected export contains **355 pairs / 354 unique contents**, with 337 train
and 18 validation occurrences. It retains 289 export groups and 41 explained
exclusions. Pinned Kohya `sd-scripts` v0.12.3 at
`cb70b96858477e716a2096292ab8aab433277f38` imports all 355 pairs, checking actual
captions, repeats, buckets and CPU tensors in **18.69 seconds**. This does not run
tokenization, training steps or GPU qualification.

NF06 compares verified group/group or export/export snapshots without scanning
the original directory. It separates caption text from provenance changes,
membership, aliases, annotations, decisions, group merges/splits, exported media
and split moves. Incompatible/tampered inputs and unsafe output roots fail. A
published receipt captures normalized records and can replay without parent inputs.
See [snapshot comparison commands](SNAPSHOT-COMPARISON.md).

The actual old/new export comparison records **46 text edits**, 46 corresponding
provenance changes and two family-merge events (293→289 groups). There are **zero
added/removed contents, changed image bytes, alias changes or train/validation
moves**. Both immutable exports remain. The corresponding full group comparison
records all 396 occurrences and the two saved exclusion decisions separately.

### Verification and retained attempts

- Full suite: **559 passed, 5 skipped** in 325.68 seconds using a fresh Python cache.
  Ruff lint and format checks pass. The skips retain their existing platform/data
  prerequisites; they are not counted as passes.
- Isolated 0.7.0 wheel: **48 command checks**, with all **61 package payload files**
  matching source, wheel, installed package and source archive. No global installation
  or hosted CI execution is claimed. Exact package hashes are in the receipt.
- Rendered attribution fixture: five workflow groups, eight screenshots, no browser
  errors or overflow, 63 protected files unchanged and legacy history preserved.
  New assistant image/conclusion saves remain nonhuman; no real human interaction
  is inferred from browser automation.
- Retained unsuccessful attempts: the original `uv` pytest launcher could not
  canonicalize its script path. A direct run then exposed stale Python bytecode
  referring to the prior checkout, causing the traceback-source assertion to fail.
  The focused check and complete fresh-cache run pass. These attempts remain in
  the qualification folder; no test was weakened to make them pass.

Implementation payload SHA-256:
`e42c874c65af6c91bc19f68618794d516dd1b611cc283687d2a5db3adadd41be`.

### Handoff

NF05 and NF06 source delivery and bounded M3 CF04/CF05/CF06/NF02 measurement are
complete. The next required task is the existing **M4 human assessment** on the
corrected report, followed by M5 dataset acceptance and the M6 human conclusion.
Assistant sampling, correction, publication and import portions are already done;
do not repeat them or fabricate human attribution. Conditional backends, profiles,
performance work and optional queue proposals retain their stated prerequisites.
The PLAN remains open; no new IDENTIFIED cycle is started.

<a id="directory-preparation-060"></a>

## Directory preparation, recovery and portable ingestion — 0.6.0, 2026-11-09

The authorized product phase in [PLAN](PLAN.md#directory-preparation-product-phase--authorized-2026-11-09)
is delivered. Source IDs: **DP01, DP02, NF05, QOL02, QOL03, NF08, SC17, SC18,
SC19, TM14, QOL11 and TM20**; bounded caption and collection support also advances
CF07–CF10. The [qualification receipt](../.cache/directory-preparation-20261109/result.json)
links the exact artifacts, tests, build and limits. The PLAN remains open for
representative and human collection acceptance. CI configuration is delivered;
hosted CI execution is not claimed.

### Completed operational TODO tasks

- [x] Deliver a source-preserving `dataset prepare` workflow with useful defaults,
  a durable job record, verified stage reuse, preview, status, resume and failure
  recovery. Distinguish structural preparation from human quality acceptance.
- [x] Publish portable indexed metadata with new verified exports and expose
  checked catalog queries, retaining compatibility with historical exports.
- [x] Correct literal caption phrases invalidated by deterministic image conversion,
  retaining original caption evidence and replayable derivative adjustments.
- [x] Add explicit pilot membership and a local image-first critical-label reviewer
  with atomic saves, optional model comparison and clear reviewer attribution.
- [x] Persist reviewer publication stages and failed attempts, recover verified
  output after restart and expose completed outputs and retry through the existing
  Publish panel (TM14/QOL11).
- [x] Repair all packaged runtime resources, restore backed-up captions without
  overwriting newer work, and add repeatable isolated-wheel/CI verification.
- [x] Complete SC17's shared executable provenance: bind new stage receipts,
  including QA, catalog builds and trainer checks, to the same versioned package
  payload identity used by durable preparation/publication jobs. Preserve legacy
  readers and verify identity parity across source and installed artifacts.
- [x] Exercise the assembled pipeline, interruption/retry, source preservation,
  catalog portability, rendered review UI and pinned trainer import; retain measured
  evidence and reconcile the active workflow documents.

Completed M6 execution tasks, preserving their original bodies:

- [x] Process the explicitly selected collection and record real-image readability,
  size distribution, caption collisions and duplicate rate.
- [x] Reconcile final intake, review, snapshot, tagging, split and export counts
  and identities; resolve unexplained discrepancies.
- [x] Record actual batch processing time and disk measurements with their scope
  and unavailable measurements stated.

Completed interface/package tasks for this delivery:

- [x] Complete rendered-layout acceptance for reviewer panels whose recorded
  milestone checks lacked visual evidence; keep functional browser checks separate
  from visual and human usability acceptance.
- [x] Requalify the installed command when delivering later source changes through
  an installation; technical-pipeline checks do not automatically qualify that build.

### Delivered behavior

`dataset prepare <directory>` composes intake, similarity, pinned local tagging,
policy decisions, export and QA without a repository configuration. Preview is
read-only and offline. Durable jobs retain settings, input/output identities,
implementation fingerprints, attempts and errors. Resume verifies source bytes and
stage artifacts, recovers its own published output after checkpoint interruption,
and reuses completed stages. JSON failures retain the current error separately
from saved-job status and print exact recovery commands; changed requested options
survive the suggested `--new` command. See [PREPARATION](PREPARATION.md).

The `conservative-v1` policy records automatic decisions without changing the
review store. It preserves explicit decisions, captions and annotations; keeps
unresolved similarity candidates together for splitting; and never declares their
semantic relationship established. Exact-byte aliases are excluded from training
only when captions agree and explicit review intent does not require preservation.
Technically unusable undecided images remain in the source and provenance. The
strict reviewed-export path keeps its original requirements.

New exports contain an indexed SQLite catalog and split-local ImageFolder metadata
with relative paths, complete occurrence records, separate model observations and
review annotations. Historical exports still verify and can receive a separate
metadata-only index. Checked queries do not imply fresh media verification.
[DATASET-CATALOG](DATASET-CATALOG.md) documents the contract.

An opaque RGB derivative removes only the exact comma-separated phrase
`transparent background`; original effective captions and versioned adjustments
remain frozen evidence. Source sidecars and saved overrides stay unchanged. No
background label is inferred, and captions emptied by the adjustment require
correction. The final collection has ten such replayable derivative adjustments.

Explicit pilot membership and the label reviewer support image-first atomic
judgments, reviewer identity/kind, notes, saved-model comparison and durable
comparison-exposure history. Original values and attribution are never rewritten
as human judgments. The two real 50-image workspaces still have revision 402,
400 assistant judgments (66 present, 284 absent, 50 uncertain), zero unreviewed
cells and unchanged judgment history; the original matches its frozen parent copy.

[Publication](PUBLICATION.md) now persists requests, settings, outputs and attempts
across restart, uses process locking and adopts only verified outputs from its own
attempt. The Publish form restores captured custom settings after reload while
polling and explicit refresh preserve unsaved edits. Recovery tests terminate real
processes after each published stage and before checkpointing.

[Recovery](RECOVERY.md) covers all owned packaged resources and a receipt-bound
caption restore command. Restore verifies image/backup identities, creates only
missing captions, retains newer files/conflicts and supports preview and retry.
Legacy receipts without image identities remain explicitly unverifiable. Shared
SC17 identity now covers new stage receipts including QA, label workspaces,
evaluations, standalone catalogs and trainer checks; historical readers remain
compatible. Tracked wheel smoke and pinned Windows/Linux CI configuration complete
the delivery tooling; the normal user installation was not modified.
SC18 is complete for CLI/package smoke; browser harness promotion remains an
optional queued portion, with the actual rendered evidence retained under `.cache`.

### Selected collection execution and trainer qualification

The [final job](../data/prepared/pilot-dir/jobs/20261110T004108922422Z-18e52db6) uses the existing source `pilot-dir`, model
and score caches, and review store. Every stage records implementation identity
`d26db4a6071c01225d59d3a96054ce1ecb244f9409d5bc28eb03acec77d653ea`,
which matches the separately installed wheel. Earlier jobs and candidate builds
are retained as history; the final artifacts supersede their qualification scope.

| Measure | Final result |
| --- | --- |
| Source preservation/readability | All 399 original files unchanged; 396/396 images decoded; 3 unsupported files recorded. |
| Image bytes and duplicates | 424,014,533 source image bytes; 381 unique hashes; 15 duplicate occurrences (3.79%). |
| Geometry | Short side 1–4000 px, median 947.5; long side 2–4000 px, median 1536. Full quartiles/aspect distribution are recorded. |
| Caption collisions | Two ambiguous same-stem image occurrences flagged; no matched existing sidecars. Unique exported occurrence filenames avoid collisions. |
| Tagging | All 381 unique vectors reused from the verified SwinV2 cache; 15 alias reuses; zero new inference. |
| Policy | 396 occurrences, 318 groups, 46 provisional split constraints; 41 exclusions: 27 below the trainer bucket minimum and 14 equivalent byte/caption aliases. |
| Export | 355 pairs in 293 groups: 337 train, 18 validation. One intentional exact-byte alias remains with its evidence. No group/byte leakage or missing captions. |
| Saved corrections | Review revision 57 and all nine overrides retained; eight included, one technically too narrow for the trainer bucket. |
| Derivatives | 258 opaque/orientation/format conversions and 97 byte copies; ten caption adjustments verified. |
| Export payload | 729 files, 372,859,089 bytes, including frozen provenance and metadata. |
| End-to-end preparation | 130.491 s; cached-model execution, including verification, concurrent with local tests. |
| Verified resume | 4.447 s; same job and all seven stage outputs reused. |
| Pinned CPU import | 28.578 s; all 355 captions/repeats/buckets and decoded finite tensors checked. |

[Collection measurements](../.cache/directory-preparation-20261109/collection-measurements.json)
and per-stage receipts retain the measured scope. Peak process memory and temporary
storage were not sampled. These are observed timings for this selected collection,
not cold-inference, larger-production-scale or comparative performance claims.

The [export](../data/prepared/pilot-dir/jobs/20261110T004108922422Z-18e52db6/attempts/export-47aa70bf6938/exports/20261110T004216165960Z-export-5398132e) and
[QA report](../data/prepared/pilot-dir/jobs/20261110T004108922422Z-18e52db6/attempts/qa-ff0d6b998767/runs/20261110T004316045743Z-qa-4a216b09/report.html) are immutable. Independent verification
reconciled original hashes, every exclusion, override, constraint and model/annotation
separation, and decoded every exported image. A relocated copy was fully verified.
Actual Hugging Face Datasets 4.8.5 loaded and decoded all 355 images offline, outside
the checkout, with an audit hook blocking reads from the original source and export.
The [independent receipts](../.cache/directory-preparation-20261109/independent/)
retain exact evidence and commands; both old and final runs remain distinguishable.

The [actual trainer receipt](../data/prepared/pilot-dir/runs/20261110T004414377489Z-trainer-e8c32044/result.json)
is bound to the final export. Pinned sd-scripts v0.12.3 at
`cb70b96858477e716a2096292ab8aab433277f38` accepted 337 train and 18 validation images,
with repeats=1, matching captions and bucket tensors. The current receipt lookup
reports `passed`. No training step, target tokenization, CUDA qualification or
human acceptance was performed. Static export/QA metadata stays frozen; the live
reviewer's Training import view reads the separate receipt.

### Source, browser and installed-package verification

- Fresh complete source suite: **474 passed, 5 skipped**, zero failures/errors;
  [JUnit](../.cache/pytest-060-final.xml) and [log](../.cache/pytest-060-final.log).
  Four skips require Windows link privileges; one needs case-only filenames.
- Ruff lint/format and Git whitespace checks passed. Fault tests cover cancellation,
  malformed contracts, changed inputs/settings/builds, concurrent workers, foreign
  artifacts, failed publication, exact aliases and preserved explicit intent.
- The critical-label UI passed rendered desktop/narrow checks with saves, comparison,
  stale-form preservation, keyboard navigation and no overflow or page errors.
  [Receipt](../.cache/label-ui-render-final/browser-result.json): 68 protected fixture
  files unchanged. Existing reviewer image/assessment/pair/publication/trainer views
  passed [rendered checks](../.cache/reviewer-render-settings/browser-result.json),
  including custom-settings recovery and 28 protected fixture files unchanged.
  [Snapshot/accounting checks](../.cache/reviewer-snapshot-render/browser-result.json)
  add 18 inspected screenshots of group/export reports, reconciliation and resource
  tables, including desktop/narrow views and DPR=2/CSS zoom=125% emulation. All 83
  retained fixture files stayed unchanged; GET-only requests produced no page errors
  or document overflow. Browser emulation is not physical Windows display scaling.
- The [installed 0.6.0 qualification](../.cache/directory-preparation-20261109/package-qualification.json)
  passed **41 CLI commands** outside the checkout with all **58 payload files**
  matching wheel and source archive. It covers resource repair, caption restore,
  prepare/preview/verified resume, alpha-caption normalization, catalog relocation,
  full export verification and tamper rejection. The generated-fixture command
  journey took 24.90 s; isolated setup took 4.11 s, recorded separately.
- Wheel SHA256: `d0d6811fb9ab8d0dd7341526d6413bcaf349f5ed640f35b0a205997f4d1c7ee5`.
  [Wheel/source archive](../.cache/directory-preparation-20261109/dist/) and exact
  dependency constraints are retained. Hosted Windows/Linux CI has not run.

Earlier candidate receipts and interrupted development checks are preserved,
including the first uncorrected-alpha pilot job, the candidate wheel, the corrected
browser harness URL error, and tests rerun after concurrent source edits stopped.
They do not replace the final frozen-build evidence above.

### Remaining acceptance and queue disposition

This completes the authorized operational product phase and the selected-collection
execution/measurement tasks. M3/M4 representative label, caption and subset quality,
M5 acceptance based on those reviewed inputs, and M6's human conclusion remain open.
Assistant judgments, preparation-policy decisions and loader compatibility retain
their own attribution. No fitted threshold was automatically adopted. NF05's source
support is delivered; its representative membership acceptance remains active.
Conditional backends/platforms and unmeasured performance proposals remain in
SHELVED with their original IDs and conditions. They are not silently completed or
promoted. Do not start a new IDENTIFIED cycle while required PLAN acceptance is open.

<a id="m3-assistant-pilot-review-and-group-refresh"></a>

## M3 assistant pilot review and corrected group partitions — 2026-11-09

The user-authorized visual review covered all 50 frozen images and all eight raw
labels per image, independently of saved predictions, captions and evaluation-set
assignments. All **400 current judgments are attributed to assistants**: 66 present,
284 absent and 50 uncertain. There are no unreviewed label cells or human judgments.
The original [label workspace](../data/reviews/label-evaluations/20261109T194816515323Z-labels-b313e382)
retains revision 402 and its complete history. The first 400 revisions recorded
the observations; revision 401 changed one ambiguous segmented-hand `gloves`
judgment to uncertain, and revision 402 clarified a transparent-background note
without changing its absent value. Evidence:
[initial judgment receipt](../.cache/m3-assistant-review-20261109/judgment-receipt.json),
[consistency audit](../.cache/m3-assistant-review-20261109/audit-receipt.json) and
[alpha audit](../.cache/m3-assistant-review-20261109/audit-alpha-receipt.json).

Completed active-continuation checklist archived from TODO:

- [x] Record the visually reviewed related links and publish a new group snapshot,
  preserving every source image and existing review history.
- [x] Add NF05 support to refresh a label workspace against corrected groups while
  preserving the exact selected identities, vocabulary and attributed judgments.
  Publish new immutable lineage evidence; retain the original QA viewing context,
  and reject changed/missing/excluded members rather than narrowing the population.
- [x] Verify group-disjoint repartitioning, unchanged judgment provenance, stale
  revision rejection and input/output preservation, then run all three saved models
  with explicit assistant-diagnostic inclusion and retain human-only coverage too.

Visual review found that five selected animation frames belonged to one related
family but crossed the original calibration/held-out boundary. Four attributed
related links were saved through the existing review API. The new
[group snapshot](../data/runs/20261109T200411043412Z-59ad428b) at review revision 48
contains all 396 images in 351 groups, with zero conflicts or similarity errors.
It retains 46 unresolved candidate pairs and 396 unreviewed inclusion decisions;
no image was deleted or excluded. The
[group-correction receipt](../.cache/m3-assistant-review-20261109/group-correction.json)
records the visual reasons, original split assignments and new family group.

NF05's generic `dataset label-refresh` creates a new workspace against a complete
corrected group snapshot. It retains exactly the selected paths/hashes, vocabulary,
judgment values, notes, timestamps, reviewer attribution and history. New group
membership includes transitive relationships through unselected images; the same
seed and fraction determine the new partition without optimizing for scores or
label coverage. Missing, changed or excluded selected occurrences, source mismatch,
stale revisions and output overlap with input lineage are rejected. Immutable
parent metadata, selection and judgment snapshots identify the carry-forward;
later reads recheck their hashes. Evaluation archives retain those immediate-parent
snapshots even if the original workspaces become unavailable. This is immediate
parent evidence, not recursive copying of every ancestral artifact. See the
[refresh contract](LABEL-EVALUATION.md#refresh-corrected-groups-without-changing-the-pilot).

The [refreshed workspace](../data/reviews/label-evaluations/20261109T201049106615Z-labels-066af8f6)
preserves all 50 selected identities and revision 402's judgments/history. It has
46 known groups, **35 calibration and 15 held-out images**; the corrected animation
family is wholly in calibration. The original QA remains historical viewing and
selection context. Both workspaces retain the model-dependent selection reason;
the refresh is a reuse of reviewed data, not a fresh independent validation set.
All 399 source paths retained their bytes and the parent judgments were preserved.
The [refresh/evaluation receipt](../.cache/m3-assistant-review-20261109/refresh-evaluation-receipt.json)
also retains the initial preservation-helper error and successful final recheck.

The [three-model diagnostic evaluation](../data/runs/20261109T201050685494Z-label-evaluation-b786e6ff)
uses saved SwinV2, EVA02-Large and ViT-Large scores with explicit assistant inclusion.
All saved baseline cutoffs are **0.35, including EVA02**; this is not a native-default
threshold comparison. Threshold fitting uses only calibration judgments; the 50
uncertain cells stay outside confusion counts and fitting. The separate
[human-only evaluation](../data/runs/20261109T201054751281Z-label-evaluation-e0cd1ef4)
excludes all 400 assistant judgments and supplies no accuracy or fitting evidence.
No thresholds or configuration were adopted or changed.

The held-out labels contain only two to four positive observations each, except
`from_behind`, which has **zero positives**, 13 negatives and two uncertain cases.
Its recall/F1 is therefore unestablished. On this small diagnostic population,
SwinV2's fitted thresholds leave held-out F1 unchanged. EVA02 improves four labels;
ViT-Large improves four but regresses `solo` F1 from **0.750 to 0.667**. These outcomes
do not establish a preferred model or generalizable threshold gains. Full per-label
counts, precision/recall, errors and fitted cutoffs are retained in the evaluation.

The [coverage audit](../.cache/m3-assistant-review-20261109/review-coverage.json)
records 24 UI screenshots, ten anime artworks, four anime stills, four icons/logos,
and eight other mixed-domain images. This selection cannot establish representative
anime accuracy. Independent representative review, sufficiently supported held-out
labels, composition/caption acceptance and unresolved group review remain open.
NF05 is partially delivered; targeted-case authoring and representative membership
review remain queued. CF04/CF05/CF06/NF02 and PLAN acceptance remain active.

Verification: the 15 new refresh regressions cover unchanged identity/history,
transitive grouping outside the pilot, successor edits, stale revisions, source and
membership drift, protected output trees, inherited-evidence tampering, live-read
rechecks, archived evaluation provenance and CLI assistant exclusion. The full
suite records **317 passed, two skipped** (319 cases, zero failures or errors) in
[pytest.xml](../.cache/m3-assistant-review-20261109/pytest.xml). Existing skips are
Windows symlink privilege and distinct case-only filenames. Ruff lint and format
checks pass for 69 files; wheel and source distribution builds pass. Source and
package checks do not supply human dataset acceptance or qualify the user's normal
installed command. No new IDENTIFIED cycle began.

The [consolidated result](../.cache/m3-assistant-review-20261109/result.json)
links review, evaluation, caption, source-test, package and preservation evidence
with selected artifact digests for this continuation.

The [isolated wheel receipt](../.cache/m3-assistant-review-20261109/wheel-smoke.json)
verifies all 47 source-package files match the installed wheel, with imports from
its `site-packages` rather than the editable checkout. Installed `label-review`,
`label-refresh` and human-only `tag-evaluate` commands succeed, preserve all 400
attributed judgments/history, and exclude them from human-only accuracy and fitting.
All 1,192 protected input files remain unchanged, including the 399 pilot files.
The commands ran from the repository's evidence subdirectory with dependencies
reused through `PYTHONPATH`; this qualifies the isolated package path, not a fully
independent dependency installation or the normal user installation, which was
unchanged. The retained
[initial harness attempt](../.cache/m3-assistant-review-20261109/wheel-smoke-harness-attempt.json)
records a wrapper `KeyError` corrected before final qualification, not an application
failure.

<a id="m4-assistant-caption-corrections"></a>

## M4 assistant caption audit and retained corrections — 2026-11-09

The [verified caption audit](../.cache/m3-assistant-review-20261109/caption-audit-verified.json)
examined all 150 nonempty saved captions for the same 50 identities across SwinV2,
EVA02 and ViT-Large. The caption auditor visually checked 33 originals, including
all 18 artwork/still images, and identified 17 images with candidate corrections.
All three saved drafts use the common 0.35 general threshold; the audit does not
claim model-specific native-default evaluation. The original 400 label judgments
were created before model-output inspection and their values remain unchanged.

Nine high-confidence corrections to the selected SwinV2 baseline were saved through
`ReviewStore` as caption overrides, advancing collection review revision 48 to 57.
Assistant attribution appears in the correction reasons and separate audit; these
are not human acceptance decisions. The other eight candidates concern alternate
model drafts, not eight additional corrections to this baseline. The corrected
[group snapshot](../data/runs/20261109T201742962852Z-c2f6282a) retains all 396 images
in 351 groups. Pair and inclusion decisions were unchanged.

The new [QA report](../data/runs/20261109T201809926829Z-qa-f2c1df96/report.html)
includes all 396 snapshot members so the retained overrides are visible. It has
nine overrides and 387 draft captions, all nonempty, with zero source errors. Text,
hashes, reasons and raw-draft analysis survived publication. The original 50 label
identities and their groups match the refreshed label workspace; the 396-member
report is not a newly reviewed representative sample. All inclusion decisions
remain unreviewed, all splits unassigned, and 46 relation proposals unresolved.
QA's `labels_reviewed: 0` and `subset_reviewed: 0` describe collection annotation
decisions. The separate critical-label workspace still contains all 400 assistant
judgments; those observations have not been erased or converted into annotations.

The [correction receipt](../.cache/m3-assistant-review-20261109/caption-correction-receipt.json)
verifies preservation of all 399 source files, all three original score/draft runs,
both label workspaces and their revision-402 observations. No fitted threshold was
applied. Its initial preflight failure is retained: the first audit hashed stripped
caption text rather than raw files with trailing newlines. The helper stopped
before any mutation; the verified audit now distinguishes both hashes and checked
all 150 caption files before corrections proceeded. Original audit evidence remains.

This closes bounded assistant caption review/correction and override-retention
checks under CF07. It does not close the original M4 tasks: representative caption
accuracy, subset/rule suitability, inclusion/exclusion decisions and recorded human
judgments remain required. M5 accepted export/import and M6 collection acceptance
continue to depend on that work. No source change was needed for these corrections.

<a id="m3-reusable-label-evaluation"></a>

## M3 reusable critical-label evaluation — 2026-11-09

Delivered NF03/CF04/CF06 source support with NF02 model-comparison context and
partial NF05 frozen-membership support. The commands `dataset label-pilot`,
`label-review` and `tag-evaluate` implement the
[critical-label evaluation contract](LABEL-EVALUATION.md). NF03 source support is
complete; representative independent judgment and calibration acceptance remain
active under CF04/CF06. NF05 retains its targeted-case and representative-selection
remainder rather than being marked wholly complete.

Completed source tasks archived from TODO:

- [x] Record explicit present, absent and uncertain judgments for a chosen raw WD
  critical-label vocabulary independently of model predictions, captions and
  inclusion; retain whether each judgment came from a human or assistant reviewer.
- [x] Freeze the evaluated image identities and related-group membership from an
  explicitly verified QA pilot and its snapshot; record selection provenance and group-disjoint calibration
  and held-out membership so aliases or related variants cannot cross that boundary.
- [x] Evaluate saved model scores against those judgments, reporting per-label
  counts, denominators, excluded unknown/uncertain examples and separately scoped
  calibration/held-out results. Count exact-byte aliases once and preserve the
  production strict score-greater-than-cutoff semantics. Threshold fitting must use calibration only and
  must not apply proposed thresholds to configuration or captions.
- [x] Verify actual label semantics, identity mismatch rejection, group/alias leakage
  prevention and held-out isolation with focused regression checks; run the reusable
  path on existing pilot scores without presenting assistant judgments as human
  acceptance or changing the selected pilot's files.

The implementation retains revisioned, attributed judgment history, rejects stale
saves and mismatched identities, validates bounded score payloads, and publishes
immutable evidence snapshots. Human judgments alone are eligible by default;
assistant diagnostics require an explicit flag. Unknown/uncertain cases remain
outside confusion counts and fits. Known groups remain disjoint; unresolved
relationships can still hide leakage. Independent review corrected an output-path
guard so results cannot be published inside frozen input artifacts.

Real saved-score execution prepared
[workspace 20261109T194816515323Z-labels-b313e382](../data/reviews/label-evaluations/20261109T194816515323Z-labels-b313e382)
from the existing 50-image QA coverage sample. It has 50 unique images, 50 known
groups, 34 calibration and 16 held-out images, eight raw labels, and zero judgments
at revision 0. Its 400 image/label checks remain unreviewed; freezing the existing
model-dependent coverage sample does not make it representative. No earlier
assistant label checks were silently converted into independent truth.

Those counts describe the initial publication checkpoint. The later
[assistant review and corrected-group refresh](#m3-assistant-pilot-review-and-group-refresh)
records the completed 400 judgments and superseding diagnostic partitions while
preserving this original evidence.

The [three-model CLI evaluation](../data/runs/20261109T194817436682Z-label-evaluation-6751c673)
read saved SwinV2, EVA02 and ViT-Large scores successfully with no inference or
threshold fit/adoption. Evidence:
[verification.json](../.cache/m3-label-evaluation-20261109/verification.json).
All 399 selected pilot paths and the configuration file retained their bytes.
Zero judgments produce coverage gaps, not model-accuracy evidence.

The wheel and source distribution built successfully. An isolated wheel's console
entry point ran the same three-model evaluation from the evidence directory,
with its installed module path verified;
[its result](../data/runs/20261109T195004695463Z-label-evaluation-250890ba) and
[wheel-verification.json](../.cache/m3-label-evaluation-20261109/wheel-verification.json)
record exact source-package file parity. Dependencies were reused from the locked
project environment via `PYTHONPATH`. The normal user installation was unchanged;
this qualifies the isolated package/console path, not a complete installer run or
the user's installed command.

Verification includes 26 new evaluation cases and one assessment regression.
Ruff lint and format checks passed for 69 files. The initial full suite recorded
301 passed, two skipped and one failure caused by a traceback retaining an old
checkout path in compiled bytecode (`co_filename` under
`C:/Users/ryanf/github/_active/`). That run remains in
[pytest.xml](../.cache/m3-label-evaluation-20261109/pytest.xml). The qualification
rerun uses `PYTHONPYCACHEPREFIX=.cache/pyc-m3-label-final` and retains
[pytest-qualified.xml](../.cache/m3-label-evaluation-20261109/pytest-qualified.xml):
**302 passed, two skipped in 51.64 seconds**, with zero failures or errors. The
existing skips cover Windows symlink privilege (`WinError 1314`) and inability to
create distinct case-only filenames. The consolidated
[result.json](../.cache/m3-label-evaluation-20261109/result.json) links source,
package and final-suite evidence for this source-support checkpoint.

The next dependency is independent review of the frozen population and actual
labels, followed by held-out calibration evidence and representative caption
review. M3 acceptance, M4–M6 and PLAN remain open. No new IDENTIFIED cycle began.

<a id="onboarding-workflow-authority-review"></a>

## Onboarding workflow authority review — 2026-11-09

Completed the requested review of the current workflow documents before further
source development. The existing design has usable scope, preservation contracts,
milestone order and evidence boundaries; the main defect was contradictory routing
after the recorded M2 pilot work. Reconciled PLAN, SHELVED and TODO to the current
M3 batch, retaining IDENTIFIED as the dated findings record rather than starting a
new review cycle. Preserved prior completion evidence and annotated its scope.

Checked all 100 stable finding IDs in IDENTIFIED against SHELVED and validated the
five workflow documents' local links/anchors. All matched. Inspected the referenced
M2 group snapshot: 396 images, 355 groups, review revision 44, zero conflicts and
zero similarity errors; its 46 unresolved pairs and 396 unreviewed image decisions
remain explicit. Its completion is a bounded evaluation checkpoint, not full
collection or independent human acceptance.

Archived the already completed M3 execution checklist below. Scheduled reusable
critical-label evaluation under NF03/CF04/CF06, with NF02 comparison context and
NF05 frozen-membership support, before implementation. Representative independent
judgments, M4–M6 acceptance and final user review remain outstanding. This entry
closes onboarding's workflow-authority review only; it does not close PLAN.

Verification: document ID/link/anchor checks passed. No application behavior or
new model/dataset qualification is claimed by this document reconciliation.

<a id="m2-selected-pilot-similarity-evaluation"></a>

## M2 selected pilot similarity evaluation — 2026-11-09

Pilot supplied by the user: `C:\github\image_dataset_train\pilot-dir`.
Inventory [20261109T161301693210Z-5e3dd546](../data/runs/20261109T161301693210Z-5e3dd546)
recorded 399 files (396 images, 3 unsupported files) and 15 exact-byte duplicate
groups. Similarity run [20261109T161326172630Z-77e16a67](../data/runs/20261109T161326172630Z-77e16a67)
used 64-bit `phash64-padded-white-gray-v1` at radius 8 and hashed all 381 eligible
unique images in 17.962 seconds (21.2 images/second). It emitted 80 proposals with
zero errors. The two payload artifacts total 115,753 bytes; the complete run
directory totals 118,173 bytes. This measures the full selected 399-file pilot,
not a projection to a larger collection. A final recheck found all 399 manifest
paths present with matching SHA256 values; the pilot remained unchanged.

At review revision 44, the store contains 42 pair decisions: 41 scored
unique-content pairs and one exact-byte pair (excluded from pHash precision and
recall). The scored set covers 34 proposals and 7 manually linked comparisons;
all anime-artwork proposals were reviewed. The remaining 46 proposals are pairs
of dated screenshots or small skull/application icons. Calibration has 13 pairs
(11 related, 2 distinct); held-out has 28 (22 related, 6 distinct). Across all 41
scored pairs, radius 8 produces 27 true positives, 7 false positives, 6 false
negatives and 1 true negative: precision 0.794, recall 0.818, F1 0.806. The
calibration fit selects radius 6 (precision 1.0, recall 0.909 on calibration);
held-out at radius 6 has precision 0.813 and recall 0.591. Held-out at the
original radius 8 has precision and recall 0.773. The sample is curated and
imbalanced, with related pairs sharing some character families, so these metrics
describe this reviewed pilot sample rather than general collection accuracy. The
radius 6 versus radius 8 tradeoff does not justify changing the provisional default.

The sample includes six known related misses outside radius 8 at distances 10,
16, 18, 22 and 24, including alternate poses of the same green-beach, witch,
thermal-band and red-devil artwork families. Eight visually distinct comparisons
were marked distinct, including different outfits and characters that had nearby
pHashes. Exact-byte duplicates remain separate inventory evidence. The isolated
fixture under `.cache/m2-duplicate-probe/` confirmed that inventory finds an
exact-byte copy and pHash proposes a same-pixel re-encode at distance 0; its
center crop was distance 22 and missed at radius 8. Fixture steps and run IDs are
in its README.

Group snapshot [20261109T173157995920Z-d841bd18](../data/runs/20261109T173157995920Z-d841bd18)
retained all 396 images in 355 groups with zero conflicts and zero similarity
errors. All 8 reviewed distinct pairs remain in separate groups; no image was
discarded. The snapshot is not export-ready: 46 non-anime proposals and all
per-image inclusion decisions remain unreviewed.

The M2 pilot review, pHash evaluation and performance measurements are complete
at the selected pilot scope. They do not qualify a larger future collection.
Focused review tests previously passed (**8 passed**); `git diff --check` passes.

Onboarding clarification: this is the completed pilot evaluation checkpoint used
to proceed with M3 source work. The frozen review store has no reviewer-identity
field, so it does not prove independent human judgments. The unresolved proposals
and image decisions above remain export/collection acceptance dependencies.

<a id="m3-same-pilot-wd-model-comparison"></a>

## M3 same-pilot WD model comparison — 2026-11-09

Completed checklist archived from TODO during onboarding reconciliation:

- [x] Compare SwinV2 and EVA02 on the same reviewed pilot; qualify the alternate
  WD weights used in that comparison.
- [x] Measure CPU tagging throughput on the selected pilot for all three selectable
  WD models; see the same-pilot run table in COMPLETED.
- [x] Measure peak process working set for all three uncached full-pilot CPU runs;
  measurements and scope are recorded in COMPLETED.
- [x] Qualify the selected CPU provider for the three pilot runs; no CUDA provider
  was requested, so GPU-specific qualification was not triggered.
- [x] Run the remaining selectable WD weight, ViT-Large, on the same pilot and
  compare its common-threshold output; quality evidence remains diagnostic only.

The three selectable pinned WD models ran on the user's 399-file `pilot-dir` inventory
[20261109T161301693210Z-5e3dd546](../data/runs/20261109T161301693210Z-5e3dd546),
with the same 381 unique image hashes, 15 duplicate-score reuses, 10,861-label
vocabulary, WD preprocessing, batch size 4, Python 3.12.10, ONNX Runtime 1.31.0,
and `CPUExecutionProvider`. These uncached full inference runs provide the
resource/timing comparison:

| Model | Run | Pinned revision | ONNX SHA256 | Tag-stage time | Unique images/sec | Peak process WS | Payload |
| --- | --- | --- | --- | ---: | ---: | ---: | ---: |
| SwinV2 | [20261109T185259750503Z-tagging-b46fc209](../data/runs/20261109T185259750503Z-tagging-b46fc209) | `627aef95638667ddcaa3ac8ae625e88ea5b02f51` | `e6774bff34d43bd49f75a47db4ef217dce701c9847b546523eb85ff6dbba1db1` | 154.588 s | 2.46 | 1.70 GiB | 19,559,885 bytes |
| EVA02-Large | [20261109T185957405860Z-tagging-f5db34c7](../data/runs/20261109T185957405860Z-tagging-f5db34c7) | `b25b82a03f7282e41aa2f257a52c7583b710bd1c` | `9e768793060c7939b277ccb382783e8670e8a042d29d77aa736be0c8cc898bfc` | 401.942 s | 0.95 | 2.18 GiB | 20,184,773 bytes |
| ViT-Large | [20261109T190653977565Z-tagging-27a14562](../data/runs/20261109T190653977565Z-tagging-27a14562) | `ae469aa2e4706a3af08d3673cf73a11d1add314c` | `e4c8001b000a6c98f2db10794f7c406daa79873d071d6ca924330fa053fa1845` | 400.334 s | 0.95 | 2.38 GiB | 19,685,491 bytes |

EVA02 took 2.60 times as long as SwinV2; ViT-Large took 2.59 times as long.
Each run freshly inferred 381 unique images and reused 15 exact duplicate scores.
The recorded CPU provider had no fallback. Peak working set came from Windows'
process memory counters queried in the same Python inference process after each
run. These timings and peaks describe this machine and this pilot only.

The repeated runs' score checksums match all 381 per-image vectors from the
earlier quality runs for their respective models. The common-threshold recaptions
and visual assessments below therefore remain bound to identical raw scores.

Score-only recaptions at the shared general threshold 0.35
([SwinV2](../data/runs/20261109T175345589807Z-recaption-857d4896),
[EVA02](../data/runs/20261109T175403124455Z-recaption-528a1e9a)) cover the same
381 content hashes. Their mean per-image tag-set Jaccard is 0.505 (median 0.50);
none of the 381 tag sets is identical. EVA02 emits more tags on average (22.38
versus 16.01). Differences such as `gameplay_mechanics` (74 versus 13),
`upper_teeth_only` (66 versus 3), and `user_interface` (64 versus 15) show
substantial vocabulary/threshold disagreement, not a quality ranking. The
default thresholds differ by model, so this shared-threshold view is a controlled
disagreement comparison, not each model's production-default caption.

ViT-Large's common-threshold recaption
([run](../data/runs/20261109T183055444382Z-recaption-628a3a15)) averages 17.40
tags per unique image. Its mean tag-set Jaccard is 0.587 against SwinV2 (median
0.600; 6 identical sets) and 0.547 against EVA02 (median 0.545; no identical
sets). This confirms material model disagreement while qualifying the pinned
ViT-Large CPU execution path; it does not establish a quality ranking.

Six side-by-side sheets under `.cache/m3-caption-review/` show 24 selected anime
artwork examples with the lowest SwinV2/EVA02 tag-set agreement. Both models
usually identify the main subject and outfit; EVA02 is more verbose and often adds
narrower attributes. The sheets are disagreement-selected diagnostic material,
not a random sample or full caption acceptance pass.

Those 24 images were checked against an eight-label controlled vocabulary in all
three full-pilot QA reports. The image judgments and reviewer notes are retained
in each report's assessment record ([SwinV2](../data/runs/20261109T183940985952Z-qa-dde6d94b),
[EVA02](../data/runs/20261109T183940984951Z-qa-3e1aea16),
[ViT-Large](../data/runs/20261109T183211480029Z-qa-19cfb244)). Selected per-label
results are:

| Label | SwinV2 P/R (TP/FP/FN/TN) | EVA02 P/R (TP/FP/FN/TN) | ViT-Large P/R (TP/FP/FN/TN) |
| --- | --- | --- | --- |
| `boots` | 0.917 / 1.000 (11/1/0/12) | 0.917 / 1.000 (11/1/0/12) | 0.909 / 0.909 (10/1/1/12) |
| `from behind` | 0.857 / 0.857 (6/1/1/16) | 0.857 / 0.857 (6/1/1/16) | 0.857 / 0.857 (6/1/1/16) |
| `gloves` | 1.000 / 1.000 (8/0/0/16) | 1.000 / 0.875 (7/0/1/16) | 1.000 / 0.875 (7/0/1/16) |
| `weapon` | 1.000 / 1.000 (4/0/0/20) | 1.000 / 1.000 (4/0/0/20) | 1.000 / 1.000 (4/0/0/20) |

These visual labels were assigned by the Codex assistant, not independently
confirmed by the user. Treat the metrics as self-evaluation diagnostics rather
than human gold-label accuracy or collection acceptance.

An exploratory per-label threshold fit used explicit judgments on the same 24
disagreement-selected images. A deterministic SHA256 split by seed `20261109`
assigned 16 images to calibration and 8 to held-out; candidate cutoffs ran from
0.01 to 0.99 in 0.01 steps, maximizing calibration F1 and preferring the native
profile cutoff on ties. The fitted cutoffs were SwinV2 0.35 for all four labels;
EVA02 `boots` 0.37, `from behind` 0.53, `gloves` 0.14 and `weapon` 0.53; ViT-Large
`boots` 0.30, `from behind` 0.62, `gloves` 0.18 and `weapon` 0.35. On the eight
held-out images, EVA02 did not improve F1 over its native cutoffs; ViT-Large's
`from behind` F1 fell from 1.000 to 0.667 while its other three labels were
unchanged; SwinV2 was unchanged. No defaults were adopted. Full per-label counts,
split provenance and metric values are in
`.cache/m3-threshold-evaluation/threshold-fit.json`. Since both subsets come from
the same low-agreement selection and the judgments are assistant diagnostics,
this is a method check, not representative calibration or independent validation.

All three recorded `1girl`, `solo`, `full body`, and `white background` correctly
on these 24 examples. The five-image, 20-label review separately found a false
`boots` label on Sarada's sandals for all three models; SwinV2 missed `open mouth`
on the tactical-outfit image, EVA02 added a false `jacket` label on the black-cat
bodysuit, and ViT-Large missed `boots` on the black-cat image and `open mouth` on
two images. Some labels had only one or four positive examples. This selected
sample contains repeated characters and variants, so the figures describe these
24 difficult comparisons only and cannot rank general caption quality.

For an additional initial label check, five anime images were visually reviewed
against a controlled 20-label vocabulary in all three model reports. The SwinV2
and EVA02 examples are common to their 50-image QA selections; the ViT-Large
report includes all 396 images. Per-model judgments are stored with the QA reports
([SwinV2](../data/runs/20261109T175753685526Z-qa-9a8c4bb5),
[EVA02](../data/runs/20261109T175821592925Z-qa-8a1a886f),
[ViT-Large](../data/runs/20261109T183211480029Z-qa-19cfb244)). The summaries
from this sample appear above. These 20-label checks cover only the five named
images; caption review is partial and no collection-wide accuracy or model
superiority is established.

The assessment summary now derives per-label TP/FP/FN/TN, precision, recall and
specificity from explicit present/missing/absent judgments, and the QA report
displays those metrics. Unchecked labels stay outside all denominators. Same-pilot
CPU throughput, in-process peak working set, and provider execution are recorded
above. Representative label/composition and caption review, and threshold
calibration on independent reviewed examples, remain open in
[TODO M3](../TODO.md#m3--tagging-quality-comparison-and-runtime-qualification).

An isolated fixture under `.cache/m2-duplicate-probe/` used a re-encoded copy,
an exact-byte duplicate, a manually cropped version of the same artwork, and a
distinct pilot image. Inventory caught the exact-byte copy; pHash proposed the
same-pixel re-encode at distance 0. The known crop was distance 22 and appeared
as a known miss at radius 8. The crop was deliberately kept outside `pilot-dir`;
fixture details and run IDs are in its README. The probe demonstrates a real
crop failure mode, not collection-wide accuracy.

Verification: focused review suite **8 passed** with an isolated basetemp at
`.cache/pytest-review-split`. `git diff --check` passed. Representative pair
coverage, known pilot misses outside the proposal radius, expected-scale
performance and collection acceptance remain open in
[M2 completion evidence](#m2-selected-pilot-similarity-evaluation).

Chronology clarification: the preceding M2-open statement preserves the earlier
source-support boundary. The later selected-pilot checkpoint at the start of this
log supplies its scoped pair/performance evidence; unresolved full-directory
decisions and independent acceptance are not supplied by that checkpoint.

<a id="m2-pair-evaluation-sets-and-calibration-fit"></a>

## M2 pair evaluation sets and calibration fit — 2026-11-09

- Added durable `calibration` / `held_out` membership for saved related/distinct
  pair judgments, including manually linked pairs outside pHash proposals. The CLI
  and browser reviewer can assign or clear set membership; older records remain
  valid and unassigned pairs retain the descriptive combined sweep.
- Added a calibration-only F1 fit with a deterministic smaller-radius tie-break,
  separate held-out metrics at the selected radius, sample counts, per-split sweeps,
  and undefined metrics where a class is absent. Conflicting alias assignments are
  excluded and reported.
- Updated reviewer output and similarity/review guidance. Marked NF01 and CF02
  source support complete in [SHELVED](SHELVED.md#m2).

Verification at this source-support checkpoint: `git diff --check` passed.
Automated tests and collection judgments had not yet been run; later pilot review
and verification are recorded in the M2 section above. This source-support change
alone did not establish collection acceptance.

## MIVIM workflow routing and queue setup — 2026-11-09

Completed the user-requested document workflow setup:

- Incorporated all 100 findings from [IDENTIFIED.md](IDENTIFIED.md) into
  [SHELVED.md](SHELVED.md), ordered by PLAN milestones with stable finding IDs,
  original actions/priorities, source links and explicit queue states.
- Preserved all 26 existing TODO task bodies and added only contextual workflow
  tags, upstream links and the completion-to-next-task handoff.
- Linked IDENTIFIED, PLAN, SHELVED, TODO and this log at their document ends.
  TODO completion now returns to SHELVED; a new IDENTIFIED cycle requires all
  required PLAN acceptance to be complete.
- Installed the reusable `mivim-milestone-workflow` skill under
  `~/.codex/skills/mivim-milestone-workflow/SKILL.md` and saved the explicitly
  requested memory note as
  `~/.codex/memories/extensions/ad_hoc/notes/20261109T153337Z-mivim-milestone-workflow.md`.

Verification: all 100 unique finding IDs and full actions are retained; all 87
prior completed checklist items and all existing TODO task bodies are preserved;
local links/anchors and whitespace checks pass. The installed skill passes the
skill-creator validator, and both profile files match their prepared copies.
These are workflow/document checks; no application test or new collection
qualification is claimed. This setup does not complete any queued feature or
close the current PLAN.

## Delivered status — 2026-11-09

- The installed `trainime` directory workflow and technical `dataset` pipeline are
  separate: the former may write/remove source captions; the latter writes
  inventory, score, and draft artifacts under configured run paths.
- M1 inventory, WD tagging execution, and Trainime recovery workflows are
  implemented. The current full regression run and isolated M2 wheel check are
  recorded below. Historical model and installed-Trainime evidence retains its
  original dates.
- M2 has an initial read-only pHash proposal command. It publishes a hashed list
  of image fingerprints and unreviewed candidate pairs, streaming pair records
  into a staged run instead of retaining the full pair list in memory. Generated
  fixture regression coverage passes; collection-specific threshold qualification
  remains outstanding.
- Durable pair/image decisions, manual caption overrides, and related-image group
  snapshots are implemented through `dataset review` and `dataset groups`.
  Exact-byte aliases retain their individual provenance and decisions.
- Group-aware splits, verified image/caption exports, independent export
  verification, and separate Kohya configurations are implemented.
- Pinned sd-scripts CPU dataset imports pass for generated exports, including
  mixed formats and training repeats. Each export can receive a separate receipt.
  The reviewer and `trainer-status` show export-bound receipt history, current-pin
  qualification, split counts, buckets, and loader logs.
- Reviewed labels/subsets persist through snapshots and exports; semantic
  group-aware balancing and per-category coverage reports are implemented.
- M4 configured caption phrases and subset rules are implemented with score-only
  regeneration, explicit review acceptance, and preserved rule provenance.
- Pilot QA reporting and browser/CLI navigation cover captions, annotations,
  related groups, and split coverage. Direct image corrections and recorded pilot
  judgments/conclusions are implemented. Graphical related/distinct pair review,
  manual comparisons, and group/export publication now complete the reviewer flow.
  Representative collection acceptance remains outstanding. Model training belongs
  to the downstream trainer; it is not an unfinished application milestone.

Development follows [PLAN.md's work order and completion boundaries](PLAN.md#work-order-and-completion-boundaries).
Unfinished requirements and acceptance evidence are tracked in
[TODO.md](../TODO.md#remaining-work-against-the-existing-plan). The feature entries
below are implementation history, not replacement milestones. Launching trainer
imports from the reviewer was an assistant-proposed follow-up, not an established
requirement or current priority.

## M2 reviewed-pair threshold evaluation — 2026-11-09

M2 is the earliest unfinished milestone in the plan. Implemented the missing
measurement support for its false/missed-match and threshold-calibration work:
`dataset similarity-evaluate` and **Evaluate saved judgments** in the pair reviewer.
The shared evaluator sweeps radii 0–64 using explicit judgments and recorded hashes,
including manual pairs outside proposals. It collapses aliases, reports evidence
gaps and undefined ratios, saves replayable pair evidence and links errors back to
graphical comparison. Source data and review state remain unchanged.

Verification: **274 passed, 2 skipped** (`.cache/m2-evaluation-final.xml`), with two
new focused tests and the existing reviewer HTTP case extended for evaluation.
Generated fixtures cover manual misses, false matches, radius boundaries, alias
weighting, missing hashes, stale/pending decisions and source-offline replay.
CLI and graphical summaries matched exactly; all 65 rows and error-to-pair navigation
were checked in the browser (`.cache/m2-evaluation-smoke`), with a retained screenshot.
Lint, JS syntax, and wheel/sdist resource comparisons passed
(`.cache/m2-evaluation-build/resource-check.json`).

This supplies M2 evaluation tooling; representative pair judgments, actual threshold
calibration and collection-scale performance acceptance remain open. Later milestone
qualification continues to depend on that selected pilot, in the existing order.

## M6 count reconciliation and processing measurements — 2026-11-09

Implemented PLAN's count/time/disk reporting requirements: occurrence-identity and
count comparisons across intake, reviews, snapshots, tagging coverage, splits and
export pairs; monotonic stage timing; logical payload sizes; captured source sizes;
and deduplicated processing receipts retained through recaption and export. The same
results appear in CLI JSON, standalone QA and the graphical Snapshot report.
Inventory timing now begins before scanning; paths publishing precomputed inventory
or scores explicitly measure publication only. Legacy gaps remain visible.

Verification: **272 passed, 2 skipped** (`.cache/m6-accounting-final.xml`), with two
new focused tests for scan-inclusive timing and portable count/resource accounting.
CLI JSON and live/standalone browser checks used an export with source and upstream
runs offline (`.cache/m6-accounting-smoke`). An older export correctly reported
partial reconciliation and unavailable measurements. Screenshot capture timed out;
browser controls/data were checked, but no new visual-layout qualification is claimed.
Lint, JS syntax, and wheel/sdist resource comparisons passed
(`.cache/m6-accounting-build/resource-check.json`).

Representative batch measurements, corrected pilot findings, and user acceptance
still require the selected collection. Stage totals exclude human review waits,
final presentation files, shared models/caches and peak temporary disk usage.

## M6 snapshot reporting source requirements — 2026-11-09

Implemented PLAN section 6's content/rating distributions, top tags, and model/provider
provenance in the shared QA summary, offline report, graphical reviewer, and CLI.
Included and whole-snapshot populations stay separate; original run rows outside the
snapshot cannot contribute. Export reports read frozen evidence with the source and
caption run offline. Missing legacy observations remain unavailable.

Verification: **270 passed, 2 skipped** (`.cache/m6-final.xml`); the final missing-versus-null
provenance refinement passed both focused reporting tests (`.cache/m6-provenance.xml`).
Only two new tests were added, covering membership, excluded rows, alias counts,
rating ties, omitted/forced tags, legacy gaps and portable export evidence. CLI JSON,
live/standalone browser reporting, and prior-export verification are recorded under
`.cache/m6-smoke`; a rendered screenshot is retained there. Lint, JS syntax, and
wheel/sdist resource checks pass (`.cache/m6-build/resource-check.json`). These are
generated observations, not new model inference or collection-quality evidence.

This delivers the requested reporting source work, not M6 collection acceptance.
The selected collection, measured run resources, corrected pilot errors, and recorded
user acceptance remain outstanding under the existing plan.

**M5 is implemented:** group-aware splits, verified immutable exports, Kohya adapters,
and actual pinned CPU import receipts are recorded in the export/trainer entries below
and [docs/EXPORT.md](EXPORT.md). Those generated-fixture imports establish the
implementation path. Representative pilot export/import acceptance remains open.

## M4 configured caption and subset rules — 2026-11-09

Implements PLAN section 4: empty-default trigger/forced phrases, explicit raw-tag
subset predicates and conditional expectations, neutral composition, and visible
conflicts. Rules generate proposals; reviewed annotations still control splits.
CLI and graphical acceptance record the caption run and rule identity. Recaptioning
reuses scores and preserves saved reviews; exports retain independently verifiable
rule evidence even when a manual/source caption takes precedence.

Verification: **268 passed, 2 skipped** (`.cache/m4-final.xml`). Three focused cases
exercise evidence/addition separation, rule conflicts and schema, score-only replay,
CLI/GUI acceptance, manual override preservation and source-independent export QA.
Generated workflow evidence is under `.cache/m4-smoke/eb5cc662`; actual CLI
recaptioning inferred zero images, and browser acceptance saved/reloaded the subset.
Its `evidence.json` records the verified export and unchanged sources. Ruff,
JavaScript syntax, wheel/sdist builds and source-resource checks pass; build
artifacts are under `.cache/m4-build`.
Browser screenshot capture timed out; visual layout acceptance remains unverified.
This closes the identified M4 source gap, not representative caption accuracy or
collection acceptance. The existing M2-M6 qualification dependencies remain in
[TODO.md](../TODO.md#remaining-work-against-the-existing-plan).

## Graphical trainer receipts and qualification — 2026-11-09

- [x] Discover exact-export receipts and identify the latest current-pin result;
  retain failed, historical, mismatched, and damaged receipt states.
- [x] Add a Training import tab with refresh, split/repeat/bucket details, receipt
  JSON and loader log links, and copyable import commands for both shell families.
- [x] Show export integrity, CPU import, and report-bound pilot assessment separately.
- [x] Share receipt interpretation with `dataset trainer-status`; retain portable
  hash matching and leave export artifacts unchanged.
- [x] Refuse to publish an import receipt if the export identity changed during loading.

Verification: **265 passed, 2 skipped** (`.cache/trainer-receipts-final.xml`), with
two focused cases covering history precedence, export identity, relocation,
changed evidence, CLI status, and graphical artifact routes. Actual pinned CPU
import passed at `.cache/trainer-ui-smoke/3d779627/runs/20261109T092828423603Z-trainer-9602f377`:
2 training images / 4 repeated instances, 1 validation image, 384x256 buckets.
Browser interaction verified the transition from Not checked to Passed, receipt
details, loader-log access, and persistence after reload. Screenshot capture was
unavailable in the browser tool; visual layout acceptance remains unverified.
`evidence.json` records unchanged export/source hashes. Ruff, JavaScript syntax,
and wheel/sdist resource checks pass under `.cache/trainer-receipts-build`.
This is generated-fixture CPU loading evidence, not model training or collection acceptance.

## Graphical pair review and publication — 2026-11-09

- [x] Compare proposed and manual pairs with verified previews, decision filters,
  pagination, saved reasons, and shared CLI revision/conflict handling.
- [x] Make saved manual links navigable and count reset links as unresolved.
- [x] Publish immutable groups and QA, or groups plus a verified training export
  and QA, with configurable splits, caption drafts, resolution, and repeats.
- [x] Keep publication responsive, show progress and output paths, retain earlier
  successful outputs on failure, and open new reports within the reviewer.
- [x] Retain caption draft provenance for subsequent export publication.

Browser evidence: `.cache/pair-ui-smoke/abb904f5/evidence.json` records generated
PNG/TIFF pair review (one related, two distinct), two groups, and publication from
the reviewer. The verified export contains two training images and one validation
image with training repeats set to two; related images stay together. Source
hashes and the original QA artifacts are unchanged. `publication.jpg` shows the
completed operation, and the new report opened with published split assignments.
These fixtures establish workflow behavior, not real collection acceptance.

Verification: **263 passed, 2 skipped** (`.cache/pair-publication-final.xml`). Two
focused cases cover pair navigation/reset, stale edits, conflict handling, partial
publication results, caption provenance, and verified exports. Ruff and both
JavaScript syntax checks pass. Wheel/sdist and resource checks are recorded under
`.cache/pair-publication-build`.

## Graphical corrections and recorded pilot assessment — 2026-11-09

- [x] `dataset review-ui` serves a loopback browser app for caption overrides,
  inclusion decisions, labels, subsets, and reasons using the shared CLI review store.
- [x] Preserve concurrent changes with review-revision checks and reload controls;
  retain source hashes, immutable QA data, and existing review history.
- [x] Record report-bound image judgments, caption checks, critical-label errors,
  reviewer notes, progress, and explicit pilot conclusions with durable history.
- [x] Expose saved pilot results through `dataset assessment`; keep export QA
  assessment available when source images are offline.
- [x] Separate browser logic into a packaged JavaScript resource, shared by saved
  reports and the local reviewer. Full images are served from verified snapshot identities.

Browser evidence: `.cache/review-ui-smoke/3625a1f9` contains generated fixtures,
unchanged-source hashes, a saved graphical correction, two pilot judgments, and a
persisted needs-changes conclusion. Actual browser saves and reload persistence
were checked, including a missing critical label. Screenshot: `pilot-assessment.jpg`.
These are automated fixture judgments, not human acceptance of a real collection.
At this milestone, pair decisions and publishing new groups/exports were CLI
operations; the later pair-review milestone above adds the graphical workflow.

Verification: **261 passed, 2 skipped** (`.cache/review-ui-final.xml`). Two focused
integration cases cover real HTTP corrections, shared CLI state, stale edits,
new verified exports, and assessment persistence/conclusion history. The browser
correction also reached a new verified export with source hashes unchanged;
`evidence.json` records that chain. Ruff, JavaScript syntax, and package-resource
checks pass. Wheel/sdist output is under `.cache/review-ui-build`.

## Pilot QA reports and navigation — 2026-11-08

- [x] Generate image previews, caption/annotation findings, and category coverage
  from unfinished group snapshots or verified, source-independent exports.
- [x] Select a repeatable coverage-focused pilot while retaining the full queue;
  distinguish preview splits from published assignments and reviewed empty annotations.
- [x] Add local browser search/filter/group/category navigation and matching
  `qa-list` pagination, with commands leading back to existing review records.
- [x] Keep reports separate from source files, review state, and input snapshots.

Verification: **259 passed, 2 skipped** (`.cache/qa-final.xml`), including two
focused integration cases for incomplete reviews, source drift, deterministic
sampling, annotation/coverage filters, and exports with their source offline.
An actual CLI report for the eight-image generated export is at
`data/runs/20261108T142431476729Z-qa-756cb373/report.html` (four selected pilot images).
Filtering that report by label, split, and pilot selection and following its
emitted command returned the correct original review record and annotations.
Ruff, JavaScript syntax, and wheel/sdist resource checks pass. The managed browser blocked local
`file://` navigation; rendered interaction remains unverified. Generated fixtures
do not establish collection accuracy or human acceptance.

## Reviewed annotations and semantic splits — 2026-11-08

- [x] Add/remove/clear human labels and set/clear a semantic subset through
  `dataset review`, preserving captions and inclusion decisions under the review lock.
- [x] Track explicit empty choices separately from unreviewed annotations; list
  included images still needing annotations with `--unannotated`.
- [x] Carry hash-bound annotations and their reasons into group/export snapshots;
  reverify export annotations against captured review provenance.
- [x] Balance whole groups using reviewed multi-label/subset counts, preserving
  the primary image-ratio objective and the prior allocator for unannotated data.
- [x] Report per-category split counts, single-group limitations, missing coverage,
  mixed-subset groups, and annotation completeness. Excluded images do not count.

Verification: **257 passed, 2 skipped** (`.cache/semantic-final.xml`). Focused
cases cover annotation edits/reruns, changed-byte invalidation, CLI navigation,
overlapping labels, mixed/rare groups, deterministic allocation, and export integration.
Generated end-to-end evidence is under `.cache/semantic-smoke/46d647e2`: eight
images in four related groups, with both categories represented equally in each
split after balancing. Source hashes were unchanged. Pinned CPU trainer import
passed at `data/runs/20261108T123908380429Z-trainer-86f5c9e8` (4 training images,
8 instances with repeats, 4 validation images). No real collection accuracy or
globally optimal split claim follows from these checks.

## Pinned trainer import and compatible derivatives — 2026-11-08

- [x] Add `dataset trainer-setup` and `dataset trainer-check`, with a separate
  pinned Python 3.12 CPU runtime and unmodified sd-scripts v0.12.3 at
  `cb70b96858477e716a2096292ab8aab433277f38`.
- [x] Run upstream configuration parsing, dataset discovery, caption reading,
  repeats, bucketing, decoding, crop/resize, and finite tensor checks offline.
- [x] Publish export-bound receipts and loader logs separately; retain failure
  evidence without rewriting an export's qualification flags.
- [x] Resolve observed loader gaps: TIFF conversion, EXIF orientation, white
  alpha compositing, and zero-sized buckets from tiny/extreme-aspect images.
  Original files remain untouched; derivatives have separate recorded hashes.

Actual CLI evidence: ordinary export import passed at
`data/runs/20261108T094454819525Z-trainer-de11f767`; mixed TIFF/alpha/EXIF import
passed at `data/runs/20261108T094608640027Z-trainer-ec477643` (2 train images,
6 instances with repeats, 1 validation image, three valid aspect-ratio buckets).
The mixed fixture/export and unchanged-source hashes are under
`.cache/trainer/qualification-be9946da`. The initial tiny-image failure is retained
at `data/runs/20261108T094308540235Z-trainer-d1a5dd0e`.
No mocks replaced trainer loading functions. No tokenizer, model training step,
GPU execution, anime-collection accuracy, or human acceptance is claimed.

Final verification: **254 passed, 2 skipped** (`.cache/trainer-final.xml`);
Ruff lint/format and whitespace checks pass. Wheel/sdist build under
`.cache/trainer-build` includes the worker and pinned dependency resources.
Final mixed-export CLI receipt after runtime checks were finalized:
`data/runs/20261108T094913631642Z-trainer-02a7d4b3`.
Setup succeeds on repeat without network when installed dependency pins match.

## Group-aware splits and verified export — 2026-11-08

- [x] Deterministic whole-group train/validation allocation with configurable seed
  and ratio, actual counts, and small-collection warnings.
- [x] Apply manual overrides, source sidecars, and optional tagging/recaption
  drafts in that order; publish only explicitly included occurrences.
- [x] Copy original image bytes and normalized captions to unique pairs; freeze
  split assignments, review provenance, and checksums in each new snapshot.
- [x] Verify copied pairs and group/byte split isolation before publication;
  independently reverify snapshots without their original source collection.
- [x] Generate separate Kohya train/validation TOML with configurable resolution
  and repeats, aspect-ratio bucketing, and no upscaling.

Five focused integration cases cover real caption publication, review-to-export
flow, deterministic reruns, alias preservation, exclusions, changed image/sidecar
bytes, missing captions, orphan files, source-offline verification, and CLI use.
Commands: [docs/EXPORT.md](EXPORT.md). Trainer import, collection quality,
and semantic label balancing are not established by these checks.

Verification: **250 passed, 2 skipped**; `.cache/export-final.xml` and
`.cache/pytest-export-final`. Ruff lint/format and whitespace checks pass.
The actual `dataset.exe` entry point also verified the generated CLI export.
The two skips remain Windows symlink privilege and case-only caption names.
The initial full run caught one changed scan-output assertion, corrected before
the passing run; its receipt remains `.cache/export-full.xml`.

## Durable review and group snapshots — 2026-11-07

- [x] List pending pairs/images; record related/distinct pair decisions and
  include/exclude image decisions, each with a reason and revision history.
- [x] Manually link related artwork outside the pHash proposal list.
- [x] Save/clear manual caption overrides independently of inclusion decisions;
  preserve source captions and generated drafts.
- [x] Persist review state atomically under a writer lock, bound to source paths
  and hashes. Reuse unchanged-source decisions and report stale records.
- [x] Publish deterministic group membership, retaining exact-byte aliases,
  individual decisions, captions, and history. Reject transitive contradictions
  before saving edits; recheck source images before publication.
- [x] Distinguish incomplete review snapshots from completed reviews and keep
  training readiness false until export/trainer validation exists.

Commands and storage contract: [docs/REVIEW.md](REVIEW.md). Generated-fixture
integration checks cover the persistent workflow, CLI navigation/manual links,
transitive conflicts, changed sources, caption preservation, and unchanged-source
reruns. Source/sidecar bytes remain unchanged. Source-sidecar revalidation and
applying overrides to final captions remain export-stage work.

Verification: **245 passed, 2 skipped** in the full source suite;
`.cache/review-suite.xml` and `.cache/pytest-review-suite`, with fresh bytecode
under `.cache/pyc-review`. Ruff lint/format and diff whitespace checks pass.
The two skips remain Windows symlink privilege and case-only caption names.
The three added integration tests exercise the new review implementation; the
earlier 38 similarity tests are separate historical work. These results establish
source execution and preservation, not a rendered reviewer, installed release,
collection acceptance, export compatibility, or training quality.

## M2 proposal execution qualification — 2026-11-07

- [x] 38 new regression cases cover real Pillow image variants, EXIF/alpha
  preparation, Hamming-index results against exhaustive comparison, stable pair
  IDs, deterministic artifacts, streamed writes, source preservation, changed
  sources, malformed inventories, decode limits, interruption, failed publication,
  CLI exit codes, optional-dependency isolation, and a real Windows junction.
- [x] Fix malformed inventory objects/rows that crashed or silently omitted
  eligible images. Validate schema, paths, kinds, decisions, reasons, and hashes
  before downstream output creation; tagging shares the inventory reader.
- [x] Reject a source root replaced by a file; check padded-square limits before
  decoding; remove deprecated Pillow pixel access without changing the hash policy.
- [x] Record current validation limits and reconcile total images, considered
  images, exact duplicate aliases skipped, and ineligible images skipped.

Verification: **242 passed, 2 skipped**, `.cache/m2-final.xml`, using
`.cache/pytest-m2-final-v2` and a fresh `.cache/pyc-m2-current` bytecode cache. Both
Windows junction tests pass. The skips remain Windows symlink privilege and
case-only caption names. Ruff lint/format and diff whitespace checks pass.
Wheel and sdist built offline under `.cache/m2-build`.

An isolated non-editable wheel, with no NumPy/ONNX runtime installed, ran
`dataset scan` and `dataset similarity` on generated PNG/BMP variants and an exact-byte
alias. Counts reconciled, one review pair was produced, and every source image and
manual caption hash remained unchanged. Evidence:
`.cache/m2-wheel-smoke/0e6d97a31665457b91db6f3c80f7874c/verification.json`
and adjacent command logs.

The checkout had a stale editable install and pytest bytecode referring to its
previous path. Locked environment sync repaired the install; a fresh local bytecode
cache resolved a traceback-source test failure. Initial failing regression
evidence remains in `.cache/similarity-initial.xml` and `.cache/m2-qualified.xml`.
These checks establish proposal execution and preservation, not anime similarity
accuracy, collection-scale throughput, approved groups, or training readiness.
See [the similarity contract](SIMILARITY.md).

## Trainime 0.5.1: numeric repair registry and dispatch

- [x] Replace the 0.5.0 single-fix CLI/doctor branches with registered numeric
  error and fix definitions, explicit one-to-many mappings, and shared dispatch.
- [x] Bare `--fix` discovers applicable registered handlers; numeric IDs, padded
  IDs, error/fix codes, comma selections, and repeated flags select handlers.
  Selection validates before mutation, deduplicates, and sorts numerically.
- [x] Menu offers, command echoes, diagnostics, operation receipts, result
  metrics, dry-run projections, and pending-repair checks use the registry.
- [x] Failures stop subsequent mutations; interrupted unselected fixes identify
  their resume codes. Collision repair retains its existing recovery behavior.

Verification: **204 passed, 2 skipped**; `.cache/registry-full.xml` and
`.cache/pytest-registry-full`. Ruff lint and formatting pass. The Windows skips
are unchanged from 0.5.0 below. Additional test-only handlers prove multiple
dispatch, numeric ordering, IDs beyond three digits, differing error/fix IDs,
one-to-many mappings, conditional menu choices, and failure isolation. `tf001`
is the only production directory repair currently implemented.

Installed 0.5.1 through `install.cmd`; every installed source module matches the
checkout. Installed-command checks cover selector aliases/repetition, bare flags
before subcommands/paths, invalid codes, read-only previews, actual SwinV2 CPU
tagging after collision repair, byte/caption preservation, repeat runs, and doctor.
The installed dispatcher also ran two additional test-only registered handlers
without changing CLI code. No personal dataset or personal error logs were used.
Evidence: `.cache/registry-installed/027500e52b65451fa59ee2dd3e9553a3/verification.json`
and adjacent command transcripts. Installer receipt:
`install-20261012T011634959Z-111187f7.log` under the application log directory.

## Trainime 0.5.0: executable te001 / tf001 repair

- [x] Stable TERROR/TERROR_FIX definitions, structured error/fix codes, and a
  runnable command in collision output.
- [x] One general recursive repair: deterministic unique stems, case-folded
  reservations, occupied-name counters, long-name handling, unchanged image bytes,
  verified recovery for ambiguous captions, and preservation of unrelated pairs.
- [x] `tag/remove --fix [tf001]`, fix-only command, targeted doctor repair, and
  one conditional menu question when te001 occurs. No normal-path menu changes.
- [x] Read-only dry-run plans and apply commands that retain the fix flag.
- [x] Shared operation lock, saved intent, exclusive renames, partial-backup
  retention, cancellation/restart recovery, and repeat-run idempotence.

Verification: **167 passed, 2 skipped**, `.cache/pytest-tf001-qualified`; Ruff lint
and formatting pass. The skips are the existing Windows symlink privilege check
and case-only caption duplicates, which standard Windows directories cannot hold.
Real junction escape checks pass. Tests use arbitrary stems, Unicode, nested groups,
existing destinations, actual native ONNX test inference, incomplete backups,
interrupted rename/journal publication, concurrent destination creation, retries,
and menu/CLI/doctor paths. No personal image directory or personal error log was
examined to develop this rule.

Final verification exposed transient Windows access-denied errors while publishing
tag reports (retained in `.cache/tf001-final-recheck.xml`). Report publication now
retries Windows sharing/access locks at most five times with bounded backoff and
logs each retry; persistent failures retain the completed staging directory.
Transient and persistent failure tests pass. Final suite receipt:
`.cache/tf001-qualified.xml`.

Installed 0.5.0 through `install.cmd`. The installed wheel matches all source
modules. Its real SwinV2 CPU run repaired two colliding generated images, retained
their exact bytes, preserved the ambiguous caption, and generated independent
captions. Repeat repair changed no names or captions. Installed dry runs wrote
nothing, and targeted doctor/fix-only commands passed on another arbitrary stem.
Final installed evidence: `.cache/tf001-installed/f67e1b0947d64f18b6579a5f4bc92809/verification.json`
and adjacent command transcripts, with isolated application data and repair journals.

## Trainime 0.4.1: terminal output polish

- [x] Dry runs explicitly report images that **can** be serviced for tags (or
  captions that can be removed), with green eligibility wording and counts.
- [x] Scanned/eligible/kept/skipped/error totals, explicit no-change preview
  wording, and a copyable command to apply the action.
- [x] Consistent cyan navigation, green success, amber attention, red failure;
  aligned Home descriptions, visible active path, clearer Settings and Help.
- [x] One progress line with elapsed time and actual caption completion counts;
  compact narrow-terminal layout, plain redirected output, and `NO_COLOR` support.
- [x] Readable image-decoder failures with a re-export instruction instead of a
  generic runtime-repair suggestion. Existing detailed operation data is retained.
- [x] Installed 0.4.1 through the supported installer. The normal user command
  resolves to `C:\Users\ryanf\.local\bin\trainime.exe`.

Verification on 2026-10-11: **66 existing workflow/diagnostics checks passed**;
Ruff lint/format and dependency-lock checks passed. Inspected 40/96-column color
renders and exercised the installed Home/Settings prompts in a Windows terminal.
Installed tag/remove previews on generated fixtures reported the correct eligible,
kept, and skipped counts, preserved every input byte, created no app-data files,
and emitted plain redirected text. Evidence: `.cache/cli-polish/`.
No personal image directory was processed for this presentation change.

## Trainime 0.4.0: installer, logs, and repair

- [x] `install.cmd` / `install.ps1` is the supported installation entry point.
  It locates its own checkout, obtains verified uv and Python when necessary,
  stages and probes a native inference runtime, installs the command, registers
  user PATH, and retains checksummed repair artifacts and an installation receipt.
- [x] Existing and missing/stale dependency locks, paths with spaces, inherited
  PowerShell 7 module paths in PowerShell 5.1, repeated installs, and offline repair.
  Stale locks are refreshed in an isolated copy; the source lock is preserved.
- [x] Structured operational logs, separate errors with full tracebacks, stable
  diagnosis codes, per-process rotation, fallback logging, common credential
  redaction, installer stdout/stderr/exit logs, and `trainime logs`.
- [x] Dependency-free startup/doctor, child-process native inference checks,
  `trainime doctor --fix`, settings recovery, damaged-model preservation/refetch,
  damaged-score preservation/recomputation, and data-specific recovery instructions.
- [x] A running Windows doctor repairs dependencies/application files in place
  without replacing its locked launcher. Its child process verifies the repair.
- [x] Normal menu choices are unchanged. Tag/remove dry runs still create no files.

Verification on 2026-10-11:

- **138 passed, 1 skipped** with `--basetemp .cache/pytest-installer-final`;
  existing Windows symlink privilege skip, real junction check passed. Ruff lint,
  formatting, and diff whitespace checks passed.
- Actual isolated installs and repeat installs with app/tool/bin paths containing
  spaces passed. The `.cmd` wrapper ran from outside the repository. Offline repair
  from the retained package passed.
- Official pinned uv bootstrap was downloaded, SHA256-verified, and executed.
  A separate empty Python-management directory automatically received CPython
  3.12.12, then supplied a successful full installation and native inference check.
- A stale-lock source copy installed successfully while preserving its original
  lock bytes. Evidence: `.cache/installer-smoke/13f2128011514c80af22e10f728a16d0/`
  (`stale-install.verification.json`, adjacent transcripts, and application logs).
- Deliberately removing NumPy from an isolated installed tool produced a readable
  doctor failure; `doctor --fix --runtime-only --json` restored it and returned
  `status=fixed`, with imports and native ONNX inference passing.
- The supported installer installed 0.4.0 into the user's command environment;
  `trainime doctor --json` passed runtime, storage, settings, command, model, and
  score-cache checks. PATH repair prioritizes the selected command over older
  user-PATH entries, preserves other entries, and checks command resolution again.
- Installed 0.4.0, real SwinV2 CPU: tagging, repeat tagging, both dry runs,
  removal with verified backups, cached retagging, and the four-choice menu passed.
  Image hashes, unrelated text, and manual captions until explicit removal were
  preserved. Evidence: `.cache/trainime-smoke/499497f2554e4395811f51c18ae7e708/verification.json`.
  Only generated test images were used.
- Initial failures are retained in that evidence directory: raw constraint paths
  containing spaces, PowerShell 5.1 receipt replacement, inherited module lookup,
  and attempting to replace a running Windows launcher. Regression checks and
  corrected install/repair runs cover each fix.

See [docs/INSTALLATION.md](INSTALLATION.md) for the recovery contract.
Windows x64 is qualified here; ARM64 native installation and other operating
systems' installer flows are not. Anime accuracy and reviewed dataset acceptance
remain separate, unfinished work.

## Trainime 0.3.0: implemented and installed

- [x] Exact four-choice Home menu; path and `--dryrun` are the only action prompts.
- [x] Session/default path precedence, atomic saved settings, quoted/Unicode paths,
  completion, concise Help, and cancellation back to Home.
- [x] One tagging action: inspection, automatic pinned model setup, inference for
  missing captions only, cache reuse, and exclusive source-side `.txt` publication.
- [x] Remove paired captions with SHA256-verified recovery copies and a durable
  per-file journal; preserve images, unrelated text, and ambiguous associations.
- [x] Read-only/offline previews, OS job locks, source rechecks, partial-operation
  reports, direct commands, bounded summaries, and copyable command/path output.
- [x] Installed CPU wheel into the existing uv tool environment. `trainime` resolves
  to `C:\Users\ryanf\.local\bin\trainime.exe` and runs outside the checkout.
- [x] Reused the already verified pinned SwinV2 artifacts in the application cache;
  the installed command is ready to tag without another model download.

Verification on 2026-10-11:

- **96 passed, 1 skipped** with `--basetemp .cache/pytest-trainime-release`.
  The existing skip is Windows symlink privilege; the real junction test passes.
- Ruff lint, formatting, wheel/sdist build, and diff whitespace checks pass.
- Live Windows terminal: exact Home menu, Settings, Ctrl+C, quoted path input,
  `--dryrun` prompt, and reuse of the session path without another path prompt.
- Installed wheel, real SwinV2 CPU: two unique generated images inferred; an
  existing manual caption preserved; all three paired captions backed up and
  removed; retagging reused two score vectors plus one exact duplicate with zero
  new inference. All image hashes and unrelated text were preserved.
- Evidence: `.cache/trainime-smoke/00eede1dc2a84d1b8ded683f8337e934/verification.json`
  and adjacent command transcripts. The imported module is the installed wheel's
  `site-packages`, not editable source. No user image collection was used.
- The initial installed smoke caught access-time changes being mistaken for
  caption edits. That run stopped removal without deleting captions; the check
  now compares size, modification time, inode, and mode, with a regression test
  that deliberately updates access times. Initial evidence is retained under
  `.cache/trainime-smoke/cc21080cd061446d853fe53e293fce10/`.

Workflow design and research links: [docs/TRAINIME.md](TRAINIME.md).
Anime accuracy, physical CUDA, large-collection performance, reviewed export,
and trainer acceptance remain pending.

## Initial M1/M3 qualification boundary (historical)

The current implementation status and later export/import evidence are recorded
at the top of this document. The following preserves the earlier milestone boundary.

M1, WD tagging, and the `trainime` interactive directory workflow are implemented.
The pinned SwinV2 model has
been downloaded and CPU inference exercised on generated fixtures. No user dataset
has been scanned or tagged, and no reviewed training export exists.
`PLAN.md` is the working design. `TAGGING-METHODS.md` contains the historical notes
originally named `OVERVIEW.md`.

## M1: inventory and validation

- [x] Package layout, Python 3.12, `uv`, CLI, strict TOML configuration.
- [x] Read-only inventory with complete SHA256 hashes and existing sidecar records.
- [x] Decode checks, frame checks, EXIF dimensions, alpha/mode/ICC and size flags.
- [x] Exact duplicate references and caption-conflict detection.
- [x] New report directory per run, deterministic manifest, atomic publication.
- [x] Preservation/failure/rerun tests, lint, format, package build, installed CLI smoke test.

## Verification: 2026-10-11

Windows, Python 3.12.10, Pillow 12.3.0, pytest 9.1.1, Ruff 0.17.0.

- `ruff check .`: passed. Initial line-length findings were corrected with formatting.
- `ruff format --check .`: passed. Historical `OVERVIEW.md` is excluded from formatting.
- `pytest -q -rs --basetemp .cache/pytest-final`: **31 passed, 1 skipped**.
  The symlink test is skipped because Windows denies symlink creation with
  `WinError 1314`. The separate real Windows junction test passes.
- `uv build`: wheel and source distribution built successfully.
- Isolated wheel installation: console entry point and module CLI both executed.
  A five-file generated fixture produced the expected report, and every input
  file's SHA256 was unchanged. Import location was the wheel environment's
  `site-packages`, not the editable source tree.
- Original notes remain in `OVERVIEW.md`, with navigation to the active documents.
  Concurrent repository edits and formatting changes are retained; byte-for-byte
  identity with the initial note is not claimed.

These checks establish intake behavior and packaging. They do not establish
anime tagging accuracy, large-collection performance, or training readiness.

## Implementation reconciliation — 2026-11-09

Completed portions extracted from the former mixed-status matrix. These entries
record source implementation; the active acceptance work is in
[TODO.md](../TODO.md#remaining-work-against-the-existing-plan).

| Milestone / source | Implemented portion |
| --- | --- |
| **M1 — intake**, PLAN section 1 | Inventory, validation, exact duplicates, source preservation, CLI/configuration and reports. |
| **M2 — similarity**, PLAN section 2 | Indexed pHash proposals, durable pair/image review, exact aliases, related groups, graphical comparisons and saved-judgment threshold evaluation with false-match/known-miss navigation. |
| **M3 — tagging**, PLAN section 3 and docs/TAGGING.md | Pinned WD profiles, reference preprocessing, raw scores, cache/resume, CPU/provider handling and score-only recaptioning. |
| **M4 — captions and review**, PLAN section 4 | Threshold/exclusion rules, opt-in triggers/forced phrases, configured subset proposals, neutral composition/conflicts, durable overrides, explicit proposal acceptance, manual annotations and pilot assessments. |
| **M5 — export**, PLAN section 5 | Whole-group semantic splits, immutable pairs, independent verification, Kohya configurations and pinned CPU import receipts. |
| **M6 — full collection**, PLAN section 6 and M6 acceptance row | Snapshot QA, pilot navigation, split coverage, caption findings, recorded judgments, content/rating distributions, top tags, provenance, count reconciliation and stage time/payload measurements. |
| **Trainime and installation**, docs/TRAINIME.md and docs/INSTALLATION.md | Installed directory tagging/removal, exact four-choice menu, settings, recovery, diagnostics and repair registry have recorded milestone evidence. |

### Delivered source work

1. **M2 reviewed-pair evaluation — source support delivered:** measured threshold
   comparisons use explicit labels and recorded hashes. Representative pilot
   selection, judgments and collection calibration remain the earliest open acceptance work.
2. **M4 caption/subset rules — source implementation delivered:** semantics are
   recorded in PLAN section 4 and docs/TAGGING.md. Rule identity now follows
   recaptioning, accepted reviews and export evidence; pilot accuracy remains open.
3. **M6 reporting — source implementation delivered:** snapshot membership,
   separate included counts, rating ties, missing observations, tag rankings,
   frozen model/provider provenance, count reconciliation and processing time/payload
   receipts now follow PLAN section 6. Full-collection execution and acceptance remain open.

## M3 and initial caption rules: implemented

- [x] Research WD SwinV2/ViT-Large/EVA02-Large and Camie v2 using primary sources.
- [x] Pinned WD downloads with model/label checksums and a separate offline inference stage.
- [x] Reference input preparation, EXIF correction, category indexing, tensor/output validation.
- [x] CPU/auto/explicit-CUDA selection; actual registered providers recorded.
- [x] Batch inference, fixed-batch-one handling, atomic raw-score cache, interrupted-run recovery.
- [x] Recheck source hashes, preserve originals/manual captions, retain every score/category.
- [x] Model/per-tag thresholds, opt-in characters, explicit exclusions, ambiguity/conflict flags.
- [x] Self-contained runs and score-only recaptioning into a new run.
- [x] Real pinned SwinV2 CPU smoke and four exact publisher-preprocessing tensor comparisons.
- [x] Final full-suite, lint, format, build, and installed-package checks for 0.2.0.

Research, commands, evidence scope, and pending comparisons are in
[docs/TAGGING.md](TAGGING.md). Camie is researched but not implemented.

## Tagging verification: 2026-10-11

- Full suite: **66 passed, 1 skipped** using the CPU extra. The existing skip is
  Windows symlink creation privilege (`WinError 1314`); junction coverage passes.
- Ruff lint and formatting: passed. Source distribution and wheel: built.
- Isolated 0.2.0 CPU wheel: `scan`, `tag`, and `recaption` commands passed using
  actual pinned SwinV2 inference, with source-image/manual-caption preservation.
- Real-model smoke: two unique generated images inferred, a duplicate reused,
  rerun served from cache, and recaption performed zero inference.
- Reference input parity: **4/4 exact tensor matches** against the inspected
  publisher method at `fbd35b187d6e8cb8a00c529d52999f82d6b5193b`.
- This establishes execution and artifact handling, not accuracy on anime images
  or acceptance of a training dataset.

## End-of-document handoff

Pull completed steps and their actual evidence from [TODO.md](../TODO.md), retaining
dates, source finding IDs, milestone, verification scope and unresolved acceptance.
Update the corresponding [SHELVED.md](SHELVED.md) state and link it to the completion
entry. Do not rewrite historical evidence as stronger qualification.

Continue any unfinished TODO work; when its active batch is complete, refill it
from SHELVED using [PLAN.md](PLAN.md) order and
[IDENTIFIED.md](IDENTIFIED.md) provenance. Only when all required PLAN acceptance is
complete should the next IDENTIFIED cycle begin. This handoff does not itself mark
the plan complete.
