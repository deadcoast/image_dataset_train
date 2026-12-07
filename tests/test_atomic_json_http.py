"""Saved-state failures expose recovery context through the existing local APIs."""

from __future__ import annotations

import errno
import json
from pathlib import Path
from threading import Thread
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import pytest
from test_atomic_json import snapshot
from test_label_evaluation import evaluation_pilot as evaluation_pilot
from test_label_review_ui import changes
from test_review_preferences_api import proposed, request, serving
from test_review_preferences_api import report_fixture as report_fixture

from image_dataset_train import atomic_json as persistence
from image_dataset_train.label_review_ui import make_label_server
from image_dataset_train.reviews import ReviewStore


def fail_sync_and_cleanup(patch, target, error):
    original_create = persistence.tempfile.mkstemp
    original_sync, original_unlink = persistence.os.fsync, Path.unlink
    owned, descriptors = [], []

    def track_create(*args, **kwargs):
        descriptor, name = original_create(*args, **kwargs)
        if Path(name).parent == target.parent:
            owned.append(Path(name))
            descriptors.append(descriptor)
        return descriptor, name

    def fail_sync(descriptor):
        if descriptor in descriptors:
            raise error
        return original_sync(descriptor)

    def fail_cleanup(path, *args, **kwargs):
        if path in owned:
            raise PermissionError(errno.EACCES, "generated cleanup lock")
        return original_unlink(path, *args, **kwargs)

    patch.setattr(persistence.tempfile, "mkstemp", track_create)
    patch.setattr(persistence.os, "fsync", fail_sync)
    patch.setattr(Path, "unlink", fail_cleanup)
    return owned


@pytest.mark.parametrize("kind", ["preferences", "review"])
@pytest.mark.parametrize("error_type,status", [(PermissionError, 403), (OSError, 400)])
def test_review_api_retains_revision_and_reports_retained_temp_on_write_failure(
    report_fixture, monkeypatch, kind, error_type, status
):
    config = report_fixture["config"]
    source_before, report_before = snapshot(config.source), snapshot(report_fixture["report"])
    with serving(report_fixture) as server:
        session = server.review_sessions[""]
        if kind == "preferences":
            path = "api/browsing-preferences"
            original = request(server, payload=proposed(server, request(server)))
            payload = proposed(server, original)
            payload["last"]["filters"]["search"] = "next fixture search"
            target = session.browsing_preferences.path
        else:
            entry = next(iter(session.entries.values()))
            path = "api/review/" + entry["id"]
            original = request(server, path)
            payload = {
                "expected_revision": original["revision"],
                "caption": "assistant-generated HTTP retry caption",
                "reason": "generated failure recovery fixture",
            }
            target = ReviewStore(config.reviews, config.source).path
        before = target.read_bytes()
        error = error_type(
            errno.EACCES if status == 403 else errno.ENOSPC, "generated publication failure"
        )
        with monkeypatch.context() as patch:
            owned = fail_sync_and_cleanup(patch, target, error)
            with pytest.raises(HTTPError) as response:
                request(server, path, payload=payload)
            assert response.value.code == status
            message = json.load(response.value)["error"]
        assert len(owned) == 1 and owned[0].is_file()
        assert str(target) in message and str(owned[0]) in message
        assert "do not treat it as published" in message
        assert target.read_bytes() == before and request(server, path) == original
        result = request(server, path, payload=payload)
        assert result["revision"] == original["revision"] + 1
        assert owned[0].is_file()  # A retry never sweeps earlier retained artifacts.
    assert snapshot(config.source) == source_before
    assert snapshot(report_fixture["report"]) == report_before


def test_label_api_reports_retained_temp_and_retry_preserves_assistant_attribution(
    evaluation_pilot, monkeypatch
):
    config, report, scored, path, _ = evaluation_pilot
    originals = {directory: snapshot(directory) for directory in (config.source, report, scored)}
    target, error = path / "judgments.json", PermissionError(errno.EACCES, "generated label lock")
    before = target.read_bytes()
    with make_label_server(config, path, scored_runs=[scored]) as server:
        worker = Thread(target=server.serve_forever, daemon=True)
        worker.start()

        def save(payload):
            request_value = Request(
                server.url + "api/save",
                data=json.dumps(payload).encode("utf-8"),
                headers={
                    "Origin": "http://" + server.authority,
                    "Content-Type": "application/json",
                },
            )
            with urlopen(request_value, timeout=10) as response:
                return json.load(response)

        try:
            session = server.label_session
            identifier = next(iter(session.store.members))
            payload = changes(session, identifier)
            with monkeypatch.context() as patch:
                owned = fail_sync_and_cleanup(patch, target, error)
                with pytest.raises(HTTPError) as response:
                    save(payload)
                assert response.value.code == 403
                message = json.load(response.value)["error"]
            assert len(owned) == 1 and str(owned[0]) in message and str(target) in message
            assert "do not treat it as published" in message
            assert target.read_bytes() == before and session.store.read()["revision"] == 0
            assert save(payload)["revision"] == len(session.store.labels)
            state = session.store.read()
            assert all(
                row["reviewer_kind"] == "assistant"
                for row in state["judgments"][identifier].values()
            )
            assert owned[0].is_file()
        finally:
            server.shutdown()
            worker.join(timeout=5)
    assert all(snapshot(directory) == value for directory, value in originals.items())
