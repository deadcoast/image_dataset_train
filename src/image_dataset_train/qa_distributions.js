// Saved measurement summaries and exact examples; never measure or rewrite a snapshot here.
const distributionMetricNames = {
  short_side: "Short side", long_side: "Long side", pixel_area: "Pixel area",
  aspect_ratio: "Aspect ratio", caption_characters: "Caption characters", caption_words: "Caption words"
};
let distributionReportAvailable = false;
let distributionExampleButtons = [];

function createDistributionNavigation() {
  const blocked = () => browsingBlocked() || qualificationRoutes?.blocked();
  function message(value, error = false) {
    status("distributionStatus", value, error);
    if (value) $("distributionStatus").focus();
  }
  function locks() {
    const unavailable = blocked();
    $("distributionPopulation").disabled = unavailable || !distributionReportAvailable;
    distributionExampleButtons.forEach(button => button.disabled = unavailable);
    $("distributionQueueNotice").hidden = !distributionImageQueue;
    $("clearDistributionQueue").disabled = unavailable;
    if (!distributionImageQueue) return;
    text("distributionQueueTitle", `${distributionImageQueue.label} · ${distributionImageQueue.entries.length} saved examples`);
    text("clearDistributionQueue", distributionImageQueue.previous.qualification ?
      "Return to previous pilot queue" : "Return to image filters");
    [...filters, "search", "pilot", "sameGroup", "reset", "showAllImages",
      "saveBrowsingView", "applyBrowsingView", "deleteBrowsingView", "reloadBrowsing",
      "clearBrowsingResume", "savedBrowsingViews", "browsingViewName"].forEach(id => $(id).disabled = true);
    $("groupFilter").hidden = true;
  }
  function open(populationKey, metricKey, order, imageId) {
    if (blocked() || !distributionReportAvailable || $("distributionPopulation").value !== populationKey) return;
    try {
      const report = data.summary.distributions;
      const population = report.populations[populationKey];
      const examples = population.metrics[metricKey].examples[order];
      if (!Array.isArray(examples) || !examples.length || examples.length > report.example_limit ||
          new Set(examples.map(example => example.image_id)).size !== examples.length)
        throw new Error("These saved examples have invalid image identities.");
      const entries = examples.map(example => {
        const matches = data.entries.filter(entry => entry.id === example.image_id);
        const entry = matches[0];
        if (matches.length !== 1 || entry.source_path !== example.source_path || entry.sha256 !== example.sha256)
          throw new Error("A saved example is unavailable in this exact report.");
        return entry;
      });
      if (!entries.some(entry => entry.id === imageId))
        throw new Error("The selected image is absent from these saved examples.");
      const previous = distributionImageQueue?.previous || {
        imageId: matched[current]?.id || null, position: current, qualification: qualificationImageQueue
      };
      distributionImageQueue = {entries, previous,
        label: `${population.label} · ${distributionMetricNames[metricKey]} · ${order}`};
      qualificationImageQueue = null;
      message(""); showPane("images"); apply(imageId); $("path").focus();
    } catch (error) {
      message(error.message + " Reopen the verified saved report to inspect its examples.", true);
    }
  }
  function clearQueue() {
    if (blocked() || !distributionImageQueue) return;
    const previous = distributionImageQueue.previous;
    distributionImageQueue = null;
    qualificationImageQueue = previous.qualification;
    apply(previous.imageId, previous.position); $("position").focus();
  }
  $("clearDistributionQueue").onclick = clearQueue;
  return {
    open, locks,
    leaveForQualification() {
      if (!distributionImageQueue) return null;
      const previous = distributionImageQueue.previous;
      distributionImageQueue = null;
      return {previousImage: previous.qualification?.previousImage || previous.imageId};
    }
  };
}
distributionNavigation = createDistributionNavigation();

function renderDistributions() {
  const report = data.summary.distributions;
  const supported = report?.schema_version === 1;
  distributionReportAvailable = false;
  distributionExampleButtons = [];
  $("distributionMetrics").replaceChildren();
  $("distributionMetricDetails").replaceChildren();
  $("distributionDetails").hidden = true;
  $("distributionUnavailable").hidden = false;
  text("distributionIdentity", "");
  text("distributionUnavailable", report ?
    "This report cannot display the saved measurement version. Measurements are unavailable and have not been recomputed." :
    "Measurements were not recorded in this saved QA report. They have not been recomputed.");
  if (!supported) { distributionNavigation.locks(); return; }
  try {
    const populationKey = $("distributionPopulation").value || "included";
    $("distributionPopulation").value = populationKey;
    const population = report.populations[populationKey], definitions = report.definitions;
    if (!population || !definitions || !report.input || report.example_limit !== 5)
      throw new Error("Incomplete measurement summary");
    const format = value => {
      if (value === null) return "Unavailable";
      if (!Number.isFinite(value)) throw new Error("Invalid saved statistic");
      return Number.isSafeInteger(value) ? value.toLocaleString("en-US") :
        Number(value.toPrecision(8)).toString();
    };
    const units = {pixels: "pixels", square_pixels: "square pixels", width_per_height: "width / height",
      unicode_code_points: "Unicode code points", whitespace_words: "whitespace-separated words"};
    text("distributionIdentity", `${report.input.kind === "export" ? "Published export" : "Groups snapshot"}: ` +
      `${report.input.run_id} · Input SHA256 ${report.input.run_sha256}`);
    text("distributionCoverage", `${population.label}: ${population.images} occurrences · ${population.unique_images} unique source hashes. ` +
      definitions.population_unit + " " + definitions.unique_images);
    text("distributionBasis", definitions.geometry_basis + " " + definitions.caption_basis);
    text("distributionDefinitions", "Median: " + definitions.median + " 95th percentile: " + definitions.p95 + " " +
      definitions.caption_characters + " " + definitions.caption_words + " " + definitions.known_empty + " " +
      definitions.bins + " " + definitions.numeric_range + " Noninteger values are displayed to eight significant digits.");
    reportTable("distributionMetrics", Object.entries(distributionMetricNames).map(([key, label]) => {
      const metric = population.metrics[key], stats = metric.statistics;
      return [`${label} (${units[metric.unit] || metric.unit})`, `${metric.available} / ${metric.total}`,
        `${metric.unavailable} / ${metric.invalid}`, key.startsWith("caption_") ? metric.known_empty : "Not applicable",
        ...["min", "median", "p95", "max"].map(name => format(stats[name]))];
    }), 8);
    Object.entries(distributionMetricNames).forEach(([key, label]) => {
      const metric = population.metrics[key], unit = units[metric.unit] || metric.unit;
      const detail = document.createElement("details"), heading = document.createElement("summary");
      detail.className = "distribution-details"; detail.dataset.metric = key;
      heading.textContent = `${label}: fixed bins and extreme examples`;
      const scope = document.createElement("p");
      scope.textContent = `${metric.available} available of ${metric.total} occurrences; ` +
        `${metric.unavailable} unavailable, ${metric.invalid} invalid. Bins count only available measurements in ${unit}.`;
      const table = document.createElement("table"), head = document.createElement("thead"), header = document.createElement("tr");
      ["Recorded interval", "Occurrences"].forEach(value => {
        const cell = document.createElement("th"); cell.textContent = value; header.append(cell);
      });
      head.append(header); table.append(head);
      const body = document.createElement("tbody");
      metric.bins.forEach(bin => {
        const row = document.createElement("tr");
        [bin.label, bin.count].forEach(value => {const cell = document.createElement("td"); cell.textContent = value; row.append(cell);});
        body.append(row);
      });
      table.append(body);
      const binWrap = document.createElement("div"); binWrap.className = "table-scroll"; binWrap.append(table);
      const examples = document.createElement("div"); examples.className = "report-grid";
      ["smallest", "largest"].forEach(order => {
        const section = document.createElement("section"), title = document.createElement("h3");
        const values = metric.examples[order];
        title.textContent = `${order === "smallest" ? "Smallest" : "Largest"}: ${values.length} of ${metric.available} available`;
        const list = document.createElement("ol"); list.className = "distribution-examples";
        values.forEach(example => {
          const item = document.createElement("li"), button = document.createElement("button"), value = document.createElement("small");
          button.type = "button"; button.textContent = example.source_path;
          button.dataset.metric = key; button.dataset.order = order; button.dataset.imageId = example.image_id;
          button.setAttribute("aria-label", `Inspect ${example.source_path}: ${label}, ${format(example.value)} ${unit}`);
          button.onclick = () => distributionNavigation.open(populationKey, key, order, example.image_id);
          value.textContent = `${format(example.value)} ${unit}`;
          item.append(button, value); list.append(item); distributionExampleButtons.push(button);
        });
        section.append(title, list);
        if (!values.length) {const empty = document.createElement("p"); empty.textContent = "No available examples."; section.append(empty);}
        examples.append(section);
      });
      const limit = document.createElement("p"); limit.className = "muted";
      limit.textContent = `At most ${report.example_limit} examples per end; they are not an exhaustive image list. ` + definitions.examples;
      detail.append(heading, scope, binWrap, examples, limit); $("distributionMetricDetails").append(detail);
    });
    distributionReportAvailable = true;
    $("distributionDetails").hidden = false;
    $("distributionUnavailable").hidden = true;
  } catch {
    text("distributionUnavailable", "The saved measurement summary is incomplete or unsupported. Reopen a verified report; measurements have not been recomputed.");
  }
  distributionNavigation.locks();
}
$("distributionPopulation").onchange = () => {
  if (browsingBlocked() || qualificationRoutes?.blocked()) return;
  renderDistributions();
};
renderDistributions();
