"""Owned storage observations never imply safe cleanup or inspect source images."""

from __future__ import annotations

import builtins
import hashlib
import json
import os
import shlex
import shutil
import subprocess
import sys
import tempfile
from contextlib import contextmanager
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace

import pytest
from filelock import FileLock
from PIL import Image
from test_tagging import make_bundle

from image_dataset_train import inventory, model_bundle, preparation
from image_dataset_train.bootstrap import dataset_main
from image_dataset_train.collection_registry import CollectionRegistry
from image_dataset_train.diagnostics import EventLog
from image_dataset_train.model_bundle import Label, bundle_path
from image_dataset_train.wd_tagger import WDTagger


def _write(path: Path, content: bytes) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(content)
    return path


def _json(path, value):
    _write(path, json.dumps(value, ensure_ascii=False).encode("utf-8"))


def _sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _tree(root):
    result = {}
    for path in sorted(root.rglob("*")):
        if path.is_symlink() or path.is_junction():
            result[path.relative_to(root).as_posix()] = ("link", os.readlink(path))
            continue
        result[path.relative_to(root).as_posix()] = (
            "directory" if path.is_dir() else path.read_bytes(),
            path.stat().st_mtime_ns,
        )
    return result


def _forbidden(*args, **kwargs):
    pytest.fail("Storage inspection attempted a write, cleanup, source scan or inference")


@contextmanager
def _readonly(monkeypatch, sources=()):
    original_open = Path.open

    def source_guard(path, *args, **kwargs):
        if any(path == source or path.is_relative_to(source) for source in sources):
            pytest.fail(f"Storage inventory opened source data: {path}")
        return original_open(path, *args, **kwargs)

    with monkeypatch.context() as patch:
        for target, name in (
            (model_bundle, "fetch_bundle"),
            (preparation, "prepare_directory"),
            (preparation, "resume_preparation"),
            (inventory, "scan"),
            (WDTagger, "__init__"),
            (CollectionRegistry, "register"),
            (CollectionRegistry, "remove"),
            (EventLog, "event"),
            (EventLog, "exception"),
            (FileLock, "acquire"),
            (Path, "mkdir"),
            (Path, "write_text"),
            (Path, "write_bytes"),
            (Path, "unlink"),
            (Path, "rmdir"),
            (Path, "rename"),
            (Path, "replace"),
            (shutil, "rmtree"),
            (shutil, "move"),
            (tempfile, "mkstemp"),
            (tempfile, "mkdtemp"),
        ):
            patch.setattr(target, name, _forbidden)
        patch.setattr(Path, "open", source_guard)
        yield


@pytest.fixture
def home(tmp_path, monkeypatch):
    selected = tmp_path / "application's [é]"
    monkeypatch.setenv("TRAINIME_HOME", str(selected))
    return selected


def _collection(
    tmp_path, home, monkeypatch, name="A", *, completed=False, captions="existing", **settings
):
    source = tmp_path / f"source {name}"
    source.mkdir()
    Image.new("RGB", (128, 192), "orange").save(source / "image.png")
    (source / "image.txt").write_text("fixture image", encoding="utf-8")
    workspace = tmp_path / f"workspace {name}"
    config = preparation.preparation_config(source, workspace)
    if settings:
        config = replace(config, **settings)
    if completed and captions == "model":
        _bundle(config)
    with monkeypatch.context() as patch:
        if not completed:

            def stop(*args, **kwargs):
                raise RuntimeError("fixture durable stop")

            patch.setattr(preparation, "_execute", stop)
        options = dict(
            captions=captions, offline=True, max_distance=0, sample_size=1, progress=lambda _: None
        )
        if completed:
            preparation.prepare_directory(config, workspace, **options)
        else:
            with pytest.raises(RuntimeError, match="fixture durable stop"):
                preparation.prepare_directory(config, workspace, **options)
    entry = CollectionRegistry(home).register(workspace, name)
    job, state = preparation.read_preparation_job(workspace)
    return SimpleNamespace(
        config=config, source=source, workspace=workspace, entry=entry, job=job, state=state
    )


def _bundle(config, *, revision=None):
    directory = bundle_path(
        config.models, config.tagging.model, revision or config.tagging.revision
    )
    make_bundle(directory, [Label(0, "general", 9), Label(1, "fixture", 0)], revision=revision)
    return directory


def _stat_error(monkeypatch, target, error):
    original = Path.stat

    def observed(path, *args, **kwargs):
        if path == target:
            raise error
        return original(path, *args, **kwargs)

    monkeypatch.setattr(Path, "stat", observed)


def _inventory(home=None, **kwargs):
    from image_dataset_train.storage_inventory import inventory_storage

    return inventory_storage(home, **kwargs)


def _entry(result, path):
    return next(row for row in result["entries"] if row["path"] == str(path))


def _root(result, path):
    return next(row for row in result["roots"] if row["path"] == str(path))


def _no_candidates(result):
    assert all(row["reference_status"] != "orphan_candidate" for row in result["entries"])


def test_absent_home_inventory_is_repeatable_and_never_creates_operational_state(
    home, tmp_path, monkeypatch
):
    before = _tree(tmp_path)
    with _readonly(monkeypatch):
        result = _inventory(home)
        again = _inventory(home)
    assert result == again
    assert result["schema_version"] == 1 and result["status"] == "complete"
    assert result["reference_scope"]["complete"] is True
    assert result["summary"]["files"] == 0 and result["summary"]["logical_bytes"] == 0
    assert result["read_only"] is True
    assert result["source_inspected"] is result["inference_performed"] is False
    assert result["deletion_supported"] is result["human_accepted"] is False
    assert result["selection"] == {"collection": None, "content_hashes": False}
    assert _tree(tmp_path) == before and not home.exists()


def test_inventory_admits_only_known_home_layouts_and_preserves_unknown_ownership(
    home, tmp_path, monkeypatch
):
    included = _write(home / "recovery" / "unclassified" / "saved.bin", b"retained")
    unrelated = _write(home / "personal photos" / "private.bin", b"never inspect")
    sibling = _write(tmp_path / "unregistered workspace" / "job.json", b"unrelated")
    before = _tree(tmp_path)
    with _readonly(monkeypatch, sources=(unrelated.parent, sibling.parent)):
        result = _inventory(home, content_hashes=True)
    assert _entry(result, included)["category"] == "backup"
    assert _entry(result, included)["protected"] is True
    assert not any(row["path"].startswith(str(unrelated.parent)) for row in result["entries"])
    assert not any(row["path"].startswith(str(sibling.parent)) for row in result["entries"])
    assert _tree(tmp_path) == before


@pytest.mark.parametrize("condition", ["malformed", "unreadable", "changed"])
def test_unusable_registry_never_becomes_an_empty_complete_reference_index(
    home, tmp_path, monkeypatch, condition
):
    registry = home / "collections.json"
    _json(registry, {"schema_version": 1, "revision": 0, "collections": []})
    payload = _write(home / "models" / "unknown" / "artifact.bin", b"preserve")
    if condition == "malformed":
        registry.write_bytes(b"{incomplete")
    before = _tree(tmp_path)
    original = Path.stat
    calls = 0

    def observed(path, *args, **kwargs):
        nonlocal calls
        value = original(path, *args, **kwargs)
        if path == registry:
            if condition == "unreadable":
                raise PermissionError("registry access denied")
            if condition == "changed":
                calls += 1
                values = {
                    name: getattr(value, name) for name in dir(value) if name.startswith("st_")
                }
                values["st_mtime_ns"] += calls
                return SimpleNamespace(**values)
        return value

    if condition in {"unreadable", "changed"}:
        monkeypatch.setattr(Path, "stat", observed)
    with _readonly(monkeypatch):
        result = _inventory(home)
    if condition in {"unreadable", "changed"}:
        monkeypatch.setattr(Path, "stat", original)
    assert result["reference_scope"]["complete"] is False
    assert result["status"] == "partial" and result["errors"]
    assert _entry(result, payload)["protected"] is True
    _no_candidates(result)
    assert _tree(tmp_path) == before


def test_registered_workspace_is_inspected_offline_without_opening_source_images(
    home, tmp_path, monkeypatch
):
    saved = _collection(tmp_path, home, monkeypatch, completed=True)
    original_source = saved.source
    offline = saved.source.with_name("offline originals")
    saved.source.rename(offline)
    before = _tree(tmp_path)
    with _readonly(monkeypatch, sources=(original_source, offline)):
        result = _inventory(home, content_hashes=True)
    assert result["reference_scope"]["collections"] == [saved.entry["id"]]
    assert result["source_inspected"] is False
    assert _root(result, saved.workspace)["status"] == "observed"
    assert _entry(result, saved.job / "job.json")["owners"] == [saved.entry["id"]]
    assert not any(row["path"].startswith(str(offline)) for row in result["entries"])
    assert _tree(tmp_path) == before


def test_historical_job_artifacts_remain_referenced_after_new_job(home, tmp_path, monkeypatch):
    saved = _collection(tmp_path, home, monkeypatch, completed=True)
    older = saved.state["stages"]["export"]["output"]
    older_path = saved.job / older
    preparation.prepare_directory(
        saved.config,
        saved.workspace,
        captions="existing",
        offline=True,
        max_distance=0,
        sample_size=1,
        new=True,
        progress=lambda _: None,
    )
    before = _tree(tmp_path)
    with _readonly(monkeypatch, sources=(saved.source,)):
        result = _inventory(home)
    assert _entry(result, older_path / "run.json")["reference_status"] == "referenced"
    assert any(edge["from_path"] == str(saved.job / "job.json") for edge in result["references"])
    assert _tree(tmp_path) == before


def test_collection_filter_preserves_other_owners_and_references_for_shared_model(
    home, tmp_path, monkeypatch
):
    shared = tmp_path / "shared model root"
    first = _collection(tmp_path, home, monkeypatch, "A", models=shared)
    second = _collection(tmp_path, home, monkeypatch, "B", models=shared, captions="model")
    directory = _bundle(second.config)
    before = _tree(tmp_path)
    with _readonly(monkeypatch, sources=(first.source, second.source)):
        result = _inventory(home, collection="A", content_hashes=True)
    assert set(result["reference_scope"]["collections"]) == {first.entry["id"], second.entry["id"]}
    assert set(_root(result, shared)["owners"]) == {first.entry["id"], second.entry["id"]}
    model = _entry(result, directory / "model.onnx")
    assert model["reference_status"] == "referenced"
    assert any(
        edge["owner"] == second.entry["id"] and edge["target"] == str(directory)
        for edge in result["references"]
    )
    assert _tree(tmp_path) == before


def test_all_registered_sources_are_excluded_before_any_configured_root_is_walked(
    home, tmp_path, monkeypatch
):
    second = _collection(tmp_path, home, monkeypatch, "B")
    first = _collection(tmp_path, home, monkeypatch, "A", models=second.source)
    before = _tree(tmp_path)
    original_iterdir = Path.iterdir

    def no_source_walk(path):
        if path == second.source or path.is_relative_to(second.source):
            pytest.fail("Configured root walked another registered collection's source")
        return original_iterdir(path)

    monkeypatch.setattr(Path, "iterdir", no_source_walk)
    with _readonly(monkeypatch, sources=(first.source, second.source)):
        result = _inventory(home, collection="A", content_hashes=True)
    assert _root(result, second.source)["status"] == "excluded"
    assert not any(row["path"].startswith(str(second.source)) for row in result["entries"])
    assert result["reference_scope"]["complete"] is False
    assert result["errors"]
    assert _tree(tmp_path) == before


def test_unresolvable_registered_source_blocks_all_root_admission_before_payload_reads(
    home, tmp_path, monkeypatch
):
    saved = _collection(tmp_path, home, monkeypatch)
    _write(home / "recovery" / "preserved.bin", b"must not inspect")
    registry = home / "collections.json"
    before = _tree(tmp_path)
    original_resolve, original_iterdir, original_open = Path.resolve, Path.iterdir, Path.open

    def denied_source(path, *args, **kwargs):
        if path == saved.source:
            raise PermissionError("registered source alias resolution denied")
        return original_resolve(path, *args, **kwargs)

    def no_owned_walk(path):
        if (
            path == home
            or path.is_relative_to(home)
            or path == saved.workspace
            or path.is_relative_to(saved.workspace)
        ):
            pytest.fail("Unknown source boundary must prevent owned-root traversal")
        return original_iterdir(path)

    def only_registry(path, *args, **kwargs):
        if path != registry and (path.is_relative_to(home) or path.is_relative_to(saved.workspace)):
            pytest.fail("Unknown source boundary must prevent owned payload reads")
        return original_open(path, *args, **kwargs)

    with monkeypatch.context() as patch:
        patch.setattr(Path, "resolve", denied_source)
        patch.setattr(Path, "iterdir", no_owned_walk)
        patch.setattr(Path, "open", only_registry)
        with _readonly(patch, sources=(saved.source,)):
            result = _inventory(home, content_hashes=True)
    assert result["status"] == "partial" and result["reference_scope"]["complete"] is False
    assert result["roots"] and all(root["status"] == "excluded" for root in result["roots"])
    assert not result["entries"]
    assert _tree(tmp_path) == before


def test_equal_copies_and_true_hardlinks_have_separate_accounting_dimensions(
    home, tmp_path, monkeypatch
):
    original = _write(home / "recovery" / "fixture" / "original.bin", b"content")
    copy = _write(original.with_name("copy.bin"), b"content")
    alias = original.with_name("hardlink.bin")
    try:
        os.link(original, alias)
    except OSError as error:
        pytest.skip(f"Native hard-link fixture is unavailable: {error}")
    stat_file = Path.stat

    def measured_allocation(path, *args, **kwargs):
        info = stat_file(path, *args, **kwargs)
        if path in {original, copy, alias}:
            values = {name: getattr(info, name) for name in dir(info) if name.startswith("st_")}
            values["st_blocks"] = 2
            return SimpleNamespace(**values)
        return info

    monkeypatch.setattr(Path, "stat", measured_allocation)
    before = _tree(tmp_path)
    with _readonly(monkeypatch):
        result = _inventory(home, content_hashes=True)
    summary = result["summary"]
    assert summary["files"] == 3 and summary["logical_bytes"] == 21
    assert summary["distinct_file_bytes"] == 14
    assert summary["allocated_bytes"] == 2048
    assert summary["physical_identity_complete"] is True
    assert summary["unique_content_bytes"] == 7 and summary["content_complete"] is True
    assert _entry(result, original)["physical_id"] == _entry(result, alias)["physical_id"]
    assert _entry(result, copy)["physical_id"] != _entry(result, alias)["physical_id"]
    group = next(row for row in result["content_groups"] if row["sha256"] == _sha(original))
    assert set(group["paths"]) == {str(original), str(copy), str(alias)}
    assert _tree(tmp_path) == before


def test_default_accounting_does_not_hash_payload_or_claim_unique_content(home, monkeypatch):
    payload = _write(home / "recovery" / "saved.bin", b"retained payload")
    original = Path.open

    def guard(path, *args, **kwargs):
        if path == payload:
            pytest.fail("Default storage accounting hashed or opened arbitrary payload")
        return original(path, *args, **kwargs)

    monkeypatch.setattr(Path, "open", guard)
    result = _inventory(home)
    assert _entry(result, payload)["logical_bytes"] == len(b"retained payload")
    assert _entry(result, payload)["sha256"] is None
    assert result["summary"]["unique_content_bytes"] is None
    assert result["summary"]["content_complete"] is False
    assert result["content_groups"] == []


def test_unknown_inode_does_not_merge_unrelated_files(home, monkeypatch):
    paths = {_write(home / "recovery" / name, b"abcd") for name in ("one.bin", "two.bin")}
    original = Path.stat

    def unknown_identity(path, *args, **kwargs):
        info = original(path, *args, **kwargs)
        if path in paths:
            values = {name: getattr(info, name) for name in dir(info) if name.startswith("st_")}
            values["st_ino"] = 0
            return SimpleNamespace(**values)
        return info

    monkeypatch.setattr(Path, "stat", unknown_identity)
    result = _inventory(home)
    assert result["summary"]["logical_bytes"] == 8
    assert result["summary"]["distinct_file_bytes"] is None
    assert result["summary"]["physical_identity_complete"] is False
    assert all(_entry(result, path)["physical_id"] is None for path in paths)


@pytest.mark.parametrize("blocks", [0, 3])
def test_allocated_bytes_use_observed_blocks_including_valid_sparse_zero(home, monkeypatch, blocks):
    path = _write(home / "recovery" / "saved.bin", b"one two three")
    original = Path.stat

    def allocated(path_to_stat, *args, **kwargs):
        info = original(path_to_stat, *args, **kwargs)
        if path_to_stat == path:
            values = {name: getattr(info, name) for name in dir(info) if name.startswith("st_")}
            values["st_blocks"] = blocks
            return SimpleNamespace(**values)
        return info

    monkeypatch.setattr(Path, "stat", allocated)
    result = _inventory(home)
    assert _entry(result, path)["allocated_bytes"] == blocks * 512
    assert result["summary"]["allocated_bytes"] == blocks * 512
    assert result["summary"]["allocated_unknown_files"] == 0


def test_unsupported_allocation_measurement_is_unknown_not_logical_size(home, monkeypatch):
    path = _write(home / "recovery" / "saved.bin", b"one two three")
    original = Path.stat

    def no_blocks(path_to_stat, *args, **kwargs):
        info = original(path_to_stat, *args, **kwargs)
        if path_to_stat == path:
            return SimpleNamespace(
                **{
                    name: getattr(info, name)
                    for name in dir(info)
                    if name.startswith("st_") and name != "st_blocks"
                }
            )
        return info

    monkeypatch.setattr(Path, "stat", no_blocks)
    result = _inventory(home)
    assert _entry(result, path)["allocated_bytes"] is None
    assert result["summary"]["allocated_bytes"] is None
    assert result["summary"]["allocated_unknown_files"] == 1
    assert result["summary"]["logical_bytes"] == 13


@pytest.mark.parametrize("hashes", [False, True])
def test_only_verified_unreferenced_model_bundle_can_be_an_orphan_candidate(
    home, monkeypatch, hashes
):
    directory = home / "models" / "swinv2-v3" / ("0" * 40)
    make_bundle(directory, [Label(0, "fixture", 0)], revision="0" * 40)
    with _readonly(monkeypatch):
        result = _inventory(home, content_hashes=hashes)
    model = _entry(result, directory / "model.onnx")
    assert model["reference_status"] == ("orphan_candidate" if hashes else "uncertain")
    assert model["integrity"] == ("verified" if hashes else "not_checked")
    assert model["protected"] is (not hashes)
    assert model["deletion_supported"] is result["deletion_supported"] is False


def test_corrupt_unreferenced_model_is_protected_even_when_content_hashing_succeeds(
    home, monkeypatch
):
    directory = home / "models" / "swinv2-v3" / ("0" * 40)
    make_bundle(directory, [Label(0, "fixture", 0)], revision="0" * 40)
    (directory / "model.onnx").write_bytes(b"corrupt model retained")
    before = _tree(home)
    with _readonly(monkeypatch):
        result = _inventory(home, content_hashes=True)
    model = _entry(result, directory / "model.onnx")
    assert model["reference_status"] == "uncertain" and model["protected"] is True
    assert model["integrity"] != "verified"
    _no_candidates(result)
    assert _tree(home) == before


@pytest.mark.parametrize(
    "unpublished", ["runs/.pending-new-job/state.bin", "collections/unregistered/payload.bin"]
)
def test_unpublished_reference_evidence_protects_an_otherwise_orphan_model(
    home, tmp_path, monkeypatch, unpublished
):
    directory = home / "models" / "swinv2-v3" / ("0" * 40)
    make_bundle(directory, [Label(0, "fixture", 0)], revision="0" * 40)
    retained = _write(home / unpublished, b"unpublished state")
    before = _tree(tmp_path)
    with _readonly(monkeypatch):
        result = _inventory(home, content_hashes=True)
    assert result["reference_scope"]["complete"] is False
    model = _entry(result, directory / "model.onnx")
    assert model["integrity"] == "verified"
    assert model["reference_status"] == "uncertain" and model["protected"] is True
    assert "incomplete_reference_scope" in model["protection_reasons"]
    assert _entry(result, retained)["logical_bytes"] == len(b"unpublished state")
    assert _entry(result, retained)["protected"] is True
    _no_candidates(result)
    assert _tree(tmp_path) == before


@pytest.mark.parametrize(
    "relative,category",
    [
        ("scores/ns/aa/.pending-score", "pending"),
        ("runs/.pending-export/payload.bin", "pending"),
        ("recovery/scores/no-receipt.bin", "backup"),
        ("operations/removed/captions/a.txt", "backup"),
        ("collections/unregistered/.pending-state", "pending"),
    ],
)
def test_pending_and_backup_files_are_protected_without_receipts(
    home, tmp_path, monkeypatch, relative, category
):
    path = _write(home / relative, b"recoverable bytes")
    before = _tree(tmp_path)
    with _readonly(monkeypatch):
        result = _inventory(home, content_hashes=True)
    record = _entry(result, path)
    assert record["category"] == category
    assert record["protected"] is True and record["protection_reasons"]
    assert record["reference_status"] != "orphan_candidate"
    assert _tree(tmp_path) == before


def test_registered_job_metadata_damage_preserves_accounting_and_reference_uncertainty(
    home, tmp_path, monkeypatch
):
    saved = _collection(tmp_path, home, monkeypatch)
    (saved.job / "job.json").write_bytes(b"{damaged")
    payload = _write(saved.workspace / "attempts" / ".pending-fixture" / "file.bin", b"retained")
    before = _tree(tmp_path)
    with _readonly(monkeypatch, sources=(saved.source,)):
        result = _inventory(home, content_hashes=True)
    assert result["status"] == "partial" and result["reference_scope"]["complete"] is False
    assert result["errors"] and _entry(result, payload)["protected"] is True
    _no_candidates(result)
    assert _tree(tmp_path) == before


def test_missing_registered_workspace_is_visible_and_does_not_hide_other_owned_files(
    home, tmp_path, monkeypatch
):
    saved = _collection(tmp_path, home, monkeypatch)
    saved.workspace.rename(tmp_path / "disconnected workspace")
    backup = _write(home / "recovery" / "saved.bin", b"backup")
    with _readonly(monkeypatch, sources=(saved.source,)):
        result = _inventory(home)
    assert _root(result, saved.workspace)["status"] == "missing"
    assert result["reference_scope"]["complete"] is False
    assert _entry(result, backup)["logical_bytes"] == 6
    _no_candidates(result)


def test_unreadable_root_is_not_reported_missing_or_complete(home, monkeypatch):
    root = home / "models"
    _write(root / "retained.bin", b"private")
    _stat_error(monkeypatch, root, PermissionError("model root denied"))
    with _readonly(monkeypatch):
        result = _inventory(home)
    assert _root(result, root)["status"] == "unreadable"
    assert result["status"] == "partial"
    assert result["summary"]["logical_complete"] is False
    assert result["reference_scope"]["complete"] is False
    _no_candidates(result)


def test_linked_payload_is_reported_without_following_its_target(home, tmp_path, monkeypatch):
    outside = _write(tmp_path / "outside" / "secret.bin", b"external secret")
    link = home / "recovery" / "linked"
    link.parent.mkdir(parents=True)
    try:
        link.symlink_to(outside.parent, target_is_directory=True)
    except OSError as error:
        pytest.skip(f"Native symlink fixture is unavailable: {error}")
    before = outside.read_bytes(), outside.stat().st_mtime_ns
    with _readonly(monkeypatch, sources=(outside.parent,)):
        result = _inventory(home, content_hashes=True)
    assert _entry(result, link)["kind"] == "link"
    assert _entry(result, link)["protected"] is True
    assert not any(row["path"].startswith(str(link / "secret.bin")) for row in result["entries"])
    assert (outside.read_bytes(), outside.stat().st_mtime_ns) == before


@pytest.mark.parametrize("selection", ["explicit", "environment"])
def test_linked_home_ancestor_is_rejected_before_resolving_away_the_link(
    home, tmp_path, monkeypatch, selection
):
    home.mkdir()
    alias = tmp_path / "linked-home-parent"
    try:
        alias.symlink_to(home, target_is_directory=True)
    except OSError as error:
        pytest.skip(f"Native symlink fixture is unavailable: {error}")
    nested = alias / "data"
    monkeypatch.setenv("TRAINIME_HOME", str(nested))
    with _readonly(monkeypatch), pytest.raises(ValueError, match="[Ll]ink"):
        _inventory(nested if selection == "explicit" else None)
    assert not (home / "data").exists()


@pytest.mark.parametrize("selection", ["explicit", "environment"])
def test_lexical_reparse_segment_cannot_disappear_through_parent_normalization(
    home, tmp_path, monkeypatch, selection
):
    alias = home / "reparse-segment"
    _write(alias / "preserved.bin", b"owned bytes")
    unresolved = alias / ".." / "selected-home"
    original = Path.stat
    before = _tree(tmp_path)

    def reparse_metadata(path, *args, **kwargs):
        info = original(path, *args, **kwargs)
        if path == alias:
            values = {name: getattr(info, name) for name in dir(info) if name.startswith("st_")}
            values["st_file_attributes"] = values.get("st_file_attributes", 0) | 0x400
            return SimpleNamespace(**values)
        return info

    with monkeypatch.context() as patch:
        patch.setattr(Path, "stat", reparse_metadata)
        patch.setenv("TRAINIME_HOME", str(unresolved))
        with _readonly(patch), pytest.raises(ValueError, match="[Ll]ink"):
            _inventory(unresolved if selection == "explicit" else None)
    assert _tree(tmp_path) == before


def test_exact_storage_commands_preserve_home_collection_and_hash_mode(
    home, tmp_path, monkeypatch, capsys
):
    saved = _collection(tmp_path, home, monkeypatch, "Named café")
    before = _tree(tmp_path)
    with _readonly(monkeypatch, sources=(saved.source,)):
        assert (
            dataset_main(
                [
                    "storage",
                    "--home",
                    str(home),
                    "--collection",
                    "Named café",
                    "--content-hashes",
                    "--json",
                ]
            )
            == 0
        )
    result = json.loads(capsys.readouterr().out)
    assert result["selection"] == {"collection": "Named café", "content_hashes": True}
    repeat = next(command for command in result["commands"] if command["argv"][1] == "storage")
    assert repeat["argv"][repeat["argv"].index("--home") + 1] == str(home)
    assert repeat["argv"][repeat["argv"].index("--collection") + 1] == "Named café"
    assert "--content-hashes" in repeat["argv"]
    assert repeat["powershell"].startswith("& ") or "$env:TRAINIME_HOME" in repeat["powershell"]
    assert "''" in repeat["powershell"]
    assert shlex.split(repeat["posix"])[-len(repeat["argv"]) :] == repeat["argv"]
    for command in result["commands"]:
        assert not set(command["argv"]) & {"delete", "cleanup", "repair", "resume"}
    assert _tree(tmp_path) == before


def test_unknown_collection_selector_fails_read_only(home, tmp_path, monkeypatch, capsys):
    before = _tree(tmp_path)
    with _readonly(monkeypatch):
        assert (
            dataset_main(["storage", "--home", str(home), "--collection", "unknown", "--json"]) == 2
        )
    result = json.loads(capsys.readouterr().out)
    assert result["status"] == "failed"
    assert _tree(tmp_path) == before and not home.exists()


@pytest.mark.parametrize("damage", ["missing", "stale"])
def test_saved_output_identity_failure_is_visible_and_prevents_orphan_claims(
    home, tmp_path, monkeypatch, damage
):
    saved = _collection(tmp_path, home, monkeypatch, completed=True)
    output = saved.job / saved.state["stages"]["export"]["output"]
    metadata = output / "run.json"
    if damage == "missing":
        metadata.unlink()
    else:
        document = json.loads(metadata.read_bytes())
        document["inspection_fixture"] = "same path rewritten after checkpoint"
        _json(metadata, document)
    before = _tree(tmp_path)
    with _readonly(monkeypatch, sources=(saved.source,)):
        result = _inventory(home, content_hashes=True)
    assert result["reference_scope"]["complete"] is False
    assert result["status"] == "partial"
    matching = [edge for edge in result["references"] if edge["target"] == str(output)]
    assert matching
    assert any(
        edge["status"] == ("missing" if damage == "missing" else "mismatch") for edge in matching
    )
    assert all(
        edge["identity_path"] == str(metadata) for edge in matching if edge["expected_sha256"]
    )
    _no_candidates(result)
    assert _tree(tmp_path) == before


def test_out_of_scope_declared_input_is_kept_as_locator_without_opening_target(
    home, tmp_path, monkeypatch
):
    saved = _collection(tmp_path, home, monkeypatch, completed=True)
    outside = _write(tmp_path / "outside references" / "run.json", b"private external metadata")
    run = saved.config.runs / "recaption-fixture"
    _json(
        run / "run.json",
        {
            "schema_version": 1,
            "stage": "recaption",
            "status": "completed",
            "source": str(saved.source),
            "files": {},
            "parent_run": str(outside.parent),
        },
    )
    before = _tree(tmp_path)
    with _readonly(monkeypatch, sources=(saved.source, outside.parent)):
        result = _inventory(home)
    assert any(edge["target"] == str(outside.parent) for edge in result["references"])
    assert not any(row["path"].startswith(str(outside.parent)) for row in result["entries"])
    assert result["reference_scope"]["complete"] is False
    assert _tree(tmp_path) == before


def test_recaption_parent_reference_is_not_lost_by_generic_catalog_projection(
    home, tmp_path, monkeypatch
):
    saved = _collection(tmp_path, home, monkeypatch)
    parent = saved.config.runs / "older captions"
    child = saved.config.runs / "recaption"
    _json(
        parent / "run.json",
        {
            "schema_version": 1,
            "stage": "tagging",
            "status": "completed",
            "source": str(saved.source),
            "files": {},
        },
    )
    _json(
        child / "run.json",
        {
            "schema_version": 1,
            "stage": "recaption",
            "status": "completed",
            "source": str(saved.source),
            "files": {},
            "parent_run": str(parent),
        },
    )
    result = _inventory(home)
    parent_edges = [edge for edge in result["references"] if edge["target"] == str(parent)]
    assert parent_edges and any(
        edge["from_path"] == str(child / "run.json") for edge in parent_edges
    )
    assert _entry(result, parent / "run.json")["reference_status"] == "referenced"


@pytest.mark.parametrize(
    "inputs",
    [["unreadable reference shape"], {"before": "not a record"}],
    ids=["malformed-container", "malformed-child"],
)
def test_malformed_declared_input_evidence_is_not_silently_dropped(
    home, tmp_path, monkeypatch, inputs
):
    saved = _collection(tmp_path, home, monkeypatch)
    run = saved.config.runs / "malformed inputs"
    _json(
        run / "run.json",
        {
            "schema_version": 1,
            "stage": "recaption",
            "status": "completed",
            "source": str(saved.source),
            "files": {},
            "inputs": inputs,
        },
    )
    before = _tree(tmp_path)
    with _readonly(monkeypatch, sources=(saved.source,)):
        result = _inventory(home, content_hashes=True)
    assert result["reference_scope"]["complete"] is False
    assert any(error["code"] == "reference_invalid" for error in result["errors"])
    assert "incomplete_reference_scope" in _entry(result, run / "run.json")["protection_reasons"]
    _no_candidates(result)
    assert _tree(tmp_path) == before


def test_completed_and_corrupt_recovery_receipts_never_expire_backup_protection(
    home, tmp_path, monkeypatch
):
    operation = home / "operations" / "removed"
    backup = _write(operation / "captions" / "image.txt", b"retained caption")
    plan = operation / "plan.json"
    _json(
        plan,
        [
            {
                "image": "image.png",
                "caption": "image.txt",
                "status": "ready",
                "image_sha256": "a" * 64,
                "caption_sha256": _sha(backup),
            }
        ],
    )
    receipt = operation / "operation.json"
    _json(
        receipt,
        {
            "schema_version": 1,
            "action": "remove",
            "source": str(tmp_path / "offline source"),
            "status": "completed",
            "backup": str(operation / "captions"),
            "plan_sha256": _sha(plan),
            "journal_sha256": None,
            "updated_at": "2026-11-14T00:00:00+00:00",
        },
    )
    first = _inventory(home, content_hashes=True)
    assert _entry(first, backup)["protected"] is True
    assert _entry(first, backup)["category"] == "backup"
    receipt.write_bytes(b"{broken")
    before = _tree(tmp_path)
    with _readonly(monkeypatch):
        damaged = _inventory(home, content_hashes=True)
    assert _entry(damaged, backup)["protected"] is True
    assert _entry(damaged, backup)["reference_status"] != "orphan_candidate"
    assert damaged["errors"] and damaged["reference_scope"]["complete"] is False
    assert _tree(tmp_path) == before


def test_unreadable_file_keeps_partial_logical_accounting_without_zero_fallback(home, monkeypatch):
    visible = _write(home / "recovery" / "visible.bin", b"visible")
    denied = _write(home / "recovery" / "denied.bin", b"inaccessible")
    _stat_error(monkeypatch, denied, PermissionError("file metadata denied"))
    with _readonly(monkeypatch):
        result = _inventory(home)
    assert _entry(result, visible)["logical_bytes"] == 7
    assert _entry(result, denied)["logical_bytes"] is None
    assert _entry(result, denied)["state"] == "unreadable"
    assert result["summary"]["logical_bytes"] == 7
    assert result["summary"]["logical_complete"] is False


def test_hashing_detects_content_read_failure_and_keeps_payload_unchanged(home, monkeypatch):
    payload = _write(home / "recovery" / "denied.bin", b"still present")
    before = payload.read_bytes(), payload.stat().st_mtime_ns
    original = Path.open

    def unreadable(path, *args, **kwargs):
        if path == payload:
            raise PermissionError("hashing access denied")
        return original(path, *args, **kwargs)

    with monkeypatch.context() as patch:
        patch.setattr(Path, "open", unreadable)
        with _readonly(patch):
            result = _inventory(home, content_hashes=True)
    assert _entry(result, payload)["sha256"] is None
    assert _entry(result, payload)["protected"] is True
    assert result["summary"]["content_complete"] is False
    assert result["summary"]["unique_content_bytes"] is None
    assert (payload.read_bytes(), payload.stat().st_mtime_ns) == before


def test_opened_file_identity_drift_invalidates_hash_without_mutating_payload(home, monkeypatch):
    payload = _write(home / "recovery" / "changed.bin", b"stable actual bytes")
    identity = payload.stat()
    before = payload.read_bytes(), identity.st_mtime_ns
    original = os.fstat

    def different_opened_size(descriptor):
        info = original(descriptor)
        if (info.st_dev, info.st_ino) == (identity.st_dev, identity.st_ino):
            values = {name: getattr(info, name) for name in dir(info) if name.startswith("st_")}
            values["st_size"] += 1
            return SimpleNamespace(**values)
        return info

    monkeypatch.setattr(os, "fstat", different_opened_size)
    with _readonly(monkeypatch):
        result = _inventory(home, content_hashes=True)
    record = _entry(result, payload)
    assert record["sha256"] is None and record["protected"] is True
    assert record["state"] in {"changed", "unreadable"}
    assert result["summary"]["content_complete"] is False
    assert (payload.read_bytes(), payload.stat().st_mtime_ns) == before


def test_changed_directory_membership_invalidates_inventory_completeness(home, monkeypatch):
    root = home / "recovery"
    _write(root / "present.bin", b"present")
    original = Path.iterdir
    count = 0

    def changing_membership(path):
        nonlocal count
        children = list(original(path))
        if path == root:
            count += 1
            if count > 1:
                children.append(root / "appeared-during-read.bin")
        return iter(children)

    monkeypatch.setattr(Path, "iterdir", changing_membership)
    result = _inventory(home)
    assert _root(result, root)["status"] == "changed"
    assert result["summary"]["logical_complete"] is False
    assert result["reference_scope"]["complete"] is False
    _no_candidates(result)


def test_saved_cache_namespace_is_referenced_without_runtime_or_cache_repair(
    home, tmp_path, monkeypatch
):
    saved = _collection(tmp_path, home, monkeypatch, completed=True, captions="model")
    run = saved.job / saved.state["stages"]["tagging"]["output"]
    namespace = json.loads((run / "run.json").read_bytes())["cache_namespace"]
    cache = next((saved.config.scores / namespace).rglob("*.npz"))
    unrelated = _write(saved.config.scores / "another-namespace" / "unknown.npz", b"other cache")
    before = _tree(tmp_path)
    with _readonly(monkeypatch, sources=(saved.source,)):
        result = _inventory(home)
    assert _entry(result, cache)["reference_status"] == "referenced"
    assert _entry(result, unrelated)["reference_status"] == "uncertain"
    assert any(
        edge["target"] == str(saved.config.scores / namespace)
        and edge["from_path"] == str(run / "run.json")
        for edge in result["references"]
    )
    assert _tree(tmp_path) == before


@pytest.mark.parametrize("condition", ["unowned_root", "invalid_namespace"])
def test_unbound_cache_namespace_remains_uncertain_without_invented_ownership(
    home, tmp_path, monkeypatch, condition
):
    saved = _collection(tmp_path, home, monkeypatch)
    namespace = "a" * 64 if condition == "unowned_root" else "unverified-namespace"
    cache = _write(saved.config.scores / namespace / "vector.npz", b"retained cache")
    root = (
        saved.config.runs
        if condition == "unowned_root"
        else saved.job / saved.state["stages"]["inventory"]["attempt"] / "runs"
    )
    run = root / "unverified tagging"
    _json(
        run / "run.json",
        {
            "schema_version": 1,
            "stage": "tagging",
            "status": "completed",
            "source": str(saved.source),
            "files": {},
            "cache_namespace": namespace,
        },
    )
    before = _tree(tmp_path)
    with _readonly(monkeypatch, sources=(saved.source,)):
        result = _inventory(home)
    assert _entry(result, cache)["reference_status"] == "uncertain"
    assert _entry(result, cache)["protected"] is True
    assert result["reference_scope"]["complete"] is False
    assert any(error["code"] == "cache_reference_unknown" for error in result["errors"])
    assert _tree(tmp_path) == before


@pytest.mark.parametrize("entry", ["launcher", "module"])
def test_storage_empty_inventory_without_optional_inference_dependencies(tmp_path, entry):
    source = Path(__file__).resolve().parents[1] / "src"
    missing_home = tmp_path / "absent application"
    script = r"""
import importlib.abc, runpy, sys
class DenyInference(importlib.abc.MetaPathFinder):
    def find_spec(self, fullname, path=None, target=None):
        if fullname.split('.')[0] in {'numpy', 'onnx', 'onnxruntime', 'huggingface_hub'}:
            raise ImportError('deliberately unavailable: ' + fullname)
sys.meta_path.insert(0, DenyInference())
args = ['storage', '--home', sys.argv[1], '--json']
if sys.argv[2] == 'launcher':
    from image_dataset_train.bootstrap import dataset_main
    raise SystemExit(dataset_main(args))
sys.argv = ['dataset', *args]
runpy.run_module('image_dataset_train', run_name='__main__')
"""
    result = subprocess.run(
        [sys.executable, "-X", "utf8", "-c", script, str(missing_home), entry],
        env={
            **os.environ,
            "PYTHONPATH": str(source),
            "PYTHONDONTWRITEBYTECODE": "1",
            "TRAINIME_HOME": str(missing_home),
        },
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )
    assert result.returncode == 0, result.stderr
    document = json.loads(result.stdout)
    assert document["schema_version"] == 1
    assert not missing_home.exists()


def test_registered_storage_inventory_remains_usable_without_inference_extras(
    home, tmp_path, monkeypatch
):
    saved = _collection(tmp_path, home, monkeypatch, completed=True)
    source = Path(__file__).resolve().parents[1] / "src"
    before = _tree(tmp_path)
    script = r"""
import importlib.abc, sys
class DenyInference(importlib.abc.MetaPathFinder):
    def find_spec(self, fullname, path=None, target=None):
        if fullname.split('.')[0] in {'numpy', 'onnx', 'onnxruntime', 'huggingface_hub'}:
            raise ImportError('deliberately unavailable: ' + fullname)
sys.meta_path.insert(0, DenyInference())
from image_dataset_train.bootstrap import dataset_main
raise SystemExit(dataset_main(['storage', '--home', sys.argv[1], '--json']))
"""
    result = subprocess.run(
        [sys.executable, "-X", "utf8", "-c", script, str(home)],
        env={**os.environ, "PYTHONPATH": str(source), "PYTHONDONTWRITEBYTECODE": "1"},
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )
    assert result.returncode == 0, result.stderr
    document = json.loads(result.stdout)
    assert saved.entry["id"] in document["reference_scope"]["collections"]
    assert _entry(document, saved.job / "job.json")["logical_bytes"] > 0
    assert not any("deliberately unavailable" in error["message"] for error in document["errors"])
    assert _tree(tmp_path) == before


def test_storage_import_failure_does_not_fall_through_operational_logging(
    home, tmp_path, monkeypatch, capsys
):
    original = builtins.__import__

    def reject(name, *args, **kwargs):
        if name == "image_dataset_train.storage_inventory_cli":
            raise ImportError("storage command deliberately unavailable")
        return original(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", reject)
    before = _tree(tmp_path)
    with _readonly(monkeypatch):
        assert dataset_main(["storage", "--json"]) == 2
    result = json.loads(capsys.readouterr().out)
    assert result["status"] == "failed"
    assert result["error"]["type"] == "ImportError"
    assert _tree(tmp_path) == before and not home.exists()


@pytest.mark.parametrize("option", ["--delete", "--cleanup", "--expire-backups"])
def test_storage_exposes_no_cleanup_operation(home, tmp_path, monkeypatch, option):
    before = _tree(tmp_path)
    with _readonly(monkeypatch), pytest.raises(SystemExit) as error:
        dataset_main(["storage", "--home", str(home), option])
    assert error.value.code == 2
    assert _tree(tmp_path) == before
