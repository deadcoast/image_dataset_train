"""Pilot selection, caption/annotation findings, and offline review navigation."""

from __future__ import annotations

import hashlib
import io
import json
import tempfile
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

from PIL import Image, ImageOps

from image_dataset_train.annotations import annotation_fields, annotation_name, annotation_summary
from image_dataset_train.atomic_json import atomic_json
from image_dataset_train.config import Config
from image_dataset_train.diagnostics import publish_directory
from image_dataset_train.execution import RunClock, processing_history, processing_report
from image_dataset_train.exporting import (
    _caption_candidate,
    _caption_from_candidate,
    _checked,
    _draft_analysis,
    _drafts,
    _export_drafts,
    _normalized_caption,
    _path,
    _published,
    _published_value,
    _rows,
    _snapshot_bytes,
    _source_bytes,
    _validate_group_artifacts,
    verify_export,
)
from image_dataset_train.inventory import file_sha256
from image_dataset_train.qa_distributions import (
    build_distributions,
    caption_observation,
    verify_distributions,
)
from image_dataset_train.reporting import content_report, reconcile_counts
from image_dataset_train.splitting import balance_report, plan_splits


def _rank(seed: int, value: str) -> str:
    return hashlib.sha256(f"{seed}\0{value}".encode()).hexdigest()


def read_qa(run: Path) -> tuple[dict, dict]:
    """Read the saved report's data independently of its source collection."""
    meta = _published(run.resolve(strict=True), {"qa"})
    raw = {
        name: _checked(run, name, meta["files"].get(name))
        for name in ("entries.jsonl", "summary.json", "coverage.json")
    }
    data = {
        "entries": _rows(raw["entries.jsonl"]),
        "summary": json.loads(raw["summary.json"]),
        "coverage": json.loads(raw["coverage.json"]),
    }
    _verify_pilot_selection(meta, data)
    if "distributions" in data["summary"]:
        verify_distributions(meta, data["entries"], data["summary"]["distributions"])
    return meta, data


def _verify_pilot_selection(meta: dict, data: dict) -> None:
    """Reconcile frozen pilot identities even when the source collection is unavailable."""
    try:
        entries, summary = data["entries"], data["summary"]
        identifiers = summary["pilot_ids"]
        by_id = {entry["id"]: entry for entry in entries}
        if (
            not isinstance(identifiers, list)
            or any(not isinstance(value, str) for value in identifiers)
            or len(set(identifiers)) != len(identifiers)
            or len(by_id) != len(entries)
            or len({entry["source_path"] for entry in entries}) != len(entries)
            or any(
                entry["id"] != _rank(0, entry["source_path"] + "\0" + entry["sha256"])
                or type(entry["pilot"]) is not bool
                or entry["pilot"] != (entry["id"] in identifiers)
                for entry in entries
            )
            or any(identifier not in by_id for identifier in identifiers)
            or summary["pilot_images"] != len(identifiers)
            or any(by_id[identifier]["decision"] == "exclude" for identifier in identifiers)
        ):
            raise ValueError("QA pilot identities or membership are inconsistent")
        selection = summary.get("pilot_selection")
        if selection is None and "pilot_selection" not in meta:
            return  # Historical reports predate explicit selection provenance.
        if (
            not isinstance(selection, dict)
            or selection != meta.get("pilot_selection")
            or selection.get("method") not in {"coverage-v1", "explicit_source_paths"}
            or not isinstance(selection.get("reason"), str)
            or not selection["reason"].strip()
            or selection.get("source_paths")
            != [by_id[identifier]["source_path"] for identifier in identifiers]
        ):
            raise ValueError("QA pilot selection provenance is inconsistent")
        if selection["method"] == "explicit_source_paths":
            if not identifiers or summary["requested_pilot_images"] != len(identifiers):
                raise ValueError("Explicit QA pilot selection must retain every selected image")
        elif identifiers != select_pilot(
            entries, summary["requested_pilot_images"], summary["seed"]
        ):
            raise ValueError("QA pilot differs from the recorded coverage selection")
    except (KeyError, TypeError) as exc:
        raise ValueError("Invalid QA pilot selection metadata") from exc


def render_qa(data: dict) -> str:
    template = Path(__file__).with_name("qa_report.html").read_text(encoding="utf-8")
    script = "\n".join(
        Path(__file__).with_name(name).read_text(encoding="utf-8")
        for name in (
            "qa_preferences.js",
            "qa_report.js",
            "qa_content.js",
            "qa_distributions.js",
            "qa_pair_inspection.js",
            "qa_workflow.js",
            "qa_training.js",
            "qa_qualification.js",
        )
    )
    if "browsing" not in data:
        # Static reports have no live session identity or application preference store.
        # Content identity isolates browser-local preferences from another snapshot.
        identity = hashlib.sha256(
            json.dumps(
                {name: data[name] for name in ("summary", "entries", "coverage")},
                sort_keys=True,
                ensure_ascii=False,
                separators=(",", ":"),
            ).encode("utf-8")
        ).hexdigest()
        data = {**data, "browsing": {"report_id": identity, "state": None, "error": None}}
    payload = json.dumps(data, ensure_ascii=False).replace("<", "\\u003c")
    return template.replace("__QA_SCRIPT__", script).replace("__QA_DATA__", payload)


def select_pilot(entries: list[dict], size: int, seed: int) -> list[str]:
    """Cover review findings/categories and geometry first, then fill with seeded variety."""
    if size < 1:
        raise ValueError("Pilot size must be positive")
    candidates = [entry for entry in entries if entry["decision"] != "exclude"]
    ordered = sorted(candidates, key=lambda entry: (_rank(seed, entry["id"]), entry["id"]))
    features = {
        entry["id"]: {
            *(f"finding:{code}" for code in entry["findings"]),
            *(f"label:{label}" for label in entry["labels"]),
            f"subset:{entry['subset']}",
            f"split:{entry['split']}",
            f"orientation:{entry['orientation']}",
            f"caption:{entry['caption_origin']}",
        }
        for entry in ordered
    }
    selected, covered, groups = [], set(), set()
    remaining = list(ordered)
    while remaining and len(selected) < size:
        best = max(
            remaining,
            key=lambda entry: (
                len(features[entry["id"]] - covered),
                entry["group_id"] not in groups,
            ),
        )
        selected.append(best["id"])
        covered.update(features[best["id"]])
        groups.add(best["group_id"])
        remaining.remove(best)
    return selected


def _commands(args: list[str]) -> dict:
    from image_dataset_train.commands import command_value

    return command_value(args)


def _preview(raw: bytes, destination: Path | io.BytesIO, pixel_limit: int) -> tuple[int, int]:
    with Image.open(io.BytesIO(raw)) as image:
        if image.width * image.height > pixel_limit:
            raise ValueError("Preview exceeds configured pixel limit")
        image = ImageOps.exif_transpose(image)
        size = image.size
        image.thumbnail((640, 640))
        rgba = image.convert("RGBA")
        white = Image.new("RGBA", rgba.size, "white")
        Image.alpha_composite(white, rgba).convert("RGB").save(destination, "JPEG", quality=85)
        return size


def _findings(member: dict, caption: str, flags: list[str]) -> list[str]:
    result = []
    if member["review_decision"] == "unreviewed":
        result.append("decision_pending")
    if member["review_decision"] != "exclude":
        if not caption:
            result.append("caption_missing")
        if not annotation_fields(member)["labels_reviewed"]:
            result.append("labels_pending")
        if not annotation_fields(member)["subset_reviewed"]:
            result.append("subset_pending")
    phrases = [part.strip().casefold() for part in caption.split(",") if part.strip()]
    if len(set(phrases)) < len(phrases):
        result.append("caption_repeated_phrase")
    if len(caption) > 1000:
        result.append("caption_long")
    result.extend("draft:" + flag for flag in flags)
    result.extend("intake:" + reason for reason in member.get("intake_reasons", []))
    return result


def _capture_input(run: Path, stages: set[str]) -> tuple[dict, bytes]:
    raw = _snapshot_bytes(run / "run.json")
    metadata = json.loads(raw)
    if not isinstance(metadata, dict):
        raise ValueError("QA input run metadata must be an object")
    return _published_value(run, metadata, stages), raw


def _input_artifacts(run: Path, metadata: dict, names: list[str]) -> dict[str, bytes]:
    artifacts = {name: _snapshot_bytes(_path(run, name)) for name in names}
    if any(
        hashlib.sha256(raw).hexdigest() != metadata.get("files", {}).get(name)
        for name, raw in artifacts.items()
    ):
        raise ValueError("QA input artifact hash mismatch")
    return artifacts


def create_qa(
    config: Config,
    run: Path,
    *,
    captions_run: Path | None = None,
    sample_size: int = 50,
    seed: int = 20261011,
    config_path: Path = Path("config.toml"),
    pilot_source_paths: list[str] | None = None,
    selection_reason: str | None = None,
) -> tuple[Path, dict]:
    if pilot_source_paths is not None:
        if (
            not isinstance(pilot_source_paths, list)
            or not pilot_source_paths
            or any(not isinstance(path, str) or not path for path in pilot_source_paths)
            or len(set(pilot_source_paths)) != len(pilot_source_paths)
        ):
            raise ValueError(
                "Explicit pilot source paths must be a nonempty list without duplicates"
            )
        if not isinstance(selection_reason, str) or not selection_reason.strip():
            raise ValueError("Explicit pilot selection requires a reason")
        pilot_source_paths = list(pilot_source_paths)
        selection_reason = selection_reason.strip()
    elif selection_reason is not None:
        raise ValueError("A selection reason requires explicit pilot source paths")
    clock = RunClock()
    run = run.resolve(strict=True)
    metadata, input_raw = _capture_input(run, {"groups", "export"})
    input_sha256 = hashlib.sha256(input_raw).hexdigest()
    controls = {run / "run.json": input_sha256}
    exported = metadata["stage"] == "export"
    drafts, draft_meta = {}, None
    if exported:
        if captions_run is not None:
            raise ValueError("An export already freezes captions; omit --captions.")
        verify_export(run)
        artifacts = _input_artifacts(
            run,
            metadata,
            [
                "manifest.jsonl",
                "provenance/groups.jsonl",
                "provenance/groups-run.json",
                "splits.json",
                "provenance/summary.json",
            ],
        )
        members = _rows(artifacts["manifest.jsonl"])
        groups = _rows(artifacts["provenance/groups.jsonl"])
        group_meta = json.loads(artifacts["provenance/groups-run.json"])
        split_plan = json.loads(artifacts["splits.json"])
        snapshot_summary = json.loads(artifacts["provenance/summary.json"])
        drafts, draft_meta = _export_drafts(run, metadata)
        controls.update(
            {
                run / name: metadata["files"][name]
                for name in ("provenance/captions-run.json", "provenance/captions-manifest.jsonl")
                if name in metadata["files"]
            }
        )
    else:
        names = ["groups.jsonl", "reviews.json", "summary.json"]
        if metadata.get("preparation_policy"):
            names += ["preparation.json", "base-groups.jsonl", "base-groups-run.json"]
        artifacts = _input_artifacts(run, metadata, names)
        group_meta, groups, artifacts = _validate_group_artifacts(
            metadata, artifacts, require_reviewed=False
        )
        members = [
            {**member, "group_id": group["group_id"]}
            for group in groups
            for member in group["members"]
        ]
        split_plan = plan_splits(
            [(m["group_id"], m) for m in members if m["review_decision"] == "include"],
            config.export,
        )
        snapshot_summary = json.loads(artifacts["summary.json"])
        if captions_run is not None:
            caption_metadata, caption_raw = _capture_input(captions_run, {"tagging", "recaption"})
            controls[captions_run / "run.json"] = hashlib.sha256(caption_raw).hexdigest()
            controls[captions_run / "manifest.jsonl"] = caption_metadata["manifest_sha256"]
        drafts, draft_meta = _drafts(captions_run, group_meta)
        if captions_run is not None and draft_meta != caption_metadata:
            raise ValueError("QA caption input changed during capture")
    controls.update(
        {run / name: hashlib.sha256(raw).hexdigest() for name, raw in artifacts.items()}
    )
    if sample_size < 1:
        raise ValueError("Pilot size must be positive")
    if pilot_source_paths is not None:
        by_path = {member["source_path"]: member for member in members}
        for path in pilot_source_paths:
            if path not in by_path:
                raise ValueError(f"Explicit pilot image is absent from the input snapshot: {path}")
            if by_path[path]["review_decision"] == "exclude":
                raise ValueError(f"Explicit pilot image is excluded: {path}")
    source = Path(group_meta["source"])
    root = config.runs.resolve()
    if root.is_relative_to(source.resolve()) or source.resolve().is_relative_to(root):
        raise ValueError("Source and QA report directories must be separate trees")
    if root.is_relative_to(run):
        raise ValueError("QA reports must not be written inside their input snapshot")
    root.mkdir(parents=True, exist_ok=True)
    staging = Path(tempfile.mkdtemp(prefix=".pending-qa-", dir=root))
    (staging / "previews").mkdir()
    entries = []
    for member in sorted(members, key=lambda item: item["source_path"]):
        identifier = _rank(0, member["source_path"] + "\0" + member["sha256"])
        errors, flags = [], []
        analysis = (
            member.get("caption_analysis")
            if exported
            else _draft_analysis(member, drafts, draft_meta)
        )
        caption, origin, preview, width, height = "", "missing", None, None, None
        observation = caption_observation(None, "missing")
        image_path = (
            _path(run, member["image_path"]) if exported else source / member["source_path"]
        )
        try:
            raw = (
                _source_bytes(
                    run,
                    member["image_path"],
                    member["image_sha256"],
                    config.validation.max_file_bytes,
                )
                if exported
                else _source_bytes(
                    source,
                    member["source_path"],
                    member["sha256"],
                    config.validation.max_file_bytes,
                )
            )
            width, height = _preview(
                raw, staging / "previews" / f"{identifier}.jpg", config.validation.max_decode_pixels
            )
            preview = f"previews/{identifier}.jpg"
        except (OSError, ValueError, Image.DecompressionBombError) as exc:
            errors.append(f"Image unavailable: {exc}")
        try:
            if exported:
                caption = member["caption"]
                origin = member["caption_origin"]["kind"]
                flags = member["caption_origin"].get("review_flags", [])
                observation = caption_observation(caption, origin)
            else:
                sidecar = None
                if member.get("sidecar_path"):
                    sidecar = _source_bytes(
                        source,
                        member["sidecar_path"],
                        member["sidecar_sha256"],
                        config.validation.max_file_bytes,
                    )
                candidate, provenance = _caption_candidate(member, sidecar, drafts)
                observation = caption_observation(
                    _normalized_caption(candidate) if isinstance(candidate, str) else candidate,
                    provenance["kind"],
                )
                caption, provenance = _caption_from_candidate(member, candidate, provenance)
                origin = provenance["kind"]
                flags = provenance.get("review_flags", [])
        except UnicodeDecodeError as exc:
            observation = {**caption_observation(None, "sidecar"), "state": "invalid"}
            errors.append(f"Caption unavailable: {exc}")
        except (OSError, ValueError) as exc:
            errors.append(f"Caption unavailable: {exc}")
        findings = _findings(member, caption, flags)
        if analysis:
            findings.extend("draft:" + flag for flag in analysis["review_flags"])
            proposed = (analysis.get("subset_proposal") or {}).get("value")
            if proposed and not annotation_fields(member)["subset_reviewed"]:
                findings.append("subset_proposal_pending")
            elif proposed and proposed != member.get("subset"):
                findings.append("subset_proposal_differs_from_review")
        if preview is None:
            findings.append("image_unavailable")
        if errors and caption == "":
            findings.append("caption_unavailable")
        args = [
            "dataset",
            "review",
            "--run",
            group_meta["similarity_run"],
            "--config",
            str(config_path.resolve()),
            "--image",
            member["source_path"],
        ]
        entries.append(
            {
                "id": identifier,
                "source_path": member["source_path"],
                "sha256": member["sha256"],
                "group_id": member["group_id"],
                "decision": member["review_decision"],
                "reason": member.get("reason", ""),
                **annotation_fields(member),
                "subset_origin": member.get("subset_origin"),
                "split": split_plan["assignments"].get(member["group_id"], "unassigned")
                if member["review_decision"] == "include"
                else "unassigned",
                "caption": caption,
                "caption_origin": origin,
                "caption_analysis": analysis,
                "caption_characters": len(caption),
                "caption_words": len(caption.split()),
                "caption_observation": observation,
                "findings": sorted(set(findings)),
                "errors": errors,
                "preview": preview,
                "image_uri": image_path.absolute().as_uri(),
                "width": width,
                "height": height,
                "orientation": (
                    "unknown"
                    if width is None
                    else "square"
                    if width == height
                    else "landscape"
                    if width > height
                    else "portrait"
                ),
                "review_args": args,
                "review_commands": _commands(args),
            }
        )
    included = [(m["group_id"], m) for m in members if m["review_decision"] == "include"]
    balance = balance_report(included, split_plan["assignments"], split_plan["validation_ratio"])
    balance["split_diagnostics"] = {
        "state": "recorded" if isinstance(split_plan.get("diagnostics"), dict) else "not_recorded",
        "source": "published_export" if exported else "group_preview",
        "input_run_id": metadata["run_id"],
        "algorithm": split_plan.get("algorithm"),
        "strategy": split_plan.get("strategy"),
        "seed": split_plan.get("seed"),
        "validation_ratio": split_plan["validation_ratio"],
        "diagnostics": split_plan.get("diagnostics"),
    }
    uncovered = {
        (row["kind"], row["name"]): row
        for row in balance["strata"]
        if row["single_group"]
        or row["missing_train"]
        or (split_plan["validation_ratio"] > 0 and row["missing_validation"])
    }
    for entry in entries:
        if entry["decision"] != "include":
            continue
        features = [("label", name) for name in entry["labels"]]
        if entry["subset"] is not None:
            features.append(("subset", entry["subset"]))
        for feature in features:
            if feature in uncovered:
                row = uncovered[feature]
                if row["single_group"]:
                    entry["findings"].append("coverage_single_group")
                if row["missing_train"] or (
                    split_plan["validation_ratio"] > 0 and row["missing_validation"]
                ):
                    entry["findings"].append("coverage_missing_split")
        if entry["group_id"] in balance["mixed_subset_groups"]:
            entry["findings"].append("coverage_mixed_subset")
        entry["findings"] = sorted(set(entry["findings"]))
    if pilot_source_paths is None:
        pilot = select_pilot(entries, sample_size, seed)
        by_id = {entry["id"]: entry for entry in entries}
        selection = {
            "method": "coverage-v1",
            "source_paths": [by_id[identifier]["source_path"] for identifier in pilot],
            "reason": "Coverage of review findings, annotations, geometry, and seeded variety",
        }
    else:
        by_path = {entry["source_path"]: entry for entry in entries}
        pilot = [by_path[path]["id"] for path in pilot_source_paths]
        sample_size = len(pilot)
        selection = {
            "method": "explicit_source_paths",
            "source_paths": pilot_source_paths,
            "reason": selection_reason,
        }
    for entry in entries:
        entry["pilot"] = entry["id"] in pilot
    findings = Counter(code for entry in entries for code in entry["findings"])
    summary = {
        "images": len(entries),
        "pilot_images": len(pilot),
        "requested_pilot_images": sample_size,
        "groups": len({entry["group_id"] for entry in entries}),
        "decisions": dict(Counter(entry["decision"] for entry in entries)),
        "findings": dict(sorted(findings.items())),
        "annotations": annotation_summary(entries),
        "caption_origins": dict(Counter(entry["caption_origin"] for entry in entries)),
        "split_images": dict(Counter(entry["split"] for entry in entries)),
        "split_state": "published" if exported else "preview",
        "validation_ratio": split_plan["validation_ratio"],
        "unresolved_pairs": snapshot_summary["unresolved_pairs"],
        "conflicts": snapshot_summary.get("conflicts", []),
        "similarity_errors": snapshot_summary["similarity_errors"],
        "review_revision": group_meta["review_revision"],
        "seed": seed,
        "pilot_ids": pilot,
        "pilot_selection": selection,
        "human_accepted": False,
        "distributions": build_distributions(
            entries,
            input_kind=metadata["stage"],
            input_run_id=metadata["run_id"],
            input_run_sha256=input_sha256,
        ),
        "reconciliation": reconcile_counts(
            groups,
            members,
            entries,
            drafts,
            group_meta,
            snapshot_summary,
            draft_meta,
            exported=exported,
        ),
        "content": content_report(
            members,
            drafts,
            draft_meta,
            evidence_source="export_provenance" if exported else "caption_run",
            manifest_available=(
                "provenance/captions-manifest.jsonl" in metadata["files"]
                if exported
                else captions_run is not None
            ),
        ),
    }
    atomic_json(staging / "coverage.json", balance)
    (staging / "entries.jsonl").write_text(
        "".join(json.dumps(entry, ensure_ascii=False, sort_keys=True) + "\n" for entry in entries),
        encoding="utf-8",
        newline="\n",
    )
    run_id = datetime.now(UTC).strftime("%Y%m%dT%H%M%S%fZ") + "-qa-" + uuid4().hex[:8]
    metrics = clock.measure(staging)
    history = processing_history(group_meta, draft_meta, metadata)
    current = {"run_id": run_id, "stage": "qa", "status": "completed", "metrics": metrics}
    expected_stages = {"inventory", "similarity", "groups", "qa"}
    if exported:
        expected_stages.add("export")
    if draft_meta:
        expected_stages.add(draft_meta["stage"])
    summary["processing"] = processing_report([*history, current], expected_stages)
    atomic_json(staging / "summary.json", summary)
    (staging / "report.html").write_text(
        render_qa({"summary": summary, "entries": entries, "coverage": balance}), encoding="utf-8"
    )
    atomic_json(
        staging / "run.json",
        {
            "schema_version": 1,
            "stage": "qa",
            "status": "completed",
            "run_id": run_id,
            "input_run": str(run),
            "input_run_sha256": input_sha256,
            "input_run_id": metadata["run_id"],
            "input_kind": metadata["stage"],
            "config_path": str(config_path.resolve()),
            "source": str(source),
            "similarity_run": group_meta["similarity_run"],
            "caption_run": str(captions_run.resolve()) if captions_run else None,
            "publication_caption_run": metadata.get("caption_run") if exported else None,
            "pilot_selection": selection,
            "caption_manifest_sha256": draft_meta["manifest_sha256"] if draft_meta else None,
            "created_at": datetime.now(UTC).isoformat(),
            "started_at": clock.started_at,
            "metrics": metrics,
            "processing_history": history,
            "files": {
                p.relative_to(staging).as_posix(): file_sha256(p)
                for p in staging.rglob("*")
                if p.is_file()
            },
        },
    )
    for path, expected in controls.items():
        if hashlib.sha256(_snapshot_bytes(path)).hexdigest() != expected:
            raise ValueError(f"QA input changed during report creation: {path}")
    final = root / run_id
    publish_directory(staging, final)
    return final, summary


def list_qa(
    run: Path,
    *,
    finding: str | None = None,
    label: str | None = None,
    subset: str | None = None,
    split: str | None = None,
    group: str | None = None,
    pilot: bool = False,
    offset: int = 0,
    limit: int = 20,
) -> dict:
    if offset < 0 or limit < 1:
        raise ValueError("QA offset must be nonnegative and limit must be positive")
    run = run.resolve(strict=True)
    _, data = read_qa(run)
    entries = data["entries"]
    if label is not None:
        label = annotation_name(label)
    if subset is not None:
        subset = annotation_name(subset)
    matches = [
        entry
        for entry in entries
        if (not finding or finding in entry["findings"])
        and (label is None or label in entry["labels"])
        and (subset is None or subset == entry["subset"])
        and (not split or split == entry["split"])
        and (not group or group == entry["group_id"])
        and (not pilot or entry["pilot"])
    ]
    return {
        "total": len(matches),
        "offset": offset,
        "entries": matches[offset : offset + limit],
        "next_offset": offset + limit if offset + limit < len(matches) else None,
    }
