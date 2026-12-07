"""Preparation progress measures current work without changing durable outcomes."""

import json
from collections import defaultdict
from dataclasses import replace
from pathlib import Path

import pytest
from PIL import Image
from test_preparation import collection as collection
from test_preparation_cache import model_collection as model_collection
from test_preparation_recovery import snapshot

from image_dataset_train import exporting, inventory, preparation, preparation_cli, similarity
from image_dataset_train.cli import main
from image_dataset_train.inventory import scan
from image_dataset_train.preparation import (
    inspect_preparation,
    preparation_config,
    prepare_directory,
    resume_preparation,
)
from image_dataset_train.reviews import review_image
from image_dataset_train.runs import run_scan
from image_dataset_train.score_cache import ScoreCache
from image_dataset_train.similarity import propose_similar
from image_dataset_train.wd_tagger import WDTagger


def _prepare(collection, events, **options):
    config, workspace = collection
    return prepare_directory(
        config,
        workspace,
        captions=options.pop("captions", "existing"),
        progress=options.pop("progress", lambda _: None),
        on_progress=events.append,
        **options,
    )


def _events(events, stage, metric=None, *, scope="work", event=None):
    return [
        item
        for item in events
        if item["stage"] == stage
        and item["scope"] == scope
        and (metric is None or item["metric"] == metric)
        and (event is None or item["event"] == event)
    ]


def _terminal(events, stage, metric, *, event="completed", scope="work"):
    selected = _events(events, stage, metric, scope=scope, event=event)
    assert len(selected) == 1, selected
    return selected[0]


def _manifest(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


def _assert_contract(events):
    assert events
    sequences = defaultdict(list)
    streams = defaultdict(list)
    required = {
        "schema_version",
        "invocation_id",
        "sequence",
        "job_id",
        "attempt",
        "stage",
        "scope",
        "event",
        "disposition",
        "metric",
        "unit",
        "completed",
        "total",
    }
    for item in events:
        assert required <= item.keys()
        assert item["schema_version"] == 1
        assert isinstance(item["invocation_id"], str) and item["invocation_id"]
        assert type(item["sequence"]) is int and item["sequence"] > 0
        sequences[item["invocation_id"]].append(item["sequence"])
        assert item["scope"] in {"preparation", "stage", "work"}
        assert item["event"] in {
            "started",
            "progress",
            "completed",
            "failed",
            "cancelled",
            "needs_review",
            "message",
        }
        assert item["disposition"] in {"executed", "reused", "recovered"}
        assert not ({"eta", "percent", "percentage", "estimated_total"} & item.keys())
        if item["event"] == "message":
            assert isinstance(item["message"], str) and item["message"]
            assert all(item[key] is None for key in ("metric", "unit", "completed", "total"))
            continue
        assert type(item["completed"]) is int and item["completed"] >= 0
        if item["total"] is not None:
            assert type(item["total"]) is int and item["total"] >= item["completed"]
        assert isinstance(item["metric"], str) and isinstance(item["unit"], str)
        key = tuple(
            item[key]
            for key in (
                "invocation_id",
                "attempt",
                "stage",
                "scope",
                "disposition",
                "metric",
            )
        )
        streams[key].append(item["completed"])
    assert all(values == sorted(set(values)) for values in sequences.values())
    assert all(values == sorted(values) for values in streams.values())


def test_small_preparation_reports_measured_work_and_durable_receipts(collection):
    config, workspace = collection
    original = snapshot(config.source)
    events, messages = [], []
    result = _prepare(collection, events, progress=messages.append)
    _assert_contract(events)
    assert result["prepared"] and not result["human_accepted"]
    assert all(type(message) is str for message in messages)
    assert snapshot(config.source) == original
    files = _events(events, "inventory", "inspected_files")
    assert files[0]["event"] == "started" and files[0]["completed"] == 0
    assert files[0]["total"] is None
    assert any(e["event"] == "progress" and 0 < e["completed"] < 6 for e in files)
    assert files[-1]["event"] == "completed" and files[-1]["completed"] == 6
    assert files[-1]["unit"] == "files"
    for metric in ("inspected_images", "hashed_images"):
        assert _terminal(events, "similarity", metric)["completed"] == 3
    assert _terminal(events, "export", "written_pairs")["completed"] == 3
    state = json.loads((Path(result["job"]) / "job.json").read_text(encoding="utf-8"))
    for name, record in state["stages"].items():
        observed = _events(events, name, "checkpoint", scope="stage")
        assert observed[0]["event"] == "started" and observed[0]["completed"] == 0
        assert observed[-1]["event"] == "completed" and observed[-1]["completed"] == 1
        assert observed[-1]["unit"] == "receipts" and observed[-1]["total"] == 1
        assert observed[-1]["attempt"] == record["attempt"]
        assert observed[-1]["job_id"] == result["job_id"]
    assert not _events(events, "tagging")
    assert _terminal(events, "preparation", "preparation", scope="preparation")["completed"] == 1
    assert not any("progress" in path.name for path in workspace.rglob("*"))


def test_inventory_counts_files_errors_and_sidecars_without_a_second_walk(collection, monkeypatch):
    config, _ = collection
    (config.source / "notes.md").write_text("unrelated", encoding="utf-8")
    (config.source / "broken.png").write_bytes(b"not a decodable image")
    events, legacy = [], []
    walk = inventory._walk
    walks = 0
    file_sha256 = inventory.file_sha256

    def counted_walk(source):
        nonlocal walks
        walks += 1
        yield from walk(source)

    def unreadable_note(path):
        if path.name == "notes.md":
            raise PermissionError("Synthetic unreadable note")
        return file_sha256(path)

    monkeypatch.setattr(inventory, "_walk", counted_walk)
    monkeypatch.setattr(inventory, "file_sha256", unreadable_note)
    records = scan(
        config.source, config.validation, progress=legacy.append, on_progress=events.append
    )
    assert len(records) == 8 and legacy == list(range(1, 9))
    assert walks == 1
    assert next(row for row in records if row.source_path == "notes.md").decision == "error"
    assert next(row for row in records if row.source_path == "broken.png").decision == "rejected"
    terminal = _terminal(events, "inventory", "inspected_files")
    assert terminal["completed"] == 8 and terminal["unit"] == "files"
    assert all(type(value) is int for value in legacy)
    _assert_contract(events)


@pytest.mark.parametrize("population", ["empty", "missing_captions"])
def test_needs_review_and_empty_work_are_terminal_without_export_completion(tmp_path, population):
    source = tmp_path / "source"
    source.mkdir()
    if population == "missing_captions":
        Image.new("RGB", (192, 256), "red").save(source / "image.png")
    workspace = tmp_path / "prepared"
    events = []
    result = _prepare((preparation_config(source, workspace), workspace), events)
    assert result["status"] == "needs_review" and not result["prepared"]
    expected = 0 if population == "empty" else 1
    assert _terminal(events, "inventory", "inspected_files")["completed"] == expected
    assert _terminal(events, "similarity", "inspected_images")["completed"] == expected
    assert not _events(events, "export", scope="stage")
    assert not _events(events, "preparation", scope="preparation", event="completed")
    terminal = _terminal(
        events, "preparation", "preparation", scope="preparation", event="needs_review"
    )
    assert terminal["completed"] == 0
    _assert_contract(events)


def test_similarity_counts_checked_images_successes_and_written_pairs(collection, monkeypatch):
    config, _ = collection
    (config.source / "alias.png").write_bytes((config.source / "a.png").read_bytes())
    inventory, _ = run_scan(config)
    original = similarity._dct_hash
    calls = 0

    def one_invalid_hash(*args):
        nonlocal calls
        calls += 1
        if calls == 2:
            raise ValueError("Synthetic hashing failure")
        return original(*args)

    monkeypatch.setattr(similarity, "_dct_hash", one_invalid_hash)
    events = []
    output, summary = propose_similar(config, inventory, max_distance=64, on_progress=events.append)
    assert summary["images_considered"] == 3 and summary["exact_duplicates_skipped"] == 1
    assert summary["images_hashed"] == 2 and summary["errors"] == 1
    assert summary["pairs_proposed"] == len(_manifest(output / "pairs.jsonl")) == 1
    for metric, count in (("inspected_images", 3), ("hashed_images", 2), ("proposed_pairs", 1)):
        assert _terminal(events, "similarity", metric)["completed"] == count
    assert _terminal(events, "similarity", "inspected_images")["total"] == 3
    _assert_contract(events)


def test_inventory_final_partial_chunk_is_reported(tmp_path):
    source = tmp_path / "source"
    source.mkdir()
    for index in range(103):
        (source / f"note{index}.txt").write_text("caption", encoding="utf-8")
    events = []
    config = preparation_config(source, tmp_path / "prepared")
    scan(source, config.validation, on_progress=events.append)
    assert _terminal(events, "inventory", "inspected_files")["completed"] == 103
    assert any(event["completed"] == 100 for event in _events(events, "inventory"))


def test_indeterminate_stages_have_receipts_without_invented_work_totals(collection):
    events = []
    _prepare(collection, events)
    for stage in ("groups", "policy", "qa"):
        assert _terminal(events, stage, "checkpoint", scope="stage")["completed"] == 1
        assert not [event for event in _events(events, stage) if event["metric"] is not None]


def test_export_payload_bytes_match_written_derivatives_and_captions(collection):
    config, _ = collection
    Image.new("RGBA", (128, 192), (200, 50, 0, 70)).save(config.source / "alpha.png")
    (config.source / "alpha.txt").write_text("red shape, transparent background", encoding="utf-8")
    source_bytes = sum(path.stat().st_size for path in config.source.iterdir())
    events = []
    result = _prepare(collection, events)
    output = Path(result["outputs"]["export"]["path"])
    manifest = _manifest(output / "manifest.jsonl")
    payload_bytes = sum(
        (output / row[key]).stat().st_size
        for row in manifest
        for key in ("image_path", "caption_path")
    )
    alpha = next(row for row in manifest if row["source_path"] == "alpha.png")
    assert alpha["image_transform"] != "copy-v1"
    assert alpha["caption"] == "red shape"
    assert payload_bytes != source_bytes
    measured = _terminal(events, "export", "written_payload_bytes")
    assert measured["completed"] == payload_bytes and measured["unit"] == "bytes"
    assert _events(events, "export", "written_payload_bytes")[0]["total"] is None
    assert _terminal(events, "export", "written_pairs")["completed"] == len(manifest) == 4
    assert measured["completed"] < sum(
        path.stat().st_size for path in output.rglob("*") if path.is_file()
    )


def test_failed_caption_write_counts_actual_image_bytes_but_no_completed_pair(
    collection, monkeypatch
):
    original = Path.open

    def fail_caption(path, mode="r", *args, **kwargs):
        if mode == "xb" and path.suffix == ".txt" and ".pending-export-" in str(path):
            raise OSError("Synthetic caption write failure")
        return original(path, mode, *args, **kwargs)

    monkeypatch.setattr(Path, "open", fail_caption)
    events = []
    with pytest.raises(OSError, match="caption write failure"):
        _prepare(collection, events)
    _, workspace = collection
    pending = next(workspace.glob("jobs/*/attempts/export-*/exports/.pending-export-*"))
    image_bytes = sum(path.stat().st_size for path in pending.rglob("*") if path.is_file())
    assert image_bytes > 0
    assert _terminal(events, "export", "written_pairs", event="failed")["completed"] == 0
    assert (
        _terminal(events, "export", "written_payload_bytes", event="failed")["completed"]
        == image_bytes
    )
    assert not _events(events, "export", scope="stage", event="completed")
    assert inspect_preparation(workspace)["status"] == "failed"


@pytest.mark.parametrize("exception", [OSError, KeyboardInterrupt])
def test_failure_before_export_emits_terminal_without_durable_completion(
    collection, monkeypatch, exception
):
    execute = preparation._execute

    def stop(stage, *args):
        if stage == "export":
            raise exception("Synthetic stop")
        return execute(stage, *args)

    monkeypatch.setattr(preparation, "_execute", stop)
    events = []
    with pytest.raises(exception, match="Synthetic stop"):
        _prepare(collection, events)
    status = "cancelled" if exception is KeyboardInterrupt else "failed"
    assert _terminal(events, "export", "checkpoint", scope="stage", event=status)["completed"] == 0
    assert (
        _terminal(events, "preparation", "preparation", scope="preparation", event=status)[
            "completed"
        ]
        == 0
    )
    assert not _events(events, "export", scope="stage", event="completed")
    assert inspect_preparation(collection[1])["status"] == status
    _assert_contract(events)


def test_published_uncheckpointed_export_recovers_receipt_without_recopy(collection, monkeypatch):
    checkpoint = preparation._checkpoint

    def crash(job, state, stage, path, *, recovered):
        if stage == "export":
            raise OSError("Synthetic checkpoint interruption")
        return checkpoint(job, state, stage, path, recovered=recovered)

    events = []
    with monkeypatch.context() as patch:
        patch.setattr(preparation, "_checkpoint", crash)
        with pytest.raises(OSError, match="checkpoint interruption"):
            _prepare(collection, events)
    assert _terminal(events, "export", "written_pairs")["completed"] == 3
    assert (
        _terminal(events, "export", "checkpoint", scope="stage", event="failed")["completed"] == 0
    )
    assert not _events(events, "export", scope="stage", event="completed")
    workspace = collection[1]
    published = next(workspace.glob("jobs/*/attempts/export-*/exports/*/manifest.jsonl")).parent
    original = snapshot(published)

    def forbidden(*args, **kwargs):
        pytest.fail("Recovered export recopied its published payload")

    monkeypatch.setattr(exporting, "export_dataset", forbidden)
    resumed = []
    result = resume_preparation(workspace, progress=lambda _: None, on_progress=resumed.append)
    assert Path(result["outputs"]["export"]["path"]) == published
    assert snapshot(published) == original
    receipt = _terminal(resumed, "export", "checkpoint", scope="stage")
    assert receipt["disposition"] == "recovered" and receipt["completed"] == 1
    assert not _events(resumed, "export")
    failed = _terminal(events, "export", "checkpoint", scope="stage", event="failed")
    assert receipt["attempt"] == failed["attempt"]
    assert receipt["invocation_id"] != failed["invocation_id"]
    assert len(list(workspace.glob("jobs/*/attempts/export-*"))) == 1


def test_completed_resume_verifies_receipts_without_replaying_work(collection, monkeypatch):
    first = _prepare(collection, [])
    outputs_before = {name: snapshot(Path(item["path"])) for name, item in first["outputs"].items()}

    def forbidden(*args, **kwargs):
        pytest.fail("Completed resume executed already published work")

    monkeypatch.setattr(preparation, "_execute", forbidden)
    events = []
    result = resume_preparation(collection[1], progress=lambda _: None, on_progress=events.append)
    assert result["outputs"] == first["outputs"]
    assert not [item for item in events if item["scope"] == "work" and item["metric"] is not None]
    for name, item in result["outputs"].items():
        assert snapshot(Path(item["path"])) == outputs_before[name]
        receipt = _terminal(events, name, "checkpoint", scope="stage")
        assert receipt["disposition"] == "reused" and receipt["completed"] == 1
    _assert_contract(events)


def test_retry_resets_attempt_counts_and_retains_previous_failure(collection, monkeypatch):
    execute = preparation._execute

    def fail(stage, *args):
        if stage == "export":
            raise OSError("Synthetic first attempt")
        return execute(stage, *args)

    failed_events = []
    with monkeypatch.context() as patch:
        patch.setattr(preparation, "_execute", fail)
        with pytest.raises(OSError, match="first attempt"):
            _prepare(collection, failed_events)
    before = inspect_preparation(collection[1])
    events = []
    result = resume_preparation(collection[1], progress=lambda _: None, on_progress=events.append)
    failed = _terminal(failed_events, "export", "checkpoint", scope="stage", event="failed")
    done = _terminal(events, "export", "checkpoint", scope="stage")
    assert done["attempt"] != failed["attempt"] and done["disposition"] == "executed"
    assert _events(events, "export", "written_pairs")[0]["completed"] == 0
    assert result["outputs"]["inventory"] == before["outputs"]["inventory"]
    assert any(
        Path(item["attempt"]).relative_to(result["job"]).as_posix() == failed["attempt"]
        for item in result["retained_attempts"]
    )


def test_review_refresh_distinguishes_reused_and_new_stage_attempts(collection):
    config, workspace = collection
    first = _prepare(collection, [])
    review_image(
        config,
        Path(first["outputs"]["similarity"]["path"]),
        "a.png",
        decision="exclude",
        reason="fixture",
    )
    events = []
    result = resume_preparation(
        workspace, refresh_reviews=True, progress=lambda _: None, on_progress=events.append
    )
    assert _terminal(events, "inventory", "checkpoint", scope="stage")["disposition"] == "reused"
    assert _terminal(events, "export", "checkpoint", scope="stage")["disposition"] == "executed"
    assert _terminal(events, "export", "written_pairs")["completed"] == 2
    assert result["outputs"]["export"]["path"] != first["outputs"]["export"]["path"]
    assert any(item["superseded_by_review_refresh"] for item in result["retained_attempts"])


def test_fresh_and_fully_cached_model_work_remain_distinct(model_collection, monkeypatch):
    config, workspace = model_collection
    (config.source / "alias.png").write_bytes((config.source / "a.png").read_bytes())
    fresh = []
    first = _prepare(model_collection, fresh, captions="model", offline=True)
    summary = first["outputs"]["tagging"]["summary"]
    assert summary["inferred_images"] == 3 and summary["cached_images"] == 0
    assert summary["duplicate_score_reuse"] == 1
    for metric, count in (
        ("inferred_contents", 3),
        ("cached_contents", 0),
        ("duplicate_occurrences", 1),
        ("verified_images", 4),
    ):
        assert _terminal(fresh, "tagging", metric)["completed"] == count
    assert any("CPUExecutionProvider" in item.get("message", "") for item in fresh)

    def forbidden(*args, **kwargs):
        pytest.fail("Fully cached tagging performed inference")

    monkeypatch.setattr(WDTagger, "predict", forbidden)
    cached = []
    second = _prepare(model_collection, cached, captions="model", offline=True, new=True)
    assert second["job_id"] != first["job_id"]
    assert _terminal(cached, "tagging", "cached_contents")["completed"] == 3
    assert _terminal(cached, "tagging", "inferred_contents")["completed"] == 0
    assert _terminal(cached, "tagging", "duplicate_occurrences")["completed"] == 1
    assert all(
        event["unit"] == "unique_contents"
        for event in _events(cached, "tagging", "cached_contents")
    )
    _assert_contract(fresh)
    _assert_contract(cached)


def test_inference_interruption_resume_counts_current_cached_and_inferred_work(
    model_collection, monkeypatch
):
    predict = WDTagger.predict
    calls = 0

    def interrupted(tagger, batch):
        nonlocal calls
        calls += 1
        if calls == 2:
            raise RuntimeError("Synthetic inference interruption")
        return predict(tagger, batch)

    first = []
    with monkeypatch.context() as patch:
        patch.setattr(WDTagger, "predict", interrupted)
        with pytest.raises(RuntimeError, match="inference interruption"):
            _prepare(model_collection, first, captions="model", offline=True)
    assert _terminal(first, "tagging", "inferred_contents", event="failed")["completed"] == 1
    resumed = []
    result = resume_preparation(
        model_collection[1], progress=lambda _: None, on_progress=resumed.append
    )
    assert _terminal(resumed, "tagging", "cached_contents")["completed"] == 1
    assert _terminal(resumed, "tagging", "inferred_contents")["completed"] == 2
    assert result["outputs"]["tagging"]["summary"]["inferred_images"] == 2
    assert _events(resumed, "tagging", "inferred_contents")[0]["completed"] == 0


def test_partial_cache_failure_keeps_actual_inference_separate_from_stored_scores(
    model_collection, monkeypatch
):
    config, workspace = model_collection
    config = replace(config, tagging=replace(config.tagging, batch_size=3))
    put = ScoreCache.put
    predict = WDTagger.predict
    calls = 0
    stored = []
    predicted = []

    def measured_predict(tagger, batch):
        result = predict(tagger, batch)
        predicted.append(len(result))
        return result

    def fail_second(cache, *args, **kwargs):
        nonlocal calls
        calls += 1
        if calls == 2:
            raise OSError("Synthetic cache publication failure")
        result = put(cache, *args, **kwargs)
        stored.append(args[0])
        return result

    monkeypatch.setattr(ScoreCache, "put", fail_second)
    monkeypatch.setattr(WDTagger, "predict", measured_predict)
    events = []
    with pytest.raises(OSError, match="cache publication failure"):
        _prepare((config, workspace), events, captions="model", offline=True)
    assert predicted == [3] and len(stored) == 1
    assert _terminal(events, "tagging", "inferred_contents", event="failed")["completed"] == 3
    assert not _events(events, "tagging", scope="stage", event="completed")


@pytest.mark.parametrize("target", ["started", "work", "stage_completed", "job_completed"])
def test_observer_exception_disables_only_observer_and_preserves_result(collection, target):
    config, workspace = collection
    observed = []
    raised = False
    calls_after_failure = []

    def observer(event):
        nonlocal raised
        if raised:
            calls_after_failure.append(event)
        observed.append(event)
        selected = {
            "started": event["event"] == "started",
            "work": event["scope"] == "work" and event["event"] == "progress",
            "stage_completed": event["scope"] == "stage" and event["event"] == "completed",
            "job_completed": event["scope"] == "preparation" and event["event"] == "completed",
        }[target]
        if selected:
            raised = True
            raise RuntimeError("Synthetic observer problem")

    result = prepare_directory(
        config, workspace, captions="existing", progress=lambda _: None, on_progress=observer
    )
    assert raised and observed
    assert calls_after_failure == []
    assert result["prepared"] and inspect_preparation(workspace)["status"] == "completed"
    assert not any(path.name.endswith(".log") for path in workspace.rglob("*"))


@pytest.mark.parametrize("target", ["stage_completed", "job_completed"])
def test_observer_cancellation_after_commit_preserves_committed_state(collection, target):
    config, workspace = collection
    observed = []

    def observer(event):
        observed.append(event)
        if event["event"] == "completed" and (
            (
                target == "stage_completed"
                and event["stage"] == "inventory"
                and event["scope"] == "stage"
            )
            or (target == "job_completed" and event["scope"] == "preparation")
        ):
            assert inspect_preparation(workspace)["outputs"]["inventory"]
            if target == "job_completed":
                assert inspect_preparation(workspace)["status"] == "completed"
            raise KeyboardInterrupt("Synthetic observer cancellation")

    with pytest.raises(KeyboardInterrupt, match="observer cancellation"):
        prepare_directory(
            config, workspace, captions="existing", progress=lambda _: None, on_progress=observer
        )
    checked = inspect_preparation(workspace)
    assert checked["outputs"]["inventory"]
    assert checked["status"] == ("completed" if target == "job_completed" else "cancelled")
    events = []
    result = resume_preparation(workspace, progress=lambda _: None, on_progress=events.append)
    assert result["prepared"]
    assert _terminal(events, "inventory", "checkpoint", scope="stage")["disposition"] == "reused"


def test_observer_mutation_cannot_change_later_events_or_persisted_job(collection):
    observed = []

    def mutate(event):
        observed.append(dict(event))
        event.update(stage="observer-only", completed=999_999, job_id="wrong", sequence=-1)

    config, workspace = collection
    result = prepare_directory(
        config, workspace, captions="existing", progress=lambda _: None, on_progress=mutate
    )
    _assert_contract(observed)
    assert result["prepared"] and result["job_id"] != "wrong"
    assert _terminal(observed, "export", "written_pairs")["completed"] == 3
    assert "observer-only" not in (Path(result["job"]) / "job.json").read_text(encoding="utf-8")


def test_observer_failure_during_worker_failure_preserves_original_exception(
    collection, monkeypatch
):
    execute = preparation._execute

    def fail(stage, *args):
        if stage == "export":
            raise OSError("Original worker failure")
        return execute(stage, *args)

    def observer(event):
        if event["event"] == "failed":
            raise RuntimeError("Observer failure must not replace worker failure")

    monkeypatch.setattr(preparation, "_execute", fail)
    config, workspace = collection
    with pytest.raises(OSError, match="Original worker failure"):
        prepare_directory(
            config, workspace, captions="existing", progress=lambda _: None, on_progress=observer
        )
    checked = inspect_preparation(workspace)
    assert checked["status"] == "failed" and checked["error"]["type"] == "OSError"


@pytest.mark.parametrize("outcome", ["completed", "needs_review", "failed", "cancelled"])
def test_cli_json_is_clean_and_progress_remains_on_stderr(collection, monkeypatch, capsys, outcome):
    config, workspace = collection
    if outcome == "needs_review":
        config = replace(config, source=workspace.parent / "empty")
        config.source.mkdir()
    if outcome in {"failed", "cancelled"}:
        execute = preparation._execute

        def stop(stage, *args):
            if stage == "export":
                if outcome == "cancelled":
                    raise KeyboardInterrupt("Synthetic CLI cancellation")
                raise OSError("Synthetic CLI failure")
            return execute(stage, *args)

        monkeypatch.setattr(preparation, "_execute", stop)
    code = main(
        [
            "prepare",
            str(config.source),
            "--workspace",
            str(workspace),
            "--captions",
            "existing",
            "--json",
        ]
    )
    captured = capsys.readouterr()
    result = json.loads(captured.out)
    assert result["status"] == outcome
    assert code == {"completed": 0, "needs_review": 1, "failed": 2, "cancelled": 130}[outcome]
    assert "files" in captured.err.lower()
    assert "inventory" in captured.err.lower()
    assert "inspected_files" not in captured.out
    assert "%" not in captured.err
    if outcome == "completed":
        assert "pairs" in captured.err.lower() and "bytes" in captured.err.lower()
        assert main(["resume", str(workspace), "--json"]) == 0
        resumed = capsys.readouterr()
        assert json.loads(resumed.out)["prepared"]
        assert "reus" in resumed.err.lower() and "verified" in resumed.err.lower()


def test_preview_and_status_do_not_emit_execution_progress(collection, capsys):
    config, workspace = collection
    assert (
        main(
            [
                "prepare",
                str(config.source),
                "--workspace",
                str(workspace),
                "--captions",
                "existing",
                "--dry-run",
                "--json",
            ]
        )
        == 0
    )
    captured = capsys.readouterr()
    assert json.loads(captured.out)["dry_run"] is True
    assert captured.err == ""
    assert not workspace.exists()
    _prepare(collection, [])
    capsys.readouterr()
    assert main(["status", str(workspace), "--json"]) == 0
    captured = capsys.readouterr()
    assert json.loads(captured.out)["prepared"] and captured.err == ""


@pytest.mark.parametrize("when", ["preparation_started", "first_file"])
def test_observer_interrupt_before_commit_preserves_cancelled_job_and_sources(collection, when):
    config, workspace = collection
    original = snapshot(config.source)
    observed = []
    interrupted = False
    after_interrupt = []

    def observer(event):
        nonlocal interrupted
        if interrupted:
            after_interrupt.append(event)
        observed.append(event)
        selected = (
            event["scope"] == "preparation" and event["event"] == "started"
            if when == "preparation_started"
            else event["metric"] == "inspected_files" and event["completed"] == 1
        )
        if selected:
            interrupted = True
            raise KeyboardInterrupt("Synthetic early observer cancellation")

    with pytest.raises(KeyboardInterrupt, match="early observer cancellation"):
        prepare_directory(
            config, workspace, captions="existing", progress=lambda _: None, on_progress=observer
        )
    assert interrupted and after_interrupt == []
    result = inspect_preparation(workspace)
    assert result["status"] == "cancelled" and "inventory" not in result["outputs"]
    assert snapshot(config.source) == original
    assert not _events(observed, "inventory", scope="stage", event="completed")
    assert resume_preparation(workspace, progress=lambda _: None)["prepared"]


@pytest.mark.parametrize("offline", [False, True])
def test_missing_model_notice_has_no_invented_download_measurement(
    collection, monkeypatch, offline
):
    called = []

    def unavailable(*args):
        called.append(args)
        raise OSError("Synthetic model fetch unavailable")

    monkeypatch.setattr("image_dataset_train.model_bundle.fetch_bundle", unavailable)
    events, legacy = [], []
    expected = ValueError if offline else OSError
    with pytest.raises(expected, match="offline|model fetch unavailable"):
        _prepare(collection, events, captions="model", offline=offline, progress=legacy.append)
    messages = _events(events, "tagging", event="message")
    assert len(called) == (0 if offline else 1)
    assert bool(messages) is not offline
    if not offline:
        assert any("pinned" in event["message"].lower() for event in messages)
        assert any("pinned" in message.lower() for message in legacy)
    assert not [event for event in _events(events, "tagging") if event["metric"] is not None]
    assert (
        _terminal(events, "tagging", "checkpoint", scope="stage", event="failed")["completed"] == 0
    )
    _assert_contract(events)


def test_damaged_completed_receipt_never_reports_verified_reuse(collection):
    result = _prepare(collection, [])
    output = Path(result["outputs"]["export"]["path"])
    manifest = _manifest(output / "manifest.jsonl")
    (output / manifest[0]["caption_path"]).write_text("damaged caption", encoding="utf-8")
    before = snapshot(output)
    events = []
    with pytest.raises(preparation.PreparationRecoveryError, match="changed"):
        resume_preparation(collection[1], progress=lambda _: None, on_progress=events.append)
    assert not _events(events, "export", scope="stage", event="completed")
    assert (
        _terminal(events, "export", "checkpoint", scope="stage", event="failed")["completed"] == 0
    )
    assert not _events(events, "export") and snapshot(output) == before


def test_progress_observation_preserves_settings_policy_and_export_payloads(collection):
    config, workspace = collection
    first = prepare_directory(config, workspace, captions="existing", progress=lambda _: None)
    events = []
    second = _prepare(collection, events, new=True)
    states = [
        json.loads((Path(result["job"]) / "job.json").read_text(encoding="utf-8"))
        for result in (first, second)
    ]
    for key in (
        "settings",
        "options",
        "implementation",
        "settings_sha256",
        "options_sha256",
        "config_sha256",
    ):
        assert states[0][key] == states[1][key]
    first_inventory = Path(first["outputs"]["inventory"]["path"])
    second_inventory = Path(second["outputs"]["inventory"]["path"])
    assert (first_inventory / "manifest.jsonl").read_bytes() == (
        second_inventory / "manifest.jsonl"
    ).read_bytes()
    payloads = []
    for result in (first, second):
        root = Path(result["outputs"]["export"]["path"])
        payloads.append(
            {
                row[key]: (root / row[key]).read_bytes()
                for row in _manifest(root / "manifest.jsonl")
                for key in ("image_path", "caption_path")
            }
        )
    assert payloads[0] == payloads[1]
    assert first["outputs"]["policy"]["summary"] == second["outputs"]["policy"]["summary"]
    assert _terminal(events, "export", "written_pairs")["completed"] == 3


@pytest.mark.parametrize("terminal_scope", ["work", "stage", "preparation"])
def test_renderer_coalesces_but_flushes_pending_counts_on_failure(
    monkeypatch, capsys, terminal_scope
):
    monkeypatch.setattr(preparation_cli.time, "monotonic", lambda: 100.0)
    display = preparation_cli._ProgressDisplay()
    base = {
        "schema_version": 1,
        "invocation_id": "fixture",
        "sequence": 1,
        "job_id": "job",
        "attempt": "attempts/export-fixture",
        "stage": "export",
        "scope": "work",
        "event": "started",
        "disposition": "executed",
        "metric": "written_pairs",
        "unit": "pairs",
        "completed": 0,
        "total": 3,
    }
    display(base)
    display({**base, "sequence": 2, "event": "progress", "completed": 1})
    initial = capsys.readouterr()
    assert initial.out == "" and "0/3" in initial.err and "1/3" in initial.err
    display({**base, "sequence": 3, "event": "progress", "completed": 2})
    assert capsys.readouterr().err == ""
    terminal = {**base, "sequence": 4, "event": "failed", "completed": 2, "scope": terminal_scope}
    if terminal_scope != "work":
        terminal.update(metric="checkpoint", unit="receipts", completed=0, total=1)
    if terminal_scope == "preparation":
        terminal.update(stage="preparation", attempt=None, metric="preparation", unit="jobs")
    display(terminal)
    final = capsys.readouterr()
    assert final.out == "" and final.err.count("2/3") == 1
    assert "completed" not in final.err.lower() and "3/3" not in final.err
    if terminal_scope != "work":
        assert "failed" in final.err.lower()


def test_renderer_escapes_control_characters_in_notices(capsys):
    preparation_cli._ProgressDisplay()(
        {
            "invocation_id": "fixture",
            "stage": "tagging",
            "attempt": None,
            "event": "message",
            "scope": "work",
            "message": "Provider\x1b[2J\nnotice",
        }
    )
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "\x1b" not in captured.err and captured.err.count("\n") == 1
    assert "\\x1b[2J\\x0anotice" in captured.err


def test_legacy_callback_exception_retains_existing_failure_behavior(collection):
    config, workspace = collection
    events = []

    def legacy(message):
        assert type(message) is str
        if message == "Preparing: export":
            raise ValueError("Synthetic legacy observer failure")

    with pytest.raises(ValueError, match="legacy observer failure"):
        prepare_directory(
            config, workspace, captions="existing", progress=legacy, on_progress=events.append
        )
    assert inspect_preparation(workspace)["status"] == "failed"
    assert (
        _terminal(events, "export", "checkpoint", scope="stage", event="failed")["completed"] == 0
    )
