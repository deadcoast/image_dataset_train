"""Selected independent exports from exact saved preparation evidence."""

from __future__ import annotations

import json
import tomllib
from dataclasses import dataclass, replace
from pathlib import Path, PurePosixPath

from filelock import FileLock, Timeout

from image_dataset_train.config import config_values
from image_dataset_train.exporting import (
    GroupSnapshot,
    _path,
    _snapshot_bytes,
    capture_group_snapshot,
    export_dataset,
)
from image_dataset_train.preparation import (
    PATH_SETTINGS,
    _assert_input_identity,
    _assert_sources,
    _config,
    _digest,
    _job_id,
    _output,
    _tree,
    read_preparation_job,
)
from image_dataset_train.split_candidates import (
    SplitSelection,
    _checksum,
    _object,
    _preview,
    _sha,
    selected_export_config,
)
from image_dataset_train.storage_inventory_files import unlinked, within


def validate_preparation_binding(value):
    _object(
        value,
        {
            "workspace",
            "job_id",
            "source",
            "job_sha256",
            "config_sha256",
            "settings_sha256",
            "options_sha256",
            "policy_run",
            "policy_run_sha256",
            "caption_run",
            "checkpoint_files",
        },
        "preparation split binding",
    )
    if (
        any(
            not isinstance(value[k], str) or not Path(value[k]).is_absolute()
            for k in ("workspace", "source", "policy_run")
        )
        or not isinstance(value["job_id"], str)
        or not value["job_id"]
    ):
        raise ValueError("Invalid prepared split ownership")
    _job_id(value["job_id"])
    if any(
        not _checksum(value[k])
        for k in (
            "job_sha256",
            "config_sha256",
            "settings_sha256",
            "options_sha256",
            "policy_run_sha256",
        )
    ):
        raise ValueError("Invalid prepared split checkpoint checksum")
    if value["caption_run"] is not None and (
        not isinstance(value["caption_run"], str) or not Path(value["caption_run"]).is_absolute()
    ):
        raise ValueError("Invalid prepared caption snapshot")
    files = value["checkpoint_files"]
    if (
        not isinstance(files, dict)
        or not {"inventory", "similarity", "groups", "policy"} <= files.keys()
        or set(files) - {"inventory", "similarity", "groups", "policy", "tagging"}
    ):
        raise ValueError("Invalid prepared split dependency checkpoints")
    for hashes in files.values():
        if (
            not isinstance(hashes, dict)
            or "run.json" not in hashes
            or not all(isinstance(k, str) and _checksum(v) for k, v in hashes.items())
        ):
            raise ValueError("Invalid prepared checkpoint artifact hashes")


@dataclass
class PreparedSplitContext:
    workspace: Path
    job: Path
    state: dict
    config: object
    snapshot: GroupSnapshot
    binding: dict
    captures: dict[Path, bytes]
    evidence: dict[str, bytes]

    def verify_current(self):
        for path, raw in self.captures.items():
            if _snapshot_bytes(path) != raw:
                raise ValueError(
                    "Preparation evidence changed during selected export; compare again"
                )
        for stage, files in self.binding["checkpoint_files"].items():
            if _tree(_output(self.job, self.state, stage)) != files:
                raise ValueError(f"Prepared {stage} checkpoint changed; compare again")
        self.snapshot.verify()


def _capture(workspace, job_id=None, supplied_config=None):
    workspace = unlinked(workspace)
    collection_raw = _snapshot_bytes(workspace / "collection.json")
    job, state = read_preparation_job(workspace, job_id=job_id)
    job = unlinked(job)
    job_raw = _snapshot_bytes(job / "job.json")
    config_raw = _snapshot_bytes(job / "config.toml")
    if json.loads(job_raw) != state or _sha(config_raw) != state["config_sha256"]:
        raise ValueError("Preparation job changed while reading split inputs")
    config = _config(state["settings"])
    if supplied_config is not None:
        proposed, saved = config_values(supplied_config), config_values(config)
        proposed.pop("exports")
        saved.pop("exports")
        if proposed != saved:
            raise ValueError("Supplied configuration differs from the saved preparation job")
    stages = ["inventory", "similarity", "groups", "policy"]
    if state["options"]["captions"] == "model":
        stages.append("tagging")
    paths, checkpoint_files = {}, {}
    for stage in stages:
        record = state["stages"].get(stage, {})
        if record.get("status") != "completed":
            raise ValueError(f"Prepared split comparison requires a completed {stage} checkpoint")
        path = unlinked(_output(job, state, stage))
        attempt = _path(job, record["attempt"])
        if (
            not record["attempt"].startswith(f"attempts/{stage}-")
            or not path.is_relative_to(attempt)
            or path.parent.name != "runs"
        ):
            raise ValueError("Prepared split checkpoint is outside its owned attempt")
        if _tree(path) != record["files"]:
            raise ValueError(f"Prepared {stage} checkpoint changed; preserve it before recovery")
        paths[stage] = path
        checkpoint_files[stage] = dict(record["files"])
    for stage, path in paths.items():
        # Tagging's historical model checks can involve a local bundle; its
        # exact completed checkpoint and policy's caption locator suffice here.
        if stage != "tagging":
            _assert_input_identity(job, state, stage, path)
    snapshot = capture_group_snapshot(paths["policy"], allow_prepared=True)
    if not snapshot.metadata.get("preparation_policy"):
        raise ValueError("Saved policy checkpoint lacks preparation provenance")
    binding = {
        "workspace": str(workspace),
        "job_id": state["job_id"],
        "source": state["source"],
        "job_sha256": _sha(job_raw),
        "config_sha256": _sha(config_raw),
        "settings_sha256": state["settings_sha256"],
        "options_sha256": state["options_sha256"],
        "policy_run": str(snapshot.directory),
        "policy_run_sha256": _sha(snapshot.metadata_raw),
        "caption_run": str(paths["tagging"]) if "tagging" in paths else None,
        "checkpoint_files": checkpoint_files,
    }
    validate_preparation_binding(binding)
    captures = {
        workspace / "collection.json": collection_raw,
        job / "job.json": job_raw,
        job / "config.toml": config_raw,
    }
    result = PreparedSplitContext(
        workspace,
        job,
        state,
        config,
        snapshot,
        binding,
        captures,
        {
            "preparation-job.json": job_raw,
            "preparation-config.toml": config_raw,
            "preparation-collection.json": collection_raw,
        },
    )
    result.verify_current()
    return result


def preview_prepared_splits(workspace: Path, *, job_id=None, candidates=(), config=None) -> dict:
    context = _capture(workspace, job_id, config)
    result = _preview(context.config, context.snapshot, candidates, context.binding)
    context.verify_current()
    return result


def export_prepared_split(
    workspace: Path,
    *,
    job_id: str,
    selection: SplitSelection,
    output: Path | None = None,
    config=None,
    captions_run=None,
    export_overrides=None,
    progress=None,
):
    if not isinstance(job_id, str) or not job_id:
        raise ValueError("Prepared split selection requires an exact job ID")
    workspace = unlinked(workspace)
    try:
        with FileLock(str(_path(workspace, "prepare.lock")), timeout=0):
            context = _capture(workspace, job_id, config)
            selected = selected_export_config(
                context.config, selection, export_overrides=export_overrides
            )
            destination = unlinked(
                output
                if output is not None
                else config.exports
                if config is not None
                else context.config.exports
            )
            if within(destination, workspace / "jobs") or within(workspace / "jobs", destination):
                raise ValueError(
                    "Independent selected exports must be outside preparation job trees"
                )
            expected_captions = context.binding["caption_run"]
            if captions_run is not None and (
                expected_captions is None or unlinked(captions_run) != Path(expected_captions)
            ):
                raise ValueError(
                    "Supplied caption run differs from the saved preparation checkpoint"
                )
            _assert_sources(context.config, _output(context.job, context.state, "inventory"))
            context.verify_current()
            return export_dataset(
                replace(selected, exports=destination),
                context.snapshot.directory,
                captions_run=Path(expected_captions) if expected_captions else None,
                progress=progress,
                allow_prepared=True,
                split_selection=selection,
                _selection_context=context,
            )
    except Timeout as exc:
        raise ValueError(
            "Another preparation owns this workspace; retry after it finishes"
        ) from exc


def _relative(value):
    if not isinstance(value, str):
        raise ValueError("Invalid archived preparation artifact path")
    path = PurePosixPath(value)
    if (
        not value
        or path.is_absolute()
        or ".." in path.parts
        or "\\" in value
        or ":" in value
        or "\0" in value
        or path.as_posix() != value
    ):
        raise ValueError("Unsafe archived preparation artifact path")
    return path


def verify_preparation_selection(binding, evidence, snapshot, reference_settings):
    """Check archived ownership without reopening the historical workspace."""
    validate_preparation_binding(binding)
    job = json.loads(evidence["preparation-job.json"])
    collection = json.loads(evidence["preparation-collection.json"])
    if not isinstance(job, dict) or not isinstance(collection, dict):
        raise ValueError("Archived preparation control documents must be objects")
    if (
        _sha(evidence["preparation-job.json"]) != binding["job_sha256"]
        or _sha(evidence["preparation-config.toml"]) != binding["config_sha256"]
    ):
        raise ValueError("Archived preparation selection identities differ")
    if (
        any(
            job.get(k) != binding[k]
            for k in (
                "job_id",
                "workspace",
                "source",
                "settings_sha256",
                "options_sha256",
                "config_sha256",
            )
        )
        or collection.get("source") != binding["source"]
    ):
        raise ValueError("Archived preparation ownership differs from selection")
    settings, options = job.get("settings"), job.get("options")
    _object(
        settings,
        {*PATH_SETTINGS, "validation", "tagging", "captions", "export"},
        "archived preparation settings",
    )
    _object(
        options,
        {"captions", "offline", "max_distance", "sample_size"},
        "archived preparation options",
    )
    if (
        _digest(settings) != binding["settings_sha256"]
        or _digest(options) != binding["options_sha256"]
        or options["captions"] not in {"model", "existing"}
        or type(options["offline"]) is not bool
        or type(options["max_distance"]) is not int
        or not 0 <= options["max_distance"] <= 64
        or type(options["sample_size"]) is not int
        or options["sample_size"] < 1
        or job.get("human_accepted") is not False
        or job.get("schema_version") != 1
        or collection.get("schema_version") != 1
    ):
        raise ValueError("Archived preparation settings/options do not reconcile")
    config = _config(settings)
    if str(config.source) != binding["source"] or any(
        not Path(settings[key]).is_absolute() for key in PATH_SETTINGS
    ):
        raise ValueError("Archived preparation paths differ from their ownership")
    if reference_settings != {
        "export": config_values(config.export),
        "validation": config_values(config.validation),
    }:
        raise ValueError("Split preview reference settings differ from its archived job")
    expected_toml = {"schema_version": 1, "paths": {key: settings[key] for key in PATH_SETTINGS}}
    for section in ("validation", "tagging", "export", "captions"):
        expected_toml[section] = {
            key: value
            for key, value in settings[section].items()
            if value is not None and not (key == "subset_rules" and not value)
        }
    if tomllib.loads(evidence["preparation-config.toml"].decode("utf-8")) != expected_toml:
        raise ValueError("Archived configuration differs from the frozen preparation settings")
    current_job = _relative(collection.get("job"))
    if len(current_job.parts) != 2 or current_job.parts[0] != "jobs":
        raise ValueError("Archived collection has invalid job ownership")
    _job_id(current_job.parts[1])
    if binding["policy_run"] != str(snapshot.directory) or binding["policy_run_sha256"] != _sha(
        snapshot.metadata_raw
    ):
        raise ValueError("Archived preparation policy differs from selected groups")
    expected_stages = {"inventory", "similarity", "groups", "policy"}
    if options["captions"] == "model":
        expected_stages.add("tagging")
    if set(binding["checkpoint_files"]) != expected_stages:
        raise ValueError("Archived preparation dependencies differ from caption mode")
    paths = {}
    job_root = Path(binding["workspace"]) / "jobs" / binding["job_id"]
    for stage, files in binding["checkpoint_files"].items():
        record = job.get("stages", {}).get(stage, {})
        if record.get("status") != "completed" or record.get("files") != files:
            raise ValueError("Archived preparation checkpoint differs from selected evidence")
        attempt, output = _relative(record.get("attempt")), _relative(record.get("output"))
        if (
            len(attempt.parts) != 2
            or attempt.parts[0] != "attempts"
            or not attempt.parts[1].startswith(stage + "-")
            or output.parts[:2] != attempt.parts
            or len(output.parts) != 4
            or output.parts[2] != "runs"
        ):
            raise ValueError("Archived preparation output is outside its owned attempt")
        for name in files:
            _relative(name)
        paths[stage] = str(job_root.joinpath(*output.parts))
    if paths["policy"] != binding["policy_run"] or paths.get("tagging") != binding["caption_run"]:
        raise ValueError("Archived policy/caption paths differ from selected ownership")
