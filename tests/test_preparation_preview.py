"""Readiness observations preserve source, operational state and execution policy."""

from __future__ import annotations

import json
import os
import shlex
import shutil
import tempfile
from collections import namedtuple
from contextlib import contextmanager
from dataclasses import replace
from pathlib import Path

import pytest
from filelock import FileLock
from PIL import Image, ImageDraw
from test_tagging import make_bundle

from image_dataset_train import (
    inventory,
    model_bundle,
    preparation,
    preparation_cli,
    preparation_readiness,
)
from image_dataset_train.cli import build_parser, main
from image_dataset_train.collection_registry import CollectionRegistry
from image_dataset_train.config import TaggingConfig, load_config
from image_dataset_train.diagnostics import EventLog, app_home
from image_dataset_train.model_bundle import MODELS, Label, bundle_path
from image_dataset_train.reviews import ReviewStore, review_image
from image_dataset_train.runs import run_scan
from image_dataset_train.score_cache import ScoreCache
from image_dataset_train.similarity import propose_similar
from image_dataset_train.wd_tagger import WDTagger

CAPTION_STATUSES = (
    "valid_sidecar",
    "valid_override",
    "generation_required",
    "unavailable",
    "not_required",
    "unknown",
)
MODEL_FILES = ("model.json", "model.onnx", "selected_tags.csv")


@pytest.fixture
def collection(tmp_path):
    source = tmp_path / "images with ' quotes [é]"
    source.mkdir()
    for index, name in enumerate(("a", "b", "c")):
        image = Image.new("RGB", (192, 256), (180, 50 + index * 30, 80))
        ImageDraw.Draw(image).rectangle((10 + index * 20, 5, 40 + index * 20, 70), fill="black")
        image.save(source / f"{name}.png")
        (source / f"{name}.txt").write_text(f"caption {name}", encoding="utf-8")
    workspace = tmp_path / "prepared dataset's [é]"
    config = preparation.preparation_config(source, workspace)
    return config, workspace


def _preview(collection, **options):
    config, workspace = collection
    return preparation.preview_preparation(
        config, workspace=workspace, **{"captions": "existing", **options}
    )


def _codes(result):
    return {finding["code"] for finding in result["readiness"]["findings"]}


def _roles(result):
    return {row["role"]: row for row in result["readiness"]["destinations"]}


def _counts(result):
    counts = result["readiness"]["captions"]["counts"]
    assert sum(counts[name] for name in CAPTION_STATUSES) == counts["eligible_images"]
    return counts


def _snapshot(root):
    return {
        path.relative_to(root).as_posix(): (
            "directory" if path.is_dir() else path.read_bytes(),
            path.stat().st_mtime_ns,
        )
        for path in sorted(root.rglob("*"))
    }


def _forbidden(*args, **kwargs):
    pytest.fail("Readiness preview attempted an operational mutation or inference")


@contextmanager
def _readonly(monkeypatch):
    # These are write/runtime entry points, not observations; setup happens first.
    with monkeypatch.context() as patch:
        for target, name in (
            (model_bundle, "fetch_bundle"),
            (preparation, "prepare_directory"),
            (preparation, "_execute"),
            (preparation, "_save"),
            (preparation, "_write_config"),
            (preparation_cli, "_remember_collection"),
            (WDTagger, "__init__"),
            (ScoreCache, "__init__"),
            (CollectionRegistry, "read"),
            (CollectionRegistry, "register"),
            (EventLog, "event"),
            (EventLog, "exception"),
            (FileLock, "acquire"),
            (Path, "mkdir"),
            (Path, "write_text"),
            (Path, "write_bytes"),
            (tempfile, "mkdtemp"),
            (tempfile, "NamedTemporaryFile"),
        ):
            patch.setattr(target, name, _forbidden)
        yield


def _bundle(config):
    directory = bundle_path(config.models, config.tagging.model, config.tagging.revision)
    make_bundle(directory, [Label(0, "general", 9), Label(1, "image", 0)])
    return directory


def _reviews(config, workspace):
    staging = replace(config, runs=workspace.parent / "review setup")
    scanned, _ = run_scan(staging)
    similarity, _ = propose_similar(staging, scanned, max_distance=0)
    return similarity


def _stat_error(monkeypatch, target, error):
    original = Path.stat

    def observe(path, *args, **kwargs):
        if path == target:
            raise error
        return original(path, *args, **kwargs)

    monkeypatch.setattr(Path, "stat", observe)


def test_existing_preview_is_repeatable_and_writes_nothing(collection, tmp_path, monkeypatch):
    config, workspace = collection
    # Host disk activity can change capacity independently of preview filesystem writes.
    capacity = namedtuple("usage", "total used free")(10_000, 2_000, 8_000)
    monkeypatch.setattr(shutil, "disk_usage", lambda _: capacity)
    # Existing unrelated artifacts must be preserved as well as absent roots.
    config.models.mkdir(parents=True)
    (config.models / "unrelated.txt").write_bytes(b"retained model artifact")
    before = _snapshot(tmp_path)
    with _readonly(monkeypatch):
        result = _preview(collection)
        repeated = _preview(collection)
    assert result == repeated
    assert _snapshot(tmp_path) == before
    assert not workspace.exists()
    assert result["dry_run"] and result["intake"]["images_seen"] == 3
    assert result["settings"] == preparation._settings(config)
    assert result["source_files_changed"] is False
    assert result["inference_performed"] is False
    assert result["caption_accuracy_established"] is False
    readiness = result["readiness"]
    assert readiness["schema_version"] == 1
    assert readiness["status"] == "no_known_blocker"
    assert readiness["scope"] == "preparation_prerequisites"
    assert readiness["workspace"]["status"] == "new"
    assert readiness["workspace"]["job_id"] is None
    assert readiness["workspace"]["stage_artifacts_checked"] is False
    assert readiness["model"]["status"] == "not_required"
    assert readiness["captions"]["review_status"] == "absent"
    assert readiness["captions"]["review_revision"] == 0
    assert _counts(result)["valid_sidecar"] == 3
    assert readiness["commands"]["status"] == "unavailable"
    assert readiness["commands"]["items"] == [] and readiness["commands"]["reason"]
    assert "human_acceptance" in readiness["unchecked"]
    assert "model_runtime_and_provider" not in readiness["unchecked"]


@pytest.mark.parametrize(
    "offline,expected", [(False, "download_required"), (True, "unavailable_offline")]
)
def test_missing_model_is_observed_without_fetch_or_zero_byte_claim(
    collection, tmp_path, monkeypatch, offline, expected
):
    config, _ = collection
    before = _snapshot(tmp_path)
    with _readonly(monkeypatch):
        result = _preview(collection, captions="model", offline=offline)
    assert _snapshot(tmp_path) == before
    readiness = result["readiness"]
    assert readiness["model"]["status"] == expected
    assert readiness["model"]["runtime_checked"] is False
    assert readiness["model"]["revision"] == config.tagging.revision
    assert readiness["status"] == ("action_needed" if offline else "no_known_blocker")
    model_bytes = readiness["storage"]["local_model"]
    assert model_bytes["status"] == "unknown" and model_bytes["bytes"] is None
    assert model_bytes["files_measured"] == 0 and model_bytes["files_unknown"] == 3
    assert model_bytes["files"] == [{"name": name, "bytes": None} for name in MODEL_FILES]
    assert "model_download" in readiness["storage"]["unknown_components"]


def test_verified_model_is_artifact_only_and_measures_only_selected_bundle(
    collection, tmp_path, monkeypatch
):
    config, _ = collection
    directory = _bundle(config)
    (directory / "unrelated-large.bin").write_bytes(b"ignored" * 1000)
    before = _snapshot(tmp_path)
    with _readonly(monkeypatch):
        result = _preview(collection, captions="model", offline=True)
    assert _snapshot(tmp_path) == before
    readiness = result["readiness"]
    assert readiness["model"]["status"] == "verified"
    assert readiness["model"]["runtime_checked"] is False
    assert "model_runtime_and_provider" in readiness["unchecked"]
    assert "generated_caption_content" in readiness["unchecked"]
    measured = readiness["storage"]["local_model"]
    sizes = [{"name": name, "bytes": (directory / name).stat().st_size} for name in MODEL_FILES]
    assert measured["files"] == sizes
    assert measured["bytes"] == sum(row["bytes"] for row in sizes)
    assert measured["status"] == "measured" and measured["complete"] is True
    assert measured["files_measured"] == 3 and measured["files_unknown"] == 0
    assert "model_download" not in readiness["storage"]["unknown_components"]
    assert _roles(result)["models"]["required_access"] == "read"


@pytest.mark.parametrize("damage", ["schema", "hash", "labels", "selection"])
def test_corrupt_local_model_is_not_repaired_or_replaced(collection, tmp_path, monkeypatch, damage):
    config, _ = collection
    directory = _bundle(config)
    metadata_path = directory / "model.json"
    metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
    if damage == "schema":
        metadata["schema_version"] = 999
    elif damage == "hash":
        (directory / "model.onnx").write_bytes(b"retained corrupted graph")
    elif damage == "labels":
        metadata["label_count"] += 1
    else:
        metadata["revision"] = "0" * 40
    metadata_path.write_text(json.dumps(metadata), encoding="utf-8")
    before = _snapshot(tmp_path)
    with _readonly(monkeypatch):
        result = _preview(collection, captions="model")
    assert _snapshot(tmp_path) == before
    assert result["readiness"]["model"]["status"] == "invalid"
    assert result["readiness"]["status"] == "action_needed"
    assert "model_invalid" in _codes(result)
    assert "model_download_required" not in _codes(result)
    assert result["readiness"]["storage"]["local_model"]["bytes"] is None


def test_inaccessible_model_metadata_is_unknown_not_absent(collection, monkeypatch):
    config, _ = collection
    path = _bundle(config) / "model.json"
    with monkeypatch.context() as patch:
        _stat_error(patch, path, PermissionError("model metadata denied"))
        with _readonly(patch):
            result = _preview(collection, captions="model", offline=True)
    assert result["readiness"]["model"]["status"] == "unknown"
    assert "model_inspection_unknown" in _codes(result)
    assert "model_unavailable_offline" not in _codes(result)
    assert "denied" in result["readiness"]["model"]["reason"]


def test_existing_caption_mode_does_not_open_irrelevant_model_metadata(collection, monkeypatch):
    config, _ = collection
    path = _bundle(config) / "model.json"
    original = Path.open

    def deny(path_to_open, *args, **kwargs):
        if path_to_open == path:
            pytest.fail("Existing captions must not inspect selected model metadata")
        return original(path_to_open, *args, **kwargs)

    monkeypatch.setattr(Path, "open", deny)
    with _readonly(monkeypatch):
        result = _preview(collection)
    assert result["readiness"]["model"]["status"] == "not_required"
    local = result["readiness"]["storage"]["local_model"]
    assert local["status"] == "not_required" and local["bytes"] is None
    assert local["files"] == [] and local["files_measured"] == local["files_unknown"] == 0
    assert _roles(result)["models"]["required_access"] == "not_required"
    assert _roles(result)["scores"]["required_access"] == "not_required"


@pytest.mark.parametrize("payload", [b"caption", b"\xef\xbb\xbfcaption", b"one\n two\twords"])
def test_valid_caption_encodings_and_normalization_remain_eligible(collection, payload):
    config, _ = collection
    (config.source / "a.txt").write_bytes(payload)
    result = _preview(collection)
    assert _counts(result)["valid_sidecar"] == 3
    assert _counts(result)["potentially_included"] == 3
    assert result["readiness"]["captions"]["issues"] == []


@pytest.mark.parametrize("payload", [None, b"", b" \n\t", b"caption\0hidden", b"\xff\xfe"])
def test_one_unavailable_caption_is_an_exclusion_not_a_collection_blocker(collection, payload):
    config, _ = collection
    sidecar = config.source / "a.txt"
    if payload is None:
        sidecar.unlink()
    else:
        sidecar.write_bytes(payload)
    result = _preview(collection)
    counts = _counts(result)
    assert counts["unavailable"] == counts["anticipated_policy_exclusions"] == 1
    assert counts["potentially_included"] == 2 and counts["saved_include_blockers"] == 0
    issue = result["readiness"]["captions"]["issues"][0]
    assert issue["source_path"] == "a.png"
    assert issue["code"] == "caption_unavailable"
    assert issue["policy_effect"] == "anticipated_exclude"
    assert "no_usable_images" not in _codes(result)
    assert result["readiness"]["status"] == "no_known_blocker"


def test_all_missing_existing_captions_block_but_model_captions_require_generation(collection):
    config, _ = collection
    for path in config.source.glob("*.txt"):
        path.unlink()
    existing = _preview(collection)
    assert _counts(existing)["potentially_included"] == 0
    assert "no_usable_images" in _codes(existing)
    assert existing["readiness"]["status"] == "action_needed"
    generated = _preview(collection, captions="model")
    assert _counts(generated)["generation_required"] == 3
    assert _counts(generated)["potentially_included"] == 3
    assert _counts(generated)["anticipated_policy_exclusions"] == 0
    assert "no_usable_images" not in _codes(generated)


def test_ambiguous_sidecar_is_not_assigned_to_either_image(collection):
    config, _ = collection
    Image.new("RGB", (192, 256), "navy").save(config.source / "a.jpg")
    result = _preview(collection)
    assert result["intake"]["reasons"]["ambiguous_sidecar_stem"] >= 2
    assert _counts(result)["eligible_images"] == 4
    assert _counts(result)["unavailable"] == 2
    assert {row["source_path"] for row in result["readiness"]["captions"]["issues"]} == {
        "a.png",
        "a.jpg",
    }


def test_saved_exclude_override_and_include_have_the_same_policy_meaning(
    collection, tmp_path, monkeypatch
):
    config, workspace = collection
    for path in config.source.glob("*.txt"):
        path.unlink()
    run = _reviews(config, workspace)
    review_image(config, run, "a.png", decision="exclude", reason="assistant fixture")
    review_image(config, run, "b.png", caption="assistant override", reason="assistant fixture")
    review_image(config, run, "c.png", decision="include", reason="assistant fixture")
    before = _snapshot(tmp_path)
    with _readonly(monkeypatch):
        result = _preview(collection)
    assert _snapshot(tmp_path) == before
    counts = _counts(result)
    assert counts["not_required"] == counts["valid_override"] == counts["unavailable"] == 1
    assert counts["saved_include_blockers"] == 1 and counts["potentially_included"] == 1
    assert result["readiness"]["captions"]["review_status"] == "read"
    assert result["readiness"]["captions"]["review_revision"] == 3
    blocked = [
        row for row in result["readiness"]["captions"]["issues"] if row["source_path"] == "c.png"
    ]
    assert blocked[0]["policy_effect"] == "saved_include_blocked"
    assert result["readiness"]["status"] == "action_needed"


def test_source_stale_review_does_not_exclude_changed_image(collection):
    config, workspace = collection
    run = _reviews(config, workspace)
    review_image(config, run, "a.png", decision="exclude", reason="assistant fixture")
    Image.new("RGB", (192, 256), "orange").save(config.source / "a.png")
    result = _preview(collection)
    assert _counts(result)["not_required"] == 0
    assert _counts(result)["potentially_included"] == 3


def test_bucket_problem_precedes_missing_caption_and_saved_exclude_stays_excluded(collection):
    config, workspace = collection
    Image.new("RGB", (6, 66), "gray").save(config.source / "strip.png")
    run = _reviews(config, workspace)
    review_image(config, run, "strip.png", decision="include", reason="assistant fixture")
    result = _preview(collection)
    issue = next(
        row
        for row in result["readiness"]["captions"]["issues"]
        if row["source_path"] == "strip.png"
    )
    assert issue["code"] == "below_trainer_bucket_minimum"
    assert issue["policy_effect"] == "saved_include_blocked"
    review_image(config, run, "strip.png", decision="exclude", reason="assistant fixture")
    corrected = _preview(collection)
    assert _counts(corrected)["not_required"] == 1
    assert _counts(corrected)["saved_include_blockers"] == 0
    assert "below_trainer_bucket_minimum" not in _codes(corrected)


@pytest.mark.parametrize("state", ["invalid", "unknown"])
def test_bad_review_state_cannot_be_treated_as_no_saved_intent(collection, monkeypatch, state):
    config, _ = collection
    store = ReviewStore(config.reviews, config.source)
    store.directory.mkdir(parents=True)
    store.path.write_text("{incomplete", encoding="utf-8")
    with monkeypatch.context() as patch:
        if state == "unknown":
            _stat_error(patch, store.path, PermissionError("saved decisions denied"))
        with _readonly(patch):
            result = _preview(collection)
    captions = result["readiness"]["captions"]
    assert captions["review_status"] == state
    assert captions["review_revision"] is None
    assert f"review_state_{state}" in _codes(result)
    assert result["readiness"]["status"] == ("action_needed" if state == "invalid" else "unknown")


def test_inventory_read_error_is_unknown_not_an_empty_complete_source(collection, monkeypatch):
    config, _ = collection
    original = inventory._signature

    def denied(path):
        if path.suffix == ".png":
            raise PermissionError("source image denied")
        return original(path)

    monkeypatch.setattr(inventory, "_signature", denied)
    with _readonly(monkeypatch):
        result = _preview(collection)
    assert result["intake"]["images_seen"] == 3
    assert "source_inventory_unknown" in _codes(result)
    assert "no_usable_images" not in _codes(result)
    source = result["readiness"]["storage"]["source_images"]
    assert source["complete"] is False and source["files_unknown"] == 3
    assert source["files_measured"] == 0
    assert result["readiness"]["status"] == "unknown"


def test_source_change_during_inventory_is_not_a_trusted_size_or_no_usable_claim(
    collection, monkeypatch
):
    original = inventory._signature
    seen = set()

    def changed(path):
        signature = original(path)
        if path.suffix == ".png":
            if path in seen:
                return (signature[0], signature[1] + 1, *signature[2:])
            seen.add(path)
        return signature

    monkeypatch.setattr(inventory, "_signature", changed)
    result = _preview(collection)
    assert "source_inventory_changed" in _codes(result)
    assert "no_usable_images" not in _codes(result)
    source = result["readiness"]["storage"]["source_images"]
    assert source["complete"] is False and source["files_unknown"] == 3
    assert source["files_measured"] == 0


def test_sidecar_permission_change_after_scan_is_unknown_not_missing(collection, monkeypatch):
    config, _ = collection
    original_scan, original_open = preparation.scan, Path.open

    def denied(path, *args, **kwargs):
        if path == config.source / "a.txt":
            raise PermissionError("caption read denied after inventory")
        return original_open(path, *args, **kwargs)

    def scan_then_deny(*args, **kwargs):
        rows = original_scan(*args, **kwargs)
        monkeypatch.setattr(Path, "open", denied)
        return rows

    monkeypatch.setattr(preparation, "scan", scan_then_deny)
    result = _preview(collection)
    assert _counts(result)["unknown"] == 1
    assert _counts(result)["unavailable"] == 0
    assert "caption_inspection_unknown" in _codes(result)
    assert result["readiness"]["status"] == "unknown"


def test_custom_shared_roots_and_single_volume_accounting(collection, tmp_path, monkeypatch):
    config, workspace = collection
    shared = tmp_path / "shared outputs"
    shared.mkdir()
    config = replace(config, models=shared, scores=shared, reviews=shared)
    measured = sum(path.stat().st_size for path in config.source.glob("*.png"))
    usage = namedtuple("usage", "total used free")(10_000, 2_000, 8_000)
    calls = []

    def disk_usage(path):
        calls.append(Path(path))
        return usage

    monkeypatch.setattr(shutil, "disk_usage", disk_usage)
    result = _preview((config, workspace))
    roles = _roles(result)
    assert list(roles) == ["workspace", "runs", "exports", "models", "scores", "reviews"]
    assert roles["runs"]["path"] == str(workspace / "runs")
    assert roles["exports"]["path"] == str(workspace / "exports")
    assert all(roles[name]["path"] == str(shared) for name in ("models", "scores", "reviews"))
    storage = result["readiness"]["storage"]
    assert storage["source_images"] == {
        "bytes": measured,
        "files_measured": 3,
        "files_unknown": 0,
        "complete": True,
        "basis": "inventory_image_logical_bytes",
    }
    assert len(storage["volumes"]) == len(calls) == 1
    assert storage["volumes"][0]["free_bytes"] == 8_000
    assert storage["volumes"][0]["capacity_status"] == "observed"
    assert storage["volumes"][0]["identity_status"] == "verified"
    assert storage["estimates"][0]["bytes"] == measured
    assert storage["estimates"][0]["limitation"]
    assert storage["total_required_bytes"] is None
    assert storage["capacity_guaranteed"] is False


@pytest.mark.parametrize(
    "error", [PermissionError("volume denied"), OSError("volume disconnected")]
)
def test_unreadable_storage_retains_unknown_not_zero_or_capacity_guarantee(
    collection, monkeypatch, error
):
    def unavailable(path):
        raise error

    monkeypatch.setattr(shutil, "disk_usage", unavailable)
    result = _preview(collection)
    assert "storage_capacity_unknown" in _codes(result)
    for volume in result["readiness"]["storage"]["volumes"]:
        assert volume["capacity_status"] == "unknown"
        assert volume["free_bytes"] is None and volume["total_bytes"] is None
        assert str(error) in volume["reason"]
    assert result["readiness"]["storage"]["capacity_guaranteed"] is False


def test_no_free_bytes_is_a_scoped_warning_without_a_required_space_total(collection, monkeypatch):
    usage = namedtuple("usage", "total used free")(100, 100, 0)
    monkeypatch.setattr(shutil, "disk_usage", lambda path: usage)
    result = _preview(collection)
    warning = next(
        row for row in result["readiness"]["findings"] if row["code"] == "storage_no_free_bytes"
    )
    assert warning["severity"] == "warning"
    assert result["readiness"]["storage"]["total_required_bytes"] is None


@pytest.mark.parametrize("allowed", [True, False])
def test_write_access_is_advisory_and_does_not_apply_to_read_only_roles(
    collection, monkeypatch, allowed
):
    monkeypatch.setattr(os, "access", lambda path, mode: allowed)
    result = _preview(collection)
    roles = _roles(result)
    for name in ("workspace", "runs", "exports"):
        assert roles[name]["write_access"] == ("allowed_advisory" if allowed else "denied_advisory")
    assert roles["reviews"]["required_access"] == "read"
    assert roles["reviews"]["write_access"] == "not_required"
    assert result["readiness"]["status"] == "no_known_blocker"
    if not allowed:
        findings = [
            row
            for row in result["readiness"]["findings"]
            if row["code"] == "destination_write_access_denied"
        ]
        assert findings and all(row["severity"] == "warning" for row in findings)


def test_file_obstructing_destination_parent_is_a_blocker_and_preserved(
    collection, tmp_path, monkeypatch
):
    config, _ = collection
    obstruction = tmp_path / "output file"
    obstruction.write_bytes(b"must not replace")
    workspace = obstruction / "nested"
    before = _snapshot(tmp_path)
    with _readonly(monkeypatch):
        result = _preview((config, workspace))
    assert _snapshot(tmp_path) == before
    assert _roles(result)["workspace"]["structure"] == "obstructed"
    assert "destination_obstructed" in _codes(result)
    assert result["readiness"]["status"] == "action_needed"


def test_destination_metadata_denial_is_not_missing_or_readable_parent(collection, monkeypatch):
    config, workspace = collection
    _stat_error(monkeypatch, workspace, PermissionError("workspace inspection denied"))
    result = _preview(collection)
    observed = _roles(result)["workspace"]
    assert observed["structure"] == "unknown"
    assert observed["ancestor"] is None
    assert observed["write_access"] == "unknown"
    assert "destination_inspection_unknown" in _codes(result)
    assert result["readiness"]["status"] == "unknown"


def test_programmatic_preview_does_not_infer_workspace_and_reports_actual_default_pin(collection):
    config, _ = collection
    config = replace(config, tagging=TaggingConfig())
    result = preparation.preview_preparation(config)
    assert result["settings"]["tagging"]["revision"] is None
    assert result["readiness"]["model"]["revision"] == MODELS[config.tagging.model].revision
    assert result["readiness"]["workspace"]["status"] == "not_supplied"
    assert result["readiness"]["workspace"]["path"] is None
    assert "workspace" not in _roles(result)


@pytest.mark.parametrize(
    "options",
    [
        {"captions": "invented"},
        {"offline": 1},
        {"max_distance": -1},
        {"max_distance": 65},
        {"max_distance": True},
        {"sample_size": 0},
        {"sample_size": False},
        {"new": "yes"},
    ],
)
def test_invalid_preview_options_fail_without_operational_writes(
    collection, tmp_path, monkeypatch, options
):
    before = _snapshot(tmp_path)
    with _readonly(monkeypatch), pytest.raises(ValueError):
        _preview(collection, **options)
    assert _snapshot(tmp_path) == before


def test_cli_exact_commands_preserve_all_effective_options_and_never_imply_new(
    collection, tmp_path, monkeypatch, capsys
):
    config, workspace = collection
    config = replace(
        config, models=tmp_path / "custom shared models", reviews=tmp_path / "shared reviews"
    )
    config_file = tmp_path / "settings's [é].toml"
    preparation._write_config(config_file, config)
    monkeypatch.chdir(tmp_path)
    request = [
        "prepare",
        str(config.source),
        "--workspace",
        str(workspace),
        "--config",
        config_file.name,
        "--captions",
        "model",
        "--model",
        "vit-large-v3",
        "--device",
        "cpu",
        "--batch-size",
        "2",
        "--resolution",
        "512",
        "--validation-ratio",
        "0.2",
        "--max-distance",
        "3",
        "--sample-size",
        "7",
        "--offline",
        "--dry-run",
        "--json",
    ]
    before = _snapshot(tmp_path)
    with _readonly(monkeypatch):
        assert main(request) == 0
    result = json.loads(capsys.readouterr().out)
    assert _snapshot(tmp_path) == before
    readiness = result["readiness"]
    assert readiness["options"] == {
        "captions": "model",
        "offline": True,
        "max_distance": 3,
        "sample_size": 7,
        "new": False,
    }
    commands = readiness["commands"]
    assert commands["status"] == "available" and commands["reason"] is None
    assert len(commands["items"]) >= 2
    parser = build_parser()
    for index, command in enumerate(commands["items"]):
        argv = command["argv"]
        assert argv[0:2] == ["dataset", "prepare"]
        selected = parser.parse_args(argv[1:])
        assert selected.source == config.source
        assert selected.workspace == workspace and selected.config == config_file
        assert selected.model == "vit-large-v3" and selected.device == "cpu"
        assert selected.batch_size == 2 and selected.resolution == 512
        assert selected.validation_ratio == 0.2
        assert selected.max_distance == 3 and selected.sample_size == 7
        assert selected.new is False
        assert selected.dryrun is (index == 0)
        if index < 2:
            assert selected.offline is True
        assert shlex.split(command["posix"]) == argv
        assert command["powershell"].startswith("& ") and "''" in command["powershell"]
        effective = preparation.preparation_config(
            selected.source, selected.workspace, base=load_config(selected.config)
        )
        assert effective.models == config.models and effective.reviews == config.reviews
    assert readiness["model"]["revision"] == MODELS["vit-large-v3"].revision
    assert readiness["model"]["path"] == str(bundle_path(config.models, "vit-large-v3"))
    assert "next_commands" not in result


def test_cli_existing_preview_text_is_actionable_without_creating_workspace(
    collection, tmp_path, monkeypatch, capsys
):
    config, workspace = collection
    before = _snapshot(tmp_path)
    with _readonly(monkeypatch):
        assert (
            main(
                [
                    "prepare",
                    str(config.source),
                    "--workspace",
                    str(workspace),
                    "--captions",
                    "existing",
                    "--dryrun",
                ]
            )
            == 0
        )
    text = capsys.readouterr().out
    assert "Readiness" in text and "dataset" in text
    rendered_workspace = (
        str(workspace).replace("'", "''") if os.name == "nt" else shlex.quote(str(workspace))
    )
    assert rendered_workspace in text and "3" in text
    assert "No files changed" in text
    assert _snapshot(tmp_path) == before


@pytest.mark.parametrize("failure", ["missing", "denied"])
def test_cli_source_inspection_failure_is_not_a_successful_empty_preview(
    collection, tmp_path, monkeypatch, capsys, failure
):
    config, workspace = collection
    source = config.source
    if failure == "missing":
        source = tmp_path / "absent source"
    else:

        def denied(*args, **kwargs):
            raise PermissionError("source traversal denied")

        monkeypatch.setattr(inventory, "_walk", denied)
    before = _snapshot(tmp_path)
    with _readonly(monkeypatch):
        assert (
            main(["prepare", str(source), "--workspace", str(workspace), "--dryrun", "--json"]) == 2
        )
    result = json.loads(capsys.readouterr().out)
    assert result["status"] == "failed" and result["prepared"] is False
    assert result["error"]["log"] is None
    assert result["error"]["type"] == (
        "FileNotFoundError" if failure == "missing" else "PermissionError"
    )
    assert "readiness" not in result
    assert _snapshot(tmp_path) == before
    assert not app_home().exists()


def _bound_job(collection, monkeypatch, *, captions="existing"):
    config, workspace = collection

    def stop_after_binding(*args, **kwargs):
        raise RuntimeError("fixture stops after durable job binding")

    with monkeypatch.context() as patch:
        patch.setattr(preparation, "_execute", stop_after_binding)
        with pytest.raises(RuntimeError, match="fixture stops"):
            preparation.prepare_directory(
                config, workspace, captions=captions, offline=True, progress=lambda _: None
            )
    return preparation.job_status(workspace)


@pytest.mark.parametrize("change", ["none", "new", "settings", "options"])
def test_existing_workspace_binding_is_observed_without_executing_or_changing_job(
    collection, tmp_path, monkeypatch, change
):
    config, workspace = collection
    saved = _bound_job(collection, monkeypatch)
    options = {"offline": True}
    expected = "matching_job"
    if change == "new":
        options["new"] = True
        expected = "new_job_requested"
    elif change == "settings":
        config = replace(config, export=replace(config.export, resolution=512))
        expected = "settings_changed"
    elif change == "options":
        options["offline"] = False
        expected = "settings_changed"
    before = _snapshot(tmp_path)
    with _readonly(monkeypatch):
        result = _preview((config, workspace), **options)
    assert _snapshot(tmp_path) == before
    observation = result["readiness"]["workspace"]
    assert observation["status"] == expected
    assert observation["job_id"] == saved["job_id"]
    assert observation["job_status"] == "failed"
    assert observation["stage_artifacts_checked"] is False
    if expected == "settings_changed":
        assert "workspace_settings_changed" in _codes(result)
        assert result["readiness"]["status"] == "action_needed"


def test_new_flag_cannot_rebind_a_workspace_to_a_different_source(
    collection, tmp_path, monkeypatch
):
    config, workspace = collection
    _bound_job(collection, monkeypatch)
    different = tmp_path / "another source"
    shutil.copytree(config.source, different)
    config = replace(config, source=different)
    before = _snapshot(tmp_path)
    with _readonly(monkeypatch):
        result = _preview((config, workspace), offline=True, new=True)
    assert _snapshot(tmp_path) == before
    assert result["readiness"]["workspace"]["status"] == "different_source"
    assert "workspace_different_source" in _codes(result)
    assert result["readiness"]["status"] == "action_needed"


@pytest.mark.parametrize("condition", ["invalid", "unknown"])
def test_existing_workspace_metadata_errors_preserve_state_and_uncertainty(
    collection, tmp_path, monkeypatch, condition
):
    _, workspace = collection
    _bound_job(collection, monkeypatch)
    binding = workspace / "collection.json"
    if condition == "invalid":
        binding.write_text("{incomplete", encoding="utf-8")
    before = _snapshot(tmp_path)
    with monkeypatch.context() as patch:
        if condition == "unknown":
            _stat_error(patch, binding, PermissionError("workspace binding denied"))
        with _readonly(patch):
            result = _preview(collection, offline=True)
    assert _snapshot(tmp_path) == before
    assert result["readiness"]["workspace"]["status"] == condition
    expected_code = (
        "workspace_invalid" if condition == "invalid" else "workspace_inspection_unknown"
    )
    assert expected_code in _codes(result)


def test_bound_offline_job_commands_do_not_offer_incompatible_online_continuation(
    collection, tmp_path, monkeypatch, capsys
):
    config, workspace = collection
    _bound_job(collection, monkeypatch, captions="model")
    before = _snapshot(tmp_path)
    with _readonly(monkeypatch):
        assert (
            main(
                [
                    "prepare",
                    str(config.source),
                    "--workspace",
                    str(workspace),
                    "--offline",
                    "--dryrun",
                    "--json",
                ]
            )
            == 0
        )
    result = json.loads(capsys.readouterr().out)
    assert _snapshot(tmp_path) == before
    assert result["readiness"]["workspace"]["status"] == "matching_job"
    commands = result["readiness"]["commands"]["items"]
    assert len(commands) == 2
    for command in commands:
        parsed = build_parser().parse_args(command["argv"][1:])
        assert parsed.offline is True and parsed.new is False


def test_explicit_new_intent_is_preserved_in_every_preview_command(collection, monkeypatch, capsys):
    config, workspace = collection
    with _readonly(monkeypatch):
        assert (
            main(
                [
                    "prepare",
                    str(config.source),
                    "--workspace",
                    str(workspace),
                    "--captions",
                    "existing",
                    "--new",
                    "--dryrun",
                    "--json",
                ]
            )
            == 0
        )
    result = json.loads(capsys.readouterr().out)
    commands = result["readiness"]["commands"]["items"]
    assert len(commands) == 2
    assert all(build_parser().parse_args(item["argv"][1:]).new for item in commands)


@pytest.mark.parametrize("overlap", ["workspace_in_source", "source_in_workspace", "shared_model"])
def test_source_destination_overlap_is_rejected_without_creating_anything(
    collection, tmp_path, monkeypatch, overlap
):
    config, workspace = collection
    if overlap == "workspace_in_source":
        workspace = config.source / "output"
    elif overlap == "source_in_workspace":
        workspace = config.source.parent
    else:
        config = replace(config, models=config.source / "models")
    before = _snapshot(tmp_path)
    with _readonly(monkeypatch), pytest.raises(ValueError, match="separate"):
        _preview((config, workspace))
    assert _snapshot(tmp_path) == before


def test_local_model_size_permission_failure_is_unknown_not_zero(collection, monkeypatch):
    config, _ = collection
    directory = _bundle(config)
    original_load, original_stat = preparation_readiness.load_bundle, Path.stat

    def verified_then_unreadable(*args, **kwargs):
        bundle = original_load(*args, **kwargs)

        def denied(path, *positional, **keywords):
            if path == directory / "model.onnx":
                raise PermissionError("model size unavailable after verification")
            return original_stat(path, *positional, **keywords)

        monkeypatch.setattr(Path, "stat", denied)
        return bundle

    monkeypatch.setattr(preparation_readiness, "load_bundle", verified_then_unreadable)
    result = _preview(collection, captions="model")
    local = result["readiness"]["storage"]["local_model"]
    assert local["status"] == "unknown" and local["bytes"] is None
    assert local["complete"] is False and local["files_unknown"] == 3
    assert "unavailable" in local["reason"] or "denied" in local["reason"]


def test_unknown_volume_identity_never_produces_aggregated_verified_capacity(
    collection, tmp_path, monkeypatch
):
    original = Path.stat
    config, workspace = collection

    def unknown_device(path, *args, **kwargs):
        info = original(path, *args, **kwargs)
        if path == tmp_path:
            # Replace only the device identity; preserve all normal path semantics.
            values = list(info)
            values[2] = 0
            return os.stat_result(values)
        return info

    monkeypatch.setattr(Path, "stat", unknown_device)
    result = _preview((config, workspace))
    volumes = result["readiness"]["storage"]["volumes"]
    assert volumes
    assert all(row["volume_id"] is None for row in volumes)
    assert all(row["identity_status"] == "unknown" for row in volumes)
    assert "storage_volume_unknown" in _codes(result)
    assert result["readiness"]["storage"]["total_required_bytes"] is None


@pytest.mark.parametrize(
    "caption,unavailable",
    [("transparent_background", True), ("transparent_background, figure", False)],
    ids=["empty-after-conversion", "retained-description"],
)
def test_derivative_caption_correction_participates_in_preview_eligibility(
    collection, caption, unavailable
):
    config, _ = collection
    Image.new("RGBA", (192, 256), (100, 50, 20, 128)).save(config.source / "a.png")
    (config.source / "a.txt").write_text(caption, encoding="utf-8")
    result = _preview(collection)
    assert _counts(result)["unavailable"] == int(unavailable)
    assert _counts(result)["potentially_included"] == 3 - int(unavailable)
    if unavailable:
        issue = result["readiness"]["captions"]["issues"][0]
        assert issue["code"] == "caption_unavailable"
        assert "opaque" in issue["message"]


def test_destination_ancestor_walk_stops_when_no_filesystem_root_can_be_observed(
    collection, monkeypatch
):
    _, workspace = collection
    unobservable = {workspace, *workspace.parents}
    original = Path.stat
    observations = []

    def missing(path, *args, **kwargs):
        if path in unobservable:
            observations.append(path)
            if len(observations) > 100:
                pytest.fail("Preview ancestor walk did not terminate at the root")
            raise FileNotFoundError("offline destination volume")
        return original(path, *args, **kwargs)

    monkeypatch.setattr(Path, "stat", missing)
    result = _preview(collection)
    observed = _roles(result)["workspace"]
    assert observed["structure"] == "unknown" and observed["ancestor"] is None
    assert "destination_inspection_unknown" in _codes(result)


def test_access_observation_failure_stays_unknown_without_write_probe(collection, monkeypatch):
    def denied(path, mode):
        raise PermissionError("access observation denied")

    monkeypatch.setattr(os, "access", denied)
    with _readonly(monkeypatch):
        result = _preview(collection)
    assert _roles(result)["workspace"]["write_access"] == "unknown"
    assert "destination_write_access_unknown" in _codes(result)
    assert result["readiness"]["status"] == "unknown"
