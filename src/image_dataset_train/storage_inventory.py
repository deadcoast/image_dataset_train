"""Read-only application storage accounting with conservative reference evidence."""

from __future__ import annotations

import os
import re
import stat
from pathlib import Path

from image_dataset_train.collection_registry import CollectionRegistry
from image_dataset_train.diagnostics import app_home
from image_dataset_train.storage_inventory_files import (
    StorageFiles,
    accounting,
    key,
    unlinked,
    within,
)
from image_dataset_train.storage_inventory_references import StorageReferences


def _verified_models(
    graph: StorageReferences, files: StorageFiles, content_hashes: bool
) -> set[str]:
    verified = set()
    if not content_hashes:
        return verified
    from image_dataset_train.model_bundle import MODELS, load_bundle

    checked = set()
    for root in graph.roots.values():
        if "models" not in root["roles"] or root["status"] != "observed":
            continue
        for entry in files.entries.values():
            path = Path(entry["path"])
            if path.name != "model.json" or not within(path, root["path"]):
                continue
            relative = path.relative_to(Path(root["path"]))
            if len(relative.parts) != 3:
                continue
            model, revision, _ = relative.parts
            if model not in MODELS or re.fullmatch(r"[a-f0-9]{40}", revision) is None:
                continue
            directory = path.parent
            if key(directory) in checked:
                continue
            checked.add(key(directory))
            required = [
                key(directory / name) for name in ("model.json", "model.onnx", "selected_tags.csv")
            ]
            if any(
                name not in files.entries
                or files.entries[name]["state"] != "observed"
                or not files.entries[name]["sha256"]
                for name in required
            ):
                continue
            try:
                load_bundle(directory, model=model, revision=revision)
                verified.update(required)
            except (OSError, ValueError, TypeError, KeyError) as exc:
                graph.error("model_unverified", directory, exc)
    return verified


def _commands(home, collection, content_hashes, graph, selected):
    from image_dataset_train.recovery_catalog_cli import _command

    repeat = ["dataset", "storage", "--home", str(home)]
    if collection is not None:
        repeat += ["--collection", collection]
    if content_hashes:
        repeat.append("--content-hashes")
    commands = [_command(repeat, label="Repeat storage inspection")]
    environment = {"TRAINIME_HOME": str(home)}
    for entry in graph.entries:
        if selected is None or entry["id"] == selected:
            commands.append(
                _command(
                    ["dataset", "collections", "show", entry["id"]],
                    environment=environment,
                    label="Inspect registered collection",
                )
            )
    for job in graph.jobs:
        if selected is None or job["owner"] == selected:
            commands.append(
                _command(
                    ["dataset", "status", job["workspace"], "--job", job["job_id"]],
                    environment=environment,
                    label="Inspect exact saved job",
                )
            )
    for receipt in graph.receipts:
        commands.append(
            _command(
                [
                    "dataset",
                    "recovery",
                    "show",
                    receipt["id"],
                    "--home",
                    str(home),
                    "--expected-sha256",
                    receipt["receipt_sha256"],
                ],
                label="Inspect recovery evidence",
            )
        )
    return commands


def inventory_storage(
    home: Path | None = None, *, collection: str | None = None, content_hashes: bool = False
) -> dict:
    """Inventory admitted storage without reading source images or changing evidence."""
    if type(content_hashes) is not bool:
        raise ValueError("content_hashes must be boolean")
    if collection is not None and (not isinstance(collection, str) or not collection):
        raise ValueError("Choose one exact registered collection ID or name")
    raw_home = home if home is not None else os.environ.get("TRAINIME_HOME") or app_home()
    home = unlinked(raw_home)
    try:
        if not stat.S_ISDIR(home.stat().st_mode):
            raise ValueError("Application home must be a directory")
    except FileNotFoundError:
        pass
    graph = StorageReferences(home)
    roots = graph.discover()
    selected = (
        CollectionRegistry._resolve(graph.entries, collection)["id"]
        if collection is not None
        else None
    )
    files = StorageFiles(roots, content_hashes=content_hashes)
    files.inspect()
    for reason, code, message in (
        (
            "pending",
            "pending_references_unknown",
            "Pending evidence may contain unpublished references.",
        ),
        (
            "unregistered_collection",
            "unregistered_references_unknown",
            "Unregistered workspace evidence is outside the checked job graph.",
        ),
    ):
        evidence = next(
            (
                entry
                for entry in files.entries.values()
                if reason in entry["protection_reasons"]
                and entry["state"] == "observed"
                and key(entry["path"]) != key(home / "collections")
            ),
            None,
        )
        if evidence is not None:
            graph.error(code, evidence["path"], message)
    for entry in files.entries.values():
        path = Path(entry["path"])
        if (
            entry["state"] == "observed"
            and entry["kind"] == "file"
            and path.name in {"run.json", "job.json"}
            and str(path) not in graph.metadata
        ):
            graph.error(
                "reference_record_uninspected",
                path,
                "Reference metadata is outside the checked catalog; retention remains uncertain",
            )
    graph.resolve()
    verified = _verified_models(graph, files, content_hashes)
    files.recheck()
    graph.recheck()
    errors = sorted(
        [*graph.errors, *files.errors],
        key=lambda item: (item["path"], item["code"], item["message"]),
    )
    errors = list({(item["code"], item["path"], item["message"]): item for item in errors}.values())
    complete = not errors
    references = sorted(graph.references.values(), key=lambda item: item["id"])
    entries = []
    for entry in sorted(files.entries.values(), key=lambda item: key(item["path"])):
        path = Path(entry["path"])
        reasons = set(entry["protection_reasons"])
        valid_references = [
            item["id"]
            for item in references
            if item["status"] in {"declared", "matched"}
            and (
                key(path) == key(item["target"])
                or item["scope"] == "tree"
                and within(path, item["target"])
            )
        ]
        if entry["state"] != "observed":
            reasons.add("changed_or_unreadable")
        if key(path) in verified and entry["state"] == "observed":
            entry["integrity"] = "verified"
        else:
            reasons.add("unverified_payload")
        if entry["category"] == "other":
            reasons.add("unknown_layout")
        if not complete:
            reasons.add("incomplete_reference_scope")
        if graph.in_progress:
            reasons.add("recorded_in_progress")
        entry["references"] = valid_references
        entry["reference_status"] = (
            "referenced"
            if valid_references
            else "orphan_candidate"
            if entry["integrity"] == "verified" and not reasons
            else "uncertain"
        )
        entry["protection_reasons"] = sorted(reasons)
        entry["protected"] = bool(reasons)
        if selected is None or selected in entry["owners"] or "application" in entry["owners"]:
            entries.append(entry)
    displayed_roots = [
        root
        for root in roots
        if selected is None or selected in root["owners"] or "application" in root["owners"]
    ]
    for root in displayed_roots:
        root["roles"].sort()
        root["owners"].sort()
    summary, content_groups = accounting(entries, content_hashes=content_hashes)
    if any(
        root["status"] in {"excluded", "unreadable", "linked", "changed"}
        for root in displayed_roots
    ):
        summary.update(
            logical_complete=False,
            physical_identity_complete=False,
            distinct_file_bytes=None,
            allocated_bytes=None,
            content_complete=False,
            unique_content_bytes=None,
        )
    return {
        "schema_version": 1,
        "status": "complete" if complete else "partial",
        "read_only": True,
        "home": str(home),
        "selection": {"collection": collection, "content_hashes": content_hashes},
        "reference_scope": {
            "kind": "all_registered_collections",
            "complete": complete,
            "collections": [entry["id"] for entry in graph.entries],
            "external_references": "unknown",
        },
        "roots": sorted(displayed_roots, key=lambda root: key(root["path"])),
        "entries": entries,
        "references": references,
        "content_groups": content_groups,
        "summary": summary,
        "errors": errors,
        "commands": _commands(home, collection, content_hashes, graph, selected),
        "source_inspected": False,
        "inference_performed": False,
        "deletion_supported": False,
        "human_accepted": False,
    }
