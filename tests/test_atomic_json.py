"""The shared JSON publication boundary preserves old bytes and recoverable failures."""

from __future__ import annotations

import errno
import importlib
import inspect
import json
import math
import os
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest
from test_reviews import prepared as prepared

from image_dataset_train import atomic_json as persistence
from image_dataset_train import diagnostics, model_bundle, operations
from image_dataset_train.preferences import Preferences
from image_dataset_train.reviews import ReviewStore, review_image


def pending(directory):
    return set(directory.glob(".pending-*"))


def snapshot(directory):
    return {p.relative_to(directory): p.read_bytes() for p in directory.rglob("*") if p.is_file()}


class FaultStream:
    """Keep real file ownership while interrupting one observable I/O stage."""

    def __init__(self, stream, stage, error, *, close_error=None, events=None):
        self.stream = stream
        self.stage = stage
        self.error = error
        self.close_error = close_error
        self.events = events if events is not None else []
        self.writes = 0

    def write(self, value):
        self.writes += 1
        self.events.append("write")
        if self.stage == "write" and self.writes == 3:
            raise self.error
        return self.stream.write(value)

    def flush(self):
        self.events.append("flush")
        if self.stage == "flush":
            raise self.error
        return self.stream.flush()

    def fileno(self):
        return self.stream.fileno()

    @property
    def closed(self):
        return self.stream.closed

    def close(self):
        self.events.append("close")
        self.stream.close()
        if self.stage == "close":
            raise self.error
        if self.close_error is not None:
            raise self.close_error

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()


def install_fault(patch, stage, error, *, close_error=None):
    opened = []
    original_open = os.fdopen

    def open_stream(fd, *args, **kwargs):
        stream = FaultStream(
            original_open(fd, *args, **kwargs), stage, error, close_error=close_error
        )
        opened.append(stream)
        return stream

    patch.setattr(persistence.os, "fdopen", open_stream)
    if stage == "serialize":

        def fail_dump(value, stream, **kwargs):
            stream.write('{"partial":')
            raise error

        patch.setattr(persistence.json, "dump", fail_dump)
    elif stage in {"fsync", "replace"}:

        def fail(*args, **kwargs):
            raise error

        patch.setattr(persistence.os, stage, fail)
    return opened


@pytest.mark.parametrize("exists", [False, True])
@pytest.mark.parametrize("stage", ["serialize", "write", "flush", "fsync", "close", "replace"])
def test_failed_stage_preserves_destination_closes_owned_file_and_retry(
    tmp_path, monkeypatch, exists, stage
):
    target = tmp_path / "metadata.json"
    original = b"previous exact revision\r\n"
    if exists:
        target.write_bytes(original)
    unrelated = tmp_path / ".pending-unrelated"
    unrelated.write_bytes(b"another operation owns this")
    error = OSError(errno.ENOSPC, f"generated {stage} interruption")
    original_args = error.args
    with monkeypatch.context() as patch:
        opened = install_fault(patch, stage, error)
        with pytest.raises(OSError) as caught:
            persistence.atomic_json(target, {"revision": 2, "caption": "猫"})
    assert caught.value is error and error.args == original_args and error.errno == errno.ENOSPC
    assert target.read_bytes() == original if exists else not target.exists()
    assert opened and all(stream.closed for stream in opened)
    retained = pending(tmp_path) - {unrelated}
    if stage == "replace":
        assert len(retained) == 1
        assert json.loads(next(iter(retained)).read_bytes()) == {"revision": 2, "caption": "猫"}
        notes = persistence.json_error_message(error)
        assert "outcome is unconfirmed" in notes
        assert str(next(iter(retained))) in notes
    else:
        assert not retained
    assert unrelated.read_bytes() == b"another operation owns this"
    assert str(target) in "\n".join(error.__notes__)
    persistence.atomic_json(target, {"revision": 2, "caption": "猫"})
    assert json.loads(target.read_bytes()) == {"revision": 2, "caption": "猫"}
    assert pending(tmp_path) == {unrelated} | retained


@pytest.mark.parametrize("exists", [False, True])
def test_success_replaces_only_after_flushed_synced_closed_complete_bytes(
    tmp_path, monkeypatch, exists
):
    target = tmp_path / "new parent [猫]" / "metadata.json"
    if exists:
        target.parent.mkdir()
        target.write_bytes(b"old")
    events, opened = [], []
    real_open, real_sync, real_replace = os.fdopen, os.fsync, os.replace
    expected = b'{\n  "a": [\n    1,\n    true,\n    null\n  ],\n  "z": "\xe7\x8c\xab"\n}\n'

    def open_stream(fd, *args, **kwargs):
        stream = FaultStream(real_open(fd, *args, **kwargs), None, None, events=events)
        opened.append(stream)
        return stream

    def sync(fd):
        assert opened and not opened[0].closed
        assert "flush" in events
        events.append("sync")
        return real_sync(fd)

    def publish(source, destination):
        assert Path(source).parent == target.parent and Path(destination) == target
        assert all(stream.closed for stream in opened)
        assert Path(source).read_bytes() == expected
        assert target.read_bytes() == b"old" if exists else not target.exists()
        assert events.index("flush") < events.index("sync") < events.index("close")
        events.append("replace")
        return real_replace(source, destination)

    with monkeypatch.context() as patch:
        patch.setattr(persistence.os, "fdopen", open_stream)
        patch.setattr(persistence.os, "fsync", sync)
        patch.setattr(persistence.os, "replace", publish)
        assert persistence.atomic_json(target, {"z": "猫", "a": [1, True, None]}) is None
    assert events[-1] == "replace"
    assert target.read_bytes() == expected and not pending(target.parent)


@pytest.mark.parametrize(
    "value,expected",
    [
        (None, b"null\n"),
        (True, b"true\n"),
        (("first", 3), b'[\n  "first",\n  3\n]\n'),
        ({2: "two", 1: "one"}, b'{\n  "1": "one",\n  "2": "two"\n}\n'),
        ([math.nan, math.inf, -math.inf], b"[\n  NaN,\n  Infinity,\n  -Infinity\n]\n"),
        ("embedded\r\nline", b'"embedded\\r\\nline"\n'),
    ],
)
def test_existing_json_value_and_byte_contract_is_preserved(tmp_path, value, expected):
    target = tmp_path / "metadata.json"
    persistence.atomic_json(target, value)
    assert target.read_bytes() == expected


@pytest.mark.parametrize("kind", ["unsupported", "circular", "mixed_keys", "surrogate"])
def test_actual_encoder_rejections_preserve_prior_bytes_and_remove_owned_temp(tmp_path, kind):
    value = {
        "unsupported": object(),
        "mixed_keys": {1: "one", "1": "text"},
        "surrogate": "\ud800",
    }.get(kind)
    if kind == "circular":
        value = []
        value.append(value)
    target = tmp_path / "metadata.json"
    target.write_bytes(b"prior state")
    with pytest.raises((TypeError, ValueError, UnicodeError)):
        persistence.atomic_json(target, value)
    assert target.read_bytes() == b"prior state" and not pending(tmp_path)


def test_fdopen_failure_closes_raw_descriptor_and_removes_owned_temp(tmp_path, monkeypatch):
    target = tmp_path / "metadata.json"
    target.write_bytes(b"prior state")
    error, descriptors = OSError(errno.EMFILE, "generated stream wrapping failure"), []

    def fail_open(descriptor, *args, **kwargs):
        descriptors.append(descriptor)
        raise error

    with monkeypatch.context() as patch:
        patch.setattr(persistence.os, "fdopen", fail_open)
        with pytest.raises(OSError) as caught:
            persistence.atomic_json(target, {"revision": 1})
    assert caught.value is error and len(descriptors) == 1
    with pytest.raises(OSError) as closed:
        os.fstat(descriptors[0])
    assert closed.value.errno == errno.EBADF
    assert target.read_bytes() == b"prior state" and not pending(tmp_path)


@pytest.mark.parametrize("primary_stage", ["write", "fsync"])
def test_secondary_close_failure_never_masks_the_primary_failure(
    tmp_path, monkeypatch, primary_stage
):
    target = tmp_path / "metadata.json"
    target.write_bytes(b"prior state")
    primary = OSError(errno.ENOSPC, "generated primary failure")
    secondary = OSError(errno.EIO, "generated close failure")
    with monkeypatch.context() as patch:
        opened = install_fault(patch, primary_stage, primary, close_error=secondary)
        with pytest.raises(OSError) as caught:
            persistence.atomic_json(target, {"revision": 2})
    assert caught.value is primary and primary.errno == errno.ENOSPC
    assert "close" in "\n".join(primary.__notes__).lower()
    assert target.read_bytes() == b"prior state" and not pending(tmp_path)
    assert all(stream.closed for stream in opened)


def test_cleanup_failure_retains_exact_owned_path_and_original_error(tmp_path, monkeypatch):
    target = tmp_path / "metadata.json"
    target.write_bytes(b"prior state")
    unrelated = tmp_path / ".pending-other-owner"
    unrelated.write_bytes(b"untouched")
    error = PermissionError(errno.EACCES, "generated synchronization lock")
    original_unlink = Path.unlink
    attempted = []

    def deny_owned_unlink(path, *args, **kwargs):
        if path.parent == tmp_path and path.name.startswith(".pending-") and path != unrelated:
            attempted.append(path)
            raise PermissionError(errno.EACCES, "generated cleanup lock")
        return original_unlink(path, *args, **kwargs)

    with monkeypatch.context() as patch:
        install_fault(patch, "fsync", error)
        patch.setattr(Path, "unlink", deny_owned_unlink)
        with pytest.raises(PermissionError) as caught:
            persistence.atomic_json(target, {"revision": 2})
    assert caught.value is error and error.errno == errno.EACCES
    retained = pending(tmp_path) - {unrelated}
    assert len(retained) == len(attempted) == 1 and retained == set(attempted)
    saved = retained.pop()
    assert json.loads(saved.read_bytes()) == {"revision": 2}
    notes = "\n".join(error.__notes__)
    assert str(saved) in notes and str(target) in notes
    assert "do not treat it as published" in notes and "generated cleanup lock" in notes
    assert target.read_bytes() == b"prior state" and unrelated.read_bytes() == b"untouched"
    # Retry owns a different temporary; it must not sweep a retained predecessor.
    persistence.atomic_json(target, {"revision": 3})
    assert json.loads(target.read_bytes()) == {"revision": 3}
    assert saved.is_file() and unrelated.is_file()
    visible = diagnostics.failure_text(error, diagnostics.EventLog(tmp_path, enabled=False))
    assert str(saved) in visible and str(target) in visible
    assert "ACCESS_DENIED" in visible


@pytest.mark.parametrize("primary_stage", [None, "write"])
def test_raw_descriptor_close_failure_does_not_retry_or_mask_prior_failure(
    tmp_path, monkeypatch, primary_stage
):
    target = tmp_path / "metadata.json"
    target.write_bytes(b"prior state")
    primary = OSError(errno.ENOSPC, "generated earlier write failure")
    closing = OSError(errno.EIO, "generated descriptor close failure")
    real_close, closed = os.close, []

    def fail_close(fd):
        closed.append(fd)
        real_close(fd)
        raise closing

    with monkeypatch.context() as patch:
        install_fault(patch, primary_stage, primary)
        patch.setattr(persistence.os, "close", fail_close)
        with pytest.raises(OSError) as caught:
            persistence.atomic_json(target, {"revision": 2})
    assert caught.value is (primary if primary_stage else closing)
    assert len(closed) == 1  # Closing a recycled descriptor is not safe recovery.
    assert target.read_bytes() == b"prior state" and not pending(tmp_path)


def test_success_does_not_unlink_a_reused_temporary_name(tmp_path, monkeypatch):
    target = tmp_path / "metadata.json"
    replace = os.replace
    reused = []

    def publish_and_reuse(source, destination):
        replace(source, destination)
        path = Path(source)
        path.write_bytes(b"another owner created this after replacement")
        reused.append(path)

    with monkeypatch.context() as patch:
        patch.setattr(persistence.os, "replace", publish_and_reuse)
        persistence.atomic_json(target, {"revision": 1})
    assert json.loads(target.read_bytes()) == {"revision": 1}
    assert len(reused) == 1 and reused[0].read_bytes() == (
        b"another owner created this after replacement"
    )


@pytest.mark.parametrize("boundary", ["before", "after"])
def test_real_replace_line_interruption_never_unlinks_an_uncertain_pending_name(tmp_path, boundary):
    target = tmp_path / "metadata.json"
    target.write_bytes(b"prior state")
    error = KeyboardInterrupt("generated replacement boundary interruption")
    published = b'{\n  "revision": 2\n}\n'
    foreign = b"another owner reused the name after the completed rename"
    source, first = inspect.getsourcelines(persistence.atomic_json)
    replace_line = first + next(i for i, line in enumerate(source) if "os.replace(" in line)
    captured = {}

    def interrupt(frame, event, value):
        if frame.f_code is not persistence.atomic_json.__code__:
            return None
        if event != "line":
            return interrupt
        if frame.f_lineno == replace_line:
            files = pending(tmp_path)
            assert len(files) == 1
            captured["pending"] = next(iter(files))
            if boundary == "before":
                raise error
        elif boundary == "after" and "pending" in captured:
            assert target.read_bytes() == published
            assert not captured["pending"].exists()
            captured["pending"].write_bytes(foreign)
            raise error
        return interrupt

    prior_trace = sys.gettrace()
    assert inspect.isbuiltin(persistence.os.replace)  # No replacement-call stub is used.
    try:
        sys.settrace(interrupt)
        with pytest.raises(KeyboardInterrupt) as caught:
            persistence.atomic_json(target, {"revision": 2})
    finally:
        sys.settrace(prior_trace)
    assert caught.value is error
    assert target.read_bytes() == (b"prior state" if boundary == "before" else published)
    assert captured["pending"].read_bytes() == (published if boundary == "before" else foreign)
    if boundary == "before":
        message = persistence.json_error_message(error)
        assert "outcome is unconfirmed" in message
        assert str(target) in message and str(captured["pending"]) in message
    # CPython can deliver the final return-line trace outside the exception region.
    # No writer note is required there; preserving both byte sequences still is.


def test_real_replace_return_interruption_reports_uncertainty_without_unlinking(tmp_path):
    target = tmp_path / "metadata.json"
    target.write_bytes(b"prior state")
    error = KeyboardInterrupt("generated native replacement return interruption")
    published = b'{\n  "revision": 2\n}\n'
    foreign = b"a different owner reused the name"
    captured = {}

    def interrupt(frame, event, function):
        if function is not os.replace:
            return
        if event == "c_call":
            files = pending(tmp_path)
            assert len(files) == 1
            captured["pending"] = next(iter(files))
        elif event == "c_return":
            assert target.read_bytes() == published and not captured["pending"].exists()
            captured["pending"].write_bytes(foreign)
            raise error

    prior_profile = sys.getprofile()
    assert inspect.isbuiltin(persistence.os.replace)
    try:
        sys.setprofile(interrupt)
        with pytest.raises(KeyboardInterrupt) as caught:
            persistence.atomic_json(target, {"revision": 2})
    finally:
        sys.setprofile(prior_profile)
    assert caught.value is error and target.read_bytes() == published
    assert captured["pending"].read_bytes() == foreign
    message = persistence.json_error_message(error)
    assert "outcome is unconfirmed" in message
    assert str(target) in message and str(captured["pending"]) in message


def test_temp_creation_failure_preserves_destination_and_reports_target(tmp_path, monkeypatch):
    target = tmp_path / "metadata.json"
    target.write_bytes(b"prior state")
    error = OSError(errno.ENOSPC, "generated temporary allocation failure")

    def fail(*args, **kwargs):
        raise error

    with monkeypatch.context() as patch:
        patch.setattr(persistence.tempfile, "mkstemp", fail)
        with pytest.raises(OSError) as caught:
            persistence.atomic_json(target, {"revision": 1})
    assert caught.value is error and target.read_bytes() == b"prior state"
    assert not pending(tmp_path) and str(target) in persistence.json_error_message(error)


def test_error_formatter_preserves_ordinary_errors_and_limits_added_context():
    error = OSError(errno.ENOSPC, "original storage failure")
    assert persistence.json_error_message(error) == str(error)
    error.add_note("Unrelated internal note should not be added to this interface")
    error.add_note("Atomic JSON: generated recovery path")
    visible = persistence.json_error_message(error)
    assert str(error) in visible and "Atomic JSON: generated recovery path" in visible
    assert "Unrelated internal note" not in visible


@pytest.mark.parametrize("exception", [KeyboardInterrupt, SystemExit])
def test_interruption_before_publication_is_cleaned_without_changing_exception(
    tmp_path, monkeypatch, exception
):
    target = tmp_path / "metadata.json"
    target.write_bytes(b"prior state")
    error = exception("generated interruption")
    with monkeypatch.context() as patch:
        install_fault(patch, "fsync", error)
        with pytest.raises(exception) as caught:
            persistence.atomic_json(target, {"revision": 2})
    assert caught.value is error and target.read_bytes() == b"prior state"
    assert not pending(tmp_path)


@pytest.mark.parametrize(
    "name", ["diagnostics", "model_bundle", "operations", "tagging", "reviews", "preferences"]
)
def test_existing_callers_share_the_same_publication_boundary(name):
    module = importlib.import_module("image_dataset_train." + name)
    assert module.atomic_json is persistence.atomic_json


def test_settings_failure_preserves_saved_and_in_memory_selection_then_retries(
    tmp_path, monkeypatch
):
    old, new = tmp_path / "images-old", tmp_path / "images-new"
    old.mkdir()
    new.mkdir()
    settings = Preferences(tmp_path / "home")
    settings.save_default(old)
    before = settings.settings_file.read_bytes()
    error = PermissionError(errno.EACCES, "generated settings lock")
    with monkeypatch.context() as patch:
        install_fault(patch, "replace", error)
        with pytest.raises(PermissionError) as caught:
            settings.save_default(new)
    assert caught.value is error
    assert settings.default_path == Preferences.load(settings.home).default_path == old
    assert settings.settings_file.read_bytes() == before
    retained = pending(settings.home)
    assert len(retained) == 1
    assert "outcome is unconfirmed" in persistence.json_error_message(error)
    settings.save_default(new)
    assert Preferences.load(settings.home).default_path == new
    assert pending(settings.home) == retained


def test_review_failed_publication_keeps_revision_history_and_releases_lock(prepared, monkeypatch):
    config, run, _ = prepared
    review_image(
        config, run, "a.png", caption="original fixture caption", reason="assistant fixture"
    )
    store = ReviewStore(config.reviews, config.source)
    original = store.path.read_bytes()
    prior = store.read()
    source = snapshot(config.source)
    error = OSError(errno.ENOSPC, "generated review synchronization failure")
    with monkeypatch.context() as patch:
        install_fault(patch, "fsync", error)
        with pytest.raises(OSError) as caught:
            review_image(
                config,
                run,
                "a.png",
                caption="revised fixture caption",
                reason="assistant fixture retry",
                expected_revision=prior["revision"],
            )
    assert caught.value is error and store.path.read_bytes() == original
    assert store.read() == prior and not pending(store.directory)
    review_image(
        config,
        run,
        "a.png",
        caption="revised fixture caption",
        reason="assistant fixture retry",
        expected_revision=prior["revision"],
    )
    final = store.read()
    assert final["revision"] == prior["revision"] + 1
    assert final["history"][:-1] == prior["history"]
    assert snapshot(config.source) == source


def test_operation_metadata_remains_old_until_a_successful_retry(tmp_path, monkeypatch):
    source = tmp_path / "images"
    source.mkdir()
    (source / "keep.txt").write_bytes(b"source sidecar stays intact")
    result = operations.Result(
        "tag",
        source,
        False,
        [operations.Item("x.png", "x.txt", "ready")],
        changed=1,
        report=tmp_path / "operation",
    )
    operations._save_result(result, "running")
    target = result.report / "operation.json"
    before, sources = target.read_bytes(), snapshot(source)
    result.changed = 2
    error = OSError(errno.ENOSPC, "generated operation metadata failure")
    with monkeypatch.context() as patch:
        install_fault(patch, "flush", error)
        with pytest.raises(OSError) as caught:
            operations._save_result(result, "complete")
    assert caught.value is error and target.read_bytes() == before
    assert not pending(target.parent)
    operations._save_result(result, "complete")
    final = json.loads(target.read_bytes())
    assert final["changed"] == 2 and final["status"] == "complete"
    assert final["action"] == "tag" and final["source"] == str(source)
    assert final["counts"] == {"ready": 1} and snapshot(source) == sources


def test_model_download_metadata_failure_is_incomplete_and_retryable(tmp_path, monkeypatch):
    payloads = {
        "model.onnx": b"generated model artifact, no inference",
        "selected_tags.csv": b"name,category\nblue_hair,0\nrating,9\n",
    }
    calls = []

    def download(**request):
        calls.append(request["filename"])
        destination = request["local_dir"] / request["filename"]
        destination.write_bytes(payloads[request["filename"]])
        return destination

    monkeypatch.setitem(sys.modules, "huggingface_hub", SimpleNamespace(hf_hub_download=download))
    path = model_bundle.bundle_path(tmp_path / "models", "swinv2-v3")
    error = OSError(errno.ENOSPC, "generated model metadata synchronization failure")
    with monkeypatch.context() as patch:
        install_fault(patch, "fsync", error)
        with pytest.raises(OSError) as caught:
            model_bundle.fetch_bundle(tmp_path / "models", "swinv2-v3")
    assert caught.value is error and not (path / "model.json").exists()
    assert not pending(path)
    assert all((path / name).read_bytes() == raw for name, raw in payloads.items())
    assert model_bundle.fetch_bundle(tmp_path / "models", "swinv2-v3") == path
    checked = model_bundle.load_bundle(path, model="swinv2-v3")
    assert checked.metadata["label_count"] == 2 and checked.metadata["model"] == "swinv2-v3"
    assert calls == ["model.onnx", "selected_tags.csv"] * 2
    assert all((path / name).read_bytes() == raw for name, raw in payloads.items())
