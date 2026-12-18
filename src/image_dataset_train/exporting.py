"""Publish reviewed, group-separated training pairs and verify them independently."""

from __future__ import annotations

import hashlib
import io
import json
import os
import stat
import tempfile
import tomllib
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path, PurePosixPath
from uuid import uuid4

from PIL import Image, ImageOps

from image_dataset_train import __version__
from image_dataset_train.annotations import annotation_fields
from image_dataset_train.atomic_json import atomic_json
from image_dataset_train.config import Config, ExportConfig
from image_dataset_train.diagnostics import publish_directory
from image_dataset_train.execution import RunClock, processing_history
from image_dataset_train.inventory import file_sha256
from image_dataset_train.progress import ProgressObserver, observed_work
from image_dataset_train.splitting import assign_splits as assign_splits
from image_dataset_train.splitting import balance_report, plan_splits, verify_split_diagnostics


def _digest(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def _identity(value: object) -> str:
    return _digest(json.dumps(value, ensure_ascii=False, sort_keys=True).encode("utf-8"))


def _path(root: Path, relative: str) -> Path:
    """Resolve a manifest path without accepting aliases outside its artifact tree."""
    if not isinstance(relative, str) or not relative or "\0" in relative:
        raise ValueError("Invalid artifact path")
    parts = PurePosixPath(relative)
    if (
        parts.is_absolute()
        or ".." in parts.parts
        or "\\" in relative
        or ":" in relative
        or parts.as_posix() != relative
    ):
        raise ValueError(f"Unsafe artifact path: {relative}")
    path = root / relative
    for part in (path, *path.parents):
        if part.is_symlink() or part.is_junction():
            raise ValueError(f"Linked artifact/source is not supported: {path}")
        if part == root:
            break
    return path


def _json(path: Path) -> dict:
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError(f"Expected a JSON object: {path}")
    return value


def _rows(raw: bytes) -> list[dict]:
    rows = [json.loads(line) for line in raw.splitlines() if line.strip()]
    if any(not isinstance(row, dict) for row in rows):
        raise ValueError("Manifest records must be objects")
    return rows


def _checked(root: Path, name: str, digest: str) -> bytes:
    raw = _path(root, name).read_bytes()
    if _digest(raw) != digest:
        raise ValueError(f"Artifact hash mismatch: {name}")
    return raw


def _published(directory: Path, stages: set[str]) -> dict:
    metadata = _json(_path(directory, "run.json"))
    return _published_value(directory, metadata, stages)


def _published_value(directory: Path, metadata: dict, stages: set[str]) -> dict:
    if (
        metadata.get("stage") not in stages
        or metadata.get("schema_version") != 1
        or metadata.get("status") not in {"completed", "completed_with_errors"}
        or directory.name.startswith(".pending-")
    ):
        raise ValueError(f"Expected a published {'/'.join(sorted(stages))} run")
    return metadata


def _snapshot_bytes(path: Path) -> bytes:
    """Capture bounded regular metadata without following lexical link ancestors."""
    from image_dataset_train.storage_inventory_files import signature, unlinked

    path = unlinked(path)
    before = path.lstat()
    limit = 64 * 1024 * 1024
    if not stat.S_ISREG(before.st_mode) or before.st_size > limit:
        raise ValueError(f"Expected bounded regular snapshot metadata: {path}")
    with path.open("rb") as stream:
        if signature(before) != signature(os.fstat(stream.fileno())):
            raise ValueError(f"Snapshot metadata changed while opening: {path}")
        raw = stream.read(limit + 1)
    unlinked(path)
    if len(raw) > limit or signature(before) != signature(path.lstat()):
        raise ValueError(f"Snapshot metadata changed while reading: {path}")
    return raw


@dataclass
class GroupSnapshot:
    directory: Path
    metadata: dict
    groups: list[dict]
    artifacts: dict[str, bytes]
    metadata_raw: bytes

    def verify(self) -> None:
        for name, raw in (*self.artifacts.items(), ("run.json", self.metadata_raw)):
            if _snapshot_bytes(self.directory / name) != raw:
                raise ValueError(f"Group snapshot changed during inspection: {name}")

    def identity(self) -> dict:
        return {
            "groups_run": str(self.directory),
            "run_sha256": _digest(self.metadata_raw),
            "run_id": self.metadata["run_id"],
            "source": self.metadata["source"],
            "review_revision": self.metadata["review_revision"],
            "files": {name: _digest(raw) for name, raw in sorted(self.artifacts.items())},
            "preparation_policy": self.metadata.get("preparation_policy"),
        }


def capture_group_snapshot(directory: Path, *, allow_prepared: bool = False) -> GroupSnapshot:
    """Read one coherent, export-eligible group snapshot without original media."""
    from image_dataset_train.storage_inventory_files import unlinked

    directory = unlinked(directory)
    raw = _snapshot_bytes(directory / "run.json")
    metadata = json.loads(raw)
    if not isinstance(metadata, dict):
        raise ValueError("Group snapshot metadata must be an object")
    _published_value(directory, metadata, {"groups"})
    if (
        not isinstance(metadata.get("files"), dict)
        or not isinstance(metadata.get("source"), str)
        or not Path(metadata["source"]).is_absolute()
        or not isinstance(metadata.get("run_id"), str)
        or not metadata["run_id"]
        or type(metadata.get("review_revision")) is not int
        or metadata["review_revision"] < 0
    ):
        raise ValueError("Group snapshot lacks a valid source, run or review identity")
    names = ["groups.jsonl", "reviews.json", "summary.json"]
    if metadata.get("preparation_policy"):
        names += ["preparation.json", "base-groups.jsonl", "base-groups-run.json"]
    artifacts = {name: _snapshot_bytes(directory / name) for name in names}
    if any(
        _digest(data) != metadata.get("files", {}).get(name) for name, data in artifacts.items()
    ):
        raise ValueError("Group snapshot artifact identity mismatch")
    _, groups, _ = _validate_group_artifacts(metadata, artifacts, allow_prepared=allow_prepared)
    result = GroupSnapshot(directory, metadata, groups, artifacts, raw)
    result.verify()
    return result


def _load_groups(
    directory: Path, *, require_reviewed: bool = True, allow_prepared: bool = False
) -> tuple[dict, list[dict], dict[str, bytes]]:
    meta = _published(directory, {"groups"})
    files = meta.get("files", {})
    artifacts = {
        name: _checked(directory, name, files.get(name))
        for name in ("groups.jsonl", "reviews.json", "summary.json")
    }
    prepared = bool(meta.get("preparation_policy"))
    if prepared:
        artifacts.update(
            {
                name: _checked(directory, name, files.get(name))
                for name in ("preparation.json", "base-groups.jsonl", "base-groups-run.json")
            }
        )
    return _validate_group_artifacts(
        meta, artifacts, require_reviewed=require_reviewed, allow_prepared=allow_prepared
    )


def _validate_group_artifacts(
    meta: dict,
    artifacts: dict[str, bytes],
    *,
    require_reviewed: bool = True,
    allow_prepared: bool = False,
) -> tuple[dict, list[dict], dict[str, bytes]]:
    """Validate captured group evidence without reopening files or reading source media."""
    summary = json.loads(artifacts["summary.json"])
    prepared = bool(meta.get("preparation_policy"))
    if require_reviewed and prepared and not allow_prepared:
        raise ValueError("This is an automated preparation snapshot; use dataset prepare/resume.")
    if (
        require_reviewed
        and not prepared
        and (
            summary.get("review_complete") is not True
            or summary.get("unresolved_pairs") != 0
            or summary.get("conflicts")
            or summary.get("similarity_errors") != 0
        )
    ):
        raise ValueError("Complete pair and image reviews, then publish a new group snapshot.")
    groups = _rows(artifacts["groups.jsonl"])
    seen, hashes, ids = set(), {}, set()
    for group in groups:
        members, key = group.get("members"), group.get("group_id")
        if not isinstance(members, list) or not members or key in ids:
            raise ValueError("Invalid or repeated group")
        identities = []
        for member in members:
            annotation_fields(member)
            path, digest = member.get("source_path"), member.get("sha256")
            if (
                not isinstance(path, str)
                or path in seen
                or not isinstance(digest, str)
                or len(digest) != 64
                or member.get("review_decision")
                not in (
                    {"include", "exclude"}
                    if require_reviewed
                    else {"include", "exclude", "unreviewed"}
                )
            ):
                raise ValueError("Invalid, repeated, or unreviewed group member")
            if digest in hashes and hashes[digest] != key:
                raise ValueError("Exact-byte aliases cross related-image groups")
            seen.add(path)
            hashes[digest] = key
            identities.append([path, digest])
        if key != _identity(sorted(identities)):
            raise ValueError("Group membership identity mismatch")
        ids.add(key)
    if prepared:
        from image_dataset_train.preparation_policy import verify_preparation

        verify_preparation(meta, groups, artifacts)
        if require_reviewed and (
            summary.get("preparation_complete") is not True
            or summary.get("blockers")
            or summary.get("conflicts")
            or summary.get("similarity_errors") != 0
        ):
            raise ValueError(
                "Preparation has blocking findings; inspect status and correct reviews."
            )
    return meta, groups, artifacts


def _drafts(directory: Path | None, group_meta: dict) -> tuple[dict, dict | None]:
    if directory is None:
        return {}, None
    directory = directory.resolve(strict=True)
    meta = _published(directory, {"tagging", "recaption"})
    if (
        meta.get("source") != group_meta["source"]
        or meta.get("inventory_manifest_sha256") != group_meta["inventory_manifest_sha256"]
    ):
        raise ValueError("Caption run must refer to the same source inventory as the groups")
    raw = _checked(directory, "manifest.jsonl", meta.get("manifest_sha256"))
    return _draft_records(raw), meta


def _draft_records(raw: bytes) -> dict:
    drafts = {}
    for row in _rows(raw):
        if row.get("decision") == "tagged":
            key = (row.get("source_path"), row.get("sha256"))
            if key in drafts:
                raise ValueError("Repeated caption draft occurrence")
            # The hashed manifest is authoritative; loose editable draft files are not overrides.
            drafts[key] = row
    return drafts


def _export_drafts(directory: Path, metadata: dict) -> tuple[dict, dict | None]:
    """Read only frozen evidence; older exports may retain metadata without observations."""
    files = metadata["files"]
    name = "provenance/captions-run.json"
    if name not in files:
        return {}, None
    meta = json.loads(_checked(directory, name, files[name]))
    name = "provenance/captions-manifest.jsonl"
    if name not in files:
        return {}, meta
    raw = _checked(directory, name, files[name])
    if _digest(raw) != meta["manifest_sha256"]:
        raise ValueError("Caption evidence differs from its recorded run")
    return _draft_records(raw), meta


def _source_bytes(root: Path, relative: str, digest: str, limit: int) -> bytes:
    path = _path(root, relative)
    with path.open("rb") as stream:
        raw = stream.read(limit + 1)
    if len(raw) > limit:
        raise ValueError(f"Source exceeds byte limit: {relative}")
    if _digest(raw) != digest:
        raise ValueError(f"Source changed since inventory: {relative}. Scan and review again.")
    return raw


def _draft_analysis(member: dict, drafts: dict, metadata: dict | None) -> dict | None:
    """Keep model/rule findings separate from reviewed captions and annotations."""
    draft = drafts.get((member["source_path"], member["sha256"]))
    if draft is None:
        return None
    metadata = metadata or {}
    return {
        "run_id": metadata.get("run_id"),
        "manifest_sha256": metadata.get("manifest_sha256"),
        "caption_version": metadata.get("caption_version"),
        "rules_sha256": metadata.get("caption_rules_sha256"),
        "composition": draft.get("composition", "unknown"),
        "subset_proposal": draft.get("subset_proposal"),
        "caption_additions": draft.get("caption_additions"),
        "observed_tags": draft.get("observed_tags", draft.get("selected_tags", [])),
        "review_flags": draft.get("review_flags", []),
    }


def _caption_candidate(member: dict, sidecar: bytes | None, drafts: dict) -> tuple[object, dict]:
    """Resolve the existing caption precedence once, without accepting invalid text."""
    if member.get("caption_override") is not None:
        text = member["caption_override"]
        provenance = {"kind": "override", "rule_version": member.get("caption_rule_version")}
    elif sidecar is not None:
        text = sidecar.decode("utf-8-sig")
        provenance = {
            "kind": "sidecar",
            "source_path": member["sidecar_path"],
            "sha256": member["sidecar_sha256"],
        }
    else:
        draft = drafts.get((member["source_path"], member["sha256"]), {})
        text = draft.get("caption")
        provenance = {"kind": "draft", "review_flags": draft.get("review_flags", [])}
        if draft.get("caption_version"):
            provenance.update(
                rule_version=draft["caption_version"],
                rules_sha256=draft.get("caption_rules_sha256"),
            )
    return text, provenance


def _normalized_caption(text: str) -> str:
    # Trainers commonly read only the first line; retain all words as one caption.
    return " ".join(text.split())


def _caption_from_candidate(member: dict, text: object, provenance: dict) -> tuple[str, dict]:
    if not isinstance(text, str) or not text.strip() or "\0" in text:
        raise ValueError(f"Missing or empty caption for {member['source_path']}; save an override.")
    return _normalized_caption(text), provenance


def _caption(member: dict, sidecar: bytes | None, drafts: dict) -> tuple[str, dict]:
    return _caption_from_candidate(member, *_caption_candidate(member, sidecar, drafts))


def _adapter(split: str, settings: ExportConfig) -> str:
    return (
        "# Run the trainer with this export directory as its working directory.\n"
        '[general]\ncaption_extension = ".txt"\nshuffle_caption = false\n\n'
        "[[datasets]]\n"
        f"resolution = {settings.resolution}\nbatch_size = 1\n"
        "enable_bucket = true\nbucket_no_upscale = true\nbucket_reso_steps = 64\n\n"
        "[[datasets.subsets]]\n"
        f'image_dir = "{split}"\nnum_repeats = {settings.repeats if split == "train" else 1}\n'
    )


def _prepare_export_image(
    raw: bytes, filename: str, pixel_limit: int, resolution: int
) -> tuple[bytes, str, int, int, str, str]:
    """Normalize only formats/orientation/alpha that the pinned loader cannot honor."""
    suffix = Path(filename).suffix.lower()
    with Image.open(io.BytesIO(raw)) as original:
        if original.width * original.height > pixel_limit:
            raise ValueError(f"Export image exceeds pixel limit: {filename}")
        if getattr(original, "n_frames", 1) != 1:
            raise ValueError("Training export requires single-frame images")
        original.load()
        has_alpha = "A" in original.getbands() or "transparency" in original.info
        transform = (
            suffix not in {".png", ".jpg", ".jpeg", ".webp", ".bmp"}
            or original.getexif().get(274, 1) != 1
            or has_alpha
        )
        if transform:
            image = ImageOps.exif_transpose(original).convert("RGBA")
            background = Image.new("RGBA", image.size, "white")
            image = Image.alpha_composite(background, image).convert("RGB")
            buffer = io.BytesIO()
            image.save(buffer, format="PNG")
            raw, suffix, image_format, policy = (
                buffer.getvalue(),
                ".png",
                "PNG",
                "png-exif-white-v1",
            )
        else:
            image, image_format, policy = original, original.format, "copy-v1"
        width, height = image.size
        scale = min(1, resolution / (width * height) ** 0.5)
        if min(width, height) * scale < 64:
            raise ValueError(
                f"{filename} is too small or narrow for 64-pixel trainer buckets at "
                f"resolution {resolution}. Exclude it or prepare a suitable derivative; "
                "export does not upscale."
            )
        return raw, suffix, width, height, image_format, policy


def _caption_for_derivative(text: str, image_transform: str) -> tuple[str, list[dict]]:
    """Remove only a literal alpha label invalidated by opaque RGB conversion."""
    if image_transform != "png-exif-white-v1":
        return text, []
    phrases = [phrase.strip() for phrase in text.split(",")]
    removed = [
        phrase
        for phrase in phrases
        if phrase.casefold().replace("_", " ") == "transparent background"
    ]
    if not removed:
        return text, []
    result = ", ".join(phrase for phrase in phrases if phrase and phrase not in removed)
    if not result:
        raise ValueError(
            "Caption is empty after preparing an opaque image; save a descriptive override"
        )
    return result, [
        {
            "policy": "opaque-alpha-caption-v1",
            "reason": "training derivative is opaque RGB",
            "removed_phrases": removed,
        }
    ]


@observed_work("export")
def export_dataset(
    config: Config,
    groups_run: Path,
    *,
    captions_run: Path | None = None,
    progress: Callable[[str], None] | None = None,
    allow_prepared: bool = False,
    on_progress: ProgressObserver | None = None,
    split_selection=None,
    _selection_context=None,
) -> tuple[Path, dict]:
    """Copy approved occurrences into a new self-contained export, then verify before publish."""
    clock = RunClock()
    selected = None
    snapshot = None
    if split_selection is not None:
        from image_dataset_train.split_candidates import resolve_split_selection
        from image_dataset_train.storage_inventory_files import unlinked, within

        groups_run = unlinked(groups_run)
        snapshot = (
            _selection_context.snapshot
            if _selection_context is not None
            else capture_group_snapshot(groups_run, allow_prepared=allow_prepared)
        )
        if snapshot.directory != groups_run:
            raise ValueError("Selected group input differs from the guarded snapshot")
        meta, groups, artifacts = snapshot.metadata, snapshot.groups, snapshot.artifacts
        selected = resolve_split_selection(
            config,
            snapshot,
            split_selection,
            preparation_binding=_selection_context.binding if _selection_context else None,
        )
        root = unlinked(config.exports)
        if any(
            within(root, path) or within(path, root)
            for path in (groups_run, split_selection.preview)
        ):
            raise ValueError(
                "Selected export output must be separate from its group/preview evidence"
            )
        for parent in (root, *root.parents):
            if (parent / "run.json").exists():
                raise ValueError("Selected export output must be outside published artifacts")
    else:
        groups_run = groups_run.resolve(strict=True)
        meta, groups, artifacts = _load_groups(groups_run, allow_prepared=allow_prepared)
    source = Path(meta["source"])
    if not source.is_absolute() or not source.is_dir():
        raise ValueError("Group snapshot source directory is unavailable")
    root = config.exports.resolve()
    if root.is_relative_to(source.resolve()) or source.resolve().is_relative_to(root):
        raise ValueError("Source and export directories must be separate trees")
    drafts, draft_meta = _drafts(captions_run, meta)
    included = [
        (group["group_id"], member)
        for group in groups
        for member in group["members"]
        if member["review_decision"] == "include"
    ]
    work = on_progress
    work.define("written_pairs", "pairs", len(included))
    work.define("written_payload_bytes", "bytes")
    if not included:
        raise ValueError("No included images to export")
    sizes = Counter(key for key, _ in included)
    split_plan = (
        selected.candidate["split_plan"] if selected else plan_splits(included, config.export)
    )
    assignments = split_plan["assignments"]
    root.mkdir(parents=True, exist_ok=True)
    run_id = datetime.now(UTC).strftime("%Y%m%dT%H%M%S%fZ") + "-export-" + uuid4().hex[:8]
    staging = Path(tempfile.mkdtemp(prefix=".pending-export-", dir=root))
    for split in ("train", "validation"):
        (staging / split).mkdir()
    rows = []
    sidecar_snapshots = {}
    payload_bytes = 0
    for group_id, member in sorted(included, key=lambda item: item[1]["source_path"]):
        raw = _source_bytes(
            source, member["source_path"], member["sha256"], config.validation.max_file_bytes
        )
        sidecar = None
        if member.get("sidecar_path"):
            sidecar = _source_bytes(
                source,
                member["sidecar_path"],
                member["sidecar_sha256"],
                config.validation.max_file_bytes,
            )
            sidecar_snapshots[member["sidecar_sha256"]] = sidecar
        caption, origin = _caption(member, sidecar, drafts)
        source_caption = caption
        identifier = _identity([member["source_path"], member["sha256"]])
        split = assignments[group_id]
        raw, suffix, width, height, image_format, policy = _prepare_export_image(
            raw,
            member["source_path"],
            config.validation.max_decode_pixels,
            config.export.resolution,
        )
        caption, caption_transforms = _caption_for_derivative(caption, policy)
        image_name = f"{split}/{identifier}{suffix}"
        caption_name = f"{split}/{identifier}.txt"
        image_path = _path(staging, image_name)
        with image_path.open("xb") as stream:
            stream.write(raw)
        payload_bytes += len(raw)
        work.update("written_payload_bytes", payload_bytes)
        caption_bytes = (caption + "\n").encode("utf-8")
        with _path(staging, caption_name).open("xb") as stream:
            stream.write(caption_bytes)
        payload_bytes += len(caption_bytes)
        work.update("written_payload_bytes", payload_bytes)
        rows.append(
            {
                **member,
                "id": identifier,
                "group_id": group_id,
                "split": split,
                "image_path": image_name,
                "caption_path": caption_name,
                "image_sha256": _digest(raw),
                "image_transform": policy,
                "caption_sha256": _digest(caption_bytes),
                "caption": caption,
                "source_caption": source_caption,
                "caption_transforms": caption_transforms,
                "caption_origin": origin,
                "caption_analysis": _draft_analysis(member, drafts, draft_meta),
                "width": width,
                "height": height,
                "format": image_format,
            }
        )
        work.update("written_pairs", len(rows))
        if progress and (len(rows) % 100 == 0 or len(rows) == len(included)):
            progress(f"Copied {len(rows)}/{len(included)} image/caption pairs")
    (staging / "manifest.jsonl").write_text(
        "".join(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n" for row in rows),
        encoding="utf-8",
        newline="\n",
    )
    counts = Counter(row["split"] for row in rows)
    actual_ratio = counts["validation"] / len(rows)
    warnings = []
    if config.export.validation_ratio and not counts["validation"]:
        warnings.append("Only one included group; validation is empty to prevent group leakage.")
    if abs(actual_ratio - config.export.validation_ratio) > 1e-9:
        warnings.append("Whole-group allocation differs from the requested validation ratio.")
    rare = sum(row["single_group"] for row in split_plan["balance"]["strata"])
    if rare:
        warnings.append(f"{rare} label/subset strata occur in only one group; see splits.json.")
    summary = {
        "schema_version": 1,
        "stage": "export",
        "images": len(rows),
        "excluded_images": sum(len(group["members"]) for group in groups) - len(rows),
        "groups": len(sizes),
        "split_images": dict(counts),
        "split_groups": dict(Counter(assignments.values())),
        "requested_validation_ratio": config.export.validation_ratio,
        "actual_validation_ratio": actual_ratio,
        "caption_origins": dict(Counter(row["caption_origin"]["kind"] for row in rows)),
        "exact_byte_aliases": len(rows) - len({row["sha256"] for row in rows}),
        "image_transforms": dict(Counter(row["image_transform"] for row in rows)),
        "caption_transforms": dict(
            Counter(change["policy"] for row in rows for change in row["caption_transforms"])
        ),
        "warnings": warnings,
        "trainer_qualified": False,
        "preparation_policy": meta.get("preparation_policy"),
        "human_accepted": False,
        "annotations": split_plan["balance"]["annotations"],
        "split_algorithm": split_plan["algorithm"],
    }
    atomic_json(staging / "summary.json", summary)
    atomic_json(staging / "splits.json", split_plan)
    evidence = staging / "provenance"
    evidence.mkdir()
    if sidecar_snapshots:
        (evidence / "sidecars").mkdir()
        for digest, data in sidecar_snapshots.items():
            (evidence / "sidecars" / f"{digest}.txt").write_bytes(data)
    for name, raw in artifacts.items():
        (evidence / name).write_bytes(raw)
    if selected:
        (evidence / "groups-run.json").write_bytes(snapshot.metadata_raw)
        (evidence / "split-preview.json").write_bytes(selected.raw)
        atomic_json(evidence / "split-selection.json", selected.receipt)
        if _selection_context is not None:
            for name, data in _selection_context.evidence.items():
                (evidence / name).write_bytes(data)
    else:
        atomic_json(evidence / "groups-run.json", meta)
    if draft_meta is not None:
        atomic_json(evidence / "captions-run.json", draft_meta)
        (evidence / "captions-manifest.jsonl").write_bytes(
            _checked(captions_run, "manifest.jsonl", draft_meta["manifest_sha256"])
        )
    for split in counts:
        (staging / f"{split}.toml").write_text(
            _adapter(split, config.export), encoding="utf-8", newline="\n"
        )
    from image_dataset_train.dataset_catalog import write_catalog

    catalog = write_catalog(staging, rows)
    files = {
        path.relative_to(staging).as_posix(): file_sha256(path)
        for path in staging.rglob("*")
        if path.is_file()
        and (
            path.parent not in (staging / "train", staging / "validation")
            or path.name == "metadata.jsonl"
        )
    }
    metadata = {
        "schema_version": 1,
        "stage": "export",
        "status": "completed",
        "run_id": run_id,
        "source": str(source),
        "groups_run": str(groups_run),
        "caption_run": str(captions_run.resolve()) if captions_run else None,
        "caption_analysis_version": 1,
        "caption_source_version": 1,
        "review_revision": meta["review_revision"],
        "pipeline_version": __version__,
        "started_at": clock.started_at,
        "processing_history": processing_history(meta, draft_meta),
        "completed_at": datetime.now(UTC).isoformat(),
        "files": files,
        "source_revalidated": True,
        "included_sidecars_revalidated": True,
        "trainer_qualified": False,
        "preparation_policy": meta.get("preparation_policy"),
        "human_accepted": False,
        "catalog": catalog,
    }
    if selected:
        metadata["split_selection_version"] = 1
    atomic_json(staging / "run.json", metadata)
    receipt = _verify_export(staging, metadata)
    atomic_json(staging / "verification.json", receipt)
    metadata["files"]["verification.json"] = file_sha256(staging / "verification.json")
    metadata["metrics"] = clock.measure(staging)
    metadata["completed_at"] = datetime.now(UTC).isoformat()
    atomic_json(staging / "run.json", metadata)
    final = root / run_id
    if selected:
        selected.verify_current()
        if _selection_context is not None:
            _selection_context.verify_current()
    publish_directory(staging, final)
    return final, summary


def _verify_export(directory: Path, meta: dict) -> dict:
    """Verify only the snapshot: it remains verifiable after the original source is offline."""
    files = meta.get("files", {})
    required = {
        "manifest.jsonl",
        "summary.json",
        "splits.json",
        "provenance/groups.jsonl",
        "provenance/reviews.json",
        "provenance/groups-run.json",
        "provenance/summary.json",
    }
    if meta.get("caption_analysis_version") == 1 and meta.get("caption_run"):
        required.update({"provenance/captions-run.json", "provenance/captions-manifest.jsonl"})
    if not required <= files.keys():
        raise ValueError("Export is missing required artifacts")
    raw = {name: _checked(directory, name, digest) for name, digest in files.items()}
    rows = _rows(raw["manifest.jsonl"])
    if not rows:
        raise ValueError("Export manifest is empty")
    summary, splits = json.loads(raw["summary.json"]), json.loads(raw["splits.json"])
    groups = _rows(raw["provenance/groups.jsonl"])
    group_meta = json.loads(raw["provenance/groups-run.json"])
    if group_meta.get("preparation_policy"):
        from image_dataset_train.preparation_policy import verify_preparation

        if meta.get("preparation_policy") != group_meta["preparation_policy"]:
            raise ValueError("Export preparation policy differs from its group evidence")
        verify_preparation(
            group_meta,
            groups,
            {
                name.removeprefix("provenance/"): data
                for name, data in raw.items()
                if name.startswith("provenance/")
            },
        )
        if meta.get("human_accepted") is not False or summary.get("human_accepted") is not False:
            raise ValueError("Prepared exports must not claim human acceptance")
    if meta.get("catalog") is not None:
        from image_dataset_train.dataset_catalog import verify_catalog_payload

        verify_catalog_payload(directory, meta["catalog"], rows)
    drafts, draft_meta = {}, None
    if meta.get("caption_analysis_version") == 1 and meta.get("caption_run"):
        drafts, draft_meta = _export_drafts(directory, meta)
    expected_members = {
        (g["group_id"], m["source_path"], m["sha256"])
        for g in groups
        for m in g["members"]
        if m["review_decision"] == "include"
    }
    expected_annotations = {
        (g["group_id"], m["source_path"], m["sha256"]): annotation_fields(m)
        for g in groups
        for m in g["members"]
        if m["review_decision"] == "include"
    }
    expected_subset_origins = {
        (g["group_id"], m["source_path"], m["sha256"]): m.get("subset_origin")
        for g in groups
        for m in g["members"]
        if m["review_decision"] == "include"
    }
    expected_origins = {
        (g["group_id"], m["source_path"], m["sha256"]): (
            m.get("decision_origin"),
            m.get("prepared_duplicate_of"),
        )
        for g in groups
        for m in g["members"]
        if m["review_decision"] == "include"
    }
    expected_caption_inputs = {
        (g["group_id"], m["source_path"], m["sha256"]): m
        for g in groups
        for m in g["members"]
        if m["review_decision"] == "include"
    }
    expected_files, members, group_splits, hash_splits = set(files) | {"run.json"}, set(), {}, {}
    counts, ids, output_hash_splits = Counter(), set(), {}
    for row in rows:
        split, key, digest = row["split"], row["group_id"], row["sha256"]
        if split not in {"train", "validation"} or splits["assignments"].get(key) != split:
            raise ValueError("Split assignment mismatch")
        for mapping, identity in (
            (group_splits, key),
            (hash_splits, digest),
            (output_hash_splits, row["image_sha256"]),
        ):
            if identity in mapping and mapping[identity] != split:
                raise ValueError("Group or exact-byte leakage across splits")
            mapping[identity] = split
        identity = (key, row["source_path"], digest)
        if annotation_fields(row) != expected_annotations.get(identity):
            raise ValueError("Export annotations differ from the reviewed snapshot")
        if row.get("subset_origin") != expected_subset_origins.get(identity):
            raise ValueError("Export subset provenance differs from the reviewed snapshot")
        if (row.get("decision_origin"), row.get("prepared_duplicate_of")) != expected_origins.get(
            identity
        ):
            raise ValueError("Export decision attribution differs from its group snapshot")
        if meta.get("caption_source_version") == 1:
            member = expected_caption_inputs.get(identity)
            if member is None:
                raise ValueError("Export caption source member is missing")
            for field in (
                "caption_override",
                "caption_rule_version",
                "sidecar_path",
                "sidecar_sha256",
            ):
                if row.get(field) != member.get(field):
                    raise ValueError("Export caption inputs differ from the frozen group")
            sidecar = None
            if member.get("sidecar_path"):
                sidecar = raw[f"provenance/sidecars/{member['sidecar_sha256']}.txt"]
                if _digest(sidecar) != member["sidecar_sha256"]:
                    raise ValueError("Archived source caption hash mismatch")
            original_caption, origin = _caption(member, sidecar, drafts)
            prepared_caption, adjustments = _caption_for_derivative(
                original_caption, row["image_transform"]
            )
            if (
                row.get("source_caption") != original_caption
                or row["caption"] != prepared_caption
                or row.get("caption_transforms") != adjustments
                or row["caption_origin"] != origin
            ):
                raise ValueError("Export caption adjustment differs from its original evidence")
        if meta.get("caption_analysis_version") == 1 and row.get("caption_analysis") != (
            _draft_analysis(row, drafts, draft_meta)
        ):
            raise ValueError("Export rule analysis differs from its caption evidence")
        if identity in members or row["id"] in ids:
            raise ValueError("Repeated exported occurrence")
        if row["id"] != _identity([row["source_path"], digest]):
            raise ValueError("Export occurrence identity mismatch")
        members.add(identity)
        ids.add(row["id"])
        image_path, caption_path = row["image_path"], row["caption_path"]
        if (
            PurePosixPath(image_path).parent.as_posix() != split
            or PurePosixPath(caption_path) != PurePosixPath(image_path).with_suffix(".txt")
            or PurePosixPath(image_path).stem != row["id"]
            or row.get("image_transform", "copy-v1") not in {"copy-v1", "png-exif-white-v1"}
            or row.get("image_transform", "copy-v1") == "copy-v1"
            and row["image_sha256"] != digest
            or row.get("image_transform") == "png-exif-white-v1"
            and PurePosixPath(image_path).suffix != ".png"
        ):
            raise ValueError("Invalid image/caption pairing")
        for name, checksum in (
            (image_path, row["image_sha256"]),
            (caption_path, row["caption_sha256"]),
        ):
            if name in expected_files:
                raise ValueError("Export filename collision")
            path = _path(directory, name)
            if file_sha256(path) != checksum:
                raise ValueError(f"Export file hash mismatch: {name}")
            expected_files.add(name)
        text = _path(directory, caption_path).read_text(encoding="utf-8")
        if not row["caption"].strip() or text != row["caption"] + "\n":
            raise ValueError("Empty or inconsistent export caption")
        counts[split] += 1
    if members != expected_members or summary["images"] != len(rows):
        raise ValueError("Export membership does not reconcile with reviewed groups")
    if dict(counts) != summary["split_images"] or group_splits != splits["assignments"]:
        raise ValueError("Export split counts do not reconcile")
    if "balance" in splits:
        balance = balance_report(
            [(row["group_id"], row) for row in rows], group_splits, splits["validation_ratio"]
        )
        if balance != splits["balance"] or balance["annotations"] != summary.get("annotations"):
            raise ValueError("Export annotation/balance counts do not reconcile")
    verify_split_diagnostics([(row["group_id"], row) for row in rows], splits)
    selected_settings = None
    selection_names = {"provenance/split-preview.json", "provenance/split-selection.json"}
    if meta.get("split_selection_version") is not None or selection_names & files.keys():
        from image_dataset_train.split_candidates import verify_split_selection

        if (
            type(meta.get("split_selection_version")) is not int
            or meta["split_selection_version"] != 1
            or not selection_names <= files.keys()
        ):
            raise ValueError("Export split selection provenance is incomplete or unsupported")
        artifacts = {
            name: raw[f"provenance/{name}"]
            for name in group_meta["files"]
            if f"provenance/{name}" in raw
        }
        names = {"groups.jsonl", "reviews.json", "summary.json"}
        if group_meta.get("preparation_policy"):
            names |= {"preparation.json", "base-groups.jsonl", "base-groups-run.json"}
        artifacts = {name: artifacts[name] for name in names}
        if any(_digest(data) != group_meta["files"][name] for name, data in artifacts.items()):
            raise ValueError("Selected export group evidence differs from original metadata")
        _validate_group_artifacts(group_meta, artifacts, allow_prepared=True)
        snapshot = GroupSnapshot(
            Path(meta["groups_run"]),
            group_meta,
            groups,
            artifacts,
            raw["provenance/groups-run.json"],
        )
        selection_receipt = json.loads(raw["provenance/split-selection.json"])
        selected_settings = verify_split_selection(
            snapshot, raw["provenance/split-preview.json"], selection_receipt, splits
        )
        if selection_receipt["preparation_binding"] is not None:
            from image_dataset_train.preparation_selection import verify_preparation_selection

            verify_preparation_selection(
                selection_receipt["preparation_binding"],
                {
                    name: raw[f"provenance/{name}"]
                    for name in (
                        "preparation-job.json",
                        "preparation-config.toml",
                        "preparation-collection.json",
                    )
                },
                snapshot,
                json.loads(raw["provenance/split-preview.json"])["reference_settings"],
            )
    for split in counts:
        name = f"{split}.toml"
        if name not in files:
            raise ValueError(f"Missing trainer adapter: {name}")
        adapter = tomllib.loads(raw[name].decode("utf-8"))
        if selected_settings is not None and adapter != tomllib.loads(
            _adapter(split, selected_settings)
        ):
            raise ValueError("Trainer adapter differs from selected frozen export settings")
        if (
            adapter["general"]["caption_extension"] != ".txt"
            or adapter["datasets"][0]["subsets"][0]["image_dir"] != split
        ):
            raise ValueError("Trainer adapter points outside its split")
    actual_files = set()
    for path in directory.rglob("*"):
        if path.is_symlink() or path.is_junction():
            raise ValueError(f"Linked file in export: {path}")
        if path.is_file():
            actual_files.add(path.relative_to(directory).as_posix())
    if actual_files != expected_files:
        raise ValueError(
            "Export has missing or untracked files, including orphan image/caption pairs"
        )
    return {
        "verified": True,
        "images": len(rows),
        "groups": len(group_splits),
        "split_images": dict(counts),
        "source_required": False,
        "trainer_qualified": False,
    }


def verified_export_metadata(directory: Path) -> tuple[dict, dict]:
    """Return the publication metadata used for verification and the resulting counts."""
    directory = directory.resolve(strict=True)
    meta = _published(directory, {"export"})
    try:
        return meta, _verify_export(directory, meta)
    except (KeyError, TypeError, AttributeError) as exc:
        raise ValueError(f"Malformed export manifest: {exc}") from exc


def verify_export(directory: Path) -> dict:
    return verified_export_metadata(directory)[1]
