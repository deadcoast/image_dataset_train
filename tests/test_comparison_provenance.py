import hashlib
import json
import shutil
import subprocess
import sys
from copy import deepcopy

import pytest
from comparison_fixture import generated_caption_metadata, make_caption_run, make_comparison_fixture

import image_dataset_train.snapshot_comparison as comparison
from image_dataset_train.atomic_json import atomic_json
from image_dataset_train.comparison_provenance import compare_provenance
from image_dataset_train.config import CaptionConfig
from image_dataset_train.exporting import _identity as group_identity
from image_dataset_train.exporting import export_dataset
from image_dataset_train.inventory import file_sha256
from image_dataset_train.model_bundle import Label, fingerprint
from image_dataset_train.preparation_policy import prepare_groups
from image_dataset_train.saved_caption_rules import (
    SavedCaptionRulesUnavailable,
    resolve_saved_caption_rule_metadata,
    resolve_saved_caption_rules,
)


@pytest.fixture
def selected(tmp_path):
    return make_comparison_fixture(tmp_path)


def _contexts(before, after):
    return comparison.compare_snapshots(before, after)["provenance"]["contexts"]


def _metadata(path):
    return json.loads((path / "run.json").read_bytes())


def _files(root):
    return {
        path.relative_to(root).as_posix(): path.read_bytes()
        for path in root.rglob("*")
        if path.is_file()
    }


def _archive_write(report, name, value):
    atomic_json(report / name, value)
    meta = _metadata(report)
    meta["files"][name] = file_sha256(report / name)
    atomic_json(report / "run.json", meta)


def _new_export(selected, value):
    config, groups, _, _ = selected
    captions = make_caption_run(config, groups, metadata=value)
    return export_dataset(config, groups, captions_run=captions)[0]


def test_same_snapshots_report_explicit_context_scopes(selected):
    _, groups, _, exported = selected
    group = comparison.compare_snapshots(groups, groups)
    exported_result = comparison.compare_snapshots(exported, exported)
    assert group["schema_version"] == exported_result["schema_version"] == 2
    assert not group["changed"] and not exported_result["changed"]
    assert {key: value["status"] for key, value in group["provenance"]["contexts"].items()} == {
        "source_occurrences": "equal",
        "source_contents": "equal",
        "review_revision": "equal",
        "review_records": "equal",
        "model": "inapplicable",
        "inference_runtime": "inapplicable",
        "caption_rules": "inapplicable",
        "publisher_implementation": "equal",
    }
    assert all(
        value["status"] == "equal" for value in exported_result["provenance"]["contexts"].values()
    )
    assert exported_result["provenance"]["source_revalidated"] is False
    assert (
        "not archived or validated"
        in exported_result["provenance"]["contexts"]["caption_rules"]["scope"]
    )


@pytest.mark.parametrize(
    "field",
    ["model", "runtime", "preprocessing", "device", "fallback", "batch", "rules", "threshold"],
)
def test_equal_text_can_have_changed_selected_processing_context(selected, field):
    _, _, _, before = selected
    value = generated_caption_metadata()
    context = "inference_runtime"
    if field == "model":
        context = "model"
        value["model"]["revision"] = "d" * 40
        value["model"]["artifact_id"] = fingerprint(
            {key: value["model"][key] for key in ("repo", "revision", "files")}
        )
    elif field == "runtime":
        value["runtime"]["onnxruntime"] = "different-recorded-version"
    elif field == "preprocessing":
        value["preprocessing"] = "different-preprocessing"
    elif field == "device":
        value["requested_device"] = "auto"
    elif field == "fallback":
        value["provider_fallback"] = "CUDA unavailable; using CPU"
    elif field == "batch":
        value["batch_size"] = 4
    elif field == "rules":
        context = "caption_rules"
        value = generated_caption_metadata(rules=CaptionConfig(general_threshold=0.4))
    else:
        context = "caption_rules"
        value = generated_caption_metadata(threshold=0.4)
    value["cache_namespace"] = fingerprint(
        {
            "artifact_id": value["model"]["artifact_id"],
            "preprocessing": value["preprocessing"],
            "runtime": value["runtime"],
        }
    )
    after = _new_export(selected, value)
    result = comparison.compare_snapshots(before, after)
    assert not result["changed"] and not any(result["changes"].values())
    assert result["provenance"]["contexts"][context]["status"] == "changed"
    assert result["provenance"]["contexts"]["source_occurrences"]["status"] == "equal"


def test_new_invocation_ids_times_and_locations_do_not_change_semantic_context(selected):
    config, groups, _, before = selected
    captions = make_caption_run(config, groups)
    meta = _metadata(captions)
    meta.update(
        stage="recaption",
        parent_run="C:/unavailable/old-run",
        started_at="2000-01-01T00:00:00Z",
        completed_at="2000-01-01T01:00:00Z",
    )
    atomic_json(captions / "run.json", meta)
    after, _ = export_dataset(config, groups, captions_run=captions)
    contexts = _contexts(before, after)
    assert all(value["status"] == "equal" for value in contexts.values())
    assert contexts["model"]["before"]["evidence"] != contexts["model"]["after"]["evidence"]


@pytest.mark.parametrize(
    "missing,context",
    [
        ("model", "model"),
        ("runtime", "inference_runtime"),
        ("batch_size", "inference_runtime"),
        ("caption_rules", "caption_rules"),
        ("default_general_threshold", "caption_rules"),
    ],
)
def test_missing_historical_fields_are_unavailable_not_equal(selected, missing, context):
    value = generated_caption_metadata()
    value.pop(missing)
    after = _new_export(selected, value)
    result = _contexts(selected[3], after)[context]
    assert result["status"] == "unavailable"
    assert result["before"]["availability"] == "available"
    assert result["after"]["availability"] == "unavailable"
    assert result["after"]["missing_fields"]


@pytest.mark.parametrize("kind", ["model", "rules"])
def test_unsupported_recorded_engines_are_unavailable(selected, kind):
    value = generated_caption_metadata()
    if kind == "model":
        value["model"]["schema_version"] = 99
    else:
        value["caption_version"] = "future-caption-engine"
    after = _new_export(selected, value)
    context = "model" if kind == "model" else "caption_rules"
    assert _contexts(selected[3], after)[context]["status"] == "unavailable"


@pytest.mark.parametrize(
    "change",
    [
        "model_type",
        "model_bool",
        "model_digest",
        "partial_model_digest",
        "runtime_type",
        "provider_type",
        "options_type",
        "batch_bool",
        "cache_hash",
        "partial_cache_hash",
        "rule_type",
        "rule_digest",
        "threshold_bool",
    ],
)
def test_malformed_present_metadata_is_not_hidden_by_missing_fields(selected, change):
    value = generated_caption_metadata()
    if change == "model_type":
        value["model"] = None
    elif change == "model_bool":
        value["model"]["label_count"] = True
    elif change in {"model_digest", "partial_model_digest"}:
        value["model"]["artifact_id"] = "0" * 64
        if change == "partial_model_digest":
            value["model"].pop("label_count")
    elif change == "runtime_type":
        value["runtime"] = []
    elif change == "provider_type":
        value["runtime"]["providers"] = [True]
    elif change == "options_type":
        value["runtime"]["provider_options"] = {"CPUExecutionProvider": {"a": 1}}
    elif change == "batch_bool":
        value["batch_size"] = True
    elif change in {"cache_hash", "partial_cache_hash"}:
        value["cache_namespace"] = "0" * 64
        if change == "partial_cache_hash":
            value.pop("batch_size")
    elif change == "rule_type":
        value["caption_rules"] = []
    elif change == "rule_digest":
        value["caption_rules_sha256"] = "0" * 64
    else:
        value["default_general_threshold"] = True
    after = _new_export(selected, value)
    with pytest.raises(ValueError):
        comparison.compare_snapshots(selected[3], after)


def test_partial_model_is_unavailable_and_base_only_export_is_inapplicable(selected):
    config, groups, _, before = selected
    partial = generated_caption_metadata()
    partial["model"] = {"artifact_id": partial["model"]["artifact_id"]}
    after = _new_export(selected, partial)
    assert _contexts(before, after)["model"]["status"] == "unavailable"
    plain, _ = export_dataset(config, groups)
    assert _contexts(plain, plain)["model"]["status"] == "inapplicable"
    assert _contexts(plain, before)["model"]["status"] == "changed"


def test_review_record_semantics_ignore_format_and_history_timestamps(selected, tmp_path):
    _, groups, _, _ = selected
    other = tmp_path / "reordered"
    shutil.copytree(groups, other)
    review = json.loads((other / "reviews.json").read_bytes())
    for event in review["history"]:
        event["at"] = "2000-01-01T00:00:00+00:00"
        event["similarity_run"] = "C:/unavailable/another-location"
    (other / "reviews.json").write_text(json.dumps(review, indent=5), encoding="utf-8")
    metadata = _metadata(other)
    metadata["files"]["reviews.json"] = file_sha256(other / "reviews.json")
    atomic_json(other / "run.json", metadata)
    result = _contexts(groups, other)
    assert result["review_records"]["status"] == "equal"
    assert (
        result["review_records"]["before"]["evidence"]
        != result["review_records"]["after"]["evidence"]
    )


def test_same_revision_with_different_valid_record_state_is_changed(selected, tmp_path):
    _, groups, _, _ = selected
    other = tmp_path / "changed-record"
    shutil.copytree(groups, other)
    review = json.loads((other / "reviews.json").read_bytes())
    key = next(iter(review["images"]))
    review["images"][key]["reason"] = "different saved reason"
    for event in review["history"]:
        if event["kind"] == "images" and event["key"] == key:
            event["record"]["reason"] = "different saved reason"
    atomic_json(other / "reviews.json", review)
    metadata = _metadata(other)
    metadata["files"]["reviews.json"] = file_sha256(other / "reviews.json")
    atomic_json(other / "run.json", metadata)
    result = _contexts(groups, other)
    assert result["review_revision"]["status"] == "equal"
    assert result["review_records"]["status"] == "changed"


@pytest.mark.parametrize(
    "change", ["revision_bool", "revision_mismatch", "caption_source", "caption_inventory"]
)
def test_nested_record_relationships_are_checked(selected, tmp_path, change):
    config, groups, _, before = selected
    if change.startswith("revision"):
        after = tmp_path / change
        shutil.copytree(groups, after)
        metadata = _metadata(after)
        metadata["review_revision"] = (
            True if change == "revision_bool" else metadata["review_revision"] + 1
        )
        atomic_json(after / "run.json", metadata)
        original = groups
    else:
        after = tmp_path / change
        shutil.copytree(before, after)
        name = "provenance/captions-run.json"
        value = json.loads((after / name).read_bytes())
        value["source" if change == "caption_source" else "inventory_manifest_sha256"] = (
            "C:/other/source" if change == "caption_source" else "0" * 64
        )
        atomic_json(after / name, value)
        metadata = _metadata(after)
        metadata["files"][name] = file_sha256(after / name)
        atomic_json(after / "run.json", metadata)
        original = before
    with pytest.raises(ValueError):
        comparison.compare_snapshots(original, after)


def test_prepared_group_caption_dependency_is_not_invented_or_followed(selected):
    config, groups, captions, _ = selected
    prepared, _ = prepare_groups(config, groups, captions_run=captions)
    captions.rename(captions.with_name("offline-captions"))
    contexts = _contexts(prepared, prepared)
    assert contexts["model"]["status"] == "unavailable"
    assert contexts["caption_rules"]["status"] == "unavailable"


def test_source_offline_new_receipt_rederives_from_archives_and_preserves_inputs(
    selected, monkeypatch
):
    config, groups, captions, exported = selected
    before_files = {
        path: _files(path) for path in (config.source, config.reviews, groups, captions, exported)
    }
    report, result = comparison.publish_comparison(
        exported, exported, output_root=config.runs / "comparisons"
    )
    assert all(_files(path) == files for path, files in before_files.items())
    config.source.rename(config.source.with_name("offline-source"))
    groups.rename(groups.with_name("offline-groups"))
    exported.rename(exported.with_name("offline-export"))
    captions.rename(captions.with_name("offline-captions"))
    monkeypatch.setattr(
        comparison, "_snapshot", lambda *a: pytest.fail("Replay opened original snapshot")
    )
    assert comparison.read_comparison(report) == result


@pytest.mark.parametrize("change", ["normalized", "result", "bool_count", "manifest", "raw_model"])
def test_outer_rehashing_cannot_hide_contradictory_recorded_context(selected, change):
    config, _, _, exported = selected
    report, _ = comparison.publish_comparison(
        exported, exported, output_root=config.runs / "comparisons"
    )
    if change == "normalized":
        name = "before-snapshot.json"
        value = json.loads((report / name).read_bytes())
        value["provenance"]["model"]["value"]["repo"] = "invented/model"
    elif change in {"result", "bool_count"}:
        name = "comparison.json"
        value = json.loads((report / name).read_bytes())
        if change == "result":
            value["provenance"]["contexts"]["model"]["status"] = "changed"
        else:
            value["provenance"]["contexts"]["source_occurrences"]["before"]["value"][
                "occurrences"
            ] = True
    elif change == "manifest":
        name = "before-snapshot.json"
        value = json.loads((report / name).read_bytes())
        value["support_manifest"]["manifest.jsonl"] = "0" * 64
    else:
        name = "before-input/provenance/captions-run.json"
        value = json.loads((report / name).read_bytes())
        value["model"]["repo"] = "invented/model"
    _archive_write(report, name, value)
    with pytest.raises(ValueError):
        comparison.read_comparison(report)


def test_legacy_five_artifact_receipt_retains_exact_original_result(selected):
    config, groups, _, _ = selected
    captured = comparison._snapshot(groups)
    legacy_snapshot = {
        key: value
        for key, value in captured.snapshot.items()
        if key not in {"provenance", "support_manifest"}
    }
    expected = comparison._compare(legacy_snapshot, legacy_snapshot)
    report = config.runs / "legacy-comparison"
    report.mkdir()
    atomic_json(report / "comparison.json", expected)
    for side in ("before", "after"):
        atomic_json(report / f"{side}-snapshot.json", legacy_snapshot)
        (report / f"{side}-run.json").write_bytes(captured.metadata_raw)
    atomic_json(
        report / "run.json",
        {
            "schema_version": 1,
            "stage": "snapshot_comparison",
            "status": "completed",
            "source": expected["source"],
            "inputs": expected["inputs"],
            "files": {path.name: file_sha256(path) for path in report.iterdir()},
        },
    )
    assert comparison.read_comparison(report) == expected
    assert "provenance" not in expected and expected["schema_version"] == 1


@pytest.mark.parametrize("action", ["compare", "publish"])
def test_both_inputs_are_fenced_after_projection(selected, monkeypatch, action):
    config, groups, _, _ = selected
    original = comparison._compare_captured

    def drift(*args):
        result = original(*args)
        (groups / "run.json").write_bytes((groups / "run.json").read_bytes() + b"\n")
        return result

    monkeypatch.setattr(comparison, "_compare_captured", drift)
    with pytest.raises(ValueError, match="changed during capture"):
        if action == "compare":
            comparison.compare_snapshots(groups, groups)
        else:
            comparison.publish_comparison(groups, groups, output_root=config.runs / "comparisons")
    assert not [
        path
        for path in (config.runs / "comparisons").glob("*-comparison-*")
        if not path.name.startswith(".pending-")
    ]


def test_metadata_only_rules_do_not_fabricate_vocabulary_or_mask_label_aware_errors():
    rules = CaptionConfig(drop_tags=["not-in-vocabulary"])
    metadata = generated_caption_metadata(rules=rules)
    assert resolve_saved_caption_rule_metadata(metadata).rules.drop_tags == ("not-in-vocabulary",)
    with pytest.raises(ValueError, match="unknown raw tags"):
        resolve_saved_caption_rules(metadata, [Label(0, "known", 0)])
    metadata.pop("default_general_threshold")
    with pytest.raises(ValueError, match="unknown raw tags"):
        resolve_saved_caption_rules(metadata, [Label(0, "known", 0)])
    with pytest.raises(SavedCaptionRulesUnavailable) as error:
        resolve_saved_caption_rule_metadata(metadata)
    assert error.value.missing_fields == ("default_general_threshold",)


def test_metadata_comparison_imports_and_existing_export_verification_need_no_ml_extras(selected):
    _, groups, _, exported = selected
    code = """
import importlib.abc,sys
class Block(importlib.abc.MetaPathFinder):
 def find_spec(self,fullname,*args):
  if fullname.split('.')[0] in {'numpy','onnx','onnxruntime','huggingface_hub'}:
   raise AssertionError(fullname)
sys.meta_path.insert(0,Block())
from pathlib import Path
from image_dataset_train.snapshot_comparison import compare_snapshots
from image_dataset_train.saved_caption_rules import resolve_saved_caption_rule_metadata
for path in sys.argv[1:]:
 result=compare_snapshots(Path(path),Path(path)); assert result['schema_version']==2
print('base imports passed')
"""
    result = subprocess.run(
        [sys.executable, "-X", "utf8", "-c", code, str(groups), str(exported)],
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert "base imports passed" in result.stdout


def test_unavailable_and_inapplicable_statuses_do_not_imply_equality():
    names = (
        "source_occurrences",
        "source_contents",
        "review_revision",
        "review_records",
        "model",
        "inference_runtime",
        "caption_rules",
        "publisher_implementation",
    )
    left = {
        name: {
            "availability": "unavailable",
            "value": {},
            "reason": "missing",
            "missing_fields": ["x"],
            "evidence": [],
        }
        for name in names
    }
    right = deepcopy(left)
    assert all(
        row["status"] == "unavailable"
        for row in compare_provenance(left, right)["contexts"].values()
    )
    right["model"]["availability"] = "inapplicable"
    assert compare_provenance(left, right)["contexts"]["model"]["status"] == "unavailable"


@pytest.mark.parametrize(
    "target", ["selected", "groups", "captions", "locator_number", "locator_bool", "locator_empty"]
)
def test_new_captures_reject_malformed_run_envelopes_and_caption_locators(selected, target):
    captured = comparison._snapshot(selected[3])
    meta = json.loads(captured.metadata_raw)
    artifacts = dict(captured.artifacts)
    if target == "selected":
        meta["schema_version"] = True
    elif target.startswith("locator"):
        meta["caption_run"] = {"locator_number": 7, "locator_bool": True, "locator_empty": ""}[
            target
        ]
    else:
        name = f"provenance/{target}-run.json"
        value = json.loads(artifacts[name])
        value["schema_version"] = True
        artifacts[name] = json.dumps(value).encode()
        meta["files"][name] = hashlib.sha256(artifacts[name]).hexdigest()
    with pytest.raises(ValueError):
        comparison._from_capture(captured.directory, json.dumps(meta).encode(), artifacts)


@pytest.mark.parametrize(
    "name",
    [
        "run.json",
        "manifest.jsonl",
        "splits.json",
        "provenance/groups-run.json",
        "provenance/groups.jsonl",
        "provenance/reviews.json",
        "provenance/summary.json",
        "provenance/captions-run.json",
        "provenance/captions-manifest.jsonl",
    ],
)
def test_all_new_captured_json_and_jsonl_reject_duplicate_keys(selected, name):
    captured = comparison._snapshot(selected[3])
    meta = json.loads(captured.metadata_raw)
    artifacts = dict(captured.artifacts)
    raw = captured.metadata_raw if name == "run.json" else artifacts[name]
    altered = raw.replace(b"{", b'{"duplicate":1,"duplicate":2,', 1)
    if name == "run.json":
        metadata_raw = altered
    else:
        artifacts[name] = altered
        meta["files"][name] = hashlib.sha256(altered).hexdigest()
        metadata_raw = json.dumps(meta).encode()
    with pytest.raises(ValueError, match="Duplicate"):
        comparison._from_capture(captured.directory, metadata_raw, artifacts)


@pytest.mark.parametrize("digest", ["z" * 64, "A" * 64])
def test_recorded_source_content_identity_requires_lowercase_sha256(selected, digest):
    captured = comparison._snapshot(selected[1])
    artifacts = dict(captured.artifacts)
    meta = json.loads(captured.metadata_raw)
    groups = [json.loads(line) for line in artifacts["groups.jsonl"].splitlines()]
    groups[0]["members"][0]["sha256"] = digest
    groups[0]["group_id"] = group_identity(
        sorted([member["source_path"], member["sha256"]] for member in groups[0]["members"])
    )
    artifacts["groups.jsonl"] = b"\n".join(json.dumps(group).encode() for group in groups)
    meta["files"]["groups.jsonl"] = hashlib.sha256(artifacts["groups.jsonl"]).hexdigest()
    with pytest.raises(ValueError, match="lowercase SHA-256"):
        comparison._from_capture(captured.directory, json.dumps(meta).encode(), artifacts)


def test_new_receipt_envelope_rejects_duplicate_keys(selected):
    config, groups, _, _ = selected
    receipt, _ = comparison.publish_comparison(
        groups, groups, output_root=config.runs / "comparisons"
    )
    path = receipt / "run.json"
    path.write_bytes(path.read_bytes().replace(b"{", b'{"duplicate":1,"duplicate":2,', 1))
    with pytest.raises(ValueError, match="Duplicate"):
        comparison.read_comparison(receipt)


def test_export_verification_uses_captured_metadata_during_a_b_a_change(selected, monkeypatch):
    exported = selected[3]
    path = exported / "run.json"
    initial = path.read_bytes()
    original = comparison._verify_export
    seen = []

    def verify(directory, captured):
        changed = json.loads(initial)
        changed["source"] = str(directory / "invented-source")
        changed["files"]["manifest.jsonl"] = "0" * 64
        atomic_json(path, changed)
        try:
            assert captured == json.loads(initial)
            seen.append(captured["source"])
            return original(directory, captured)
        finally:
            path.write_bytes(initial)

    monkeypatch.setattr(comparison, "_verify_export", verify)
    result = comparison.compare_snapshots(exported, exported)
    assert len(seen) == 2 and not result["changed"]
    assert path.read_bytes() == initial
