"""Relationship witnesses explain rejected edits without changing saved evidence."""

import copy
import json
from http.client import HTTPConnection
from threading import Thread
from urllib.parse import urlsplit

import pytest
from test_reviews import prepared as prepared

from image_dataset_train.cli import main
from image_dataset_train.qa import create_qa
from image_dataset_train.relationship_conflicts import RelationshipConflict
from image_dataset_train.review_history import preview_restore, restore_review
from image_dataset_train.review_ui import make_server
from image_dataset_train.reviews import (
    ReviewConflict,
    ReviewStore,
    _groups,
    _relationship_conflict,
    load_context,
    pair_for_paths,
    publish_groups,
    review_image,
    review_link,
)


def snapshot(config):
    return {
        str(path): path.read_bytes()
        for root in (config.source, config.reviews, config.runs)
        for path in root.rglob("*")
        if path.is_file() and path.name != "reviews.lock"
    }


def seed(config, run, left, right, decision="related"):
    return review_link(config, run, [left, right], decision, "Generated assistant fixture")


def reject(config, run, left, right, decision, revision):
    before = snapshot(config)
    with pytest.raises(RelationshipConflict) as caught:
        review_link(
            config,
            run,
            [left, right],
            decision,
            "Generated assistant rejected attempt",
            expected_revision=revision,
        )
    assert snapshot(config) == before
    witness = caught.value.witness
    assert witness["review_revision"] == revision
    assert witness["source_revalidated"] is False
    assert witness["inventory_manifest_sha256"] == load_context(run).inventory_hash
    assert witness["source"] == str(config.source)
    assert witness["similarity_run"] == str(run)
    assert "No decision was saved" in str(caught.value)
    return witness, caught.value


def endpoints(witness):
    return [witness["path"][0]["left"]["source_path"]] + [
        edge["right"]["source_path"] for edge in witness["path"]
    ]


def test_distinct_attempt_shows_saved_chain_and_preserves_all_evidence(prepared):
    config, run, _ = prepared
    first = seed(config, run, "a.png", "b.png")
    second = seed(config, run, "b.png", "c.png")
    witness, error = reject(config, run, "a.png", "c.png", "distinct", 2)
    assert endpoints(witness) == ["a.png", "b.png", "c.png"]
    assert witness["distinct_pair"]["origin"] == "attempted"
    assert witness["distinct_pair"]["pair_id"] == witness["attempted"]["key"]
    assert [edge["origin"] for edge in witness["path"]] == ["saved", "saved"]
    assert {edge["pair_id"] for edge in witness["editable_pairs"]} == {
        first["pair_id"],
        second["pair_id"],
    }
    rows = load_context(run).rows
    for edge in [witness["distinct_pair"], *witness["path"]]:
        for side in ("left", "right"):
            node = edge[side]
            assert node["sha256"] == rows[node["source_path"]]["sha256"]
            assert node["sha256"] in str(error)
    # Consumers can serialize/copy the diagnostic without mutating the exception.
    payload = error.payload()
    payload["relationship_conflict"]["path"].clear()
    assert len(error.witness["path"]) == 2


def test_related_attempt_identifies_its_edge_and_saved_distinct_relationship(prepared):
    config, run, _ = prepared
    saved = seed(config, run, "a.png", "c.png", "distinct")
    seed(config, run, "a.png", "b.png")
    witness, _ = reject(config, run, "b.png", "c.png", "related", 2)
    assert endpoints(witness) == ["a.png", "b.png", "c.png"]
    assert witness["distinct_pair"]["origin"] == "saved"
    assert [edge["origin"] for edge in witness["path"]] == ["saved", "attempted"]
    assert {edge["decision"] for edge in witness["editable_pairs"]} == {"related", "distinct"}
    assert saved["pair_id"] in {edge["pair_id"] for edge in witness["editable_pairs"]}
    assert witness["attempted"]["key"] not in {
        edge["pair_id"] for edge in witness["editable_pairs"]
    }


def test_exact_alias_contradiction_has_no_editable_relationship(prepared):
    config, run, _ = prepared
    witness, error = reject(config, run, "a.png", "d.png", "distinct", 0)
    assert endpoints(witness) == ["a.png", "d.png"]
    assert witness["editable_pairs"] == []
    edge = witness["path"][0]
    assert edge["kind"] == "exact" and edge["origin"] == "inventory"
    assert "pair_id" not in edge and edge["left"]["sha256"] == edge["right"]["sha256"]
    assert "no saved relationship to edit" in str(error)
    assert not ReviewStore(config.reviews, config.source).path.exists()


def test_exact_alias_bridge_survives_user_image_exclusion(prepared):
    config, run, _ = prepared
    seed(config, run, "a.png", "b.png")
    review_image(config, run, "a.png", decision="exclude", reason="Generated assistant fixture")
    witness, _ = reject(config, run, "b.png", "d.png", "distinct", 2)
    assert endpoints(witness) == ["b.png", "a.png", "d.png"]
    assert [edge["kind"] for edge in witness["path"]] == ["related", "exact"]
    assert len(witness["editable_pairs"]) == 1


def synthetic_context(prepared, records):
    config, run, _ = prepared
    context = load_context(run)
    # Add two unique synthetic inventory occurrences only for pure graph probes.
    context.rows = copy.deepcopy(context.rows)
    for name in ("e.png", "f.png"):
        context.rows[name] = {**context.rows["b.png"], "source_path": name, "sha256": name[0] * 64}
    state = {"revision": 9, "pairs": {}, "images": {}}
    for left, right, decision in records:
        pair = pair_for_paths(context, [left, right])
        state["pairs"][pair["pair_id"]] = {
            key: value for key, value in pair.items() if key != "pair_id"
        } | {"decision": decision, "reason": "Generated assistant graph probe"}
    return context, state


@pytest.mark.parametrize("reverse_rows,reverse_pairs", [(False, True), (True, False), (True, True)])
def test_shortest_witness_and_conflict_choice_do_not_depend_on_insertion_order(
    prepared, reverse_rows, reverse_pairs
):
    context, state = synthetic_context(
        prepared,
        [
            ("a.png", "e.png", "related"),
            ("e.png", "c.png", "related"),
            ("a.png", "b.png", "related"),
            ("b.png", "c.png", "related"),
            ("a.png", "f.png", "related"),
            ("e.png", "f.png", "distinct"),
            ("a.png", "c.png", "distinct"),
        ],
    )
    attempt = pair_for_paths(context, ["a.png", "c.png"])["pair_id"]
    groups, conflicts = _groups(context, state)
    expected = _relationship_conflict(
        context, state, "pairs", attempt, state["pairs"][attempt], conflicts
    ).witness
    assert endpoints(expected) == ["a.png", "b.png", "c.png"]
    if reverse_rows:
        context.rows = dict(reversed(list(context.rows.items())))
    if reverse_pairs:
        state["pairs"] = dict(reversed(list(state["pairs"].items())))
    actual_groups, actual_conflicts = _groups(context, state)
    actual = _relationship_conflict(
        context, state, "pairs", attempt, state["pairs"][attempt], actual_conflicts
    ).witness
    assert actual == expected and actual_groups == groups
    assert all(set(conflict) == {"left", "right"} for conflict in actual_conflicts)


@pytest.mark.parametrize("damage", ["stale_hash", "ineligible", "missing"])
def test_historical_inactive_relations_do_not_shorten_the_witness(prepared, damage):
    context, state = synthetic_context(
        prepared,
        [
            ("a.png", "b.png", "related"),
            ("b.png", "c.png", "related"),
            ("a.png", "c.png", "distinct"),
            ("a.png", "e.png", "related"),
            ("e.png", "c.png", "related"),
        ],
    )
    if damage == "stale_hash":
        context.rows["e.png"]["sha256"] = "0" * 64
    elif damage == "ineligible":
        context.rows["e.png"]["decision"] = "exclude"
    else:
        del context.rows["e.png"]
    key = pair_for_paths(context, ["a.png", "c.png"])["pair_id"]
    _, conflicts = _groups(context, state)
    witness = _relationship_conflict(
        context, state, "pairs", key, state["pairs"][key], conflicts
    ).witness
    assert endpoints(witness) == ["a.png", "b.png", "c.png"]
    assert "e.png" not in json.dumps(witness)


def test_stale_revision_and_changed_attempt_source_do_not_claim_graph_explanation(prepared):
    config, run, _ = prepared
    seed(config, run, "a.png", "b.png")
    seed(config, run, "b.png", "c.png")
    before = snapshot(config)
    with pytest.raises(ReviewConflict):
        review_link(config, run, ["a.png", "c.png"], "distinct", "stale", expected_revision=1)
    assert snapshot(config) == before
    (config.source / "c.png").write_bytes(b"changed source")
    before = snapshot(config)
    with pytest.raises(ValueError, match="Source changed") as caught:
        review_link(config, run, ["a.png", "c.png"], "distinct", "changed", expected_revision=2)
    assert not isinstance(caught.value, RelationshipConflict)
    assert snapshot(config) == before


def test_restore_conflict_uses_same_witness_without_changing_history(prepared):
    config, run, _ = prepared
    original = seed(config, run, "a.png", "b.png")
    seed(config, run, "a.png", "b.png", "unreviewed")
    seed(config, run, "a.png", "c.png")
    seed(config, run, "b.png", "c.png", "distinct")
    plan = preview_restore(config, run, 1)
    before = snapshot(config)
    with pytest.raises(RelationshipConflict) as caught:
        restore_review(
            config,
            run,
            1,
            expected_revision=4,
            expected_plan_sha256=plan["plan_sha256"],
            reason="Generated restore",
            reviewer="Generated assistant",
            reviewer_kind="assistant",
        )
    witness = caught.value.witness
    assert witness["review_revision"] == 4
    assert witness["attempted"]["key"] == original["pair_id"]
    assert endpoints(witness) == ["b.png", "a.png", "c.png"]
    assert [edge["origin"] for edge in witness["path"]] == ["attempted", "saved"]
    assert snapshot(config) == before


def test_cli_json_and_text_explain_same_rejection_with_existing_exit(prepared, tmp_path, capsys):
    config, run, _ = prepared
    seed(config, run, "a.png", "b.png")
    seed(config, run, "b.png", "c.png")
    settings = tmp_path / "conflict.toml"
    settings.write_text(
        f'schema_version=1\n[paths]\nsource="{config.source.as_posix()}"\n'
        f'runs="{config.runs.as_posix()}"\nreviews="{config.reviews.as_posix()}"\n',
        encoding="utf-8",
    )
    args = [
        "review",
        "--run",
        str(run),
        "--config",
        str(settings),
        "--link",
        "a.png",
        "c.png",
        "--decision",
        "distinct",
        "--reason",
        "Generated assistant attempt",
    ]
    before = snapshot(config)
    assert main([*args, "--json"]) == 2
    captured = capsys.readouterr()
    result = json.loads(captured.out)
    assert endpoints(result["relationship_conflict"]) == ["a.png", "b.png", "c.png"]
    assert result["error"] in captured.err
    assert "Error report:" in captured.err
    assert main(args) == 2
    plain = capsys.readouterr()
    assert not plain.out and result["error"] in plain.err
    assert snapshot(config) == before


def test_history_cli_keeps_failed_envelope_and_does_not_log_rejected_restore(
    prepared, tmp_path, capsys
):
    config, run, _ = prepared
    seed(config, run, "a.png", "b.png")
    seed(config, run, "a.png", "b.png", "unreviewed")
    seed(config, run, "a.png", "c.png")
    seed(config, run, "b.png", "c.png", "distinct")
    settings = tmp_path / "history-conflict.toml"
    settings.write_text(
        f'schema_version=1\n[paths]\nsource="{config.source.as_posix()}"\n'
        f'runs="{config.runs.as_posix()}"\nreviews="{config.reviews.as_posix()}"\n',
        encoding="utf-8",
    )
    args = [
        "review-history",
        "restore",
        "--run",
        str(run),
        "--config",
        str(settings),
        "--revision",
        "1",
        "--json",
    ]
    assert main(args) == 0
    plan = json.loads(capsys.readouterr().out)
    before = snapshot(config)
    assert (
        main(
            [
                *args,
                "--apply",
                "--expected-revision",
                str(plan["current_revision"]),
                "--expected-plan-sha256",
                plan["plan_sha256"],
                "--reason",
                "Generated restore",
                "--reviewer",
                "Generated assistant",
                "--reviewer-kind",
                "assistant",
            ]
        )
        == 2
    )
    result = json.loads(capsys.readouterr().out)
    assert result["status"] == "failed"
    assert result["error"]["type"] == "RelationshipConflict"
    assert result["relationship_conflict"]["review_revision"] == 4
    assert endpoints(result["relationship_conflict"]) == ["b.png", "a.png", "c.png"]
    assert snapshot(config) == before
    assert not (tmp_path / "test-app-home").exists()


def test_real_http_conflict_witness_is_distinct_from_revision_conflict(prepared):
    config, run, _ = prepared
    seed(config, run, "a.png", "b.png")
    seed(config, run, "b.png", "c.png")
    groups, _ = publish_groups(config, run)
    report, _ = create_qa(config, groups)
    before = snapshot(config)
    with make_server(config, report) as server:
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:

            def request(revision):
                connection = HTTPConnection("127.0.0.1", server.server_port, timeout=10)
                connection.request(
                    "POST",
                    urlsplit(server.url).path + "api/pairs",
                    body=json.dumps(
                        {
                            "left": "a.png",
                            "right": "c.png",
                            "decision": "distinct",
                            "reason": "Generated assistant HTTP attempt",
                            "expected_revision": revision,
                        }
                    ),
                    headers={
                        "Origin": "http://" + server.authority,
                        "Content-Type": "application/json",
                    },
                )
                response = connection.getresponse()
                code, payload = response.status, json.loads(response.read())
                connection.close()
                return code, payload

            code, payload = request(2)
            assert code == 400 and payload["relationship_conflict"]["review_revision"] == 2
            assert endpoints(payload["relationship_conflict"]) == ["a.png", "b.png", "c.png"]
            code, stale = request(1)
            assert code == 409 and "relationship_conflict" not in stale
        finally:
            server.shutdown()
            thread.join(timeout=5)
            assert not thread.is_alive()
    assert snapshot(config) == before
