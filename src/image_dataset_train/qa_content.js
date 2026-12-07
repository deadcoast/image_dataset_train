// The same saved summary drives offline reports and the live reviewer.
function showPane(name) {
  invalidateCopyFeedback();
  ["images", "content", "pairs", "publish", "training"].forEach(item => {
    $(item + "Pane").hidden = item !== name;
    $(item + "Tab").setAttribute("aria-pressed", String(item === name));
  });
}
$("imagesTab").onclick = () => showPane("images");
$("contentTab").onclick = () => showPane("content");

function reportTable(id, rows, columns = 2) {
  $(id).replaceChildren();
  if (!rows.length) rows = [["No recorded values"]];
  rows.forEach(values => {
    const tr = document.createElement("tr");
    values.forEach(value => {
      const td = document.createElement("td");
      td.textContent = value;
      if (values.length === 1) td.colSpan = columns;
      tr.append(td);
    });
    $(id).append(tr);
  });
}
function renderContent() {
  const report = data.summary.content;
  $("contentUnavailable").hidden = !!report;
  $("contentDetails").hidden = !report;
  $("contentScope").disabled = !report;
  if (!report) return;
  const scope = report.scopes[$("contentScope").value], annotations = scope.reviewed_annotations;
  text("contentCoverage", `${scope.images} occurrences · ${scope.unique_images} unique image hashes · ` +
    `${scope.tagged_images} with matching tagged evidence · ${scope.untagged_images} without evidence. ` +
    Object.entries(scope.decisions).map(([name, count]) => `${name}: ${count}`).join(" · "));
  text("annotationCoverage", `Labels reviewed: ${annotations.labels_reviewed}/${scope.images}; ` +
    `subset reviewed: ${annotations.subset_reviewed}/${scope.images}; unassigned subset: ${annotations.unassigned_subset}. Labels can overlap.`);
  reportTable("contentAnnotations", [
    ...Object.entries(annotations.labels).map(([name, count]) => ["Label: " + name, count]),
    ...Object.entries(annotations.subsets).map(([name, count]) => ["Subset: " + name, count])
  ]);
  text("compositionCoverage", `${scope.composition.unavailable_images} images without composition evidence; unknown means scored but unresolved.`);
  reportTable("contentComposition", Object.entries(scope.composition.counts));
  const proposals = scope.subset_proposals;
  text("proposalCoverage", `${proposals.unmatched_images} unmatched · ${proposals.ambiguous_images} conflicting · ${proposals.unavailable_images} unavailable. Proposals do not assign reviewed subsets.`);
  reportTable("contentProposals", Object.entries(proposals.counts));
  text("ratingCoverage", `${scope.ratings.available_images}/${scope.images} with scores · ${scope.ratings.tied_images} ties · ${scope.ratings.unavailable_images} unavailable.`);
  reportTable("contentRatings", Object.entries(scope.ratings.counts));
  [["observed", scope.observed_tags], ["selected", scope.selected_tags]].forEach(([name, tags]) => {
    text(name + "Coverage", `${tags.available_images}/${scope.images} with recorded ${name} tags · ${tags.unavailable_images} unavailable. Showing ${tags.top_tags.length} of ${tags.distinct_tags} tags, ranked by image count.`);
    reportTable(name === "observed" ? "contentObserved" : "contentSelected", tags.top_tags.map(tag =>
      [tag.name, ({0: "General", 4: "Character"})[tag.category] || String(tag.category), tag.images]), 3);
  });
  const provenance = report.provenance || {}, model = provenance.model || {}, runtime = provenance.runtime || {};
  $("contentProvenance").replaceChildren();
  [
    ["Evidence", report.manifest_available ? "Saved caption manifest" : report.provenance ? "Metadata only; observations unavailable" : "No tagging run supplied"],
    ["Caption run", provenance.run_id], ["Stage", provenance.stage],
    ["Model", model.repo || model.model], ["Revision", model.revision], ["Artifact", model.artifact_id],
    ["Providers", runtime.providers?.join(", ")], ["Requested device", provenance.requested_device],
    ["Fallback", Object.hasOwn(provenance, "provider_fallback") ? (provenance.provider_fallback || "None") : null],
    ["Preprocessing", provenance.preprocessing], ["Caption rules", provenance.caption_version],
    ["Rules digest", provenance.caption_rules_sha256], ["Manifest digest", provenance.manifest_sha256]
  ].forEach(([name, value]) => {
    const dt = document.createElement("dt"), dd = document.createElement("dd");
    dt.textContent = name; dd.textContent = value == null || value === "" ? "Not recorded" : String(value);
    $("contentProvenance").append(dt, dd);
  });
  text("contentProvenanceJson", JSON.stringify(report.provenance, null, 2));
}
$("contentScope").onchange = renderContent;
renderContent();

function renderAccounting() {
  const counts = data.summary.reconciliation, processing = data.summary.processing;
  $("runAccounting").hidden = !counts || !processing;
  if (!counts || !processing) return;
  const snapshot = counts.snapshot, intake = counts.intake, review = counts.review;
  status("reconciliationStatus", `Count reconciliation: ${counts.status}. ` + counts.unavailable.join(" "), counts.status === "mismatch");
  reportTable("reconciliationCounts", [
    ["Inventory files", intake?.files ?? "Unavailable"],
    ["Inventory images", intake?.images ?? "Unavailable"],
    ["Eligible / ineligible at intake", intake ? `${intake.eligible_images} / ${intake.ineligible_images}` : "Unavailable"],
    ["Grouped images", review.images],
    ["Included / excluded / unreviewed", ["include", "exclude", "unreviewed"].map(d => review.decisions[d] || 0).join(" / ")],
    ["Snapshot images / unique hashes", `${snapshot.images} / ${snapshot.unique_images}`],
    ["Tagged / without tagged evidence", `${snapshot.tagged_images} / ${snapshot.without_tagged_evidence}`],
    ["Tagged rows outside this snapshot", snapshot.tagged_outside_snapshot],
    ["Available / missing captions", `${snapshot.captions} / ${snapshot.missing_captions}`],
    ["Train / validation images", `${snapshot.split_images.train || 0} / ${snapshot.split_images.validation || 0}`],
    ["Verified export pairs", snapshot.exported_pairs ?? "Group preview"]
  ]);
  text("sourceDisk", intake ? `Recorded source: ${intake.source_bytes.toLocaleString()} bytes across files with known sizes; ${intake.source_image_bytes.toLocaleString()} image bytes; ${intake.files_without_size} file sizes unavailable.` : "Source disk sizes were not captured in this snapshot.");
  reportTable("reconciliationChecks", counts.checks.map(check => [
    check.name, typeof check.expected === "string" ? "Recorded identities" : check.expected,
    typeof check.actual === "string" ? (check.matches ? "Same identities" : "Different identities") : check.actual,
    check.matches ? "Matches" : "MISMATCH"
  ]), 4);
  text("processingTotals", `${processing.recorded_processing_seconds.toFixed(3)} recorded processing seconds · ${processing.recorded_payload_bytes.toLocaleString()} payload bytes · ${processing.recorded_payload_files.toLocaleString()} files across referenced runs.`);
  const gaps = [];
  if (processing.missing_stages.length) gaps.push("Missing stage receipts: " + processing.missing_stages.join(", "));
  if (processing.unmeasured_runs.length) gaps.push(`${processing.unmeasured_runs.length} runs have no measurements`);
  if (processing.partial_scope_runs.length) gaps.push(`${processing.partial_scope_runs.length} runs measure publication only`);
  text("processingGaps", gaps.length ? gaps.join(" · ") + ". Totals cover only recorded work." : "All referenced stages have processing measurements.");
  reportTable("processingStages", processing.stages.map(stage => [
    `${stage.stage} · ${stage.run_id}` + (stage.metrics && stage.metrics.timing_scope !== "stage_processing" ? " (publication only)" : ""),
    stage.metrics?.elapsed_seconds.toFixed(3) ?? "Unavailable",
    stage.metrics?.payload_bytes.toLocaleString() ?? "Unavailable",
    stage.metrics?.payload_files ?? "Unavailable"
  ]), 4);
}
renderAccounting();

function renderSplitDiagnostics() {
  const saved = data.coverage.split_diagnostics;
  const diagnostics = saved?.diagnostics;
  const available = saved?.state === "recorded" && [1, 2].includes(diagnostics?.schema_version);
  const shown = value => value == null ? "Not recorded" : String(value);
  const number = value => Number.isFinite(value) ? Number(value.toPrecision(12)).toString() : "Not recorded";
  $("splitDiagnosticsDetails").hidden = !available;
  text("splitSnapshot", saved ?
    (saved.source === "published_export" ? "Frozen export: " : "Group preview: ") +
      shown(saved.input_run_id) + (saved.source === "published_export" ?
        ". These are its saved assignments and settings." :
        ". These settings were used when this preview was created; no export is changed.") :
    "This saved QA snapshot predates recorded split diagnostics.");
  text("splitSettings", saved ?
    `Algorithm: ${shown(saved.algorithm)} · Strategy: ${shown(saved.strategy)} · ` +
    `Split seed: ${shown(saved.seed)} · Validation ratio: ${shown(saved.validation_ratio)}` :
    `Saved validation ratio: ${shown(data.summary.validation_ratio)}. Other split settings were not recorded here.`);
  if (!available) {
    text("splitSearchOutcome", diagnostics && saved?.state === "recorded" ?
      "This report cannot display the saved split diagnostics version. Search outcomes are unavailable." :
      "Split objective values and search outcomes were not recorded for this snapshot. They have not been recomputed.");
    text("splitStructuralLimits", data.summary.validation_ratio === 0 ?
      "Validation target is zero; absence from validation is expected." :
      "Groups remain indivisible. A reviewed category confined to one group cannot appear in both splits.");
    text("splitAnnotationLimits", "The category table shows recorded reviewed annotations; missing search diagnostics do not establish balanced coverage.");
    return;
  }
  const {objective, start, end, search, structure} = diagnostics;
  const reasons = {
    size_strategy: "image-count-only strategy was selected",
    no_reviewed_strata: "no reviewed labels or subsets contribute categories",
    zero_validation_ratio: "the validation ratio is zero",
    fewer_than_two_groups: "fewer than two included groups are available"
  };
  const changes = search.accepted_moves + search.accepted_swaps;
  let outcome;
  if (!search.attempted) {
    outcome = "Semantic search was not attempted: " +
      search.not_attempted_reasons.map(reason => reasons[reason] || reason).join("; ") + ".";
  } else if (search.termination === "pass_limit_reached") {
    outcome = `Search stopped at the ${search.budgets.passes}-pass budget after ${changes} accepted changes. ` +
      "There was no final check for further improvement.";
  } else {
    outcome = `No improving candidate was found in the inspected neighborhood after ${search.passes_evaluated} ` +
      `${search.passes_evaluated === 1 ? "pass" : "passes"} ` +
      `and ${changes} accepted changes.`;
  }
  if (search.shortlist_limited_passes) {
    outcome += ` The swap shortlist limit restricted ${search.shortlist_limited_passes} ` +
      `${search.shortlist_limited_passes === 1 ? "pass" : "passes"}.`;
  }
  text("splitSearchOutcome", outcome);
  const limitations = [`${structure.groups} indivisible groups across ${structure.images} included images; ` +
    `the largest group has ${structure.largest_group_images} images.`];
  if (structure.zero_validation_target) {
    limitations.push("Validation target is zero; absence from validation is expected.");
  } else {
    const confined = structure.single_group_strata.filter(row => row.limit === "indivisible_single_group").length;
    if (confined) limitations.push(`${confined} reviewed categories occur in only one group and cannot appear in both splits.`);
    if (structure.noninteger_validation_target) {
      limitations.push("The requested validation image count is fractional, so an exact image count is impossible.");
    }
    limitations.push("No exhaustive whole-group feasibility check was performed.");
  }
  text("splitStructuralLimits", limitations.join(" "));
  text("splitAnnotationLimits", `Included images with unreviewed labels: ${structure.labels_unreviewed_images}; ` +
    `unreviewed subset: ${structure.subsets_unreviewed_images}. ` +
    `Reviewed with no labels: ${shown(structure.labels_reviewed_empty_images)}; ` +
    `reviewed with no assigned subset: ${shown(structure.subsets_reviewed_unassigned_images)}. ` +
    `${structure.images_without_reviewed_features} images contribute no reviewed category features. ` +
    "Unreviewed annotations are unknown; reviewed empty choices are explicit. Labels may overlap.");
  text("splitObjectiveDefinition", "The primary objective minimizes the absolute difference between validation images and their requested count. " +
    "Only ties in that objective compare category error: the sum of the label and subset families' mean squared errors, " +
    "each category normalized by its image count. A primary improvement can increase category error.");
  reportTable("splitObjectives", [
    ["Validation images / target", `${start.validation_images} / ${number(start.target_validation_images)}`,
      `${end.validation_images} / ${number(end.target_validation_images)}`],
    ["Image-count error (primary)", number(start.image_count_error), number(end.image_count_error)],
    ["Normalized category error (secondary)", number(start.category_error), number(end.category_error)],
    ...Object.keys(objective.family_strata).map(family => [
      `${family === "label" ? "Label" : "Subset"} family mean error (${objective.family_strata[family]} categories)`,
      number(start.family_category_errors[family]), number(end.family_category_errors[family])])
  ], 3);
  text("splitObjectiveScope", `Start is the seeded image-count allocation; end is this snapshot's assignment. ` +
    `Only reviewed category features contribute. Values are displayed to 12 significant digits; ` +
    `candidate changes are compared after rounding to ${objective.delta_round_digits} decimal places.`);
  reportTable("splitSearchWork", [
    ["Evaluated passes / budget", `${search.passes_evaluated} / ${search.budgets.passes}`],
    ["Accepted moves / swaps", `${search.accepted_moves} / ${search.accepted_swaps}`],
    ["Move scores / legal moves evaluated", `${search.move_scores_evaluated} / ${search.legal_moves_evaluated}`],
    ["Swap pairs evaluated", search.swap_pairs_evaluated],
    ["Swap representatives per side / pair budget per pass",
      `${search.budgets.swap_representatives_per_side} / ${search.budgets.swap_pairs_per_pass}`],
    ["Passes limited by the swap shortlist", search.shortlist_limited_passes]
  ]);
  text("splitSearchLimits", "The search inspects single-group moves and bounded swaps between distinct group signatures. " +
    "Pass counts include the final unsuccessful scan, when present. Recorded budgets apply to this search. " +
    "No improvement within the inspected neighborhood does not prove a global optimum.");
}
renderSplitDiagnostics();
