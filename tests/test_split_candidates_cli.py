"""Exact CLI preview/selection, independent publication and preserved job evidence."""

import builtins
import hashlib
import json
from dataclasses import replace
from pathlib import Path

import pytest
from filelock import FileLock
from test_exports import reviewed as reviewed
from test_preparation import collection as collection
from test_preparation import run as prepare

from image_dataset_train import bootstrap, exporting
from image_dataset_train.cli import build_parser, main
from image_dataset_train.exporting import verify_export
from image_dataset_train.preparation import _write_config, read_preparation_job
from image_dataset_train.reviews import publish_groups, review_image


def snapshot(root):
    return {
        path.relative_to(root).as_posix(): path.read_bytes()
        for path in root.rglob("*")
        if path.is_file()
    }


def invoke(args, capsys, *, expected=0, entry=main):
    assert entry([*args, "--json"]) == expected
    captured = capsys.readouterr()
    return json.loads(captured.out), captured.err


@pytest.fixture
def manual(reviewed, tmp_path, monkeypatch):
    config, groups, _ = reviewed
    similarity = Path(json.loads((groups / "run.json").read_text())["similarity_run"])
    review_image(config, similarity, "c.png", caption="reviewed caption", reason="CLI fixture")
    groups, _ = publish_groups(config, similarity)
    path = tmp_path / "settings [日本語] ' exact.toml"
    _write_config(path, config)
    monkeypatch.setenv("TRAINIME_HOME", str(tmp_path / "app-home"))
    return config, groups, path


def manual_args(manual):
    _, groups, config_path = manual
    return ["split-preview", "--groups", str(groups), "--config", str(config_path)]


def saved_preview(manual, tmp_path, capsys):
    return invoke(
        [
            *manual_args(manual),
            "--candidate",
            "7",
            "4",
            "3",
            "--output",
            str(tmp_path / "preview 日本語.json"),
        ],
        capsys,
    )[0]


def chosen_args(view, *, index=1):
    command = view["next_commands"][index]["argv"]
    assert command[0] == "dataset"
    return [value for value in command[1:] if value != "--json"]


@pytest.mark.parametrize("entry", [main, bootstrap.dataset_main])
def test_manual_preview_reads_no_source_payload_and_writes_nothing(
    manual, tmp_path, monkeypatch, capsys, entry
):
    config, _, _ = manual
    before = snapshot(tmp_path)
    original_open = Path.open

    def metadata_only(path, *args, **kwargs):
        if path.is_relative_to(config.source):
            raise AssertionError("Preview attempted to open source media or sidecars")
        return original_open(path, *args, **kwargs)

    with monkeypatch.context() as patch:
        patch.setattr(Path, "open", metadata_only)
        value, stderr = invoke(manual_args(manual), capsys, entry=entry)
    assert value["read_only"] is True and value["artifact"] is None
    assert value["next_commands"] == [] and stderr == ""
    assert value["preview"]["source_revalidated"] is False
    assert value["preview"]["human_accepted"] is False
    assert snapshot(tmp_path) == before


def test_preview_order_defaults_and_duplicate_requests_are_deterministic(manual, capsys):
    args = manual_args(manual)
    first, _ = invoke([*args, "--candidate", "9", "4", "3", "--candidate", "-7", "8", "2"], capsys)
    second, _ = invoke(
        [
            *args,
            "--candidate",
            "-7",
            "8",
            "2",
            "--candidate",
            "9",
            "4",
            "3",
            "--candidate",
            "9",
            "4",
            "3",
        ],
        capsys,
    )
    assert first == second
    candidates = first["preview"]["candidates"]
    assert len(candidates) == 3 and candidates[0]["is_default"]
    assert [item["export_settings"]["seed"] for item in candidates[1:]] == [-7, 9]
    assert all(not item["is_default"] for item in candidates[1:])
    assert not {"winner", "best", "recommended"} & first["preview"].keys()


@pytest.mark.parametrize("spec", [(1, 0, 1), (1, 33, 1), (1, 1, 0), (1, 1, 65)])
def test_invalid_budget_is_structured_and_has_no_operational_writes(manual, tmp_path, capsys, spec):
    before = snapshot(tmp_path)
    value, stderr = invoke(
        [*manual_args(manual), "--candidate", *map(str, spec)], capsys, expected=2
    )
    assert value["status"] == "failed" and value["error"]["type"] == "ValueError"
    assert stderr == "" and snapshot(tmp_path) == before


def test_too_many_candidates_are_rejected_without_publishing(manual, tmp_path, capsys):
    args = manual_args(manual)
    for seed in range(8):
        args += ["--candidate", str(seed), "1", "1"]
    before = snapshot(tmp_path)
    value, _ = invoke(args, capsys, expected=2)
    assert value["status"] == "failed" and snapshot(tmp_path) == before


def test_saved_preview_bytes_commands_and_no_clobber(manual, tmp_path, capsys):
    view = saved_preview(manual, tmp_path, capsys)
    artifact, preview = view["artifact"], view["preview"]
    raw = Path(artifact["path"]).read_bytes()
    assert hashlib.sha256(raw).hexdigest() == artifact["sha256"]
    assert json.loads(raw) == preview
    assert view["read_only"] is False and len(view["next_commands"]) == 2
    for candidate, command in zip(preview["candidates"], view["next_commands"], strict=True):
        parsed = build_parser().parse_args(command["argv"][1:])
        assert parsed.groups == manual[1] and parsed.config == manual[2]
        assert parsed.candidate == candidate["candidate_id"]
        assert parsed.expected_preview_sha256 == artifact["sha256"]
        assert command["powershell"] and command["posix"]
    before = snapshot(tmp_path)
    failure, _ = invoke([*manual_args(manual), "--output", artifact["path"]], capsys, expected=2)
    assert failure["status"] == "failed" and snapshot(tmp_path) == before


@pytest.mark.parametrize("location", ["source", "groups"])
def test_preview_output_refuses_protected_trees(manual, tmp_path, capsys, location):
    config, groups, _ = manual
    path = (config.source if location == "source" else groups) / "preview.json"
    before = snapshot(tmp_path)
    value, _ = invoke([*manual_args(manual), "--output", str(path)], capsys, expected=2)
    assert value["status"] == "failed" and snapshot(tmp_path) == before


@pytest.mark.parametrize("as_json", [False, True])
@pytest.mark.parametrize("interrupted", [False, True])
def test_preview_publication_failure_retains_recovery_notes_and_pending_evidence(
    manual, tmp_path, monkeypatch, capsys, as_json, interrupted
):
    from image_dataset_train import atomic_json as atomic_module

    target = tmp_path / "failed-preview.json"
    protected = {root: snapshot(root) for root in (manual[0].source, manual[1], manual[0].reviews)}

    def publication_failure(*args, **kwargs):
        if interrupted:
            raise KeyboardInterrupt()
        raise OSError("Synthetic exclusive publication failure")

    monkeypatch.setattr(atomic_module.os, "link", publication_failure)
    args = [*manual_args(manual), "--output", str(target)]
    if as_json:
        args.append("--json")
    assert main(args) == (130 if interrupted else 2)
    captured = capsys.readouterr()
    if as_json:
        value = json.loads(captured.out)
        assert value["status"] == ("cancelled" if interrupted else "failed")
        message = value["error"]["message"]
        assert captured.err == ""
    else:
        message = captured.err
        assert captured.out == ""
    pending = list(tmp_path.glob(".pending-*"))
    assert len(pending) == 1 and not target.exists()
    assert str(pending[0]) in message and "publication outcome is unconfirmed" in message
    assert "do not edit either as an independent copy" in message
    assert json.loads(pending[0].read_text(encoding="utf-8"))["kind"] == "split-candidate-preview"
    assert all(snapshot(root) == before for root, before in protected.items())


def test_selected_manual_export_consumes_exact_inspected_plan_without_search(
    manual, tmp_path, monkeypatch, capsys
):
    config, groups, _ = manual
    previous, _ = exporting.export_dataset(config, groups)
    previous_bytes, source_bytes = snapshot(previous), snapshot(config.source)
    view = saved_preview(manual, tmp_path, capsys)
    candidate = view["preview"]["candidates"][1]

    def forbid_search(*args, **kwargs):
        raise AssertionError("Selection must use the inspected assignments")

    monkeypatch.setattr(exporting, "plan_splits", forbid_search)
    result, stderr = invoke(chosen_args(view), capsys)
    output = Path(result["run"])
    assert output != previous and result["selection"]["candidate_id"] == candidate["candidate_id"]
    assert json.loads((output / "splits.json").read_text()) == candidate["split_plan"]
    assert result["human_accepted"] is False
    assert stderr == "" or "Copied" in stderr
    assert snapshot(previous) == previous_bytes and snapshot(config.source) == source_bytes
    Path(view["artifact"]["path"]).rename(tmp_path / "unavailable-preview.json")
    config.source.rename(tmp_path / "offline-source")
    assert verify_export(output)["verified"]


@pytest.mark.parametrize("change", ["bytes", "hash", "candidate", "config", "override"])
def test_stale_or_conflicting_selection_is_rejected_before_output_creation(
    manual, tmp_path, capsys, change
):
    config, _, config_path = manual
    view = saved_preview(manual, tmp_path, capsys)
    args = chosen_args(view)
    if change == "bytes":
        with Path(view["artifact"]["path"]).open("ab") as stream:
            stream.write(b"\n")
    elif change == "hash":
        args[args.index("--expected-preview-sha256") + 1] = "0" * 64
    elif change == "candidate":
        args[args.index("--candidate") + 1] = "0" * 64
    elif change == "config":
        _write_config(config_path, replace(config, export=replace(config.export, repeats=2)))
    else:
        args += ["--seed", "999"]
    before = snapshot(tmp_path)
    value, _ = invoke(args, capsys, expected=2)
    assert value["status"] == "failed" and snapshot(tmp_path) == before
    assert not config.exports.exists()


@pytest.mark.parametrize("option", ["--split-preview", "--candidate", "--expected-preview-sha256"])
def test_partial_selection_does_not_fall_back_to_normal_export(manual, tmp_path, capsys, option):
    view = saved_preview(manual, tmp_path, capsys)
    args = chosen_args(view)
    index = args.index(option)
    del args[index : index + 2]
    before = snapshot(tmp_path)
    value, _ = invoke(args, capsys, expected=2)
    assert "together" in value["error"]["message"] and snapshot(tmp_path) == before


def test_ordinary_export_remains_available_with_json(manual, capsys):
    config, groups, config_path = manual
    value, _ = invoke(["export", "--groups", str(groups), "--config", str(config_path)], capsys)
    assert Path(value["run"]).parent == config.exports
    assert "selection" not in value and verify_export(Path(value["run"]))["verified"]


def test_matching_cli_probability_override_accepts_saved_integer_zero(manual, tmp_path, capsys):
    config, _, config_path = manual
    _write_config(config_path, replace(config, export=replace(config.export, validation_ratio=0)))
    view = saved_preview(manual, tmp_path, capsys)
    value, _ = invoke([*chosen_args(view), "--validation-ratio", "0"], capsys)
    output = Path(value["run"])
    plan = json.loads((output / "splits.json").read_text(encoding="utf-8"))
    assert plan == view["preview"]["candidates"][1]["split_plan"]
    assert type(plan["validation_ratio"]) is int and plan["validation_ratio"] == 0
    assert set(plan["assignments"].values()) == {"train"}
    assert verify_export(output)["verified"]


@pytest.fixture
def prepared(collection, tmp_path, monkeypatch):
    config, workspace = collection
    monkeypatch.setenv("TRAINIME_HOME", str(tmp_path / "app-home"))
    result = prepare(config, workspace)
    return config, workspace, result


def prepared_view(prepared, tmp_path, capsys, *, save=True, extra=()):
    _, workspace, _ = prepared
    return invoke(
        [
            "split-preview",
            "--workspace",
            str(workspace),
            "--candidate",
            "7",
            "4",
            "3",
            *(["--output", str(tmp_path / "prepared-preview.json")] if save else []),
            *extra,
        ],
        capsys,
    )[0]


def test_workspace_preview_uses_saved_job_without_local_config_or_source_reads(
    prepared, tmp_path, monkeypatch, capsys
):
    config, workspace, result = prepared
    config.source.rename(tmp_path / "offline-images")
    cwd = tmp_path / "empty-cwd"
    cwd.mkdir()
    monkeypatch.chdir(cwd)
    before = snapshot(tmp_path)
    view = prepared_view(prepared, tmp_path, capsys, save=False)
    binding = view["preview"]["preparation_binding"]
    assert binding["workspace"] == str(workspace) and binding["job_id"] == result["job_id"]
    assert view["preview"]["selection_eligibility"] == "prepared_job_export"
    assert snapshot(tmp_path) == before


def test_workspace_selection_publishes_independently_without_job_mutation(
    prepared, tmp_path, capsys
):
    config, workspace, result = prepared
    view = prepared_view(prepared, tmp_path, capsys)
    command = chosen_args(view)
    assert "--config" not in command and "--groups" not in command
    assert command[command.index("--job") + 1] == result["job_id"]
    jobs, source = snapshot(workspace / "jobs"), snapshot(config.source)
    binding = (workspace / "collection.json").read_bytes()
    selected, _ = invoke(command, capsys)
    output = Path(selected["run"])
    assert output.parent == config.exports and not output.is_relative_to(workspace / "jobs")
    assert snapshot(workspace / "jobs") == jobs and snapshot(config.source) == source
    assert (workspace / "collection.json").read_bytes() == binding
    assert selected["human_accepted"] is False and verify_export(output)["verified"]


def test_historical_explicit_job_remains_selectable_after_current_job_advances(
    prepared, tmp_path, capsys
):
    config, workspace, first = prepared
    view = prepared_view(prepared, tmp_path, capsys)
    second = prepare(config, workspace, new=True)
    assert first["job_id"] != second["job_id"]
    jobs, binding = snapshot(workspace / "jobs"), (workspace / "collection.json").read_bytes()
    selected, _ = invoke(chosen_args(view), capsys)
    assert verify_export(Path(selected["run"]))["verified"]
    assert snapshot(workspace / "jobs") == jobs
    assert (workspace / "collection.json").read_bytes() == binding


@pytest.mark.parametrize(
    "fault", ["wrong_job", "missing_job", "lock", "jobs_output", "config", "generic"]
)
def test_prepared_selection_enforces_exact_job_guard(prepared, tmp_path, capsys, fault):
    config, workspace, _ = prepared
    view = prepared_view(prepared, tmp_path, capsys)
    command = chosen_args(view)
    if fault == "wrong_job":
        command[command.index("--job") + 1] = "not-a-job"
    elif fault == "missing_job":
        index = command.index("--job")
        del command[index : index + 2]
    elif fault == "jobs_output":
        command += ["--output", str(workspace / "jobs" / "independent")]
    elif fault == "config":
        other = tmp_path / "changed.toml"
        _write_config(other, replace(config, export=replace(config.export, resolution=512)))
        command += ["--config", str(other)]
    elif fault == "generic":
        job, _ = read_preparation_job(workspace)
        command = [
            "export",
            "--groups",
            view["preview"]["source_snapshot"]["groups_run"],
            "--config",
            str(job / "config.toml"),
            *command[command.index("--split-preview") :],
        ]
    before = snapshot(tmp_path)
    if fault == "lock":
        with FileLock(workspace / "prepare.lock", timeout=0):
            value, _ = invoke(command, capsys, expected=2)
    else:
        value, _ = invoke(command, capsys, expected=2)
    assert value["status"] == "failed" and snapshot(tmp_path) == before


def test_workspace_without_selection_cannot_bypass_preparation(prepared, tmp_path, capsys):
    before = snapshot(tmp_path)
    value, _ = invoke(["export", "--workspace", str(prepared[1])], capsys, expected=2)
    assert "together" in value["error"]["message"] and snapshot(tmp_path) == before


def test_preview_startup_failure_creates_no_log_or_configuration(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("TRAINIME_HOME", str(tmp_path / "app-home"))
    original = builtins.__import__

    def unavailable(name, *args, **kwargs):
        if name == "image_dataset_train.split_candidates_cli":
            raise ImportError("Synthetic unavailable preview module")
        return original(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", unavailable)
    result, _ = invoke(
        ["split-preview", "--groups", "missing"], capsys, expected=2, entry=bootstrap.dataset_main
    )
    assert result["error"]["type"] == "ImportError" and snapshot(tmp_path) == {}


def test_unexpected_preview_failure_keeps_json_and_read_only_boundary(
    manual, tmp_path, monkeypatch, capsys
):
    from image_dataset_train import split_candidates

    def failure(*args, **kwargs):
        raise RuntimeError("Synthetic observation failure")

    monkeypatch.setattr(split_candidates, "preview_split_candidates", failure)
    before = snapshot(tmp_path)
    result, _ = invoke(manual_args(manual), capsys, expected=2)
    assert result["error"]["type"] == "RuntimeError" and snapshot(tmp_path) == before


def test_human_preview_shows_tradeoffs_and_explicit_save_guidance(manual, capsys):
    assert main([*manual_args(manual), "--candidate", "7", "4", "3"]) == 0
    output = capsys.readouterr().out
    assert "No candidate is selected automatically" in output
    assert "Image-count error:" in output and "category error:" in output
    assert "Source bytes were not revalidated" in output and "--output" in output
