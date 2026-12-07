"""Pure, bounded projections of recorded snapshot processing context."""

from __future__ import annotations

import hashlib
import json
import re
from copy import deepcopy
from pathlib import Path

from image_dataset_train.implementation import validate_implementation_identity
from image_dataset_train.model_bundle import fingerprint
from image_dataset_train.review_state import _json, validate_review_state
from image_dataset_train.saved_caption_rules import (
    SavedCaptionRulesUnavailable,
    resolve_saved_caption_rule_metadata,
)

CONTEXTS = {
    "source_occurrences": (
        "Selected source occurrences",
        "Recorded source path/hash membership; no current source bytes are read.",
    ),
    "source_contents": (
        "Selected source contents",
        "Distinct recorded source hashes; aliases do not add unique contents.",
    ),
    "review_revision": (
        "Saved review revision",
        "Revision of the frozen review state, not dataset acceptance.",
    ),
    "review_records": (
        "Saved review records",
        "All frozen image/pair records, including nonmember records; "
        "history timestamps and run locations are excluded.",
    ),
    "model": (
        "Selected caption model",
        "Model identity recorded by the selected caption dependency; no live bundle verification.",
    ),
    "inference_runtime": (
        "Recorded inference context",
        "Original recorded inference settings retained through recaption; "
        "no new inference or GPU qualification.",
    ),
    "caption_rules": (
        "Saved caption rules",
        "Recorded grammar, default threshold and digest; "
        "label vocabulary is not archived or validated here.",
    ),
    "publisher_implementation": (
        "Snapshot publisher implementation",
        "Recorded package version/payload of the snapshot publisher, "
        "separate from inference runtime.",
    ),
}


def canonical(value: object) -> bytes:
    return json.dumps(
        value, sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False
    ).encode("utf-8")


def digest(value: object) -> str:
    return hashlib.sha256(canonical(value)).hexdigest()


def object_bytes(raw: bytes, name: str) -> dict:
    value = _json(raw)
    if not isinstance(value, dict):
        raise ValueError(f"Comparison {name} must be an object")
    return value


def run_metadata(raw: bytes, name: str, stages: set[str]) -> dict:
    """Validate the supported published envelope from the exact captured bytes."""
    value = object_bytes(raw, name)
    if (
        type(value.get("schema_version")) is not int
        or value["schema_version"] != 1
        or value.get("stage") not in stages
        or value.get("status") not in {"completed", "completed_with_errors"}
    ):
        raise ValueError(f"Comparison {name} has an invalid published run envelope")
    return value


def _text(value: object, field: str) -> None:
    if type(value) is not str or not value.strip() or "\0" in value:
        raise ValueError(f"Recorded {field} must be nonempty text without NUL")


def _integer(value: object, field: str, minimum: int = 0) -> None:
    if type(value) is not int or value < minimum:
        raise ValueError(f"Recorded {field} must be an integer >= {minimum}")


def _hash(value: object, field: str, length: int = 64) -> None:
    if type(value) is not str or re.fullmatch(f"[0-9a-f]{{{length}}}", value) is None:
        raise ValueError(f"Recorded {field} must be a full lowercase {length}-digit hash")


def _observation(
    value: dict | None, evidence: list[dict], *, missing=(), reason="", availability=None
) -> dict:
    missing = sorted(set(missing))
    availability = availability or ("unavailable" if missing else "available")
    return {
        "availability": availability,
        "value": deepcopy(value),
        "reason": reason
        or (
            "Missing recorded fields: " + ", ".join(missing)
            if missing
            else "Recorded evidence is available."
        ),
        "missing_fields": missing,
        "evidence": deepcopy(evidence),
    }


def _model(metadata: dict, evidence: list[dict]) -> dict:
    if "model" not in metadata:
        return _observation(None, evidence, missing=["model"])
    model = metadata["model"]
    if type(model) is not dict:
        raise ValueError("Recorded caption model must be an object")
    for key in ("schema_version", "label_count"):
        if key in model:
            _integer(model[key], "model." + key, 1)
    for key in ("family", "model", "repo"):
        if key in model:
            _text(model[key], "model." + key)
    if (
        "schema_version" in model
        and model["schema_version"] != 1
        or "family" in model
        and model["family"] != "wd-v3"
    ):
        return _observation(
            {key: model[key] for key in ("schema_version", "family") if key in model},
            evidence,
            availability="unavailable",
            reason="The recorded model schema/family is unsupported.",
        )
    for key, length in (("revision", 40), ("artifact_id", 64)):
        if key in model:
            _hash(model[key], "model." + key, length)
    if "files" in model:
        files = model["files"]
        if type(files) is not dict or set(files) - {"model.onnx", "selected_tags.csv"}:
            raise ValueError("Recorded model files must contain the supported artifact hashes")
        for key, value in files.items():
            _hash(value, "model.files." + key)
    keys = (
        "schema_version",
        "family",
        "model",
        "repo",
        "revision",
        "artifact_id",
        "files",
        "label_count",
    )
    missing = ["model." + key for key in keys if key not in model]
    if "files" in model:
        missing += [
            "model.files." + key
            for key in ("model.onnx", "selected_tags.csv")
            if key not in model["files"]
        ]
    if (
        {"artifact_id", "repo", "revision", "files"} <= model.keys()
        and set(model["files"]) == {"model.onnx", "selected_tags.csv"}
        and fingerprint({key: model[key] for key in ("repo", "revision", "files")})
        != model["artifact_id"]
    ):
        raise ValueError("Recorded caption model artifact identity mismatch")
    return _observation(
        {key: model[key] for key in keys if key in model}, evidence, missing=missing
    )


def _runtime(metadata: dict, evidence: list[dict], model: dict) -> dict:
    names = ("preprocessing", "runtime", "requested_device", "provider_fallback", "batch_size")
    missing = [key for key in names if key not in metadata]
    value = {key: metadata[key] for key in names if key in metadata}
    for key in ("preprocessing", "requested_device"):
        if key in metadata:
            _text(metadata[key], key)
    if "provider_fallback" in metadata and metadata["provider_fallback"] is not None:
        _text(metadata["provider_fallback"], "provider_fallback")
    if "batch_size" in metadata:
        _integer(metadata["batch_size"], "batch_size", 1)
    if "runtime" in metadata:
        runtime = metadata["runtime"]
        if type(runtime) is not dict:
            raise ValueError("Recorded runtime must be an object")
        versions = ("onnxruntime", "numpy", "pillow", "python", "machine")
        missing += [
            "runtime." + key
            for key in (*versions, "providers", "provider_options")
            if key not in runtime
        ]
        for key in versions:
            if key in runtime:
                _text(runtime[key], "runtime." + key)
        if "providers" in runtime:
            providers = runtime["providers"]
            if (
                type(providers) is not list
                or not providers
                or any(type(item) is not str for item in providers)
                or len(set(providers)) != len(providers)
            ):
                raise ValueError("Recorded runtime providers must be a nonempty unique array")
            for provider in providers:
                _text(provider, "runtime.providers")
        if "provider_options" in runtime:
            options = runtime["provider_options"]
            if type(options) is not dict or any(
                type(key) is not str
                or type(row) is not dict
                or any(type(k) is not str or type(v) is not str for k, v in row.items())
                for key, row in options.items()
            ):
                raise ValueError("Recorded provider options must be string-valued mappings")
        value["runtime"] = {
            key: runtime[key]
            for key in (*versions, "providers", "provider_options")
            if key in runtime
        }
    if "cache_namespace" in metadata:
        _hash(metadata["cache_namespace"], "cache_namespace")
        if (
            "preprocessing" in metadata
            and "runtime" in metadata
            and not any(field.startswith("runtime.") for field in missing)
            and model["availability"] == "available"
        ):
            expected = fingerprint(
                {
                    "artifact_id": model["value"]["artifact_id"],
                    "preprocessing": metadata["preprocessing"],
                    "runtime": metadata["runtime"],
                }
            )
            if expected != metadata["cache_namespace"]:
                raise ValueError("Recorded inference cache namespace contradicts its context")
    return _observation(value, evidence, missing=missing)


def _rules(metadata: dict, evidence: list[dict]) -> dict:
    keys = ("caption_version", "caption_rules", "default_general_threshold", "caption_rules_sha256")
    value = {key: metadata[key] for key in keys if key in metadata}
    try:
        resolve_saved_caption_rule_metadata(metadata)
    except SavedCaptionRulesUnavailable as exc:
        return _observation(
            value, evidence, missing=exc.missing_fields, availability="unavailable", reason=str(exc)
        )
    return _observation(value, evidence)


def snapshot_provenance(
    metadata: dict, artifacts: dict[str, bytes], members: list[dict], *, run_sha256: str
) -> dict:
    """Derive contexts from already admitted captured metadata, without filesystem access."""
    kind = metadata["stage"]
    files = {name: hashlib.sha256(raw).hexdigest() for name, raw in artifacts.items()}
    files["run.json"] = run_sha256

    def evidence(*names):
        return [{"artifact": name, "sha256": files[name]} for name in names if name in files]

    group_name = "run.json" if kind == "groups" else "provenance/groups-run.json"
    group = metadata if kind == "groups" else object_bytes(artifacts[group_name], group_name)
    reviews_name = "reviews.json" if kind == "groups" else "provenance/reviews.json"
    reviews = object_bytes(artifacts[reviews_name], reviews_name)
    if reviews.get("source") != group["source"]:
        raise ValueError("Snapshot source identities differ from the frozen review state")
    validate_review_state(reviews, Path(group["source"]))
    if group["source"] != metadata["source"]:
        raise ValueError("Comparison group evidence source differs from selected snapshot")
    for owner in (group, metadata):
        if "review_revision" in owner:
            _integer(owner["review_revision"], "review_revision")
            if owner["review_revision"] != reviews["revision"]:
                raise ValueError("Recorded review revision contradicts the captured review state")
    identities = sorted((row["source_path"], row["sha256"]) for row in members)
    contents = sorted({sha for _, sha in identities})
    source_name = "groups.jsonl" if kind == "groups" else "manifest.jsonl"
    records = deepcopy({key: reviews[key] for key in ("images", "pairs")})
    for row in records["images"].values():
        if row.get("subset_origin") is not None:
            row["subset_origin"].pop("run", None)
    result = {
        "source_occurrences": _observation(
            {"occurrences": len(identities), "membership_sha256": digest(identities)},
            evidence(source_name),
        ),
        "source_contents": _observation(
            {"unique_contents": len(contents), "contents_sha256": digest(contents)},
            evidence(source_name),
        ),
        "review_revision": _observation(
            {"revision": group["review_revision"]} if "review_revision" in group else None,
            evidence(group_name, reviews_name),
            missing=[] if "review_revision" in group else ["review_revision"],
        ),
        "review_records": _observation(
            {
                "images": len(records["images"]),
                "pairs": len(records["pairs"]),
                "records_sha256": digest(records),
            },
            evidence(reviews_name),
        ),
    }
    metric = metadata.get("metrics", {})
    if type(metric) is not dict:
        raise ValueError("Recorded publisher metrics must be an object")
    if "implementation" in metric:
        implementation = metric["implementation"]
        validate_implementation_identity(implementation)
        publisher = _observation(
            {key: implementation[key] for key in ("version", "payload_sha256")},
            evidence("run.json"),
        )
    else:
        publisher = _observation(None, evidence("run.json"), missing=["metrics.implementation"])

    caption_name = "provenance/captions-run.json"
    if kind == "export" and "caption_run" in metadata and metadata["caption_run"] is not None:
        _text(metadata["caption_run"], "caption_run")
    if kind == "export" and caption_name in artifacts:
        if "caption_run" in metadata and metadata["caption_run"] is None:
            raise ValueError(
                "Archived caption metadata contradicts explicit absence of a dependency"
            )
        caption = run_metadata(artifacts[caption_name], caption_name, {"tagging", "recaption"})
        if caption.get("source") != group["source"] or caption.get(
            "inventory_manifest_sha256"
        ) != group.get("inventory_manifest_sha256"):
            raise ValueError("Caption context differs from the frozen group source/inventory")
        if caption.get("stage") not in {"tagging", "recaption"}:
            raise ValueError("Captured caption context must come from tagging or recaption")
        caption_manifest = "provenance/captions-manifest.jsonl"
        if "manifest_sha256" in caption:
            _hash(caption["manifest_sha256"], "caption manifest")
        if caption_manifest in artifacts and files[caption_manifest] != caption.get(
            "manifest_sha256"
        ):
            raise ValueError("Captured caption manifest identity mismatch")
        selected = evidence(caption_name, caption_manifest)
        result["model"] = _model(caption, selected)
        result["inference_runtime"] = _runtime(caption, selected, result["model"])
        result["caption_rules"] = _rules(caption, selected)
    else:
        dependency = metadata if kind == "export" else None
        dependency_name = "run.json"
        if kind == "groups" and metadata.get("preparation_policy"):
            dependency_name = "preparation.json"
            dependency = object_bytes(artifacts[dependency_name], dependency_name)
        if (
            dependency is not None
            and "caption_run" in dependency
            and dependency["caption_run"] is not None
        ):
            _text(dependency["caption_run"], "caption_run")
        absent = (
            dependency is None or "caption_run" in dependency and dependency["caption_run"] is None
        )
        unavailable = _observation(
            None,
            evidence(dependency_name),
            availability="inapplicable" if absent else "unavailable",
            missing=[] if absent else ["archived caption metadata"],
            reason="This snapshot explicitly selects no caption dependency."
            if absent
            else "Selected or historical caption metadata is not archived in this snapshot; "
            "external locators are not followed.",
        )
        result.update(
            {
                name: deepcopy(unavailable)
                for name in ("model", "inference_runtime", "caption_rules")
            }
        )
    result["publisher_implementation"] = publisher
    return {key: result[key] for key in CONTEXTS}


def compare_provenance(before: dict, after: dict) -> dict:
    contexts = {}
    for key, (label, scope) in CONTEXTS.items():
        left, right = before[key], after[key]
        availability = {left["availability"], right["availability"]}
        if "unavailable" in availability:
            status, reason = (
                "unavailable",
                "Incomplete recorded evidence cannot establish equality or change.",
            )
        elif availability == {"inapplicable"}:
            status, reason = "inapplicable", "Neither selected snapshot has this dependency."
        elif availability == {"available"}:
            equal = canonical(left["value"]) == canonical(right["value"])
            status = "equal" if equal else "changed"
            reason = (
                "Recorded context values are equal." if equal else "Recorded context values differ."
            )
        else:
            status, reason = "changed", "An explicitly recorded dependency appeared or disappeared."
        contexts[key] = {
            "label": label,
            "scope": scope,
            "status": status,
            "reason": reason,
            "before": deepcopy(left),
            "after": deepcopy(right),
        }
    return {"schema_version": 1, "source_revalidated": False, "contexts": contexts}
