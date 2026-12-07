// Live pair review and publication share the image reviewer's API and save state.
if (data.session) {
  let pairResult = null, currentPair = null, pairRevision = null, pairOffset = 0;
  let pairRequest = 0, pairLoading = false, pairSaving = false, publicationRevision = null, publicationTimer = null;
  let evaluatingPairs = false, evaluationRevision = null;
  let publicationSettingsLoaded = false, publicationSettingsDirty = false;
  let publicationRequest = 0, publicationLoading = false, publicationStarting = false, publicationJob = null;
  let publicationCopies = [];
  let pairBrowsingLoaded = false, pendingPairResume = null;
  let pairConflict = null;
  const pairInspection = createPairInspection(pair => currentPair === pair);
  browsingPreferences.onPairRestore(pair => { pairBrowsingLoaded = false; pendingPairResume = pair; });
  ["pairs", "publish", "training"].forEach(name => $(name + "Tab").hidden = false);
  data.entries.forEach(entry => {
    const option = document.createElement("option");
    option.value = entry.source_path;
    $("imagePaths").append(option);
  });

  function switchPane(name) {
    showPane(name);
    if (name === "pairs") {
      if (!pairBrowsingLoaded) {
        pendingPairResume = browsingPreferences.pair(); pairBrowsingLoaded = true;
      }
      loadPairs(currentPair?.pair_id);
    }
    if (name === "publish") loadPublication();
    if (name === "training") loadTraining();
    if (name === "images" && matched[current]) loadForms(matched[current], ++generation);
  }
  ["images", "pairs", "publish", "training"].forEach(name => $(name + "Tab").onclick = () => switchPane(name));

  function validPairTarget() {
    return currentPair && typeof currentPair.pair_id === "string" && currentPair.pair_id &&
      Number.isInteger(pairRevision) && pairRevision >= 0 &&
      typeof currentPair.left_source_path === "string" && currentPair.left_source_path &&
      typeof currentPair.right_source_path === "string" && currentPair.right_source_path &&
      currentPair.left_source_path !== currentPair.right_source_path;
  }
  function pairIndex() {
    return pairResult?.pairs.findIndex(pair => pair.pair_id === currentPair?.pair_id) ?? -1;
  }
  function pairCanSave() {
    return validPairTarget() && !pairLoading && !pairSaving && !evaluatingPairs &&
      ["unreviewed", "related", "distinct"].includes($("pairDecision").value) &&
      ["", "calibration", "held_out"].includes($("pairEvaluationSet").value) &&
      $("pairReason").value.trim().length > 0;
  }
  function pairCanNavigate() {
    return !workflowDirty && !pairLoading && !pairSaving && !evaluatingPairs;
  }
  function pairLocks() {
    workflowBusy = pairLoading || pairSaving || evaluatingPairs;
    lockNavigation();
    const locked = !pairCanNavigate(), index = pairIndex();
    ["pairFilter", "refreshPairs", "comparePair", "manualLeft", "manualRight", "evaluatePairs"].forEach(id => $(id).disabled = locked);
    document.querySelectorAll("#pairEvaluationErrors button").forEach(button => button.disabled = locked);
    $("pairPrev").disabled = locked || pairOffset === 0;
    $("pairNext").disabled = locked || pairResult?.pair_next_offset == null;
    $("pairPreviousItem").disabled = locked || !validPairTarget() || index < 0 || (index === 0 && pairOffset === 0);
    $("pairNextItem").disabled = locked || !validPairTarget() || index < 0 || (index === pairResult.pairs.length - 1 && pairResult.pair_next_offset == null);
    document.querySelectorAll("#pairQueue button").forEach(button => button.disabled = locked);
    $("pairFields").disabled = workflowBusy || !validPairTarget();
    $("savePair").disabled = !pairCanSave();
    $("saveNextPair").disabled = !pairCanSave() || index < 0;
    $("reloadPair").disabled = workflowBusy || !validPairTarget();
    text("reloadPair", workflowDirty ? "Discard pair edits and reload" : "Reload this pair");
    ["showAllPairs", "openManualPair", "pairSnapshot"].forEach(id => $(id).disabled = locked);
    $("pairConflictKeep").disabled = workflowBusy || !validPairTarget();
    document.querySelectorAll("#pairConflictActions button").forEach(button => button.disabled = workflowBusy || !validPairTarget());
  }
  function focusPair(id) {
    if (!$("pairsPane").hidden) $(id).focus();
  }
  function clearPairConflict() {
    pairConflict = null; $("pairConflict").hidden = true;
    ["pairConflictDistinct", "pairConflictPath", "pairConflictActions"].forEach(id => $(id).replaceChildren());
  }
  function sameConflictNode(left, right) {
    return left.source_path === right.source_path && left.sha256 === right.sha256;
  }
  function sameConflictPair(left, right) {
    return left.pair_id === right.pair_id && left.decision === right.decision &&
      ((sameConflictNode(left.left, right.left) && sameConflictNode(left.right, right.right)) ||
       (sameConflictNode(left.left, right.right) && sameConflictNode(left.right, right.left)));
  }
  function validPairConflict(value, pair, revision, payload) {
    const hash = value => typeof value === "string" && /^[a-f0-9]{64}$/.test(value);
    const node = value => value && typeof value.source_path === "string" && value.source_path && hash(value.sha256);
    const edge = value => value && node(value.left) && node(value.right) && value.left.source_path !== value.right.source_path;
    const relationship = value => edge(value) && typeof value.pair_id === "string" && value.pair_id &&
      ["saved", "attempted"].includes(value.origin) && ["related", "distinct"].includes(value.decision);
    if (!value || value.schema_version !== 1 || value.review_revision !== revision ||
        typeof value.source !== "string" || !value.source || !hash(value.inventory_manifest_sha256) ||
        typeof value.similarity_run !== "string" || !value.similarity_run ||
        value.attempted?.kind !== "pairs" || value.attempted.key !== pair.pair_id ||
        !relationship(value.distinct_pair) || value.distinct_pair.decision !== "distinct" ||
        !Array.isArray(value.path) || !value.path.length || !Array.isArray(value.editable_pairs)) return false;
    const record = value.attempted.record;
    // Pair records use Python str.strip: Unicode whitespace plus the four
    // information separators, while a byte-order mark is preserved.
    const reason = payload.reason.replace(/^[\p{White_Space}\u001c-\u001f]+|[\p{White_Space}\u001c-\u001f]+$/gu, "");
    if (!record || record.decision !== payload.decision || record.reason !== reason ||
        (record.evaluation_set === undefined ? "" : record.evaluation_set) !== payload.evaluation_set ||
        !["left", "right"].every(side => record[side + "_source_path"] === pair[side + "_source_path"] &&
          hash(record[side + "_sha256"]) && record[side + "_sha256"] === pair[side + "_sha256"])) return false;
    let previous = value.distinct_pair.left;
    for (const step of value.path) {
      if (!edge(step) || !sameConflictNode(previous, step.left)) return false;
      if (step.kind === "exact") {
        if (step.origin !== "inventory" || step.left.sha256 !== step.right.sha256) return false;
      } else if (step.kind !== "related" || !relationship(step) || step.decision !== "related") return false;
      previous = step.right;
    }
    if (!sameConflictNode(previous, value.distinct_pair.right)) return false;
    const relationships = [value.distinct_pair, ...value.path.filter(step => step.kind === "related")];
    const attempted = {pair_id:pair.pair_id, decision:record.decision,
      left:{source_path:pair.left_source_path, sha256:pair.left_sha256},
      right:{source_path:pair.right_source_path, sha256:pair.right_sha256}};
    if (relationships.some(edge => edge.origin === "attempted" && !sameConflictPair(edge, attempted))) return false;
    const saved = relationships.filter(edge => edge.origin === "saved");
    if (saved.some(edge => edge.pair_id === pair.pair_id)) return false;
    return value.editable_pairs.every(edge => relationship(edge) && edge.origin === "saved" &&
      saved.some(item => sameConflictPair(item, edge))) &&
      saved.every(edge => value.editable_pairs.some(item => sameConflictPair(item, edge)));
  }
  function conflictEdgeContent(edge, exact = false) {
    const container = document.createElement("div"), heading = document.createElement("strong");
    const attribution = edge.origin === "attempted" ? "Your attempted judgment (not saved)" : "Saved judgment";
    heading.textContent = exact ? "Identical bytes · inventory identity" : attribution + " · " + edge.decision;
    const names = document.createElement("p");
    names.textContent = edge.left.source_path + " ↔ " + edge.right.source_path;
    const details = document.createElement("details"), summary = document.createElement("summary"), identities = document.createElement("pre");
    summary.textContent = "Content identities"; identities.setAttribute("tabindex", "0");
    identities.textContent = edge.left.source_path + "\nSHA-256: " + edge.left.sha256 + "\n\n" +
      edge.right.source_path + "\nSHA-256: " + edge.right.sha256 + (edge.pair_id ? "\n\nPair: " + edge.pair_id : "");
    details.append(summary, identities); container.append(heading, names, details); return container;
  }
  function renderPairConflict(value, pair, revision, payload) {
    clearPairConflict();
    if (!validPairConflict(value, pair, revision, payload)) return false;
    pairConflict = value; $("pairConflict").hidden = false;
    text("pairConflictContext", "Rejected at saved review revision " + revision + ". Your draft is unchanged.");
    $("pairConflictDistinct").append(conflictEdgeContent(value.distinct_pair));
    value.path.forEach(edge => {
      const item = document.createElement("li"); item.append(conflictEdgeContent(edge, edge.kind === "exact"));
      $("pairConflictPath").append(item);
    });
    text("pairConflictIdentity", "Source: " + value.source + "\nInventory SHA-256: " + value.inventory_manifest_sha256 +
      "\nSimilarity run: " + value.similarity_run + "\nReview revision: " + revision);
    const saved = new Map(value.editable_pairs.map(edge => [edge.pair_id, edge]));
    text("pairConflictGuidance", saved.size ?
      "Inspect a saved relationship before deciding whether to change it. Opening one below discards only the current unsaved pair edits after it loads. No judgment is changed automatically." :
      "There is no saved relationship on this path to edit. Exact-byte aliases cannot be separated by changing a relationship judgment.");
    saved.forEach(edge => {
      const button = document.createElement("button"); button.type = "button";
      button.textContent = "Discard pair edits and inspect saved " + edge.decision + ": " + edge.left.source_path + " ↔ " + edge.right.source_path;
      button.onclick = () => {
        if (pairConflict !== value || workflowBusy || !validPairTarget()) return;
        return compare(edge.left.source_path, edge.right.source_path, true, true, {edge, revision});
      };
      $("pairConflictActions").append(button);
    });
    pairLocks(); return true;
  }
  $("pairConflictKeep").onclick = () => {
    if (pairConflict && !workflowBusy && validPairTarget()) focusPair("pairReason");
  };
  function clearPairTarget() {
    clearPairConflict();
    currentPair = null; pairRevision = null; pairResult = null; pairOffset = 0;
    pairInspection.clear();
    $("pairQueue").replaceChildren(); $("pairDetail").hidden = true;
    text("pairProgress", "");
    ["showAllPairs", "openManualPair", "pairSnapshot"].forEach(id => $(id).hidden = true);
  }
  function emptyPairQueue(result) {
    const allPairs = Object.values(result.pair_counts).reduce((sum, count) => sum + count, 0);
    const images = Object.values(result.image_counts).reduce((sum, count) => sum + count, 0);
    ["showAllPairs", "openManualPair", "pairSnapshot"].forEach(id => $(id).hidden = true);
    if (result.pairs.length) { status("pairMessage", ""); return; }
    if (!allPairs) {
      status("pairMessage", images >= 2 ? "No saved or proposed pairs. Compare two inventory images if you want to review a relationship." : "No saved or proposed pairs. At least two eligible inventory images are needed for a comparison.");
      $("openManualPair").hidden = images < 2; $("pairSnapshot").hidden = false;
    } else {
      status("pairMessage", $("pairFilter").value === "unreviewed" ? "No unresolved pairs remain in this queue. You can inspect the saved pair decisions." : "No pairs match this decision filter.");
      $("showAllPairs").hidden = false;
    }
  }
  function showPair(pair, revision, remember = true) {
    clearPairConflict();
    currentPair = pair; pairRevision = revision;
    workflowDirty = false;
    $("pairDetail").hidden = !pair;
    pairInspection.show(pair);
    if (pair) {
      ["left", "right"].forEach(side => {
        text(side + "PairName", pair[side + "_source_path"]);
      });
      text("pairInfo", pair.left_source_path + " ↔ " + pair.right_source_path + " · Review revision " + revision +
        (pair.hamming_distance == null ? " · manual comparison" : " · pHash distance " + pair.hamming_distance));
      $("pairDecision").value = pair.decision;
      $("pairEvaluationSet").value = pair.evaluation_set || "";
      $("pairReason").value = pair.reason || "";
    }
    document.querySelectorAll("#pairQueue button").forEach(button => button.setAttribute("aria-current", String(button.dataset.pair === pair?.pair_id)));
    if (remember && pairResult) browsingPreferences.capturePair({decision: $("pairFilter").value,
      offset: pairOffset, pair_id: pair?.pair_id || null});
    pairLocks();
  }
  async function loadPairs(preferred, restoring = false, options = {}) {
    if (!pairCanNavigate()) return {ok:false};
    if (pendingPairResume) {
      $("pairFilter").value = pendingPairResume.decision; pairOffset = pendingPairResume.offset;
      preferred = pendingPairResume.pair_id; pendingPairResume = null; restoring = true;
    }
    const requested = {decision: $("pairFilter").value, offset: pairOffset, pair_id: preferred || null};
    const ticket = ++pairRequest;
    let focus = "pairMessage";
    pairLoading = true; pairLocks();
    try {
      const result = await api("api/pairs?decision=" + requested.decision + "&offset=" + pairOffset);
      if (ticket !== pairRequest) return {ok:false};
      if (pairOffset && !result.pairs.length && result.pair_total <= pairOffset) {
        pairOffset = Math.max(0, Math.floor((result.pair_total - 1) / 20) * 20);
        pairLoading = false;
        return loadPairs(preferred, restoring, options);
      }
      pairResult = result;
      if (evaluationRevision !== null && result.revision !== evaluationRevision) {
        text("pairEvaluationStatus", `Saved evaluation covers revision ${evaluationRevision}; current reviews are revision ${result.revision}. Evaluate again to include changes.`);
      }
      text("pairProgress", `${result.pair_counts.unreviewed || 0} unresolved · ${result.groups} current groups · ${result.pair_total} matching pairs`);
      $("pairQueue").replaceChildren();
      result.pairs.forEach(pair => {
        const button = document.createElement("button");
        button.className = "item"; button.dataset.pair = pair.pair_id;
        button.textContent = pair.left_source_path + " ↔ " + pair.right_source_path;
        const small = document.createElement("small"); small.textContent = pair.decision;
        button.append(small); button.onclick = () => {
          if (!pairCanNavigate()) return;
          pendingPairResume = null; status("pairMessage", ""); showPair(pair, result.revision); focusPair("pairInfo");
        };
        $("pairQueue").append(button);
      });
      emptyPairQueue(result);
      const changed = options.expectedRevision !== undefined && result.revision !== options.expectedRevision;
      const selected = result.pairs.find(pair => pair.pair_id === preferred);
      const missingResume = restoring && preferred && !selected;
      const target = changed ? null : selected || (options.exact ? null : result.pairs[options.last ? result.pairs.length - 1 : 0]);
      showPair(target, result.revision, !missingResume);
      if (target) focus = "pairInfo";
      if (missingResume) {
        pendingPairResume = browsingPreferences.pair();
        status("pairMessage", "The saved pair is no longer on this page. The current queue is shown; choose a pair or navigate to save a new position. " + $("pairMessage").textContent);
        focus = "pairMessage";
      }
      return {ok:true, selected:target, changed};
    } catch (error) {
      if (ticket !== pairRequest) return {ok:false};
      pendingPairResume = requested;
      clearPairTarget(); $("pairSnapshot").hidden = false;
      status("pairMessage", "Pair queue unavailable: " + error.message + " Restore access, then reload the pair queue.", true);
      return {ok:false};
    } finally {
      if (ticket === pairRequest) {
        pairLoading = false; pairLocks();
        if (options.focus !== false) focusPair(focus);
      }
    }
  }
  async function compare(left, right, discard = false, focus = true, conflictInspection = null) {
    if (pairLoading || pairSaving || evaluatingPairs || (workflowDirty && !discard)) return {ok:false};
    const reloading = discard && currentPair !== null;
    $("manualLeft").value = left; $("manualRight").value = right;
    const ticket = ++pairRequest;
    let target = "pairMessage";
    pairLoading = true; pairLocks();
    try {
      const result = await api("api/compare?" + new URLSearchParams({left, right}));
      if (ticket !== pairRequest) return {ok:false};
      if (conflictInspection) {
        const {edge, revision} = conflictInspection;
        if (!Number.isInteger(result.revision) || result.revision < revision ||
            result.pair?.pair_id !== edge.pair_id ||
            !["left", "right"].every(side => result.pair[side + "_source_path"] === edge[side].source_path &&
              result.pair[side + "_sha256"] === edge[side].sha256)) {
          throw new Error("The comparison identity no longer matches the conflict. Your draft is preserved; reload the original pair before continuing.");
        }
      }
      clearPairTarget(); status("pairMessage", ""); text("pairProgress", "Selected comparison");
      showPair(result.pair, result.revision); target = "pairInfo";
      if (conflictInspection) status("pairMessage", "Opened saved relationship · current review revision " + result.revision +
        (result.revision !== conflictInspection.revision ? ". The conflict described revision " + conflictInspection.revision + "." : ".") +
        " Review this relationship before changing any judgment.");
      return {ok:true};
    } catch (error) {
      if (ticket !== pairRequest) return {ok:false};
      if (reloading) {
        status("pairMessage", conflictInspection ?
          "Relationship inspection unavailable: " + error.message + " Your current pair edits and conflict explanation are preserved." :
          "Pair reload unavailable: " + error.message + " Your edits and saved revision are preserved. Restore access, then reload this pair.", true);
      } else {
        clearPairTarget(); $("openManualPair").hidden = false;
        status("pairMessage", "Comparison unavailable: " + error.message + " Check the recorded paths and source access, then compare again.", true);
      }
      return {ok:false};
    } finally {
      if (ticket === pairRequest) { pairLoading = false; pairLocks(); if (focus) focusPair(target); }
    }
  }
  async function movePair(direction) {
    if (!pairCanNavigate() || !validPairTarget()) return;
    const index = pairIndex();
    if (index < 0) return;
    const next = pairResult.pairs[index + direction];
    pendingPairResume = null;
    if (next) { status("pairMessage", ""); showPair(next, pairResult.revision); focusPair("pairInfo"); }
    else if ((direction > 0 && pairResult.pair_next_offset != null) || (direction < 0 && pairOffset > 0)) {
      const revision = pairRevision;
      pairOffset = direction > 0 ? pairResult.pair_next_offset : Math.max(0, pairOffset - 20);
      const outcome = await loadPairs(undefined, false, {last:direction < 0, expectedRevision:revision});
      if (outcome.changed) {
        status("pairMessage", "The pair queue changed; choose a pair to continue. No automatic advance was made.", true);
        focusPair("pairMessage");
      }
    }
  }
  $("pairFilter").onchange = () => { if (!pairCanNavigate()) return; pendingPairResume = null; pairOffset = 0; return loadPairs(); };
  $("refreshPairs").onclick = () => loadPairs(currentPair?.pair_id);
  $("pairPrev").onclick = () => { if (!pairCanNavigate() || !pairOffset) return; pendingPairResume = null; pairOffset = Math.max(0, pairOffset - 20); return loadPairs(); };
  $("pairNext").onclick = () => { if (!pairCanNavigate() || pairResult?.pair_next_offset == null) return; pendingPairResume = null; pairOffset = pairResult.pair_next_offset; return loadPairs(); };
  $("pairPreviousItem").onclick = () => movePair(-1);
  $("pairNextItem").onclick = () => movePair(1);
  $("comparePair").onclick = () => compare($("manualLeft").value, $("manualRight").value);
  $("reloadPair").onclick = () => currentPair && compare(currentPair.left_source_path, currentPair.right_source_path, true);
  $("showAllPairs").onclick = () => { if (!pairCanNavigate()) return; pendingPairResume = null; $("pairFilter").value = "all"; pairOffset = 0; return loadPairs(); };
  $("openManualPair").onclick = () => { if (!pairCanNavigate()) return; $("manualPair").open = true; $("manualLeft").focus(); };
  $("pairSnapshot").onclick = () => { if (pairCanNavigate()) switchPane("content"); };
  $("pairForm").oninput = () => { if (validPairTarget() && !workflowBusy) { clearPairConflict(); workflowDirty = true; pairLocks(); } };

  async function savePair(advance = false) {
    if (!pairCanSave() || (advance && pairIndex() < 0)) return;
    clearPairConflict();
    const pair = currentPair, revision = pairRevision, index = pairIndex();
    const filter = $("pairFilter").value, originalOffset = pairOffset;
    const payload = {left:pair.left_source_path, right:pair.right_source_path,
      expected_revision:revision, decision:$("pairDecision").value,
      evaluation_set:$("pairEvaluationSet").value, reason:$("pairReason").value};
    const ticket = ++pairRequest;
    let successor = advance ? pairResult.pairs[index + 1] : null;
    pairSaving = true; pairLocks();
    try {
      // Resolve a boundary successor before writing. Its identity and revision must
      // agree with the queue the reviewer actually saw; an ordinal alone is unsafe.
      if (advance && !successor && pairResult.pair_next_offset != null) {
        const offset = pairResult.pair_next_offset;
        const next = await api("api/pairs?decision=" + filter + "&offset=" + offset);
        if (ticket !== pairRequest) return;
        if (next.revision !== revision || !next.pairs?.length ||
            (next.pair_offset !== undefined && next.pair_offset !== offset)) {
          throw new Error("The pair queue changed. Your edits are preserved; reload this pair and the queue before saving and advancing.");
        }
        successor = next.pairs[0];
      }
      const saved = await api("api/pairs", payload);
      if (ticket !== pairRequest) return;
      if (saved.pair_id !== pair.pair_id || !Number.isInteger(saved.revision) || saved.revision < revision) {
        throw new Error("The server did not confirm this pair's saved revision. Your edits are preserved; reload this pair to check the saved decision.");
      }
      workflowDirty = false; pairSaving = false; pendingPairResume = null;
      pairRevision = saved.revision;
      currentPair = {...pair, decision:payload.decision, evaluation_set:payload.evaluation_set, reason:payload.reason};
      const prefix = "Pair decision saved · revision " + saved.revision;
      let outcome;
      if (index < 0) {
        outcome = await compare(pair.left_source_path, pair.right_source_path, true, false);
        status("pairMessage", outcome.ok ? prefix : prefix + ". The comparison could not reload; restore access and reload this pair.", !outcome.ok);
      } else {
        if (advance && successor) {
          const removed = filter !== "all" && payload.decision !== filter;
          pairOffset = Math.floor((originalOffset + index + 1 - Number(removed)) / 20) * 20;
        }
        outcome = await loadPairs(advance && successor ? successor.pair_id : saved.pair_id, false,
          {exact:true, expectedRevision:saved.revision, focus:false});
        if (!outcome.ok) status("pairMessage", prefix + ". The queue could not reload; restore access and reload the pair queue.", true);
        else if (outcome.changed || (advance && successor && !outcome.selected)) {
          status("pairMessage", prefix + ". The queue changed; choose a pair to continue. No automatic advance was made.", true);
        } else if (advance && !successor) {
          status("pairMessage", prefix + ". This was the last pair in the queue; no next pair was selected.");
        } else if (advance) status("pairMessage", prefix + ". Showing the next pair.");
        else status("pairMessage", prefix + (outcome.selected ? "" : ". This pair no longer matches the filter; choose a pair to continue."));
      }
      focusPair(advance && successor && outcome.ok && outcome.selected ? "pairInfo" : "pairMessage");
      document.dispatchEvent(new Event("reviews-saved"));
    } catch (error) {
      if (ticket === pairRequest) {
        const explained = renderPairConflict(error.relationshipConflict, pair, revision, payload);
        status("pairMessage", explained ? "Pair decision not saved. The relationships below conflict with this decision. Your edits are preserved." : error.message, true);
        focusPair("pairMessage");
      }
    } finally {
      if (ticket === pairRequest) { pairSaving = false; pairLocks(); }
    }
  }
  $("pairForm").onsubmit = event => { event.preventDefault(); return savePair(); };
  $("saveNextPair").onclick = () => savePair(true);
  document.addEventListener("keydown", event => {
    if ($("pairsPane").hidden || event.defaultPrevented || event.repeat || event.isComposing || event.keyCode === 229 ||
        event.ctrlKey || event.altKey || event.metaKey || event.shiftKey) return;
    const editable = element => element && (["INPUT", "SELECT", "TEXTAREA"].includes(element.tagName) ||
      element.isContentEditable || element.closest?.('[contenteditable=""], [contenteditable="true"], [role="textbox"]'));
    if (editable(event.target) || editable(document.activeElement)) return;
    const action = {ArrowRight:"pairNextItem", j:"pairNextItem", ArrowLeft:"pairPreviousItem", k:"pairPreviousItem", s:"savePair", n:"saveNextPair"}[event.key];
    if (!action || $(action).disabled) return;
    event.preventDefault();
    if (action === "savePair") savePair(); else $(action).click();
  });

  $("evaluatePairs").onclick = async () => {
    evaluatingPairs = true; pairLocks();
    status("pairEvaluationStatus", "Evaluating saved judgments…");
    try {
      const result = await api("api/similarity-evaluation", {}), counts = result.counts, point = result.current;
      evaluationRevision = result.review_revision;
      $("pairEvaluation").hidden = false;
      status("pairEvaluationStatus", `Saved evaluation · review revision ${result.review_revision}`);
      text("pairEvaluationCoverage", `${result.related_pairs} related / ${result.distinct_pairs} distinct evaluated content pairs · ${counts.alias_judgments_collapsed || 0} alias judgments combined · ${counts.exact_byte_judgments || 0} exact-byte judgments separate · ${counts.hash_unavailable || 0} pairs without hashes · ${counts.conflicting_judgments || 0} conflicting pairs · ${counts.stale_decisions || 0} stale decisions. ` +
        (result.both_classes_reviewed ? "Both classes are represented." : "Both related and distinct examples are needed for a useful threshold comparison."));
      text("pairEvaluationCurrent", `Proposal radius ${point.max_distance}: ${point.false_positive} false matches · ${point.false_negative} known misses. ${counts.unjudged_indexed_pairs} indexed content pairs have no usable judgment.`);
      const split = result.evaluation_sets, splitCounts = split.counts, held = split.held_out_at_fit;
      const metric = value => value === null ? "undefined" : (100 * value).toFixed(1) + "%";
      text("pairEvaluationSplit", split.fit_radius === null
        ? `Calibration/held-out sets: ${splitCounts.calibration} / ${splitCounts.held_out} pairs. A fit radius needs both related and distinct calibration examples (${splitCounts.calibration_related} / ${splitCounts.calibration_distinct}); held-out metrics are not selected.`
        : `Calibration/held-out sets: ${splitCounts.calibration} / ${splitCounts.held_out} pairs. Fitted radius ${split.fit_radius} (maximum calibration F1, stricter radius wins ties); held-out at that radius: precision ${metric(held.precision)}, recall ${metric(held.recall)}, F1 ${metric(held.f1)}.`);
      const percent = value => value === null ? "—" : (100 * value).toFixed(1) + "%";
      reportTable("pairThresholds", result.thresholds.map(row => [
        row.max_distance + (row.max_distance === point.max_distance ? " (proposal radius)" : ""),
        row.true_positive, row.false_positive, row.false_negative, row.true_negative,
        percent(row.precision), percent(row.recall), percent(row.f1)
      ]), 8);
      text("pairEvaluationErrorCount", `Showing ${result.error_examples.length} of ${result.error_examples_total} evaluated errors. All evaluated pairs are saved in pairs.jsonl.`);
      $("pairEvaluationErrors").replaceChildren();
      result.error_examples.forEach(pair => {
        const example = pair.judgments[0], button = document.createElement("button");
        button.textContent = `${pair.finding}: ${example.left_source_path} ↔ ${example.right_source_path} (distance ${pair.distance})`;
        button.onclick = async () => { await compare(example.left_source_path, example.right_source_path); $("pairMessage").scrollIntoView({block:"start"}); };
        $("pairEvaluationErrors").append(button);
      });
      text("pairEvaluationPath", "Saved evaluation: " + result.run);
    } catch (error) { status("pairEvaluationStatus", error.message, true); }
    finally { evaluatingPairs = false; pairLocks(); }
  };

  let reviewChangesRequest = 0, reviewChangesResult = null, reviewChangesLoading = false;
  let qualificationChangesIdentity = null;
  function reviewChangesLocks() {
    $("reviewChangesPrev").disabled = reviewChangesLoading || !reviewChangesResult?.offset;
    $("reviewChangesNext").disabled = reviewChangesLoading || reviewChangesResult?.next_offset == null;
  }
  function renderReviewChanges(result, restarted) {
    const labels = {unchanged: "Saved reviews match this report.",
      history_only: "Review history advanced; the saved records now match this report.",
      changed: `${result.net_change_count} saved records differ from this report.`};
    status("reviewChangesStatus", (restarted ? "Saved reviews changed while paging; showing the first page. " : "") + labels[result.state]);
    text("reviewChangesRevision", `Report revision ${result.snapshot_revision} · Inspected current revision ${result.current_revision} · ${result.history_delta_count} later history events`);
    const counts = [`${result.counts.images} image records`, `${result.counts.pairs} pair records`, `${result.counts.outside_report} outside this report`];
    if (result.counts.partial_report) counts.push(`${result.counts.partial_report} partly in this report`);
    if (result.counts.incompatible) counts.push(`${result.counts.incompatible} differ from selected inventory`);
    text("reviewChangesCounts", counts.join(" · "));
    $("reviewChangesList").replaceChildren();
    result.differences.forEach(change => {
      const item = document.createElement("li"), heading = document.createElement("strong");
      heading.textContent = change.kind === "images" ? change.identity.source_path : `${change.identity.left_source_path} ↔ ${change.identity.right_source_path}`;
      const scope = document.createElement("p"); scope.className = "muted";
      const membership = {in_report: "In this report", outside_report: "Outside this report", partial_report: "Partly in this report"};
      scope.textContent = `${membership[change.report_membership]} · ${change.inventory_compatible ? "Matches selected inventory" : "Different from selected inventory"}`;
      const details = document.createElement("details"), summary = document.createElement("summary"), values = document.createElement("pre");
      summary.textContent = "Content identities"; values.textContent = JSON.stringify(change.identity, null, 2);
      details.append(summary, values); item.append(heading, scope, details);
      const fields = document.createElement("details"), fieldsSummary = document.createElement("summary");
      const names = change.changes.slice(0, 3).map(field => field.field).join(", ");
      const remaining = change.changes.length - 3;
      fieldsSummary.textContent = `${change.changes.length} changed fields: ${names}${remaining > 0 ? `, +${remaining} more` : ""}`;
      fields.append(fieldsSummary);
      change.changes.forEach(field => {
        const label = document.createElement("p"), value = document.createElement("pre");
        label.textContent = field.field;
        const before = field.before_present ? JSON.stringify(field.before) : "<absent>";
        const after = field.after_present ? JSON.stringify(field.after) : "<absent>";
        value.textContent = `Snapshot: ${before}\nCurrent: ${after}`;
        fields.append(label, value);
      });
      item.append(fields);
      $("reviewChangesList").append(item);
    });
    const shown = result.differences.length;
    text("reviewChangesPage", shown ? `${result.offset + 1}–${result.offset + shown} of ${result.filtered_count} matching records` : "No matching changed records on this page.");
    reviewChangesLocks();
  }
  async function loadReviewChanges(offset = 0, expectedIdentity = null, restarted = false) {
    const ticket = ++reviewChangesRequest;
    reviewChangesLoading = true; reviewChangesLocks();
    status("reviewChangesStatus", "Inspecting saved changes…");
    try {
      const query = new URLSearchParams({limit: "20", offset: String(offset)});
      if ($("reviewChangesKind").value) query.set("kind", $("reviewChangesKind").value);
      const result = await api("api/review-changes?" + query);
      if (ticket !== reviewChangesRequest) return;
      const expected = qualificationChangesIdentity || expectedIdentity;
      if (expected && result.inspection_sha256 !== expected) {
        if (qualificationChangesIdentity) throw new Error("The selected change snapshot is stale. Refresh changes to inspect the current revision.");
        reviewChangesResult = null;
        return loadReviewChanges(0, null, true);
      }
      reviewChangesResult = result;
      renderReviewChanges(result, restarted);
    } catch (error) {
      if (ticket !== reviewChangesRequest) return;
      reviewChangesResult = null;
      $("reviewChangesList").replaceChildren();
      text("reviewChangesRevision", ""); text("reviewChangesCounts", ""); text("reviewChangesPage", "");
      status("reviewChangesStatus", "Changes unavailable: " + error.message, true);
    } finally {
      if (ticket === reviewChangesRequest) { reviewChangesLoading = false; reviewChangesLocks(); }
    }
  }
  $("refreshReviewChanges").onclick = () => { qualificationChangesIdentity = null; return loadReviewChanges(0); };
  $("reviewChangesKind").onchange = () => loadReviewChanges(0);
  $("reviewChangesPrev").onclick = () => loadReviewChanges(Math.max(0, reviewChangesResult.offset - 20), reviewChangesResult.inspection_sha256);
  $("reviewChangesNext").onclick = () => loadReviewChanges(reviewChangesResult.next_offset, reviewChangesResult.inspection_sha256);
  document.addEventListener("reviews-saved", () => {
    if (qualificationChangesIdentity) {
      ++reviewChangesRequest; reviewChangesLoading = false; reviewChangesResult = null;
      $("reviewChangesList").replaceChildren();
      ["reviewChangesRevision", "reviewChangesCounts", "reviewChangesPage"].forEach(id => text(id, ""));
      status("reviewChangesStatus", "Saved reviews changed. Refresh changes to inspect the current revision.", true);
      reviewChangesLocks();
    } else loadReviewChanges(0);
  });
  qualificationRoutes = {
    blocked: () => pairLoading || pairSaving || evaluatingPairs || publicationLoading || publicationStarting,
    changes(result) {
      ++reviewChangesRequest; reviewChangesLoading = false;
      qualificationChangesIdentity = result.inspection_sha256; reviewChangesResult = result;
      $("reviewChangesKind").value = "";
      renderReviewChanges(result, false);
    },
  };

  const defaults = data.publication;
  function restorePublicationSettings(settings) {
    $("publicationCaptions").value = settings.captions_run || "";
    $("publicationRatio").value = settings.export.validation_ratio * 100;
    $("publicationSeed").value = settings.export.seed;
    $("publicationStrategy").value = settings.export.split_strategy;
    $("publicationResolution").value = settings.export.resolution;
    $("publicationRepeats").value = settings.export.repeats;
  }
  restorePublicationSettings(defaults);
  text("publicationDestinations", "Groups and QA: " + defaults.runs + " · Training exports: " + defaults.exports);
  $("publicationForm").oninput = $("publicationForm").onchange = () => { publicationSettingsDirty = true; };

  function publicationLocks() {
    $("publicationFields").disabled = publicationLoading || publicationStarting ||
      publicationRevision === null || publicationJob?.status === "running";
  }
  function nextPublicationRequest() {
    clearTimeout(publicationTimer);
    publicationTimer = null;
    publicationCopies.forEach(control => control.invalidate());
    return ++publicationRequest;
  }
  function publicationUnavailable(error) {
    // Keep the last durable job and its output links visible while reconnecting.
    publicationRevision = null;
    status("publicationStatus", error.message + " Refresh review status to reconnect. No publication is started by refreshing.", true);
    publicationLocks();
  }
  function showPublication(result, ticket) {
    publicationJob = result;
    status("publicationStatus", result.message, result.status === "failed");
    publicationLocks();
    publicationCopies.forEach(control => control.dispose()); publicationCopies = [];
    $("publicationOutputs").replaceChildren();
    Object.entries(result.outputs).forEach(([kind, output]) => {
      const item = document.createElement("li"), path = document.createElement("div");
      const summary = output.summary;
      let description = kind === "groups" ? `Groups · revision ${summary.review_revision} · ${summary.groups} groups · ${summary.review_complete ? "decisions complete" : "review incomplete"}` :
        kind === "export" ? `Verified export · ${summary.images} images · ${summary.split_images.train || 0} train / ${summary.split_images.validation || 0} validation` :
          `QA · ${summary.images} images · ${summary.pilot_images} pilot images`;
      item.append(document.createTextNode(description), document.createElement("br"));
      const copy = createPathCopy(path, kind === "qa" ? "published QA report folder" : kind + " folder");
      copy.set(output.path, result.attempt_id + ":" + kind + ":" + output.path);
      publicationCopies.push(copy);
      item.append(path); $("publicationOutputs").append(item);
    });
    $("openPublication").hidden = !result.outputs.qa;
    if (result.outputs.qa) $("openPublication").href = result.outputs.qa.url;
    if (result.status === "running") publicationTimer = setTimeout(() => {
      // A cleared timer may already be queued. It cannot start a stale read.
      if (ticket === publicationRequest && !publicationStarting) pollPublication();
    }, 750);
  }
  async function pollPublication() {
    const ticket = nextPublicationRequest();
    try {
      const job = await api("api/publication");
      if (ticket !== publicationRequest) return;
      showPublication(job, ticket);
    } catch (error) {
      if (ticket === publicationRequest) publicationUnavailable(error);
    }
  }
  async function loadPublication() {
    qualificationChangesIdentity = null;
    loadReviewChanges(0);
    const ticket = nextPublicationRequest();
    publicationLoading = true; publicationLocks();
    try {
      const [state, job] = await Promise.all([api("api/pairs?decision=all"), api("api/publication")]);
      if (ticket !== publicationRequest) return;
      if (!publicationSettingsLoaded) {
        if (job.settings && !publicationSettingsDirty) restorePublicationSettings(job.settings);
        publicationSettingsLoaded = true;
      }
      publicationRevision = state.revision;
      status("publicationReadiness", `Current revision ${state.revision} · ${state.groups} groups · ${state.pair_counts.unreviewed || 0} unresolved pairs · ${state.image_counts.unreviewed || 0} unreviewed images · ${state.similarity_errors} similarity errors`);
      showPublication(job, ticket);
    } catch (error) {
      if (ticket === publicationRequest) publicationUnavailable(error);
    } finally {
      if (ticket === publicationRequest) { publicationLoading = false; publicationLocks(); }
    }
  }
  $("refreshPublication").onclick = loadPublication;
  $("publicationForm").onsubmit = async event => {
    event.preventDefault();
    if (publicationRevision === null || publicationLoading || publicationStarting || publicationJob?.status === "running") return;
    const ticket = nextPublicationRequest();
    publicationStarting = true; publicationLocks();
    let accepted = false;
    try {
      await api("api/publication", {
        mode: event.submitter?.value || "groups", expected_revision: publicationRevision,
        captions_run: $("publicationCaptions").value.trim(),
        export: {validation_ratio: Number($("publicationRatio").value) / 100,
          seed: Number($("publicationSeed").value), split_strategy: $("publicationStrategy").value,
          resolution: Number($("publicationResolution").value), repeats: Number($("publicationRepeats").value)}
      });
      accepted = true;
    } catch (error) {
      if (ticket === publicationRequest) publicationUnavailable(error);
    } finally {
      publicationStarting = false;
      // GET adds navigable output links and observes an immediately completed
      // job. A reconnect may also have run before this POST was accepted. Read
      // after settlement in either case; never replay an ambiguous mutation.
      if (accepted || ticket !== publicationRequest) await loadPublication();
      else publicationLocks();
    }
  };
  publicationLocks();
}
