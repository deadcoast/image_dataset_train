"""Qualification actions preserve exact snapshots and never confer acceptance."""

import copy
import json
from http.client import HTTPConnection
from pathlib import Path
from threading import Thread
from urllib.parse import urlencode, urlsplit

import pytest
from test_exports import _receipt
from test_exports import reviewed as reviewed

from image_dataset_train.exporting import export_dataset
from image_dataset_train.qa import create_qa
from image_dataset_train.review_ui import ReviewSession, make_server
from image_dataset_train.reviews import ReviewConflict, ReviewStore, review_image


def tree(root):
    return {p.relative_to(root).as_posix(): p.read_bytes() for p in root.rglob("*") if p.is_file()}


@pytest.fixture
def navigation(reviewed, monkeypatch, tmp_path):
    config, groups, drafts = reviewed
    monkeypatch.setenv("TRAINIME_HOME", str(tmp_path / "home"))
    report, _ = create_qa(config, groups, captions_run=drafts, sample_size=100)
    return ReviewSession(config, report)


@pytest.fixture
def exported_navigation(reviewed, monkeypatch, tmp_path):
    config, groups, drafts = reviewed
    monkeypatch.setenv("TRAINIME_HOME", str(tmp_path / "home"))
    export, _ = export_dataset(config, groups, captions_run=drafts)
    report, _ = create_qa(config, export, sample_size=100)
    return ReviewSession(config, report), export


def pilot_entries(session):
    return [session.entries[value] for value in session.data["summary"]["pilot_ids"]]


def judge(session, entry, verdict, kind="assistant"):
    store = session.assessments
    return store.save(
        {
            "image_id": entry["id"],
            "expected_revision": store.read()["revision"],
            "verdict": verdict,
            "reviewer_kind": kind,
            "reviewer": "Generated fixture actor",
            "notes": "Synthetic qualification navigation; not collection acceptance",
            "caption_check": "correct" if verdict == "accepted" else "not_checked",
            "label_checks": {label: "correct" for label in entry["labels"]},
        }
    )


def test_exact_pilot_navigation_works_offline_without_any_writes(navigation, tmp_path):
    session = navigation
    session.config.source.rename(session.config.source.with_name("offline"))
    before = tree(tmp_path)
    result = session.qualification()
    section = result["pilot"]
    assert result["report"] == session.page()["qualification_report"]
    assert section["status"] == "ready" and section["assessment_revision"] == 0
    assert section["counts"] == {"unassessed": 4, "needs_attention": 0}
    assert section["summary"]["human_accepted"] is False
    assert result["receipt"]["status"] == "unavailable"
    assert result["changes"]["state"] == "unchanged"
    resolved = session.qualification(target="pilot", token=section["token"], queue="unassessed")
    assert resolved["images"] == section["queues"]["unassessed"]
    assert [item["image_id"] for item in resolved["images"]] == session.data["summary"]["pilot_ids"]
    for item in resolved["images"]:
        entry = session.entries[item["image_id"]]
        assert (item["source_path"], item["sha256"]) == (entry["source_path"], entry["sha256"])
        assert entry["pilot"] and item["reviewer_kind"] is None
    aliases = [item for item in resolved["images"] if item["source_path"] in {"a.png", "alias.png"}]
    assert len(aliases) == 2 and aliases[0]["sha256"] == aliases[1]["sha256"]
    assert aliases[0]["image_id"] != aliases[1]["image_id"]
    assert tree(tmp_path) == before


def test_queue_semantics_keep_explicit_unreviewed_attention_and_attribution_separate(navigation):
    session = navigation
    entries = pilot_entries(session)
    judge(session, entries[0], "unreviewed", "human")
    judge(session, entries[1], "needs_changes", "assistant")
    judge(session, entries[2], "rejected", "human")
    judge(session, entries[3], "accepted", "assistant")
    section = session.qualification()["pilot"]
    assert section["counts"] == {"unassessed": 1, "needs_attention": 2}
    assert section["queues"]["unassessed"][0]["reviewer_kind"] == "human"
    assert {item["verdict"] for item in section["queues"]["needs_attention"]} == {
        "needs_changes",
        "rejected",
    }
    assert {item["reviewer_kind"] for item in section["queues"]["needs_attention"]} == {
        "human",
        "assistant",
    }
    assert section["summary"]["reviewer_kinds"] == {"human": 1, "assistant": 2, "unknown": 0}
    assert not section["summary"]["human_accepted"]


def test_legacy_attribution_is_unknown_and_accepted_assistant_is_not_unassessed(
    navigation, tmp_path
):
    session = navigation
    for entry in pilot_entries(session):
        judge(session, entry, "accepted")
    section = session.qualification()["pilot"]
    assert section["counts"] == {"unassessed": 0, "needs_attention": 0}
    assert section["summary"]["reviewer_kinds"]["assistant"] == 4
    assert not section["summary"]["human_accepted"]
    state = session.assessments.read()
    entry = pilot_entries(session)[0]
    state["images"][entry["id"]].pop("reviewer_kind")
    for event in state["history"]:
        if event["image_id"] == entry["id"]:
            event["record"].pop("reviewer_kind")
    session.assessments.path.write_text(json.dumps(state), encoding="utf-8")
    before = tree(tmp_path)
    section = session.qualification()["pilot"]
    assert section["summary"]["reviewer_kinds"] == {"human": 0, "assistant": 3, "unknown": 1}
    assert not section["summary"]["human_accepted"]
    assert (
        session.qualification(target="pilot", token=section["token"], queue="unassessed")["images"]
        == []
    )
    assert tree(tmp_path) == before


def test_assessment_change_rejects_old_queue_without_substitution(navigation, tmp_path):
    session = navigation
    old = session.qualification()["pilot"]
    judge(session, pilot_entries(session)[0], "accepted")
    before = tree(tmp_path)
    with pytest.raises(ReviewConflict, match="changed"):
        session.qualification(target="pilot", token=old["token"], queue="unassessed")
    assert tree(tmp_path) == before
    current = session.qualification()["pilot"]
    assert current["token"] != old["token"] and current["counts"]["unassessed"] == 3


def test_same_names_different_report_cannot_reuse_queue_token(navigation):
    session = navigation
    old = session.qualification()["pilot"]
    another, _ = create_qa(session.config, Path(session.meta["input_run"]), sample_size=1)
    other = ReviewSession(session.config, another)
    assert set(session.entries) == set(other.entries)
    with pytest.raises(ReviewConflict):
        other.qualification(target="pilot", token=old["token"], queue="unassessed")
    assert other.qualification()["pilot"]["counts"]["unassessed"] == 1


@pytest.mark.parametrize("name", ["run.json", "entries.jsonl", "summary.json", "coverage.json"])
def test_changed_report_never_returns_navigation(navigation, name):
    session = navigation
    token = session.qualification()["pilot"]["token"]
    path = session.run / name
    path.write_bytes(path.read_bytes() + b" ")
    with pytest.raises(ReviewConflict, match="QA report changed"):
        session.qualification(target="pilot", token=token, queue="unassessed")


def test_missing_report_member_never_returns_old_destinations(navigation, tmp_path):
    session = navigation
    token = session.qualification()["pilot"]["token"]
    path = session.run / "entries.jsonl"
    path.rename(path.with_name("temporarily-missing-entries.jsonl"))
    before = tree(tmp_path)
    with pytest.raises(FileNotFoundError):
        session.qualification(target="pilot", token=token, queue="unassessed")
    assert tree(tmp_path) == before


def test_pilot_resolution_avoids_unrelated_receipt_and_change_reads(navigation, monkeypatch):
    session = navigation
    token = session.qualification()["pilot"]["token"]

    def forbidden(**options):
        raise AssertionError("Unrelated qualification evidence was read")

    monkeypatch.setattr(session, "training", forbidden)
    monkeypatch.setattr(session, "review_changes", forbidden)
    assert session.qualification(target="pilot", token=token, queue="unassessed")["images"]


def test_summary_keeps_pilot_available_if_other_evidence_is_missing(navigation, monkeypatch):
    session = navigation

    def unavailable(**options):
        raise FileNotFoundError("Generated missing evidence")

    monkeypatch.setattr(session, "training", unavailable)
    monkeypatch.setattr(session, "review_changes", unavailable)
    result = session.qualification()
    assert result["pilot"]["status"] == "ready"
    assert (
        result["receipt"]
        == result["changes"]
        == {"status": "unavailable", "error": "Generated missing evidence"}
    )


def test_corrupt_assessment_is_not_an_empty_queue(navigation):
    session = navigation
    judge(session, pilot_entries(session)[0], "needs_changes")
    session.assessments.path.write_text("{}", encoding="utf-8")
    result = session.qualification()
    assert result["pilot"]["status"] == "unavailable" and result["pilot"]["error"]
    assert "queues" not in result["pilot"]


def test_concurrent_assessment_read_rejects_mixed_projection(navigation, monkeypatch):
    session = navigation
    real = session.assessments.read
    calls = 0

    def changed():
        nonlocal calls
        calls += 1
        result = real()
        if calls == 2:
            result = copy.deepcopy(result)
            result["conclusion"] = {"generated": "different observation"}
        return result

    monkeypatch.setattr(session.assessments, "read", changed)
    result = session.qualification()
    assert result["pilot"]["status"] == "unavailable"
    assert "changed while inspecting" in result["pilot"]["error"]


def test_receipt_actions_preserve_current_failed_and_historical_identity(
    exported_navigation, tmp_path
):
    session, export = exported_navigation
    failed = _receipt(session.config, export, 1, qualified=False, error="Generated failure")
    current = _receipt(session.config, export, 2)
    historical = _receipt(session.config, export, 3, qualified=False, revision="older-pin")
    before = tree(tmp_path)
    result = session.qualification()
    receipt = result["receipt"]
    assert receipt["training_status"] == "passed"
    assert receipt["current"]["id"] == current.name
    assert receipt["failed"]["id"] == historical.name and not receipt["failed"]["current_pin"]
    token = receipt["token"]
    assert session.qualification()["receipt"]["token"] == token  # checked_at is not identity.
    resolved = session.qualification(target="receipt", token=token, receipt_id=historical.name)
    assert resolved["receipt"] == receipt["failed"]
    full = next(item for item in resolved["training"]["receipts"] if item["id"] == historical.name)
    assert full["receipt_run_sha256"] == resolved["receipt"]["receipt_run_sha256"]
    assert full["status"] == "other_pin" and full["result"]["qualified"] is False
    with pytest.raises(ValueError, match="not a current qualification destination"):
        session.qualification(target="receipt", token=token, receipt_id=failed.name)
    assert tree(tmp_path) == before


@pytest.mark.parametrize("mutation", ["replace", "missing", "new-current", "export"])
def test_changed_receipt_or_export_rejects_old_exact_target(
    exported_navigation, mutation, tmp_path
):
    session, export = exported_navigation
    receipt = _receipt(session.config, export, 1)
    old = session.qualification()["receipt"]
    if mutation == "replace":
        meta = json.loads((receipt / "run.json").read_text())
        meta["completed_at"] = "2026-11-13T00:00:00+00:00"
        (receipt / "run.json").write_text(json.dumps(meta), encoding="utf-8")
    elif mutation == "missing":
        receipt.rename(receipt.with_name("hidden-receipt"))
    elif mutation == "new-current":
        _receipt(session.config, export, 2, qualified=False)
    else:
        (export / "run.json").write_bytes((export / "run.json").read_bytes() + b" ")
    before = tree(tmp_path)
    with pytest.raises(ReviewConflict, match="changed"):
        session.qualification(target="receipt", token=old["token"], receipt_id=receipt.name)
    assert tree(tmp_path) == before


def test_no_receipts_do_not_select_or_manufacture_a_target(exported_navigation):
    session, _ = exported_navigation
    section = session.qualification()["receipt"]
    assert section["training_status"] == "not_checked"
    assert section["current"] is section["failed"] is None
    with pytest.raises(ValueError, match="not a current qualification destination"):
        session.qualification(target="receipt", token=section["token"], receipt_id="missing")


def test_corrupt_pilot_does_not_hide_intact_receipt_navigation(exported_navigation, tmp_path):
    session, export = exported_navigation
    receipt = _receipt(session.config, export, 1)
    judge(session, pilot_entries(session)[0], "needs_changes")
    session.assessments.path.write_text("{}", encoding="utf-8")
    before = tree(tmp_path)
    summary = session.qualification()
    assert summary["pilot"]["status"] == "unavailable"
    section = summary["receipt"]
    assert section["status"] == "ready" and section["current"]["id"] == receipt.name
    resolved = session.qualification(
        target="receipt", token=section["token"], receipt_id=receipt.name
    )
    assert resolved["training"]["pilot_assessment"] is None
    assert resolved["training"]["pilot_assessment_error"]
    assert resolved["receipt"]["integrity"] is True
    assert tree(tmp_path) == before


def test_changed_snapshot_resolution_returns_exact_existing_inspection(navigation, tmp_path):
    session = navigation
    old = session.qualification()["changes"]
    entry = pilot_entries(session)[0]
    review_image(
        session.config,
        session.similarity,
        entry["source_path"],
        caption="changed",
        reason="generated",
    )
    with pytest.raises(ReviewConflict):
        session.qualification(target="changes", token=old["token"])
    current = session.qualification()["changes"]
    assert current["state"] == "changed" and current["net_change_count"] == 1
    before = tree(tmp_path)
    selected = session.qualification(target="changes", token=current["token"])
    assert selected["changes"] == session.review_changes()
    assert selected["changes"]["inspection_sha256"] == current["inspection_sha256"]
    assert selected["changes"]["differences"][0]["identity"]["source_path"] == entry["source_path"]
    assert (
        ReviewStore(session.config.reviews, session.config.source).read()["revision"]
        == current["current_revision"]
    )
    assert tree(tmp_path) == before


@pytest.mark.parametrize(
    "query",
    [
        "unknown=x",
        "target=pilot&target=pilot",
        "target=",
        "token=" + "0" * 64,
        "target=pilot&token=x&queue=unassessed",
        "target=pilot&token=" + "0" * 64 + "&queue=all",
        "target=changes&token=" + "0" * 64 + "&queue=unassessed",
        "target=receipt&token=" + "0" * 64 + "&receipt_id=",
    ],
)
def test_http_malformed_navigation_rejected_without_writes(navigation, query, tmp_path):
    session = navigation
    with make_server(session.config, session.run) as server:
        worker = Thread(target=server.serve_forever, daemon=True)
        worker.start()
        try:
            before = tree(tmp_path)
            connection = HTTPConnection(server.authority, timeout=10)
            connection.request("GET", urlsplit(server.url).path + "api/qualification?" + query)
            response = connection.getresponse()
            assert response.status == 400
            assert response.headers["Cache-Control"] == "no-store"
            assert json.loads(response.read())["error"]
            connection.close()
            assert tree(tmp_path) == before
        finally:
            server.shutdown()
            worker.join(timeout=5)


def test_http_summary_and_stale_navigation_use_readonly_get_and_conflict_status(
    navigation, tmp_path
):
    session = navigation
    with make_server(session.config, session.run) as server:
        worker = Thread(target=server.serve_forever, daemon=True)
        worker.start()

        def get(query=""):
            connection = HTTPConnection(server.authority, timeout=10)
            connection.request("GET", urlsplit(server.url).path + "api/qualification" + query)
            response = connection.getresponse()
            value = json.loads(response.read())
            code = response.status
            assert response.headers["Cache-Control"] == "no-store"
            connection.close()
            return code, value

        try:
            before = tree(tmp_path)
            code, summary = get()
            assert code == 200 and tree(tmp_path) == before
            query = "?" + urlencode(
                {"target": "pilot", "token": summary["pilot"]["token"], "queue": "unassessed"}
            )
            assert get(query)[0] == 200 and tree(tmp_path) == before
            judge(session, pilot_entries(session)[0], "accepted")
            before = tree(tmp_path)
            code, result = get(query)
            assert code == 409 and "changed" in result["error"]
            assert tree(tmp_path) == before
        finally:
            server.shutdown()
            worker.join(timeout=5)
