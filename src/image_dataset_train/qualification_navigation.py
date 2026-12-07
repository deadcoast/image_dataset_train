"""Read-only destinations for an exact QA snapshot's outstanding qualification work."""

from __future__ import annotations

from image_dataset_train.review_selection import fingerprint
from image_dataset_train.reviews import ReviewConflict


def report_identity(session):
    return {"path": str(session.run), "sha256": session.assessments.digest}


def _pilot(session):
    assessment = session.assessments
    state = assessment.read()
    queues = {"unassessed": [], "needs_attention": []}
    for identifier in assessment.data["summary"]["pilot_ids"]:
        entry = assessment.entries[identifier]
        record = state["images"].get(identifier)
        verdict = record["verdict"] if record else "unreviewed"
        kind = record.get("reviewer_kind", "unknown") if record else None
        queue = (
            "unassessed"
            if verdict == "unreviewed"
            else "needs_attention"
            if verdict in {"needs_changes", "rejected"}
            else None
        )
        if queue:
            queues[queue].append(
                {
                    "image_id": identifier,
                    "source_path": entry["source_path"],
                    "sha256": entry["sha256"],
                    "verdict": verdict,
                    "reviewer_kind": kind,
                }
            )
    result = {
        "status": "ready",
        "assessment_revision": state["revision"],
        "assessment_sha256": fingerprint(state),
        "summary": assessment.summary(state),
        "counts": {name: len(images) for name, images in queues.items()},
        "queues": queues,
    }
    if assessment.read() != state:
        raise ReviewConflict("Pilot assessment changed while inspecting; refresh qualification")
    return result, None


def _receipt_target(item):
    return {
        name: item[name]
        for name in (
            "id",
            "path",
            "receipt_run_sha256",
            "receipt_result_sha256",
            "status",
            "exact_export",
            "current_pin",
            "integrity",
        )
    }


def _receipt(session):
    result = session.training(require_assessment=False)
    if result["status"] == "not_export":
        return {
            "status": "unavailable",
            "error": "This is a group snapshot. Trainer receipts belong to an exported QA report.",
        }, None
    current = next(
        (item for item in result["receipts"] if item["id"] == result["latest_receipt"]), None
    )
    failed = next(
        (
            item
            for item in result["receipts"]
            if item["integrity"] and item["result"].get("qualified") is False
        ),
        None,
    )
    section = {
        "status": "ready",
        "training_status": result["status"],
        "export": result["export"],
        "export_run_sha256": result.get("export_run_sha256"),
        "export_manifest_sha256": result.get("export_manifest_sha256"),
        "pin": result["pin"],
        "current": _receipt_target(current) if current else None,
        "failed": _receipt_target(failed) if failed else None,
        "error": result.get("error"),
        "discovery_errors": result["discovery_errors"],
    }
    return section, result


def _changes(session):
    result = session.review_changes()
    return {
        "status": "ready",
        **{
            name: result[name]
            for name in (
                "state",
                "inspection_sha256",
                "snapshot_revision",
                "current_revision",
                "net_change_count",
                "history_delta_count",
            )
        },
    }, result


READERS = {"pilot": _pilot, "receipt": _receipt, "changes": _changes}


def _section(session, report, target):
    section, payload = READERS[target](session)
    if section["status"] == "ready":
        section["token"] = fingerprint({"report": report, "target": target, "snapshot": section})
    return section, payload


def qualification_navigation(session, *, target=None, token=None, queue=None, receipt_id=None):
    """Summarize or revalidate a deliberate destination; never save or substitute one."""
    if target is None:
        if any(value is not None for value in (token, queue, receipt_id)):
            raise ValueError("Choose an exact qualification target")
    else:
        if not isinstance(target, str) or target not in READERS:
            raise ValueError("Qualification target must be pilot, receipt or changes")
        if (
            not isinstance(token, str)
            or len(token) != 64
            or any(character not in "0123456789abcdef" for character in token)
        ):
            raise ValueError("Choose a qualification target from the current summary")
        if target == "pilot":
            if queue not in ("unassessed", "needs_attention") or receipt_id is not None:
                raise ValueError("Choose the unassessed or needs-attention pilot queue")
        elif target == "receipt":
            if (
                queue is not None
                or not isinstance(receipt_id, str)
                or not receipt_id
                or len(receipt_id) > 255
                or "\0" in receipt_id
            ):
                raise ValueError("Choose an exact receipt from the qualification summary")
        elif queue is not None or receipt_id is not None:
            raise ValueError("Changed-snapshot navigation does not accept another target")

    session.assessments._check_report()
    report = report_identity(session)
    if target is None:
        result = {"report": report}
        for name in READERS:
            try:
                result[name], _ = _section(session, report, name)
            except (ValueError, OSError) as exc:
                result[name] = {"status": "unavailable", "error": str(exc)}
        session.assessments._check_report()
        return result

    section, payload = _section(session, report, target)
    if section.get("token") != token:
        raise ReviewConflict(
            "Qualification evidence changed or is unavailable; refresh the summary"
        )
    result = {"report": report, "target": target, "token": token}
    if target == "pilot":
        result.update(
            queue=queue,
            images=section["queues"][queue],
            assessment_revision=section["assessment_revision"],
            assessment_sha256=section["assessment_sha256"],
        )
    elif target == "receipt":
        selected = next(
            (
                item
                for item in (section["current"], section["failed"])
                if item and item["id"] == receipt_id
            ),
            None,
        )
        if selected is None:
            raise ValueError("That receipt is not a current qualification destination")
        result.update(receipt=selected, training=payload)
    else:
        result["changes"] = payload
    session.assessments._check_report()
    return result
