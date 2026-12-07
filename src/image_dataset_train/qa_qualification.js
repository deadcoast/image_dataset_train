// Qualification actions open checked evidence in the existing review surfaces.
// They never save judgments, publish a snapshot or start an import.
function createQualificationNavigation() {
  let snapshot = null, summaryRequest = 0, navigationRequest = 0;
  let loading = false, navigating = false, activity = 0;
  const queueNames = {unassessed: "Unassessed pilot images", needs_attention: "Pilot images needing changes"};
  const queueButtons = {unassessed: ["pilotUnassessed", "trainingUnassessed"],
    needs_attention: ["pilotAttention", "trainingAttention"]};
  const sameReport = report => report && report.path === data.qualification_report?.path &&
    report.sha256 === data.qualification_report?.sha256;
  const blocked = () => browsingBlocked() || qualificationRoutes?.blocked();
  const pane = () => ["images", "content", "pairs", "publish", "training"].find(name => !$(name + "Pane").hidden);
  function message(value, error = false, focus = false) {
    status("qualificationStatus", value, error); $("qualificationStatus").hidden = !value;
    if (focus && value) $("qualificationStatus").focus();
  }
  function locks() {
    const unavailable = blocked() || loading || navigating;
    Object.entries(queueButtons).forEach(([queue, ids]) => ids.forEach(id => {
      $(id).disabled = unavailable || snapshot?.pilot?.status !== "ready" || !snapshot.pilot.counts[queue];
    }));
    ["Current", "Failed"].forEach(kind => {
      $("qualification" + kind + "Receipt").disabled = unavailable || snapshot?.receipt?.status !== "ready" ||
        !snapshot.receipt[kind.toLowerCase()];
    });
    $("qualificationChanges").disabled = unavailable || snapshot?.changes?.status !== "ready";
    ["refreshPilotQualification", "refreshTrainingQualification"].forEach(id => $(id).disabled = loading);
    $("qualificationQueueNotice").hidden = !qualificationImageQueue;
    $("clearQualificationQueue").disabled = blocked() || navigating;
    if (qualificationImageQueue) {
      const queue = qualificationImageQueue, stale = snapshot?.pilot?.token !== queue.token;
      text("qualificationQueueTitle", `${queueNames[queue.queue]} · ${queue.ids.size} images · Assessment revision ${queue.revision}` +
        (stale ? " · Changed or unavailable: refresh qualification to reopen this queue." : ""));
      [...filters, "search", "pilot", "sameGroup"].forEach(id => $(id).disabled = true);
      $("groupFilter").hidden = true;
      if (navigating || stale) {
        $("previous").disabled = $("next").disabled = true;
        $("queue").querySelectorAll("button").forEach(button => button.disabled = true);
      }
    }
  }
  function renderSummary(result, preservePilotSummary = false) {
    const pilot = result.pilot;
    if (pilot.status === "ready") {
      showProgress(pilot.summary, false);
      renderTrainingPilot(pilot.summary);
    } else if (!preservePilotSummary) {
      showPilotUnavailable();
      renderTrainingPilot(null, pilot.error);
    }
    Object.entries(queueButtons).forEach(([queue, ids]) => ids.forEach(id => {
      text(id, pilot.status === "ready" ? `${queueNames[queue]} (${pilot.counts[queue]})` : queueNames[queue]);
    }));
    text("pilotQualificationContext", pilot.status === "ready" ?
      `Assessment revision ${pilot.assessment_revision}. Needs attention includes needs-changes and rejected judgments; reviewer attribution remains separate.` :
      "Pilot navigation unavailable: " + pilot.error);
    const receipts = result.receipt;
    text("receiptQualificationContext", receipts.status === "ready" ?
      (receipts.current ? "Open the exact current-pin evidence or inspect a failed attempt." : "No current-pin receipt is available.") :
      "Receipt navigation unavailable: " + receipts.error);
    ["Current", "Failed"].forEach(kind => {
      const target = receipts[kind.toLowerCase()];
      text("qualification" + kind + "Receipt", kind === "Current" ?
        `Open current receipt${target ? " · " + (trainingLabels[target.status] || target.status) : ""}` :
        `Open latest failed receipt${target && (!target.exact_export || !target.current_pin) ? " · historical" : ""}`);
    });
    const changes = result.changes;
    text("changesQualificationContext", changes.status === "ready" ?
      `Report revision ${changes.snapshot_revision} · Saved revision ${changes.current_revision} · ${changes.net_change_count} changed records` :
      "Change navigation unavailable: " + changes.error);
    text("qualificationChanges", changes.status === "ready" && changes.state === "unchanged" ?
      "Inspect matching snapshot evidence" : "Inspect changes since this report");
    locks();
  }
  async function refresh(explicit = false) {
    const ticket = ++summaryRequest; ++navigationRequest; navigating = false;
    if (explicit) message("Checking qualification evidence…", false, true);
    const startedActivity = activity;
    loading = true; locks();
    try {
      const result = await api("api/qualification");
      if (ticket !== summaryRequest) return;
      if (!sameReport(result.report)) throw new Error("This qualification belongs to another report. Reopen the verified report.");
      const stalePilot = result.pilot.status === "ready" && result.pilot.assessment_revision < pilotProgressRevision;
      if (stalePilot) result.pilot = {status: "unavailable", error: "A newer assessment was loaded while checking. Refresh qualification again."};
      snapshot = result; renderSummary(result, stalePilot);
      if (explicit && startedActivity === activity) message("Qualification refreshed.");
    } catch (error) {
      if (ticket !== summaryRequest) return;
      snapshot = null;
      const unavailable = {status: "unavailable", error: error.message};
      renderSummary({pilot: unavailable, receipt: unavailable, changes: unavailable});
      message("Qualification unavailable: " + error.message, true, explicit && startedActivity === activity);
    } finally { if (ticket === summaryRequest) { loading = false; lockNavigation(); } }
  }
  function validateImages(images) {
    if (!Array.isArray(images) || new Set(images.map(image => image.image_id)).size !== images.length)
      throw new Error("The selected pilot queue has invalid image identities. Refresh qualification.");
    return images.map(image => {
      const matches = data.entries.filter(entry => entry.id === image.image_id);
      const entry = matches[0];
      if (matches.length !== 1 || !entry.pilot || entry.source_path !== image.source_path || entry.sha256 !== image.sha256)
        throw new Error("A selected pilot image is missing from this exact report. Reopen its verified snapshot.");
      return entry;
    });
  }
  async function open(target, options = {}) {
    if (blocked() || loading || navigating) return;
    const section = snapshot?.[target === "pilot" ? "pilot" : target];
    if (!section || section.status !== "ready") { message("Refresh qualification before opening this evidence.", true, true); return; }
    const token = options.token || section.token, ticket = ++navigationRequest;
    message("Checking the selected evidence…", false, true);
    const stamp = {activity, browsing: browsingActivity, generation, pane: pane()};
    const active = () => ticket === navigationRequest && activity === stamp.activity &&
      browsingActivity === stamp.browsing && generation === stamp.generation && pane() === stamp.pane && !blocked();
    navigating = true; locks();
    try {
      const query = new URLSearchParams({target, token});
      if (options.queue) query.set("queue", options.queue);
      if (options.receipt) query.set("receipt_id", options.receipt.id);
      const result = await api("api/qualification?" + query);
      if (!active()) {
        if (ticket === navigationRequest) message("Navigation cancelled because you continued working. Open the evidence again when ready.");
        return;
      }
      if (!sameReport(result.report) || result.target !== target || result.token !== token)
        throw new Error("The selected evidence no longer matches this report. Refresh qualification.");
      if (target === "pilot") {
        if (result.queue !== options.queue || result.assessment_revision !== section.assessment_revision)
          throw new Error("The pilot assessment changed. Refresh qualification before opening it.");
        const entries = validateImages(result.images);
        if (!entries.length) { message("There are no images in this pilot queue. Refresh qualification for current counts.", false, true); return; }
        const selected = options.imageId ? entries.find(entry => entry.id === options.imageId) : entries[0];
        if (!selected) throw new Error("The exact pilot image is no longer in this queue. Refresh qualification.");
        const distributionReturn = distributionNavigation?.leaveForQualification();
        const previous = distributionReturn ? distributionReturn.previousImage :
          qualificationImageQueue?.previousImage || matched[current]?.id;
        qualificationImageQueue = {queue: options.queue, token, revision: result.assessment_revision,
          ids: new Set(entries.map(entry => entry.id)), previousImage: previous};
        showPane("images"); apply(selected.id); $("path").focus();
      } else if (target === "receipt") {
        if (result.receipt.id !== options.receipt.id ||
            ["path", "receipt_run_sha256", "receipt_result_sha256"].some(name => result.receipt[name] !== options.receipt[name]))
          throw new Error("The selected receipt changed. Refresh qualification.");
        showQualificationReceipt(result.training, result.receipt);
        showPane("training"); $("receiptHeading").focus();
      } else {
        if (result.changes.inspection_sha256 !== section.inspection_sha256)
          throw new Error("The selected change snapshot is stale. Refresh qualification.");
        qualificationRoutes.changes(result.changes);
        showPane("publish"); $("reviewChangesHeading").focus();
      }
      message("");
    } catch (error) {
      if (active()) message(error.message + " Refresh qualification to choose current evidence.", true, true);
    } finally {
      if (ticket === navigationRequest) { navigating = false; lockNavigation(); }
    }
  }
  function clearQueue() {
    if (blocked() || navigating || !qualificationImageQueue) return;
    const previous = qualificationImageQueue.previousImage;
    qualificationImageQueue = null; apply(previous); $("position").focus();
  }
  function unavailablePilot(error) {
    if (snapshot?.pilot?.status !== "ready") return;
    snapshot.pilot = {status: "unavailable", error};
    Object.entries(queueButtons).forEach(([queue, ids]) => ids.forEach(id => text(id, queueNames[queue])));
    text("pilotQualificationContext", error); locks();
  }
  ["click", "keydown", "focusin"].forEach(name => document.addEventListener(name, () => { ++activity; }, true));
  Object.entries(queueButtons).forEach(([queue, ids]) => ids.forEach(id => $(id).onclick = () => open("pilot", {queue})));
  ["Current", "Failed"].forEach(kind => $("qualification" + kind + "Receipt").onclick = () => {
    const receipt = snapshot?.receipt?.[kind.toLowerCase()];
    if (receipt) return open("receipt", {receipt});
  });
  $("qualificationChanges").onclick = () => open("changes");
  ["refreshPilotQualification", "refreshTrainingQualification"].forEach(id => $(id).onclick = () => refresh(true));
  $("clearQualificationQueue").onclick = clearQueue;
  ["pilotQualificationActions", "trainingQualificationActions", "receiptQualificationActions", "snapshotQualificationActions"].forEach(id => $(id).hidden = false);
  return {
    refresh, locks,
    openQueueImage(imageId) {
      if (qualificationImageQueue) return open("pilot", {...qualificationImageQueue, imageId});
    },
    assessmentChanged(revision) {
      if (snapshot?.pilot?.status === "ready" && revision !== snapshot.pilot.assessment_revision) {
        unavailablePilot("Assessments changed. Refresh qualification to reopen a current queue.");
      }
    },
    assessmentUnavailable(error) { unavailablePilot(error || "Pilot assessment unavailable. Refresh qualification."); },
  };
}
if (data.session) {
  qualificationNavigation = createQualificationNavigation();
  qualificationNavigation.refresh();
}
