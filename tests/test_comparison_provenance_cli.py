"""Context explanations preserve NF06 occurrence semantics and exact JSON results."""

import copy
import json
import os
from pathlib import Path

import pytest
from comparison_fixture import (
    generated_caption_metadata,
    make_caption_run,
    make_comparison_fixture,
)
from PIL import Image

import image_dataset_train.snapshot_comparison_cli as comparison_cli
from image_dataset_train.cli import main
from image_dataset_train.config import CaptionConfig
from image_dataset_train.exporting import export_dataset
from image_dataset_train.inventory import file_sha256
from image_dataset_train.model_bundle import fingerprint
from image_dataset_train.reviews import publish_groups, review_image
from image_dataset_train.runs import run_scan
from image_dataset_train.similarity import propose_similar
from image_dataset_train.snapshot_comparison import _compare, compare_snapshots, read_comparison


@pytest.fixture
def generated(tmp_path):
    return make_comparison_fixture(tmp_path / "generated")


def _tree(root):
    if not root.exists():
        return None
    return {
        path.relative_to(root).as_posix(): path.read_bytes() if path.is_file() else None
        for path in root.rglob("*")
    }


def _offline(path, root):
    target = path.with_name(path.name + "-offline")
    assert path.resolve().is_relative_to(root.resolve())
    assert target.absolute().is_relative_to(root.resolve())
    path.rename(target)
    return target


def _args(before, after):
    return ["snapshot-compare", "--before", str(before), "--after", str(after)]


def _observation(value, *, availability="available", missing=()):
    return {
        "availability": availability,
        "value": value,
        "reason": "Captured fixture evidence" if availability == "available" else "Not recorded",
        "missing_fields": list(missing),
        "evidence": [{"artifact": "run.json", "sha256": "a" * 64}],
    }


def _presentation(tmp_path):
    def snapshot(name):
        return {
            "kind": "export",
            "source": str(tmp_path / "source"),
            "input": {"run": str(tmp_path / name), "run_sha256": name[0] * 64},
            "members": [],
        }

    result = _compare(snapshot("before"), snapshot("after"))
    values = {
        "source_occurrences": (
            "Selected source occurrences",
            {"occurrences": 0, "membership_sha256": "a" * 64},
        ),
        "source_contents": (
            "Selected source contents",
            {"unique_contents": 0, "contents_sha256": "b" * 64},
        ),
        "review_revision": ("Saved review revision", {"revision": 7}),
        "review_records": (
            "Saved review records",
            {"images": 2, "pairs": 1, "records_sha256": "c" * 64},
        ),
        "model": (
            "Selected caption model",
            {"repo": "fixture/model", "revision": "d" * 40, "artifact_id": "e" * 64},
        ),
        "inference_runtime": (
            "Recorded inference context",
            {
                "preprocessing": "fixture-preprocess-v1",
                "requested_device": "cpu",
                "batch_size": 4,
                "provider_fallback": None,
                "runtime": {
                    "providers": ["CPUExecutionProvider"],
                    "onnxruntime": "1.2.3",
                    "provider_options": {
                        "CPUExecutionProvider": {"arena_extend_strategy": "next_power_of_two"}
                    },
                },
            },
        ),
        "caption_rules": (
            "Saved caption rules",
            {
                "caption_version": "fixture-v1",
                "default_general_threshold": 0.35,
                "caption_rules_sha256": "f" * 64,
                "caption_rules": {"max_tags": 20, "general_threshold": None},
            },
        ),
        "publisher_implementation": (
            "Snapshot publisher implementation",
            {
                "version": "0.34.0",
                "payload_sha256": "1" * 64,
            },
        ),
    }
    result["schema_version"] = 2
    result["provenance"] = {
        "schema_version": 1,
        "source_revalidated": False,
        "contexts": {
            name: {
                "label": label,
                "scope": "All frozen records, including nonmembers and stale records.",
                "status": "equal",
                "reason": "Both sides record the same semantic context.",
                "before": _observation(value),
                "after": _observation(copy.deepcopy(value)),
            }
            for name, (label, value) in values.items()
        },
    }
    return result


def test_human_context_rows_preserve_exact_inputs_and_occurrence_scope(tmp_path, capsys):
    result = _presentation(tmp_path)
    before = copy.deepcopy(result)
    comparison_cli._print_comparison(result)
    output = capsys.readouterr().out
    assert "export; no changes to occurrence records" in output
    for side in ("before", "after"):
        assert result["inputs"][side]["run"] in output
        assert result["inputs"][side]["run_sha256"] in output
    assert "Occurrences: 0 -> 0; unique contents: 0 -> 0" in output
    assert "Frozen processing context (independent of occurrence-record changes)" in output
    for context in result["provenance"]["contexts"].values():
        assert f"{context['label']}: equal. {context['reason']}" in output
    assert "All frozen records, including nonmembers and stale records." in output
    assert "Original source media were not revalidated" in output
    assert result == before


@pytest.mark.parametrize("field", ["batch_size", "provider_options", "caption_rules", "revision"])
def test_context_only_changes_show_bounded_field_deltas_without_occurrence_changes(
    tmp_path, capsys, field
):
    result = _presentation(tmp_path)
    name = {
        "batch_size": "inference_runtime",
        "provider_options": "inference_runtime",
        "caption_rules": "caption_rules",
        "revision": "review_revision",
    }[field]
    context = result["provenance"]["contexts"][name]
    context.update(
        status="changed", reason="Recorded context differs; occurrence counters are independent."
    )
    value = context["after"]["value"]
    if field == "batch_size":
        value["batch_size"] = 8
    elif field == "provider_options":
        value["runtime"]["provider_options"]["CPUExecutionProvider"]["arena_extend_strategy"] = (
            "same_as_requested"
        )
    elif field == "caption_rules":
        value["caption_rules"]["max_tags"] = 30
    else:
        value["revision"] = 8
    comparison_cli._print_comparison(result)
    output = capsys.readouterr().out
    assert result["changed"] is False
    assert "no changes to occurrence records" in output
    assert f"{context['label']}: changed." in output
    assert "Changed fields:" in output and field in output
    section = output.split(f"{context['label']}: changed.", 1)[1].split("\n  ", 1)[0]
    assert "Both:" not in section
    assert "    Before:" in output and "    After:" in output
    assert "Comparable: yes" not in output and "equivalent processing" not in output


@pytest.mark.parametrize("available_side", ["before", "after", "neither"])
def test_missing_context_stays_unavailable_with_per_side_missing_fields(
    tmp_path, capsys, available_side
):
    result = _presentation(tmp_path)
    context = result["provenance"]["contexts"]["model"]
    context.update(status="unavailable", reason="The selected caption metadata is incomplete.")
    for side in ("before", "after"):
        if side != available_side:
            context[side] = _observation(
                {"repo": "fixture/model"},
                availability="unavailable",
                missing=("model.revision", "model.files"),
            )
    comparison_cli._print_comparison(result)
    output = capsys.readouterr().out
    assert "Selected caption model: unavailable." in output
    assert "unavailable; partial:" in output
    assert 'missing: "model.revision", "model.files"' in output
    assert 'reason: "Not recorded"' in output
    assert "Selected caption model: equal" not in output
    assert "Selected caption model: changed" not in output


def test_explicit_dependency_appearance_is_changed_not_unavailable(tmp_path, capsys):
    result = _presentation(tmp_path)
    context = result["provenance"]["contexts"]["model"]
    context.update(status="changed", reason="An explicit selected dependency appeared.")
    context["before"] = _observation(None, availability="inapplicable")
    comparison_cli._print_comparison(result)
    output = capsys.readouterr().out
    assert "Selected caption model: changed. An explicit selected dependency appeared." in output
    assert "Before: inapplicable" in output and 'After: "fixture/model"' in output
    assert result["changed"] is False


def test_unsupported_context_shows_per_side_reason_without_missing_fields(tmp_path, capsys):
    result = _presentation(tmp_path)
    context = result["provenance"]["contexts"]["model"]
    context.update(status="unavailable", reason="Selected metadata cannot be compared.")
    for side, reason in (
        ("before", "Unsupported model schema 99"),
        ("after", "Unsupported model family: generated\u202e\x85\n" + "x" * 300),
    ):
        context[side] = _observation(None, availability="unavailable")
        context[side]["reason"] = reason
    comparison_cli._print_comparison(result)
    output = capsys.readouterr().out
    assert 'Before: unavailable; reason: "Unsupported model schema 99"' in output
    assert 'After: unavailable; reason: "Unsupported model family: generated' in output
    assert r"\u202e\u0085\n" in output
    assert "\u202e" not in output and "\x85" not in output
    assert "x" * 180 not in output
    assert "missing:" not in output


def test_groups_show_inapplicable_context_without_inventing_equality(tmp_path, capsys):
    result = _presentation(tmp_path)
    result["kind"] = "groups"
    result["availability"]["effective_captions"] = False
    for name in ("model", "inference_runtime", "caption_rules"):
        context = result["provenance"]["contexts"][name]
        context.update(status="inapplicable", reason="This group snapshot selects no caption run.")
        context["before"] = context["after"] = _observation(None, availability="inapplicable")
    comparison_cli._print_comparison(result)
    output = capsys.readouterr().out
    assert "Group captions compare saved overrides" in output
    for label in ("Selected caption model", "Recorded inference context", "Saved caption rules"):
        assert label + ": inapplicable." in output
        assert label + ": equal" not in output


@pytest.mark.parametrize("future", [False, True])
def test_historical_or_unsupported_context_is_never_enriched(tmp_path, capsys, monkeypatch, future):
    result = _presentation(tmp_path)
    if future:
        result["provenance"]["schema_version"] = 99
    else:
        result.pop("provenance")
        result["schema_version"] = 1
    before = copy.deepcopy(result)
    monkeypatch.setattr(
        comparison_cli, "load_config", lambda *args: pytest.fail("No current config")
    )
    comparison_cli._print_comparison(result)
    output = capsys.readouterr().out
    assert "Processing provenance: unavailable" in output
    assert ("unsupported" if future else "not recorded") in output
    assert "Selected caption model:" not in output
    assert result == before


def test_json_is_exact_service_result_with_no_human_summary_or_invented_verdict(
    tmp_path, capsys, monkeypatch
):
    result = _presentation(tmp_path)
    monkeypatch.setattr(comparison_cli, "compare_snapshots", lambda *_: copy.deepcopy(result))
    monkeypatch.setattr(
        comparison_cli, "_print_comparison", lambda *_: pytest.fail("JSON must stay pure")
    )
    assert (
        main(
            [
                "snapshot-compare",
                "--before",
                str(tmp_path / "before"),
                "--after",
                str(tmp_path / "after"),
                "--json",
            ]
        )
        == 0
    )
    captured = capsys.readouterr()
    assert captured.err == ""
    assert json.loads(captured.out) == result
    assert "comparable" not in json.loads(captured.out)


def test_large_rules_and_provider_values_are_bounded_and_control_characters_escaped(
    tmp_path, capsys
):
    result = _presentation(tmp_path)
    runtime = result["provenance"]["contexts"]["inference_runtime"]
    runtime["after"]["value"]["runtime"]["provider_options"] = {
        f"provider-{index}": {"large": "do-not-dump-" * 1000} for index in range(20)
    }
    runtime.update(status="changed", reason="Recorded provider options differ.")
    model = result["provenance"]["contexts"]["model"]
    model["before"]["value"]["repo"] = model["after"]["value"]["repo"] = (
        "unsafe\x1b[31m\n\u0085\u202e\ud800例" + "x" * 500
    )
    runtime["after"]["value"]["runtime"]["providers"] = ["CPU\u0085\u202e\ud800例"]
    rules = result["provenance"]["contexts"]["caption_rules"]
    rules["status"] = "unavailable"
    for side in ("before", "after"):
        rules[side]["availability"] = "unavailable"
        rules[side]["value"]["caption_version"] = "unsupported-fixture-engine"
        rules[side]["value"]["caption_rules"]["general_threshold"] = "rule\u202e\n" + "x" * 1000
    comparison_cli._print_comparison(result)
    output = capsys.readouterr().out
    assert "\x1b" not in output and "unsafe\\u001b[31m\\n" in output
    assert all(character not in output for character in ("\u0085", "\u202e", "\ud800"))
    assert "CPU\\u0085\\u202e\\ud800例" in output
    assert 'rule override "rule\\u202e\\n' in output
    assert "do-not-dump-" not in output
    assert "(more in --json)" in output
    assert max(map(len, output.splitlines())) < 800


def test_windows_input_paths_keep_literal_backslashes_but_escape_controls(tmp_path, capsys):
    result = _presentation(tmp_path)
    result["inputs"]["before"]["run"] = "C:\\datasets\\old run\\例"
    result["inputs"]["after"]["run"] = "C:\\datasets\\new\nline\t\x1b[31m\u202e"
    comparison_cli._print_comparison(result)
    output = capsys.readouterr().out
    assert "Before: C:\\datasets\\old run\\例\n" in output
    assert "After: C:\\datasets\\new\\nline\\t\\u001b[31m\\u202e\n" in output
    assert "C:\\\\datasets" not in output
    assert "\x1b" not in output and "\u202e" not in output


@pytest.mark.parametrize(
    "rules,default,available,effective,override",
    [
        ({"general_threshold": None}, 0.35, True, "0.35", "none"),
        ({"general_threshold": 0.4}, 0.35, True, "0.4", "0.4"),
        ({"general_threshold": 0}, 0.35, True, "0", "0"),
        (None, 0.35, False, "not established", "not recorded"),
        ({"general_threshold": None}, None, False, "not established", "none"),
        ({"general_threshold": 0.4}, 0.35, False, "not established", "0.4"),
    ],
)
def test_caption_threshold_summary_distinguishes_override_default_and_missing_evidence(
    tmp_path, capsys, rules, default, available, effective, override
):
    result = _presentation(tmp_path)
    context = result["provenance"]["contexts"]["caption_rules"]
    value = {"caption_version": "wd-caption-v2" if available else "unsupported-fixture-engine"}
    if rules is not None:
        value["caption_rules"] = rules
    if default is not None:
        value["default_general_threshold"] = default
    availability = "available" if available else "unavailable"
    context.update(status="equal" if available else "unavailable")
    context["before"] = context["after"] = _observation(value, availability=availability)
    comparison_cli._print_comparison(result)
    output = capsys.readouterr().out
    assert f"effective general threshold {effective}; rule override {override};" in output
    assert f"saved default {default if default is not None else 'not recorded'};" in output


def test_real_rule_override_change_shows_effective_threshold_and_unchanged_default(
    generated, capsys
):
    config, groups, _, before = generated
    metadata = generated_caption_metadata(
        rules=CaptionConfig(general_threshold=0.4), threshold=0.35
    )
    captions = make_caption_run(config, groups, metadata=metadata)
    after, _ = export_dataset(config, groups, captions_run=captions)
    assert main([*_args(before, after), "--json"]) == 0
    result = json.loads(capsys.readouterr().out)
    assert result["changed"] is False
    assert result["provenance"]["contexts"]["caption_rules"]["status"] == "changed"
    assert main(_args(before, after)) == 0
    output = capsys.readouterr().out
    assert "effective general threshold 0.35; rule override none; saved default 0.35;" in output
    assert "effective general threshold 0.4; rule override 0.4; saved default 0.35;" in output


@pytest.mark.parametrize("kind", ["groups", "export"])
def test_real_cli_is_config_free_offline_and_preserves_all_input_roots(
    generated, tmp_path, monkeypatch, capsys, kind
):
    config, groups, _, exported = generated
    selected = groups if kind == "groups" else exported
    _offline(config.source, tmp_path)
    cwd = tmp_path / "no-config"
    cwd.mkdir()
    protected = (tmp_path / "generated", cwd, Path(os.environ["TRAINIME_HOME"]))
    before = {path: _tree(path) for path in protected}
    monkeypatch.chdir(cwd)
    monkeypatch.setattr(comparison_cli, "load_config", lambda *_: pytest.fail("No current config"))
    assert main([*_args(selected, selected), "--json"]) == 0
    captured = capsys.readouterr()
    assert captured.err == ""
    result = json.loads(captured.out)
    assert result == compare_snapshots(selected, selected)
    assert result["schema_version"] == 2 and result["changed"] is False
    assert result["summary"]["before_occurrences"] == 3
    contexts = result["provenance"]["contexts"]
    for name in ("model", "inference_runtime", "caption_rules"):
        assert contexts[name]["status"] == ("inapplicable" if kind == "groups" else "equal")
    assert result["provenance"]["source_revalidated"] is False
    assert {path: _tree(path) for path in protected} == before


@pytest.mark.parametrize("changed_context", ["model", "inference_runtime", "caption_rules"])
def test_real_selected_context_can_change_with_identical_occurrence_records(
    generated, capsys, changed_context
):
    config, groups, _, before = generated
    metadata = generated_caption_metadata(
        threshold=0.6 if changed_context == "caption_rules" else 0.35
    )
    if changed_context == "model":
        metadata["model"]["revision"] = "b" * 40
        metadata["model"]["artifact_id"] = fingerprint(
            {key: metadata["model"][key] for key in ("repo", "revision", "files")}
        )
        metadata["cache_namespace"] = fingerprint(
            {
                "artifact_id": metadata["model"]["artifact_id"],
                "preprocessing": metadata["preprocessing"],
                "runtime": metadata["runtime"],
            }
        )
    if changed_context == "inference_runtime":
        metadata["batch_size"] = 8
    captions = make_caption_run(config, groups, metadata=metadata)
    after, _ = export_dataset(config, groups, captions_run=captions)
    protected = {path: _tree(path) for path in (config.source, config.reviews, before, after)}
    assert main([*_args(before, after), "--json"]) == 0
    result = json.loads(capsys.readouterr().out)
    assert result["changed"] is False and all(not changes for changes in result["changes"].values())
    assert result["provenance"]["contexts"][changed_context]["status"] == "changed"
    assert main(_args(before, after)) == 0
    output = capsys.readouterr().out
    label = result["provenance"]["contexts"][changed_context]["label"]
    assert "no changes to occurrence records" in output and label + ": changed." in output
    assert "Changed fields:" in output
    assert {path: _tree(path) for path in protected} == protected


def test_fresh_run_ids_do_not_change_equal_semantic_context(generated, capsys):
    config, groups, first_captions, before = generated
    second_captions = make_caption_run(config, groups)
    after, _ = export_dataset(config, groups, captions_run=second_captions)
    assert first_captions != second_captions and before != after
    assert main([*_args(before, after), "--json"]) == 0
    result = json.loads(capsys.readouterr().out)
    assert result["inputs"]["before"]["run_sha256"] != result["inputs"]["after"]["run_sha256"]
    assert result["changed"] is False
    assert {context["status"] for context in result["provenance"]["contexts"].values()} == {"equal"}


def test_saved_review_revision_changes_without_changing_final_records(generated, capsys):
    config, before, _, _ = generated
    metadata = json.loads((before / "run.json").read_text(encoding="utf-8"))
    similarity = Path(metadata["similarity_run"])
    first = review_image(
        config, similarity, "a.png", decision="include", reason="Temporary generated audit"
    )
    second = review_image(
        config, similarity, "a.png", decision="include", reason="Generated fixture"
    )
    assert second["revision"] == first["revision"] + 1
    after, _ = publish_groups(config, similarity)
    assert main([*_args(before, after), "--json"]) == 0
    result = json.loads(capsys.readouterr().out)
    assert result["changed"] is False
    contexts = result["provenance"]["contexts"]
    assert contexts["review_revision"]["status"] == "changed"
    assert contexts["review_records"]["status"] == "equal"
    assert main(_args(before, after)) == 0
    output = capsys.readouterr().out
    assert "Saved review revision: changed" in output
    assert "Saved review records: equal" in output


def test_missing_archived_caption_context_is_unavailable_even_with_current_defaults(
    generated, capsys, monkeypatch
):
    config, groups, _, _ = generated
    captions = make_caption_run(config, groups, metadata={})
    output, _ = export_dataset(config, groups, captions_run=captions)
    monkeypatch.setattr(
        comparison_cli, "load_config", lambda *_: pytest.fail("No current defaults")
    )
    assert main([*_args(output, output), "--json"]) == 0
    result = json.loads(capsys.readouterr().out)
    for name in ("model", "inference_runtime", "caption_rules"):
        assert result["provenance"]["contexts"][name]["status"] == "unavailable"
    assert main(_args(output, output)) == 0
    human = capsys.readouterr().out
    assert "Selected caption model: unavailable" in human
    assert "Recorded inference context: unavailable" in human
    assert "Saved caption rules: unavailable" in human


@pytest.mark.parametrize("configured", [False, True])
def test_real_publication_retains_exact_json_and_offline_receipt_replay(
    generated, tmp_path, capsys, configured
):
    config, groups, captions, exported = generated
    protected = _tree(tmp_path / "generated")
    root = tmp_path / "comparisons"
    if configured:
        configuration = tmp_path / "selected.toml"
        configuration.write_text(
            "schema_version = 1\n[paths]\n"
            f'source = "{config.source.as_posix()}"\n'
            f'runs = "{root.as_posix()}"\n',
            encoding="utf-8",
        )
        arguments = ["--publish", "--config", str(configuration)]
    else:
        arguments = ["--output", str(root)]
    assert main([*_args(exported, exported), *arguments, "--json"]) == 0
    result = json.loads(capsys.readouterr().out)
    receipt = Path(result.pop("report"))
    assert receipt.parent == root and read_comparison(receipt) == result
    assert _tree(tmp_path / "generated") == protected
    for path in (config.source, groups, captions, exported):
        _offline(path, tmp_path)
    before = _tree(tmp_path)
    assert read_comparison(receipt) == result
    assert _tree(tmp_path) == before


def test_equal_occurrence_totals_do_not_hide_changed_recorded_source_bytes(generated, capsys):
    config, before, _, _ = generated
    original = file_sha256(config.source / "a.png")
    Image.new("RGB", (96, 128), "blue").save(config.source / "a.png")
    assert file_sha256(config.source / "a.png") != original
    inventory, _ = run_scan(config)
    similarity, _ = propose_similar(config, inventory, max_distance=64)
    after, _ = publish_groups(config, similarity)
    protected = {path: _tree(path) for path in (config.source, config.reviews, before, after)}
    assert main([*_args(before, after), "--json"]) == 0
    result = json.loads(capsys.readouterr().out)
    summary = result["summary"]
    assert summary["before_occurrences"] == summary["after_occurrences"] == 3
    assert summary["changed_content"] == summary["added"] == summary["removed"] == 1
    assert result["provenance"]["contexts"]["source_occurrences"]["status"] == "changed"
    assert result["provenance"]["contexts"]["source_contents"]["status"] == "changed"
    assert main(_args(before, after)) == 0
    human = capsys.readouterr().out
    assert "changes found in occurrence records" in human
    assert "Occurrences: 3 -> 3" in human
    assert "Added: 1; removed: 1; changed source content: 1" in human
    assert {path: _tree(path) for path in protected} == protected
