"""Verified occurrence-level differences between immutable dataset snapshots."""

from __future__ import annotations

import hashlib
import json
import os
import re
import tempfile
from collections import defaultdict
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path, PurePosixPath
from uuid import uuid4

from image_dataset_train.annotations import annotation_fields
from image_dataset_train.atomic_json import atomic_json
from image_dataset_train.comparison_provenance import (
    canonical,
    compare_provenance,
    object_bytes,
    run_metadata,
    snapshot_provenance,
)
from image_dataset_train.diagnostics import publish_directory
from image_dataset_train.exporting import (
    _checked,
    _path,
    _published,
    _published_value,
    _rows,
    _snapshot_bytes,
    _validate_group_artifacts,
    _verify_export,
)
from image_dataset_train.implementation import implementation_identity
from image_dataset_train.inventory import file_sha256
from image_dataset_train.reviews import _separate


def _identity(row: dict) -> tuple[str, str]:
    return row["source_path"], row["sha256"]


def _key(row: dict) -> dict:
    return {"source_path": row["source_path"], "sha256": row["sha256"]}


def _normalize(row: dict, kind: str) -> dict:
    exported = kind == "export"
    override = row.get("caption_override")
    caption = (
        {
            "text": row["caption"],
            "origin": row["caption_origin"],
            "source_text": row.get("source_caption", row["caption"]),
            "transforms": row.get("caption_transforms", []),
        }
        if exported
        else {
            "text": override,
            "origin": (
                {"kind": "saved_override", "rule_version": row.get("caption_rule_version")}
                if override is not None
                else None
            ),
        }
    )
    return {
        **_key(row),
        "group_id": row["group_id"],
        "caption": caption,
        "annotations": {**annotation_fields(row), "subset_origin": row.get("subset_origin")},
        "decision": {
            "value": row["review_decision"],
            "origin": row.get("decision_origin"),
            "reason": row.get("reason"),
            "duplicate_of": row.get("prepared_duplicate_of"),
        },
        "split": row["split"] if exported else None,
        "media": (
            {
                "sha256": row["image_sha256"],
                "transform": row.get("image_transform", "copy-v1"),
                "width": row["width"],
                "height": row["height"],
            }
            if exported
            else None
        ),
    }


def _support_names(meta: dict) -> set[str]:
    if not isinstance(meta.get("files"), dict):
        raise ValueError("Snapshot has no artifact manifest")
    if meta["stage"] == "groups":
        required = {"groups.jsonl", "reviews.json", "summary.json"}
        prefix = ""
    else:
        required = {
            "manifest.jsonl",
            "splits.json",
            "provenance/groups-run.json",
            "provenance/groups.jsonl",
            "provenance/reviews.json",
            "provenance/summary.json",
        }
        prefix = "provenance/"
        caption_metadata, caption_manifest = (
            "provenance/captions-run.json",
            "provenance/captions-manifest.jsonl",
        )
        if caption_manifest in meta["files"] and caption_metadata not in meta["files"]:
            raise ValueError("Caption manifest lacks its archived metadata")
        required.update(
            name for name in (caption_metadata, caption_manifest) if name in meta["files"]
        )
        if meta.get("caption_analysis_version") == 1 and meta.get("caption_run"):
            required.update((caption_metadata, caption_manifest))
    if meta.get("preparation_policy"):
        required.update(
            prefix + name
            for name in ("preparation.json", "base-groups.jsonl", "base-groups-run.json")
        )
    if not required <= meta["files"].keys():
        raise ValueError("Snapshot lacks required comparison evidence")
    return required


def _from_capture(directory: Path, metadata_raw: bytes, artifacts: dict[str, bytes]) -> dict:
    meta = run_metadata(metadata_raw, "run metadata", {"groups", "export"})
    _published_value(directory, meta, {"groups", "export"})
    source = meta.get("source")
    if not isinstance(source, str) or not Path(source).is_absolute():
        raise ValueError("Snapshot is missing its absolute source identity")
    if set(artifacts) != _support_names(meta) or any(
        hashlib.sha256(raw).hexdigest() != meta["files"][name] for name, raw in artifacts.items()
    ):
        raise ValueError("Captured comparison artifact manifest or hash mismatch")
    # Existing group/export validators parse JSON permissively. Admit every archived
    # control record strictly first, without changing historical receipt replay.
    for name, raw in artifacts.items():
        if name.endswith(".jsonl"):
            for line in raw.splitlines():
                if line.strip():
                    object_bytes(line, name)
        else:
            object_bytes(raw, name)
        if name.endswith("base-groups-run.json"):
            run_metadata(raw, name, {"groups"})
    kind = meta["stage"]
    if kind == "export":
        rows = _rows(artifacts["manifest.jsonl"])
        group_meta = run_metadata(
            artifacts["provenance/groups-run.json"], "group metadata", {"groups"}
        )
        if (
            group_meta.get("stage") != "groups"
            or group_meta.get("source") != source
            or group_meta.get("preparation_policy") != meta.get("preparation_policy")
        ):
            raise ValueError("Export group context contradicts selected snapshot metadata")
        group_names = _support_names(group_meta)
        group_artifacts = {name: artifacts["provenance/" + name] for name in group_names}
        if any(
            hashlib.sha256(raw).hexdigest() != group_meta["files"][name]
            for name, raw in group_artifacts.items()
        ):
            raise ValueError("Nested group artifact identity mismatch")
        _, groups, _ = _validate_group_artifacts(
            group_meta, group_artifacts, require_reviewed=False
        )
        included = {
            (member["source_path"], member["sha256"]): group["group_id"]
            for group in groups
            for member in group["members"]
            if member["review_decision"] == "include"
        }
        if {(_identity(row)): row["group_id"] for row in rows} != included:
            raise ValueError("Export occurrence identities differ from captured included groups")
        splits = object_bytes(artifacts["splits.json"], "split plan")
        if any(
            row["split"] not in {"train", "validation"}
            or splits["assignments"].get(row["group_id"]) != row["split"]
            for row in rows
        ):
            raise ValueError("Captured export split assignments do not reconcile")
    else:
        _, groups, _ = _validate_group_artifacts(meta, artifacts, require_reviewed=False)
        rows = [
            {**member, "group_id": group["group_id"]}
            for group in groups
            for member in group["members"]
        ]
    normalized = sorted((_normalize(row, kind) for row in rows), key=_identity)
    for row in normalized:
        if type(row["sha256"]) is not str or re.fullmatch("[0-9a-f]{64}", row["sha256"]) is None:
            raise ValueError("Snapshot source identity must be a full lowercase SHA-256")
        path = row["source_path"]
        relative = PurePosixPath(path)
        if (
            not path
            or not relative.parts
            or relative.is_absolute()
            or ".." in relative.parts
            or any(part.endswith((" ", ".")) for part in relative.parts)
            or "\\" in path
            or ":" in path
            or "\0" in path
            or relative.as_posix() != path
        ):
            raise ValueError("Unsafe snapshot source path")
    if len({row["source_path"] for row in normalized}) != len(normalized):
        raise ValueError("Snapshot contains repeated source paths")
    checksum = hashlib.sha256(metadata_raw).hexdigest()
    return {
        "kind": kind,
        "source": os.path.abspath(source),
        "input": {
            "run": str(directory),
            "run_sha256": checksum,
            "status": meta["status"],
            "verification": "full_export" if kind == "export" else "group_snapshot",
        },
        "members": normalized,
        "support_manifest": {
            name: hashlib.sha256(raw).hexdigest() for name, raw in sorted(artifacts.items())
        },
        "provenance": snapshot_provenance(meta, artifacts, normalized, run_sha256=checksum),
    }


@dataclass
class _CapturedSnapshot:
    directory: Path
    snapshot: dict
    metadata_raw: bytes
    artifacts: dict[str, bytes]

    def verify_current(self) -> None:
        for name, raw in (*self.artifacts.items(), ("run.json", self.metadata_raw)):
            if _snapshot_bytes(self.directory / name) != raw:
                raise ValueError(
                    f"Comparison input changed during capture: {self.directory / name}"
                )


def _snapshot(directory: Path) -> _CapturedSnapshot:
    from image_dataset_train.storage_inventory_files import unlinked

    directory = unlinked(directory).resolve(strict=True)
    raw = _snapshot_bytes(directory / "run.json")
    meta = run_metadata(raw, "run metadata", {"groups", "export"})
    _published_value(directory, meta, {"groups", "export"})
    artifacts = {
        name: _snapshot_bytes(_path(directory, name)) for name in sorted(_support_names(meta))
    }
    if meta["stage"] == "export":
        try:
            _verify_export(directory, meta)
        except (KeyError, TypeError, AttributeError) as exc:
            raise ValueError(f"Malformed export manifest: {exc}") from exc
    snapshot = _from_capture(directory, raw, artifacts)
    captured = _CapturedSnapshot(directory, snapshot, raw, artifacts)
    captured.verify_current()
    return captured


def _compare_captured(before: dict, after: dict) -> dict:
    return {
        **_compare(before, after),
        "schema_version": 2,
        "provenance": compare_provenance(before["provenance"], after["provenance"]),
    }


def _compare(before: dict, after: dict) -> dict:
    if before["kind"] != after["kind"]:
        raise ValueError(
            "Compare snapshots of the same kind; groups and exports have different scopes"
        )
    if before["source"] != after["source"]:
        raise ValueError("Snapshot source identities differ")
    left = {_identity(row): row for row in before["members"]}
    right = {_identity(row): row for row in after["members"]}
    common = sorted(left.keys() & right.keys())
    changes = {
        "added": [right[key] for key in sorted(right.keys() - left.keys())],
        "removed": [left[key] for key in sorted(left.keys() - right.keys())],
    }
    left_paths = {row["source_path"]: row["sha256"] for row in left.values()}
    right_paths = {row["source_path"]: row["sha256"] for row in right.values()}
    changes["changed_content"] = [
        {"source_path": path, "before_sha256": left_paths[path], "after_sha256": right_paths[path]}
        for path in sorted(left_paths.keys() & right_paths.keys())
        if left_paths[path] != right_paths[path]
    ]
    changes["caption_changes"] = [
        {**_key(left[key]), "before": left[key]["caption"], "after": right[key]["caption"]}
        for key in common
        if left[key]["caption"]["text"] != right[key]["caption"]["text"]
    ]
    caption_provenance = [
        {
            key: {name: value for name, value in row["caption"].items() if name != "text"}
            for key, row in snapshot.items()
        }
        for snapshot in (left, right)
    ]
    changes["caption_provenance_changes"] = [
        {
            **_key(left[key]),
            "before": caption_provenance[0][key],
            "after": caption_provenance[1][key],
        }
        for key in common
        if caption_provenance[0][key] != caption_provenance[1][key]
    ]
    for field, category in (
        ("annotations", "annotation_changes"),
        ("decision", "decision_changes"),
        ("group_id", "group_changes"),
        ("split", "split_moves"),
        ("media", "media_changes"),
    ):
        changes[category] = [
            {**_key(left[key]), "before": left[key][field], "after": right[key][field]}
            for key in common
            if left[key][field] != right[key][field]
        ]
    aliases = []
    for snapshot in (left, right):
        by_hash = defaultdict(list)
        for row in snapshot.values():
            by_hash[row["sha256"]].append(row["source_path"])
        aliases.append({sha: sorted(paths) for sha, paths in by_hash.items()})
    changes["alias_changes"] = [
        {"sha256": sha, "before": aliases[0].get(sha, []), "after": aliases[1].get(sha, [])}
        for sha in sorted(aliases[0].keys() | aliases[1].keys())
        if aliases[0].get(sha, []) != aliases[1].get(sha, [])
    ]
    for destination, origin, category, destination_name, origin_name in (
        (right, left, "group_merges", "after_group_id", "before_group_ids"),
        (left, right, "group_splits", "before_group_id", "after_group_ids"),
    ):
        related = defaultdict(lambda: defaultdict(list))
        for key in common:
            related[destination[key]["group_id"]][origin[key]["group_id"]].append(key)
        changes[category] = [
            {
                destination_name: group,
                origin_name: sorted(previous),
                "occurrences": [
                    _key(destination[key])
                    for key in sorted(key for keys in previous.values() for key in keys)
                ],
            }
            for group, previous in sorted(related.items())
            if len(previous) > 1
        ]
    return {
        "schema_version": 1,
        "stage": "snapshot_comparison",
        "kind": before["kind"],
        "source": before["source"],
        "inputs": {"before": before["input"], "after": after["input"]},
        "availability": {
            "effective_captions": before["kind"] == "export",
            "exported_splits": before["kind"] == "export",
            "source_revalidated": False,
        },
        "summary": {
            "before_occurrences": len(left),
            "after_occurrences": len(right),
            "before_unique_contents": len(aliases[0]),
            "after_unique_contents": len(aliases[1]),
            "before_groups": len({row["group_id"] for row in left.values()}),
            "after_groups": len({row["group_id"] for row in right.values()}),
            "common_occurrences": len(common),
            **{name: len(items) for name, items in changes.items()},
        },
        "changed": any(changes.values()),
        "changes": changes,
    }


def compare_snapshots(before: Path, after: Path) -> dict:
    """Verify and compare frozen inputs without reading original image/caption bytes."""
    left, right = _snapshot(before), _snapshot(after)
    result = _compare_captured(left.snapshot, right.snapshot)
    left.verify_current()
    right.verify_current()
    return result


def publish_comparison(before: Path, after: Path, *, output_root: Path) -> tuple[Path, dict]:
    """Publish a self-contained comparison receipt without copying training media."""
    left, right = _snapshot(before), _snapshot(after)
    result = _compare_captured(left.snapshot, right.snapshot)
    root = output_root.absolute()
    _path(root, "comparison-location-check")
    root = root.resolve()
    _separate(Path(result["source"]), root)
    if any(root.is_relative_to(Path(value["run"])) for value in result["inputs"].values()):
        raise ValueError("Comparison output must not be inside either input snapshot")
    root.mkdir(parents=True, exist_ok=True)
    pending = Path(tempfile.mkdtemp(prefix=".pending-comparison-", dir=root))
    atomic_json(pending / "comparison.json", result)
    for name, captured in (("before", left), ("after", right)):
        atomic_json(pending / f"{name}-snapshot.json", captured.snapshot)
        (pending / f"{name}-run.json").write_bytes(captured.metadata_raw)
        for artifact, raw in captured.artifacts.items():
            target = pending / f"{name}-input" / artifact
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(raw)
    identifier = datetime.now(UTC).strftime("%Y%m%dT%H%M%S%fZ") + "-comparison-" + uuid4().hex[:8]
    atomic_json(
        pending / "run.json",
        {
            "schema_version": 1,
            "comparison_version": 2,
            "stage": "snapshot_comparison",
            "status": "completed",
            "run_id": identifier,
            "created_at": datetime.now(UTC).isoformat(),
            "source": result["source"],
            "inputs": result["inputs"],
            "implementation": implementation_identity(),
            "files": {
                path.relative_to(pending).as_posix(): file_sha256(path)
                for path in sorted(pending.rglob("*"))
                if path.is_file()
            },
        },
    )
    destination = root / identifier
    left.verify_current()
    right.verify_current()
    publish_directory(pending, destination)
    return destination, result


def read_comparison(directory: Path) -> dict:
    """Check the published receipt and replay its differences from captured records."""
    directory = directory.absolute()
    meta = _published(directory, {"snapshot_comparison"})
    files = meta.get("files", {})
    if "comparison_version" in meta:
        meta = run_metadata(
            _snapshot_bytes(directory / "run.json"), "comparison receipt", {"snapshot_comparison"}
        )
        if type(meta["comparison_version"]) is not int or meta["comparison_version"] != 2:
            raise ValueError("Unsupported comparison receipt version")
        return _read_comparison_v2(directory, meta)
    required = {
        "comparison.json",
        "before-snapshot.json",
        "after-snapshot.json",
        "before-run.json",
        "after-run.json",
    }
    if set(files) != required:
        raise ValueError("Comparison receipt has missing or unrecognized artifacts")
    raw = {name: _checked(directory, name, files[name]) for name in required}
    snapshots = [json.loads(raw[f"{name}-snapshot.json"]) for name in ("before", "after")]
    result = json.loads(raw["comparison.json"])
    if (
        result != _compare(*snapshots)
        or result["inputs"] != meta["inputs"]
        or result["source"] != meta["source"]
    ):
        raise ValueError("Comparison receipt differs from its captured snapshot records")
    for name in ("before", "after"):
        if (
            hashlib.sha256(raw[f"{name}-run.json"]).hexdigest()
            != result["inputs"][name]["run_sha256"]
        ):
            raise ValueError("Comparison input metadata checksum mismatch")
    return result


def _read_comparison_v2(directory: Path, meta: dict) -> dict:
    files = meta.get("files", {})
    if not isinstance(files, dict):
        raise ValueError("Invalid comparison receipt artifact manifest")
    required = {
        "comparison.json",
        "before-snapshot.json",
        "after-snapshot.json",
        "before-run.json",
        "after-run.json",
    }
    raw = {name: _checked(directory, name, digest) for name, digest in files.items()}
    if not required <= raw.keys():
        raise ValueError("Comparison receipt is missing captured inputs")
    captured = []
    for side in ("before", "after"):
        recorded = object_bytes(raw[f"{side}-snapshot.json"], "normalized snapshot")
        selected = object_bytes(raw[f"{side}-run.json"], "captured run")
        names = _support_names(selected)
        required.update(f"{side}-input/{name}" for name in names)
        if not required <= raw.keys():
            raise ValueError("Comparison receipt is missing supporting artifacts")
        artifacts = {name: raw[f"{side}-input/{name}"] for name in names}
        rebuilt = _from_capture(Path(recorded["input"]["run"]), raw[f"{side}-run.json"], artifacts)
        if canonical(recorded) != canonical(rebuilt):
            raise ValueError("Comparison normalized snapshot differs from archived evidence")
        captured.append(rebuilt)
    if set(raw) != required:
        raise ValueError("Comparison receipt has unrecognized supporting artifacts")
    result = object_bytes(raw["comparison.json"], "result")
    if (
        canonical(result) != canonical(_compare_captured(*captured))
        or canonical(result["inputs"]) != canonical(meta["inputs"])
        or result["source"] != meta["source"]
    ):
        raise ValueError("Comparison receipt differs from its captured snapshot records")
    return result
