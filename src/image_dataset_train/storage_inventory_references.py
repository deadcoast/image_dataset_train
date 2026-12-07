"""Checked storage ownership and reference evidence; source locations are never walked."""

from __future__ import annotations

import hashlib
import json
import os
import stat
from pathlib import Path, PurePosixPath

from image_dataset_train.collection_registry import CollectionRegistry
from image_dataset_train.storage_inventory_files import (
    key,
    location,
    signature,
    stable_hash,
    unlinked,
    within,
)


def digest(value) -> str:
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, ensure_ascii=False).encode()
    ).hexdigest()


def is_hash(value) -> bool:
    return (
        isinstance(value, str) and len(value) == 64 and all(c in "0123456789abcdef" for c in value)
    )


class StorageReferences:
    def __init__(self, home: Path):
        self.home = home
        self.roots: dict[str, dict] = {}
        self.references: dict[str, dict] = {}
        self.errors: list[dict] = []
        self.entries: list[dict] = []
        self.sources: list[Path] = []
        self.jobs: list[dict] = []
        self.receipts: list[dict] = []
        self.metadata: dict[str, str | None] = {}
        self.home_members: tuple[str, ...] | None = None
        self.in_progress = False
        self.source_admission_safe = True

    def error(self, code, path, error):
        self.errors.append({"code": code, "path": str(path), "message": str(error)})

    def capture(self, path: Path, *, object_value=True):
        path = unlinked(path)
        before = path.stat()
        if not stat.S_ISREG(before.st_mode) or before.st_size > 64 * 1024 * 1024:
            raise ValueError(f"Not bounded regular storage metadata: {path}")
        with path.open("rb") as stream:
            if signature(os.fstat(stream.fileno())) != signature(before):
                raise ValueError(f"Storage metadata changed while opening: {path}")
            raw = stream.read(64 * 1024 * 1024 + 1)
        unlinked(path)
        if len(raw) > 64 * 1024 * 1024 or signature(path.stat()) != signature(before):
            raise ValueError(f"Storage metadata changed during inspection: {path}")
        checksum = hashlib.sha256(raw).hexdigest()
        previous = self.metadata.setdefault(str(path), checksum)
        if previous != checksum:
            raise ValueError(f"Storage metadata changed between reads: {path}")
        if not object_value:
            return raw, checksum
        value = json.loads(raw)
        if not isinstance(value, dict):
            raise ValueError(f"Expected metadata object: {path}")
        return value, checksum

    def root(self, path: Path | str, role: str, owner: str):
        raw = Path(path)
        if not raw.is_absolute():
            raise ValueError(f"Storage root must be absolute: {raw}")
        path = location(raw)
        item = self.roots.setdefault(
            key(path),
            {"path": str(path), "roles": [], "owners": [], "status": "observed", "reason": None},
        )
        if role not in item["roles"]:
            item["roles"].append(role)
        if owner not in item["owners"]:
            item["owners"].append(owner)
        if not self.source_admission_safe:
            item.update(
                status="excluded", reason="Registered source aliases could not be resolved safely."
            )
            self.error("source_alias_unknown", path, item["reason"])
            return False
        if any(within(path, source) or within(source, path) for source in self.sources):
            item.update(
                status="excluded",
                reason="Root overlaps a registered source; source was not inspected.",
            )
            self.error("source_overlap", path, item["reason"])
            return False
        try:
            unlinked(raw)
        except ValueError as exc:
            item.update(status="linked", reason=str(exc))
            self.error("linked_root", path, exc)
            return False
        except OSError as exc:
            item.update(status="unreadable", reason=str(exc))
            self.error("root_unavailable", path, exc)
            return False
        return True

    def edge(
        self,
        source,
        checksum,
        kind,
        target,
        *,
        owner=None,
        scope="tree",
        expected=None,
        identity=None,
    ):
        if (
            not isinstance(target, str)
            or not Path(target).is_absolute()
            or ".." in Path(target).parts
        ):
            self.error("reference_invalid", source, f"Invalid {kind} target: {target}")
            return
        if expected is not None and not is_hash(expected):
            self.error("reference_invalid", source, f"Invalid {kind} target hash")
            return
        target = str(location(target))
        identity = str(location(identity)) if identity is not None else None
        value = {
            "from_path": str(source),
            "from_sha256": checksum,
            "kind": kind,
            "target": target,
            "scope": scope,
            "owner": owner,
            "identity_path": identity,
            "expected_sha256": expected,
            "observed_sha256": None,
            "status": "declared",
            "reason": None,
        }
        identifier = digest(value)
        self.references[identifier] = {"id": identifier, **value}

    def _registry(self):
        registry = CollectionRegistry(self.home)
        try:
            try:
                captured, _ = self.capture(registry.path)
            except FileNotFoundError:
                captured = None
                self.metadata[str(registry.path)] = None
            document = registry.read()
            if captured is not None and captured != document:
                raise ValueError("Collection registry changed during inspection")
            self.entries = sorted(document["collections"], key=lambda entry: entry["id"])
            self.sources = [location(entry["source"]) for entry in self.entries]
            # Unknown aliases are an admission failure, not merely an orphan warning.
            for entry in self.entries:
                try:
                    self.sources.append(Path(entry["source"]).resolve())
                except (OSError, ValueError, RuntimeError) as exc:
                    self.source_admission_safe = False
                    self.error("source_alias_unknown", entry["source"], exc)
        except (OSError, ValueError, TypeError, KeyError) as exc:
            self.error("registry_unavailable", registry.path, exc)

    def _home_roots(self):
        roles = {
            "models": "models",
            "scores": "scores",
            "runs": "runs",
            "operations": "operations",
            "recovery": "recovery",
            "collections": "unregistered_collections",
            "logs": "controls",
            "locks": "controls",
            "installer": "controls",
        }
        for name, role in roles.items():
            self.root(self.home / name, role, "application")
        for name in ("collections.json", "settings.json", "install.json", "collections.lock"):
            self.root(self.home / name, "controls", "application")
        try:
            # Only retain sibling pending evidence; unrelated home children are not scanned.
            if not self.source_admission_safe or any(
                within(self.home, source) or within(source, self.home) for source in self.sources
            ):
                return
            children = sorted(self.home.iterdir())
            self.home_members = tuple(path.name for path in children)
            for path in children:
                if path.name.startswith(".pending-"):
                    self.root(path, "controls", "application")
        except FileNotFoundError:
            pass
        except OSError as exc:
            self.error("home_unavailable", self.home, exc)

    def _jobs(self, entry):
        from image_dataset_train.preparation import inspect_preparation, read_preparation_job

        workspace, owner = Path(entry["workspace"]), entry["id"]
        if not self.root(workspace, "workspace", owner):
            return None
        jobs = []
        try:
            unlinked(workspace / "jobs")
            candidates = sorted((workspace / "jobs").iterdir())
        except (OSError, ValueError) as exc:
            self.error("jobs_unavailable", workspace / "jobs", exc)
            return None
        roots_safe = True
        for job in candidates:
            try:
                unlinked(job)
                if not stat.S_ISDIR(job.stat().st_mode):
                    continue
                self.capture(workspace / "collection.json")
                captured, checksum = self.capture(job / "job.json")
                self.capture(job / "config.toml", object_value=False)
                checked, state = read_preparation_job(workspace, job_id=job.name)
                if (
                    key(checked) != key(job)
                    or captured != state
                    or key(state["source"]) != key(entry["source"])
                ):
                    raise ValueError("Job identity or source differs from registration")
                self.jobs.append({"owner": owner, "workspace": str(workspace), "job_id": job.name})
                jobs.append((job, state, checksum))
                self.in_progress |= state["status"] in {"planned", "running"}
                for role in ("runs", "exports", "reviews", "models", "scores"):
                    roots_safe &= self.root(state["settings"][role], role, owner)
                self.edge(
                    job / "job.json",
                    checksum,
                    "job_control",
                    str(job / "job.json"),
                    owner=owner,
                    scope="exact",
                )
                self.edge(
                    job / "job.json",
                    checksum,
                    "job_configuration",
                    str(job / "config.toml"),
                    owner=owner,
                    scope="exact",
                    expected=state["config_sha256"],
                    identity=job / "config.toml",
                )
                if state["options"]["captions"] == "model":
                    from image_dataset_train.model_bundle import bundle_path

                    tagging = state["settings"]["tagging"]
                    model = bundle_path(
                        Path(state["settings"]["models"]), tagging["model"], tagging.get("revision")
                    )
                    self.edge(job / "job.json", checksum, "selected_model", str(model), owner=owner)
                view = inspect_preparation(
                    workspace, job_id=job.name, verify=False, verify_cache=False
                )
                for stage in [*view["stages"], *view["retained_attempts"]]:
                    if stage.get("error"):
                        self.error("attempt_unavailable", job, stage["error"])
                    if stage.get("attempt"):
                        self.edge(
                            job / "job.json",
                            checksum,
                            "retained_attempt",
                            stage["attempt"],
                            owner=owner,
                        )
                for stage in state["stages"].values():
                    if stage.get("output"):
                        relative = PurePosixPath(stage["output"])
                        if (
                            relative.is_absolute()
                            or ".." in relative.parts
                            or "\\" in stage["output"]
                        ):
                            raise ValueError("Unsafe job output locator")
                        target = job / relative
                        expected = stage.get("files", {}).get("run.json")
                        self.edge(
                            job / "job.json",
                            checksum,
                            "job_output",
                            str(target),
                            owner=owner,
                            expected=expected,
                            identity=target / "run.json" if expected else None,
                        )
            except (OSError, ValueError, TypeError, KeyError, ImportError) as exc:
                roots_safe = False
                self.error("job_unavailable", job, exc)
        return jobs if roots_safe else None

    def _inputs(self, metadata, source, checksum, owner):
        fields = (
            "input_run",
            "inventory_run",
            "groups_run",
            "caption_run",
            "similarity_run",
            "parent_run",
            "base_groups_run",
        )
        for field in fields:
            target = metadata.get(field)
            if target is None:
                continue
            expected = metadata.get(field + "_sha256")
            name = "run.json"
            if field == "inventory_run" and metadata.get("inventory_manifest_sha256"):
                expected, name = metadata["inventory_manifest_sha256"], "manifest.jsonl"
            elif field == "base_groups_run":
                expected = metadata.get("base_groups_sha256")
            self.edge(
                source,
                checksum,
                field,
                target,
                owner=owner,
                expected=expected,
                identity=Path(target) / name if isinstance(target, str) and expected else None,
            )
        if "inputs" not in metadata:
            return
        inputs = metadata["inputs"]
        if not isinstance(inputs, dict):
            self.error("reference_invalid", source, "Recorded inputs must be an object")
            return
        if metadata.get("stage") == "snapshot_comparison" and set(inputs) != {"before", "after"}:
            self.error(
                "reference_invalid", source, "Comparison inputs must identify before and after"
            )
        if isinstance(inputs, dict):
            for name, value in inputs.items():
                if isinstance(value, dict) and isinstance(value.get("run"), str):
                    if not is_hash(value.get("run_sha256")):
                        self.error(
                            "reference_invalid", source, f"Input {name} lacks a valid target hash"
                        )
                    self.edge(
                        source,
                        checksum,
                        f"input_{name}",
                        value["run"],
                        owner=owner,
                        expected=value.get("run_sha256"),
                        identity=Path(value["run"]) / "run.json",
                    )
                elif isinstance(name, str) and Path(name).is_absolute() and isinstance(value, dict):
                    if not is_hash(value.get("run.json")) or any(
                        not isinstance(relative, str)
                        or not relative
                        or not PurePosixPath(relative).parts
                        or PurePosixPath(relative).as_posix() != relative
                        or PurePosixPath(relative).is_absolute()
                        or ".." in PurePosixPath(relative).parts
                        or "\\" in relative
                        or ":" in relative
                        or not is_hash(recorded_hash)
                        for relative, recorded_hash in value.items()
                    ):
                        self.error(
                            "reference_invalid",
                            source,
                            "Publication input has an invalid file identity map",
                        )
                    self.edge(
                        source,
                        checksum,
                        "publication_input",
                        name,
                        owner=owner,
                        expected=value.get("run.json"),
                        identity=Path(name) / "run.json",
                    )
                else:
                    self.error(
                        "reference_invalid",
                        source,
                        f"Unsupported or malformed input reference: {name}",
                    )

    def _catalog(self, entry, jobs):
        from image_dataset_train.collection_catalog import collection_snapshot

        snapshot = collection_snapshot(entry)
        for error in snapshot["errors"]:
            self.error("catalog_incomplete", error["path"], error["error"])
        by_job = {job.name: state for job, state, _ in jobs}
        for record in snapshot["runs"]:
            try:
                path = Path(record["path"])
                metadata, checksum = self.capture(path / "run.json")
                if checksum != record["run_sha256"]:
                    raise ValueError("Catalog run changed before reference inspection")
                self._inputs(metadata, path / "run.json", checksum, entry["id"])
                preparation = path / "preparation.json"
                expected = metadata.get("files", {}).get("preparation.json")
                if expected:
                    value, observed = self.capture(preparation)
                    if observed != expected:
                        raise ValueError("Preparation reference evidence hash mismatch")
                    self._inputs(value, preparation, observed, entry["id"])
                namespace = metadata.get("cache_namespace")
                state = by_job.get(record.get("job_id"))
                if namespace is not None:
                    if not is_hash(namespace) or state is None:
                        self.error(
                            "cache_reference_unknown",
                            path,
                            "Cache namespace lacks a checked owning job/root",
                        )
                    else:
                        target = Path(state["settings"]["scores"]) / namespace
                        self.edge(
                            path / "run.json",
                            checksum,
                            "historical_cache_namespace",
                            str(target),
                            owner=entry["id"],
                        )
            except (OSError, ValueError, TypeError, KeyError) as exc:
                self.error("run_reference_unknown", record["path"], exc)
        for publication in snapshot["publications"]:
            try:
                metadata, checksum = self.capture(Path(publication["path"]))
                if checksum != publication["sha256"]:
                    raise ValueError("Publication changed during reference inspection")
                for attempt in publication["attempts"]:
                    self.in_progress |= attempt["status"] == "running"
                    self._inputs(attempt["request"], publication["path"], checksum, entry["id"])
                    for output in attempt["outputs"].values():
                        if isinstance(output, dict) and output.get("path"):
                            self.edge(
                                publication["path"],
                                checksum,
                                "publication_output",
                                output["path"],
                                owner=entry["id"],
                                expected=output.get("run_sha256"),
                                identity=Path(output["path"]) / "run.json",
                            )
            except (OSError, ValueError, TypeError, KeyError) as exc:
                self.error("publication_reference_unknown", publication["path"], exc)

    def _recovery(self):
        from image_dataset_train.recovery_catalog import list_recovery

        if any(
            self.roots[key(self.home / name)]["status"] in {"excluded", "linked", "unreadable"}
            for name in ("operations", "recovery")
        ):
            self.error(
                "recovery_incomplete", self.home, "Recovery root could not be safely admitted"
            )
            return
        snapshot = list_recovery(self.home)
        for error in snapshot["errors"]:
            self.error("recovery_incomplete", error["path"], error["error"])
        for record in snapshot["records"]:
            try:
                for path, expected in record["metadata_inputs"].items():
                    _, checksum = self.capture(Path(path), object_value=False)
                    if checksum != expected:
                        raise ValueError("Recovery evidence changed during inspection")
                self.receipts.append(record)
                for path in record["recovery_locations"]:
                    self.edge(
                        record["receipt"],
                        record["receipt_sha256"],
                        "recovery_evidence",
                        path,
                        owner="application",
                    )
            except (OSError, ValueError, TypeError, KeyError) as exc:
                self.error("recovery_incomplete", record["receipt"], exc)

    def discover(self):
        self._registry()
        self._home_roots()
        for entry in self.entries:
            try:
                jobs = self._jobs(entry)
                if jobs is not None:
                    self._catalog(entry, jobs)
            except (OSError, ValueError, TypeError, KeyError, ImportError) as exc:
                self.error("collection_incomplete", entry["workspace"], exc)
        self._recovery()
        return list(self.roots.values())

    def resolve(self):
        for reference in self.references.values():
            target = Path(reference["target"])
            admitted = any(
                root["status"] not in {"excluded", "linked"} and within(target, root["path"])
                for root in self.roots.values()
            )
            try:
                if not admitted or any(within(target, source) for source in self.sources):
                    raise ValueError("Reference target is outside admitted storage scope")
                unlinked(target)
                target.stat()
                if reference["expected_sha256"]:
                    identity = Path(reference["identity_path"])
                    if not within(identity, target):
                        raise ValueError("Target identity is outside its reference")
                    _, observed = self.capture(identity, object_value=False)
                    reference["observed_sha256"] = observed
                    reference["status"] = (
                        "matched" if observed == reference["expected_sha256"] else "mismatch"
                    )
                    if reference["status"] == "mismatch":
                        raise ValueError("Recorded target identity differs from current metadata")
            except FileNotFoundError as exc:
                reference.update(status="missing", reason=str(exc))
            except (OSError, ValueError) as exc:
                reference.update(
                    status="mismatch" if reference["status"] == "mismatch" else "unknown",
                    reason=str(exc),
                )
            if reference["status"] not in {"declared", "matched"}:
                self.error("reference_unresolved", target, reference["reason"])

    def recheck(self):
        changed = set()
        if self.home_members is not None:
            try:
                unlinked(self.home)
                if tuple(sorted(path.name for path in self.home.iterdir())) != self.home_members:
                    raise ValueError("Application home membership changed during inspection")
            except (OSError, ValueError) as exc:
                self.error("home_changed", self.home, exc)
        for name, expected in self.metadata.items():
            try:
                try:
                    actual = stable_hash(Path(name))
                except FileNotFoundError:
                    actual = None
                if actual != expected:
                    raise ValueError("Storage reference metadata changed during inspection")
            except (OSError, ValueError) as exc:
                changed.add(name)
                self.error("metadata_changed", name, exc)
        if changed:
            for reference in self.references.values():
                if reference["from_path"] in changed or reference["identity_path"] in changed:
                    reference.update(
                        status="unknown", reason="Reference evidence changed during inspection"
                    )
