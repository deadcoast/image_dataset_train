"""Read-only preparation prerequisites; no runtime, fetch, publication or write probes."""

from __future__ import annotations

import os
import shutil
import stat
from dataclasses import asdict
from pathlib import Path

from image_dataset_train.config import Config
from image_dataset_train.exporting import _caption, _source_bytes
from image_dataset_train.inventory import Record
from image_dataset_train.model_bundle import MODELS, bundle_path, load_bundle
from image_dataset_train.preparation_policy import member_eligibility, prepare_member_caption
from image_dataset_train.reviews import ELIGIBLE, ReviewStore, _image_key

MODEL_FILES = ("model.json", "model.onnx", "selected_tags.csv")
CAPTION_STATUSES = (
    "valid_sidecar",
    "valid_override",
    "generation_required",
    "unavailable",
    "not_required",
    "unknown",
)


def finding(code: str, severity: str, message: str, **context) -> dict:
    return {"code": code, "severity": severity, "message": message, **context}


def _signature(path: Path) -> tuple[int, int, int, int]:
    info = path.stat()
    if not stat.S_ISREG(info.st_mode):
        raise ValueError(f"Expected a regular file: {path}")
    return info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns


def _model(config: Config, captions: str, offline: bool, findings: list) -> tuple[dict, dict]:
    observed = {
        "status": "not_required",
        "model": None,
        "revision": None,
        "path": None,
        "reason": None,
        "runtime_checked": False,
    }
    size = {
        "status": "not_required",
        "bytes": None,
        "files_measured": 0,
        "files_unknown": 0,
        "complete": False,
        "basis": "selected_local_model_bundle_artifacts",
        "files": [],
        "reason": None,
    }
    if captions == "existing":
        return observed, size
    model = config.tagging.model
    revision = config.tagging.revision or MODELS[model].revision
    directory = bundle_path(config.models.resolve(), model, revision)
    observed.update(model=model, revision=revision, path=str(directory))
    size.update(
        status="unknown",
        files_unknown=3,
        files=[{"name": name, "bytes": None} for name in MODEL_FILES],
    )
    try:
        metadata_signature = _signature(directory / "model.json")
    except FileNotFoundError:
        status = "unavailable_offline" if offline else "download_required"
        reason = (
            "The selected local model is missing; offline preparation cannot download it."
            if offline
            else "The selected local model will need a download during preparation."
        )
    except OSError as exc:
        status, reason = "unknown", str(exc)
    except ValueError as exc:
        status, reason = "invalid", str(exc)
    else:
        try:
            before = {"model.json": metadata_signature}
            before.update({name: _signature(directory / name) for name in MODEL_FILES[1:]})
        except FileNotFoundError as exc:
            status, reason = "invalid", f"Incomplete existing model bundle: {exc}"
        except OSError as exc:
            status, reason = "unknown", str(exc)
        except ValueError as exc:
            status, reason = "invalid", str(exc)
        else:
            try:
                load_bundle(directory, model=model, revision=revision)
                status, reason = "verified", None
            except OSError as exc:
                status, reason = "unknown", str(exc)
            except (ValueError, TypeError, KeyError) as exc:
                status, reason = "invalid", str(exc)
            try:
                after = {name: _signature(directory / name) for name in MODEL_FILES}
                if before != after:
                    status, reason = "unknown", "Model files changed during inspection."
            except (OSError, ValueError) as exc:
                status, reason = "unknown", f"Model files changed or became unreadable: {exc}"
            if status == "verified":
                size.update(
                    status="measured",
                    bytes=sum(value[2] for value in before.values()),
                    files_measured=3,
                    files_unknown=0,
                    complete=True,
                    files=[{"name": name, "bytes": before[name][2]} for name in MODEL_FILES],
                )
    observed.update(status=status, reason=reason)
    size["reason"] = reason
    if status != "verified":
        code, severity = {
            "download_required": ("model_download_required", "warning"),
            "unavailable_offline": ("model_unavailable_offline", "blocker"),
            "invalid": ("model_invalid", "blocker"),
            "unknown": ("model_inspection_unknown", "unknown"),
        }[status]
        findings.append(finding(code, severity, reason, path=str(directory)))
    return observed, size


def _reviews(config: Config, findings: list) -> tuple[str, dict | None]:
    try:
        store = ReviewStore(config.reviews, config.source.resolve())
        try:
            before = _signature(store.path)
        except FileNotFoundError:
            before = None
        state = store.read()
        try:
            after = _signature(store.path)
        except FileNotFoundError:
            after = None
        if before != after:
            raise OSError("Saved reviews changed during inspection; repeat the preview.")
        return "absent" if before is None else "read", state
    except OSError as exc:
        findings.append(finding("review_state_unknown", "unknown", str(exc)))
        return "unknown", None
    except (ValueError, TypeError, KeyError) as exc:
        findings.append(finding("review_state_invalid", "blocker", str(exc)))
        return "invalid", None


def _caption_status(config: Config, row: dict, member: dict, mode: str) -> tuple[str, str | None]:
    if member["review_decision"] == "exclude":
        return "not_required", None
    if "sidecar_read_error" in row["reasons"]:
        raise OSError(f"Sidecar could not be inventoried: {row['sidecar_path']}")
    sidecar = (
        _source_bytes(
            config.source,
            row["sidecar_path"],
            row["sidecar_sha256"],
            config.validation.max_file_bytes,
        )
        if row.get("sidecar_path")
        else None
    )
    if mode == "model" and sidecar is None and member.get("caption_override") is None:
        return "generation_required", None
    try:
        caption, origin = _caption(member, sidecar, {})
        prepare_member_caption(caption, row)
    except (UnicodeError, ValueError) as exc:
        return "unavailable", str(exc)
    return "valid_override" if origin["kind"] == "override" else "valid_sidecar", None


def _captions(config: Config, records: list[Record], mode: str, findings: list) -> dict:
    review_status, state = _reviews(config, findings)
    counts = dict.fromkeys(CAPTION_STATUSES, 0)
    counts.update(
        eligible_images=0,
        anticipated_policy_exclusions=0,
        saved_include_blockers=0,
        potentially_included=0,
    )
    issues = []
    source_unknown = False
    for record in records:
        if record.decision == "error" or record.kind == "image" and record.size_bytes is None:
            changed = "source_changed_during_scan" in record.reasons
            findings.append(
                finding(
                    "source_inventory_changed" if changed else "source_inventory_unknown",
                    "blocker" if changed else "unknown",
                    record.error
                    or (
                        "Source changed during inventory; repeat the preview."
                        if changed
                        else "Source image size could not be established."
                    ),
                    source_path=record.source_path,
                )
            )
            source_unknown = True
        if record.kind != "image" or record.decision not in ELIGIBLE:
            continue
        row = asdict(record)
        counts["eligible_images"] += 1
        reviewed = state["images"].get(_image_key(row), {}) if state is not None else {}
        saved = reviewed.get("decision", "unreviewed")
        member = {**row, **reviewed, "review_decision": saved}
        code, reason, severity = None, None, None
        try:
            if state is None:
                raise OSError("Saved review intent could not be inspected.")
            caption_status, reason = _caption_status(config, row, member, mode)
        except OSError as exc:
            caption_status, reason = "unknown", str(exc)
            code, severity = "caption_inspection_unknown", "unknown"
        except ValueError as exc:
            caption_status, reason = "unknown", str(exc)
            code, severity = "caption_source_integrity", "blocker"
        counts[caption_status] += 1
        availability = (
            None
            if caption_status in {"unknown", "generation_required"}
            else caption_status != "unavailable"
        )
        eligibility = member_eligibility(row, saved, config.export.resolution, availability)
        if caption_status == "unknown":
            effect = "unknown"
        elif saved == "exclude":
            effect = "saved_exclude"
            code, severity = "saved_review_excluded", "info"
            reason = "Saved review excludes this image; no caption is required."
        elif eligibility["saved_include_blocked"]:
            effect = "saved_include_blocked"
            counts["saved_include_blockers"] += 1
            code, severity = eligibility["problem"], "blocker"
        elif eligibility["decision"] == "exclude":
            effect = "anticipated_exclude"
            counts["anticipated_policy_exclusions"] += 1
            code, severity = eligibility["problem"], "warning"
        else:
            effect = "potential_include"
            counts["potentially_included"] += 1
        if code:
            message = (
                "Image is below the trainer's bucket minimum at the selected resolution."
                if code == "below_trainer_bucket_minimum"
                else reason or "A usable caption is required."
            )
            if effect == "anticipated_exclude":
                message += " Preparation policy would exclude this image."
            elif effect == "saved_include_blocked":
                message += " Its saved inclusion needs correction before export."
            issues.append(
                {
                    "source_path": row["source_path"],
                    "sha256": row["sha256"],
                    "review_decision": saved,
                    "caption_status": caption_status,
                    "policy_effect": effect,
                    "code": code,
                    "message": message,
                }
            )
            findings.append(finding(code, severity, message, source_path=row["source_path"]))
    if not counts["potentially_included"] and not counts["unknown"] and not source_unknown:
        findings.append(
            finding(
                "no_usable_images",
                "blocker",
                "No image can currently pass preparation eligibility.",
            )
        )
    return {
        "scope": "current_source_and_saved_reviews",
        "review_status": review_status,
        "review_revision": state["revision"] if state is not None else None,
        "counts": counts,
        "issues": issues,
    }


def _destination(
    role: str, path: Path, access: str, findings: list
) -> tuple[dict, os.stat_result | None]:
    path = path.expanduser().absolute()
    result = {
        "role": role,
        "path": str(path),
        "required_access": access,
        "structure": "unknown",
        "ancestor": None,
        "write_access": "not_required" if access != "write" else "unknown",
        "volume_id": None,
        "reason": None,
    }
    if access == "not_required":
        result["reason"] = "This destination is not used by the selected caption mode."
        return result, None
    candidate, info = path, None
    try:
        while True:
            try:
                info = candidate.stat()
            except (FileNotFoundError, NotADirectoryError):
                if candidate.parent == candidate:
                    raise OSError(f"No existing ancestor is available for {path}") from None
                candidate = candidate.parent
                continue
            break
        result["ancestor"] = str(candidate)
        if not stat.S_ISDIR(info.st_mode):
            result.update(structure="obstructed", reason=f"Not a directory: {candidate}")
            if access != "not_required":
                findings.append(
                    finding(
                        "destination_obstructed",
                        "blocker",
                        result["reason"],
                        roles=[role],
                        path=str(path),
                    )
                )
        else:
            result["structure"] = "directory" if candidate == path else "missing"
            if access == "write":
                try:
                    allowed = os.access(candidate, os.W_OK | os.X_OK)
                    result["write_access"] = "allowed_advisory" if allowed else "denied_advisory"
                    if not allowed:
                        result["reason"] = (
                            "Write access appears denied; no write probe was performed."
                        )
                        findings.append(
                            finding(
                                "destination_write_access_denied",
                                "warning",
                                result["reason"],
                                roles=[role],
                                path=str(path),
                            )
                        )
                except OSError as exc:
                    result["reason"] = str(exc)
                    findings.append(
                        finding(
                            "destination_write_access_unknown",
                            "unknown",
                            str(exc),
                            roles=[role],
                            path=str(path),
                        )
                    )
        if info.st_dev:
            result["volume_id"] = f"device:{info.st_dev}"
    except OSError as exc:
        result["reason"] = str(exc)
        if access != "not_required":
            findings.append(
                finding(
                    "destination_inspection_unknown",
                    "unknown",
                    str(exc),
                    roles=[role],
                    path=str(path),
                )
            )
    return result, info


def _destinations(config: Config, workspace: Path | None, model: dict, mode: str, findings: list):
    roots = []
    if workspace is not None:
        roots.append(("workspace", workspace, "write"))
    roots.extend(
        (
            ("runs", config.runs, "write"),
            ("exports", config.exports, "write"),
            (
                "models",
                config.models,
                "not_required"
                if mode == "existing"
                else "write"
                if model["status"] in {"download_required", "unavailable_offline"}
                else "read",
            ),
            ("scores", config.scores, "not_required" if mode == "existing" else "write"),
            ("reviews", config.reviews, "read"),
        )
    )
    destinations, volumes = [], {}
    source = config.source.resolve()
    for role, path, access in roots:
        result, info = _destination(role, path, access, findings)
        # The service API can be called without preparation_config/workspace normalization.
        destination = path.resolve()
        if destination.is_relative_to(source) or source.is_relative_to(destination):
            result.update(structure="obstructed", reason="Source and destination trees overlap.")
            findings.append(
                finding(
                    "destination_obstructed",
                    "blocker",
                    result["reason"],
                    roles=[role],
                    path=str(path),
                )
            )
        destinations.append(result)
        if access == "not_required":
            continue
        observed_path = result["ancestor"] or str(path.absolute())
        key = result["volume_id"] or f"unknown:{observed_path}"
        if key in volumes:
            volumes[key]["roles"].append(role)
            continue
        volume = {
            "volume_id": result["volume_id"],
            "identity_status": "verified" if result["volume_id"] else "unknown",
            "capacity_status": "unknown",
            "observation_path": observed_path,
            "roles": [role],
            "total_bytes": None,
            "free_bytes": None,
            "reason": result["reason"],
        }
        volumes[key] = volume
        if result["volume_id"] is None:
            findings.append(
                finding(
                    "storage_volume_unknown",
                    "unknown",
                    "Storage volume identity is unavailable.",
                    roles=[role],
                    path=observed_path,
                )
            )
        if info is None:
            continue
        try:
            capacity = shutil.disk_usage(observed_path)
            volume.update(
                capacity_status="observed", total_bytes=capacity.total, free_bytes=capacity.free
            )
            if capacity.free == 0:
                findings.append(
                    finding(
                        "storage_no_free_bytes",
                        "warning",
                        "No free bytes were reported on this volume.",
                        roles=[role],
                        path=observed_path,
                    )
                )
        except OSError as exc:
            volume["reason"] = str(exc)
            findings.append(
                finding(
                    "storage_capacity_unknown",
                    "unknown",
                    str(exc),
                    roles=[role],
                    path=observed_path,
                )
            )
    return destinations, list(volumes.values())


def inspect_readiness(
    config: Config,
    records: list[Record],
    *,
    workspace: Path | None,
    options: dict,
    workspace_observation: dict,
    workspace_findings: list,
) -> dict:
    """Inspect only local prerequisites and return detached JSON-compatible facts."""
    findings = list(workspace_findings)
    mode, offline = options["captions"], options["offline"]
    model, model_size = _model(config, mode, offline, findings)
    captions = _captions(config, records, mode, findings)
    destinations, volumes = _destinations(config, workspace, model, mode, findings)
    images = [row for row in records if row.kind == "image"]
    measured = [row for row in images if row.size_bytes is not None and row.decision != "error"]
    complete = len(measured) == len(images)
    source_size = sum(row.size_bytes for row in measured)
    unknown_components = ["working_artifacts", "final_export"]
    if model["status"] not in {"verified", "not_required"}:
        unknown_components.insert(0, "model_download")
    findings.sort(
        key=lambda item: (item["code"], item.get("source_path", ""), item.get("path", ""))
    )
    status = (
        "action_needed"
        if any(item["severity"] == "blocker" for item in findings)
        else "unknown"
        if any(item["severity"] == "unknown" for item in findings)
        else "no_known_blocker"
    )
    unchecked = ["similarity_and_relationships", "final_export_and_capacity", "human_acceptance"]
    if mode == "model":
        unchecked[:0] = ["model_runtime_and_provider", "generated_caption_content"]
    return {
        "schema_version": 1,
        "status": status,
        "scope": "preparation_prerequisites",
        "options": options,
        "model": model,
        "captions": captions,
        "workspace": workspace_observation,
        "destinations": destinations,
        "storage": {
            "source_images": {
                "bytes": source_size,
                "files_measured": len(measured),
                "files_unknown": len(images) - len(measured),
                "complete": complete,
                "basis": "inventory_image_logical_bytes",
            },
            "local_model": model_size,
            "volumes": volumes,
            "estimates": [
                {
                    "component": "image_copy_reference",
                    "bytes": source_size if complete else None,
                    "basis": "one_copy_of_measured_image_inputs",
                    "limitation": "Copy reference only; required output space remains unknown.",
                }
            ],
            "unknown_components": unknown_components,
            "total_required_bytes": None,
            "capacity_guaranteed": False,
        },
        "findings": findings,
        "commands": {
            "status": "unavailable",
            "reason": "No lossless CLI selection was supplied.",
            "items": [],
        },
        "unchecked": unchecked,
    }
