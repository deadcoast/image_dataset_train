"""Bounded comparisons and explicit immutable choices preserve published datasets."""

import json
from copy import deepcopy
from dataclasses import replace
from pathlib import Path

import pytest
from test_exports import reviewed as reviewed
from test_preparation import collection as collection
from test_preparation import run

from image_dataset_train import exporting, preparation_selection, split_candidates
from image_dataset_train.atomic_json import atomic_json
from image_dataset_train.config import ExportConfig
from image_dataset_train.exporting import capture_group_snapshot, export_dataset, verify_export
from image_dataset_train.preparation_selection import export_prepared_split, preview_prepared_splits
from image_dataset_train.split_candidates import (
    SplitCandidateSpec,
    SplitSelection,
    preview_split_candidates,
    read_split_preview,
    selected_export_config,
    write_split_preview,
)
from image_dataset_train.splitting import (
    SplitSearchBudget,
    plan_splits,
    split_work_bound,
    verify_split_diagnostics,
)


def _tree(path):
    return {str(p.relative_to(path)): p.read_bytes() for p in path.rglob("*") if p.is_file()}


def _selection(config, groups, tmp_path, *, candidates=None):
    candidates = (SplitCandidateSpec(17, 2, 2),) if candidates is None else candidates
    preview = preview_split_candidates(config, groups, candidates=candidates)
    saved = write_split_preview(preview, tmp_path / "preview.json")
    request = SplitSelection(
        Path(saved["path"]), preview["candidates"][-1]["candidate_id"], saved["sha256"]
    )
    return preview, request


@pytest.mark.parametrize(
    "passes,shortlist", [(0, 1), (33, 1), (True, 1), (1, 0), (1, 65), (1, False)]
)
def test_budget_rejects_out_of_range_and_boolean_values(passes, shortlist):
    with pytest.raises(ValueError):
        SplitSearchBudget(passes, shortlist)


@pytest.mark.parametrize("passes,shortlist", [(1, 1), (1, 64), (2, 2), (8, 16), (32, 1), (32, 64)])
def test_custom_budget_measured_work_stays_within_independent_small_bounds(passes, shortlist):
    included = [
        (f"group-{n}", {"labels": ["shared", str(n)], "subset": "a" if n % 2 else "b"})
        for n in range(8)
    ]
    settings, budget = ExportConfig(validation_ratio=0.5), SplitSearchBudget(passes, shortlist)
    plan = plan_splits(included, settings, budget=budget)
    search = plan["diagnostics"]["search"]
    assert plan["diagnostics"]["schema_version"] == (1 if (passes, shortlist) == (32, 64) else 2)
    assert search["passes_evaluated"] <= passes
    assert search["swap_pairs_evaluated"] <= passes * min(4, shortlist) ** 2
    bound = split_work_bound(included, settings, budget)
    assert bound["candidate_delta_evaluations"] == passes * (8 + min(4, shortlist) ** 2)
    assert bound["reviewed_feature_terms"] == passes * (24 + min(4, shortlist) ** 2 * 6)
    verify_split_diagnostics(included, plan)


def test_zero_search_work_is_explicit_for_size_strategy():
    included = [(str(n), {"labels": [str(n)]}) for n in range(8)]
    settings = ExportConfig(split_strategy="size")
    assert split_work_bound(included, settings, SplitSearchBudget()) == {
        "candidate_delta_evaluations": 0,
        "reviewed_feature_terms": 0,
    }


def test_comparison_is_deterministic_default_first_and_read_only(reviewed, tmp_path):
    config, groups, _ = reviewed
    before = _tree(tmp_path)
    specs = [
        SplitCandidateSpec(17, 2, 2),
        SplitCandidateSpec(-8, 1, 1),
        SplitCandidateSpec(config.export.seed),
    ]
    first = preview_split_candidates(config, groups, candidates=specs)
    second = preview_split_candidates(config, groups, candidates=list(reversed(specs)) + specs)
    assert first == second and len(first["candidates"]) == 3
    assert [c["export_settings"]["seed"] for c in first["candidates"]] == [
        config.export.seed,
        -8,
        17,
    ]
    assert first["candidates"][0]["is_default"] is True
    assert first["source_revalidated"] is False and first["human_accepted"] is False
    assert "winner" not in first
    assert before == _tree(tmp_path)


def test_default_candidate_keeps_ordinary_split_plan(reviewed):
    config, groups, _ = reviewed
    snapshot = capture_group_snapshot(groups)
    included = split_candidates._included(snapshot)
    preview = preview_split_candidates(config, groups)
    assert preview["candidates"][0]["split_plan"] == plan_splits(included, config.export)


def test_candidate_limit_rejects_before_any_search(reviewed, monkeypatch):
    config, groups, _ = reviewed
    monkeypatch.setattr(
        split_candidates, "plan_splits", lambda *a, **k: pytest.fail("search started")
    )
    with pytest.raises(ValueError, match="eight"):
        preview_split_candidates(
            config, groups, candidates=[SplitCandidateSpec(n) for n in range(8)]
        )


@pytest.mark.parametrize("metric", split_candidates.WORK_KEYS)
def test_aggregate_work_limit_admits_nothing_when_any_bound_exceeded(reviewed, monkeypatch, metric):
    config, groups, _ = reviewed
    bound = dict.fromkeys(split_candidates.WORK_KEYS, 0)
    bound[metric] = split_candidates.LIMITS[metric] + 1
    monkeypatch.setattr(split_candidates, "split_work_bound", lambda *a: bound)
    monkeypatch.setattr(
        split_candidates, "plan_splits", lambda *a, **k: pytest.fail("search started")
    )
    with pytest.raises(ValueError, match="aggregate"):
        preview_split_candidates(config, groups)


def test_metadata_drift_during_comparison_is_rejected(reviewed, monkeypatch):
    config, groups, _ = reviewed
    original = split_candidates.plan_splits

    def drift(*args, **kwargs):
        plan = original(*args, **kwargs)
        (groups / "run.json").write_bytes((groups / "run.json").read_bytes() + b" ")
        return plan

    monkeypatch.setattr(split_candidates, "plan_splits", drift)
    with pytest.raises(ValueError, match="changed"):
        preview_split_candidates(config, groups)


def test_preview_can_use_offline_source_metadata(reviewed):
    config, groups, _ = reviewed
    config.source.rename(config.source.with_name("offline"))
    result = preview_split_candidates(config, groups)
    assert result["source_revalidated"] is False


def test_selected_export_uses_saved_plan_without_search_and_verifies_offline(
    reviewed, tmp_path, monkeypatch
):
    config, groups, drafts = reviewed
    old_export, _ = export_dataset(config, groups, captions_run=drafts)
    old_bytes = _tree(old_export)
    preview, request = _selection(config, groups, tmp_path)
    chosen = preview["candidates"][-1]
    selected = selected_export_config(config, request)
    monkeypatch.setattr(exporting, "plan_splits", lambda *a, **k: pytest.fail("export searched"))
    monkeypatch.setattr(
        split_candidates, "plan_splits", lambda *a, **k: pytest.fail("selection searched")
    )
    output, _ = export_dataset(selected, groups, captions_run=drafts, split_selection=request)
    assert json.loads((output / "splits.json").read_bytes()) == chosen["split_plan"]
    assert (output / "provenance/split-preview.json").read_bytes() == request.preview.read_bytes()
    assert (output / "provenance/groups-run.json").read_bytes() == (
        groups / "run.json"
    ).read_bytes()
    assert old_bytes == _tree(old_export)
    request.preview.unlink()
    config.source.rename(config.source.with_name("offline"))
    groups.rename(groups.with_name("offline-groups"))
    assert verify_export(output)["verified"] and verify_export(old_export)["verified"]


@pytest.mark.parametrize("change", ["export", "validation", "override"])
def test_selected_settings_reject_competing_or_stale_configuration(reviewed, tmp_path, change):
    config, groups, _ = reviewed
    _, request = _selection(config, groups, tmp_path)
    changed = config
    overrides = {}
    if change == "export":
        changed = replace(config, export=replace(config.export, repeats=2))
    elif change == "validation":
        changed = replace(config, validation=replace(config.validation, max_file_bytes=1024))
    else:
        overrides = {"seed": 999}
    with pytest.raises(ValueError):
        selected_export_config(changed, request, export_overrides=overrides)


@pytest.mark.parametrize("changed", ["preview", "snapshot", "implementation"])
def test_stale_selection_is_rejected_before_output_creation(
    reviewed, tmp_path, monkeypatch, changed
):
    config, groups, drafts = reviewed
    _, request = _selection(config, groups, tmp_path)
    selected = selected_export_config(config, request)
    if changed == "preview":
        request.preview.write_bytes(request.preview.read_bytes() + b" ")
    elif changed == "snapshot":
        (groups / "run.json").write_bytes((groups / "run.json").read_bytes() + b" ")
    else:
        monkeypatch.setattr(
            split_candidates, "implementation_identity", lambda: {"different": True}
        )
    with pytest.raises(ValueError):
        export_dataset(selected, groups, captions_run=drafts, split_selection=request)
    assert not config.exports.exists()


@pytest.mark.parametrize("location", ["source", "groups", "existing"])
def test_preview_writer_protects_existing_and_owned_trees(reviewed, tmp_path, location):
    config, groups, _ = reviewed
    preview = preview_split_candidates(config, groups)
    path = (
        config.source if location == "source" else groups if location == "groups" else tmp_path
    ) / "preview.json"
    if location == "existing":
        path.write_bytes(b"retained")
    with pytest.raises((ValueError, FileExistsError)):
        write_split_preview(preview, path)
    assert path.read_bytes() == b"retained" if location == "existing" else not path.exists()


def _rehash(preview):
    for candidate in preview["candidates"]:
        candidate["plan_sha256"] = split_candidates._hash(candidate["split_plan"])
        candidate["assignments_sha256"] = split_candidates._hash(
            candidate["split_plan"]["assignments"]
        )
        candidate["candidate_id"] = split_candidates._hash(
            {k: v for k, v in candidate.items() if k != "candidate_id"}
        )
    preview["preview_id"] = split_candidates._hash(
        {k: v for k, v in preview.items() if k != "preview_id"}
    )


@pytest.mark.parametrize("change", ["balance", "diagnostics", "plan_shape", "assignment"])
def test_rehashed_inconsistent_evidence_is_rejected_before_export(reviewed, tmp_path, change):
    config, groups, drafts = reviewed
    preview = preview_split_candidates(config, groups)
    plan = preview["candidates"][0]["split_plan"]
    if change == "balance":
        plan["balance"]["annotations"]["images"] += 1
    elif change == "diagnostics":
        plan["diagnostics"]["end"]["category_error"] += 1
    elif change == "plan_shape":
        plan["extra"] = "unsupported"
    else:
        plan["assignments"]["not-a-group"] = "train"
    _rehash(preview)
    path = tmp_path / "changed.json"
    atomic_json(path, preview)
    request = SplitSelection(
        path, preview["candidates"][0]["candidate_id"], split_candidates._sha(path.read_bytes())
    )
    with pytest.raises(ValueError):
        export_dataset(config, groups, captions_run=drafts, split_selection=request)
    assert not config.exports.exists()


def test_prepared_preview_is_lock_free_and_selected_output_preserves_job(
    collection, tmp_path, monkeypatch
):
    config, workspace = collection
    result = run(config, workspace)
    before = _tree(workspace / "jobs")
    with monkeypatch.context() as observer:
        observer.setattr(
            preparation_selection,
            "FileLock",
            lambda *a, **k: pytest.fail("read-only preview acquired a writing lock"),
        )
        preview = preview_prepared_splits(
            workspace, job_id=result["job_id"], candidates=[SplitCandidateSpec(17, 2, 2)]
        )
    saved = write_split_preview(preview, tmp_path / "preview.json")
    request = SplitSelection(
        Path(saved["path"]), preview["candidates"][-1]["candidate_id"], saved["sha256"]
    )
    monkeypatch.setattr(
        exporting, "plan_splits", lambda *a, **k: pytest.fail("selected export searched")
    )
    output, _ = export_prepared_split(workspace, job_id=result["job_id"], selection=request)
    assert output.parent == config.exports
    assert before == _tree(workspace / "jobs")
    assert verify_export(output)["verified"]
    config.source.rename(config.source.with_name("offline"))
    workspace.rename(workspace.with_name("offline-workspace"))
    relocated = workspace.with_name("offline-workspace") / output.relative_to(workspace)
    assert verify_export(relocated)["verified"]


def test_prepared_preview_without_job_binding_cannot_bypass_export_guard(collection, tmp_path):
    config, workspace = collection
    result = run(config, workspace)
    groups = Path(result["outputs"]["policy"]["path"])
    preview, request = _selection(config, groups, tmp_path)
    assert preview["selection_eligibility"] == "prepared_preview_only"
    selected = selected_export_config(config, request)
    with pytest.raises(ValueError, match="prepared|Prepared"):
        export_dataset(selected, groups, allow_prepared=True, split_selection=request)


def test_historical_explicit_job_survives_same_source_current_pointer_advance(collection, tmp_path):
    config, workspace = collection
    original = run(config, workspace)
    preview = preview_prepared_splits(workspace, job_id=original["job_id"])
    saved = write_split_preview(preview, tmp_path / "historical.json")
    request = SplitSelection(
        Path(saved["path"]), preview["candidates"][0]["candidate_id"], saved["sha256"]
    )
    newer = run(config, workspace, new=True)
    assert newer["job_id"] != original["job_id"]
    output, _ = export_prepared_split(workspace, job_id=original["job_id"], selection=request)
    assert verify_export(output)["verified"]


@pytest.mark.parametrize("changed", ["source", "job", "output"])
def test_prepared_selection_rejects_drift_and_job_tree_destination(collection, tmp_path, changed):
    config, workspace = collection
    result = run(config, workspace)
    preview = preview_prepared_splits(workspace, job_id=result["job_id"])
    saved = write_split_preview(preview, tmp_path / "preview.json")
    request = SplitSelection(
        Path(saved["path"]), preview["candidates"][0]["candidate_id"], saved["sha256"]
    )
    output = tmp_path / "independent"
    if changed == "source":
        (config.source / "new.txt").write_text("new source occurrence")
    elif changed == "job":
        job = Path(result["job"]) / "job.json"
        job.write_bytes(job.read_bytes() + b" ")
    else:
        output = Path(result["job"]) / "exports"
    with pytest.raises(ValueError):
        export_prepared_split(workspace, job_id=result["job_id"], selection=request, output=output)
    assert not output.exists()


@pytest.mark.parametrize(
    "field,value",
    [("files", None), ("source", "relative"), ("review_revision", True), ("run_id", "")],
)
def test_captured_group_control_shapes_fail_before_candidate_search(
    reviewed, monkeypatch, field, value
):
    config, groups, _ = reviewed
    metadata = json.loads((groups / "run.json").read_bytes())
    metadata[field] = value
    atomic_json(groups / "run.json", metadata)
    monkeypatch.setattr(
        split_candidates, "plan_splits", lambda *a, **k: pytest.fail("search started")
    )
    with pytest.raises(ValueError, match="identity"):
        preview_split_candidates(config, groups)


def test_preview_writer_detaches_document_before_publication(reviewed, tmp_path, monkeypatch):
    config, groups, _ = reviewed
    preview = preview_split_candidates(config, groups)
    expected = deepcopy(preview)
    writer = split_candidates.atomic_json

    def mutate_caller(path, document, **kwargs):
        preview["candidates"].clear()
        writer(path, document, **kwargs)

    monkeypatch.setattr(split_candidates, "atomic_json", mutate_caller)
    saved = write_split_preview(preview, tmp_path / "detached.json")
    assert read_split_preview(Path(saved["path"]), expected_sha256=saved["sha256"]) == expected


@pytest.mark.parametrize(
    "change",
    ["settings_hash", "options_hash", "config_settings", "reference_settings", "checkpoint_path"],
)
def test_archived_preparation_rejects_rehashed_but_contradictory_contracts(collection, change):
    config, workspace = collection
    result = run(config, workspace)
    context = preparation_selection._capture(workspace, result["job_id"])
    reference = {
        "export": split_candidates.config_values(config.export),
        "validation": split_candidates.config_values(config.validation),
    }
    preparation_selection.verify_preparation_selection(
        context.binding, context.evidence, context.snapshot, reference
    )
    binding, evidence = deepcopy(context.binding), deepcopy(context.evidence)
    job = json.loads(evidence["preparation-job.json"])
    if change == "settings_hash":
        job["settings"]["export"]["repeats"] += 1
    elif change == "options_hash":
        job["options"]["sample_size"] += 1
    elif change == "config_settings":
        evidence["preparation-config.toml"] = evidence["preparation-config.toml"].replace(
            b"repeats = 1", b"repeats = 2"
        )
        binding["config_sha256"] = job["config_sha256"] = split_candidates._sha(
            evidence["preparation-config.toml"]
        )
    elif change == "reference_settings":
        reference["export"]["repeats"] += 1
    else:
        job["stages"]["policy"]["output"] = "attempts/policy-other/runs/invented"
    evidence["preparation-job.json"] = json.dumps(job).encode("utf-8")
    binding["job_sha256"] = split_candidates._sha(evidence["preparation-job.json"])
    with pytest.raises(ValueError):
        preparation_selection.verify_preparation_selection(
            binding, evidence, context.snapshot, reference
        )
