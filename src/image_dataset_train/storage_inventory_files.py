"""No-follow storage observations and separate path, physical and content totals."""

from __future__ import annotations

import hashlib
import os
import stat
from pathlib import Path


def location(path: Path | str) -> Path:
    return Path(os.path.abspath(Path(path).expanduser()))


def key(path: Path | str) -> str:
    return os.path.normcase(str(location(path)))


def within(path: Path | str, root: Path | str) -> bool:
    return Path(key(path)).is_relative_to(Path(key(root)))


def linked(info) -> bool:
    return stat.S_ISLNK(info.st_mode) or bool(getattr(info, "st_file_attributes", 0) & 0x400)


def unlinked(path: Path | str) -> Path:
    path = Path(path).expanduser()
    if not path.is_absolute():
        path = Path.cwd() / path
    # Inspect lexical ancestors before normalizing '..', which could otherwise
    # erase a junction/symlink segment from an explicitly supplied path.
    for part in (*reversed(path.parents), path):
        try:
            info = part.lstat()
        except FileNotFoundError:
            continue
        if linked(info):
            raise ValueError(f"Linked storage path is not followed: {part}")
    return location(path)


def signature(info) -> tuple:
    return info.st_dev, info.st_ino, info.st_mode, info.st_size, info.st_mtime_ns


def stable_hash(path: Path, before=None) -> str:
    path = unlinked(path)
    before = before or path.lstat()
    if not stat.S_ISREG(before.st_mode):
        raise ValueError(f"Expected a regular storage file: {path}")
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        opened = os.fstat(stream.fileno())
        if signature(before) != signature(opened):
            raise ValueError(f"Storage file changed while opening: {path}")
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    unlinked(path)
    if signature(before) != signature(path.lstat()):
        raise ValueError(f"Storage file changed while hashing: {path}")
    return digest.hexdigest()


class StorageFiles:
    def __init__(self, roots: list[dict], *, content_hashes: bool):
        self.roots = roots
        self.content_hashes = content_hashes
        self.entries: dict[str, dict] = {}
        self.states: dict[str, tuple] = {}
        self.members: dict[str, tuple[str, ...]] = {}
        self.errors: list[dict] = []
        self.hashes: dict[tuple, str] = {}

    def error(self, code, path, error):
        self.errors.append({"code": code, "path": str(path), "message": str(error)})

    def _entry(self, path: Path) -> dict:
        roots = [r for r in self.roots if r["status"] != "excluded" and within(path, r["path"])]
        roles = {role for root in roots for role in root["roles"]}
        parts = {part.lower() for part in path.parts}
        pending = any(part.startswith(".pending-") for part in path.parts)
        category = (
            "pending"
            if pending
            else "backup"
            if roles & {"recovery", "operations"}
            else "model"
            if "models" in roles
            else "cache"
            if "scores" in roles
            else "snapshot"
            if roles & {"runs", "exports"} or "attempts" in parts
            else "metadata"
            if path.suffix.lower() in {".json", ".toml", ".lock"}
            else "other"
        )
        ownership = (
            "registered_workspace"
            if "workspace" in roles
            else "managed_layout"
            if any("application" in r["owners"] for r in roots)
            else "configured_root"
            if roots
            else "uncertain"
        )
        protection = []
        if category in {"backup", "pending"}:
            protection.append(category)
        if "unregistered_collections" in roles and "workspace" not in roles:
            protection.append("unregistered_collection")
        if "attempts" in parts:
            protection.append("retained_attempt")
        return {
            "path": str(path),
            "roots": sorted(r["path"] for r in roots),
            "owners": sorted({owner for root in roots for owner in root["owners"]}),
            "kind": "unavailable",
            "category": category,
            "ownership": ownership,
            "state": "observed",
            "logical_bytes": None,
            "allocated_bytes": None,
            "physical_id": None,
            "sha256": None,
            "integrity": "not_checked",
            "reference_status": "uncertain",
            "references": [],
            "protected": True,
            "protection_reasons": protection,
            "deletion_supported": False,
        }

    def _walk(self, path: Path):
        identity = key(path)
        if identity in self.entries:
            return
        entry = self._entry(path)
        self.entries[identity] = entry
        try:
            # Inspect a link itself, but never list or open its target.
            info = path.lstat()
            if linked(info):
                entry.update(kind="link", state="linked", integrity="unknown")
                self.error("linked_path", path, "Link target was not inspected")
                return
            unlinked(path)
            self.states[identity] = signature(info)
            if stat.S_ISDIR(info.st_mode):
                entry["kind"] = "directory"
                children = tuple(sorted(child.name for child in path.iterdir()))
                self.members[identity] = children
                for name in children:
                    self._walk(path / name)
            elif stat.S_ISREG(info.st_mode):
                entry.update(kind="file", logical_bytes=info.st_size)
                if info.st_dev and info.st_ino:
                    entry["physical_id"] = f"{info.st_dev}:{info.st_ino}"
                blocks = getattr(info, "st_blocks", None)
                if isinstance(blocks, int) and blocks >= 0:
                    entry["allocated_bytes"] = blocks * 512
                if self.content_hashes:
                    cache_key = (
                        signature(info) if entry["physical_id"] else (str(path), *signature(info))
                    )
                    if cache_key not in self.hashes:
                        self.hashes[cache_key] = stable_hash(path, info)
                    entry.update(sha256=self.hashes[cache_key], integrity="hashed")
            else:
                entry.update(state="unsupported", integrity="unknown")
                self.error("unsupported_file", path, "Non-regular storage entry was not opened")
        except FileNotFoundError as exc:
            entry.update(state="missing", integrity="unknown")
            if path != next(
                (Path(r["path"]) for r in self.roots if key(r["path"]) == identity), None
            ):
                entry["state"] = "changed"
                self.error("entry_disappeared", path, exc)
        except (OSError, ValueError) as exc:
            entry.update(
                state="unreadable",
                integrity="unknown",
                logical_bytes=None,
                allocated_bytes=None,
                sha256=None,
            )
            self.error("entry_unavailable", path, exc)

    def inspect(self):
        for root in sorted(
            self.roots, key=lambda item: (len(Path(item["path"]).parts), key(item["path"]))
        ):
            if root["status"] == "excluded":
                continue
            path = Path(root["path"])
            if root["status"] == "linked":
                entry = self._entry(path)
                entry.update(kind="link", state="linked", integrity="unknown")
                self.entries[key(path)] = entry
                continue
            self._walk(path)
            state = self.entries[key(path)]["state"]
            root["status"] = (
                state if state in {"missing", "unreadable", "linked", "changed"} else "observed"
            )
            if state != "observed":
                root["reason"] = f"Storage root is {state}."
        self.recheck()
        return list(self.entries.values())

    def recheck(self):
        for identity, expected in self.states.items():
            entry = self.entries[identity]
            path = Path(entry["path"])
            try:
                unlinked(path)
                if signature(path.lstat()) != expected:
                    raise ValueError("Storage metadata changed during inspection")
                if identity in self.members:
                    if (
                        tuple(sorted(child.name for child in path.iterdir()))
                        != self.members[identity]
                    ):
                        raise ValueError("Storage directory membership changed during inspection")
            except (OSError, ValueError) as exc:
                if entry["state"] != "changed":
                    self.error("entry_changed", path, exc)
                entry.update(
                    state="changed",
                    integrity="unknown",
                    sha256=None,
                    logical_bytes=None,
                    allocated_bytes=None,
                )
                for root in self.roots:
                    if key(root["path"]) == identity:
                        root.update(status="changed", reason=str(exc))


def accounting(entries: list[dict], *, content_hashes: bool) -> tuple[dict, list[dict]]:
    observed = [row for row in entries if row["kind"] == "file" and row["state"] == "observed"]
    unknown = [row for row in entries if row["state"] not in {"observed", "missing"}]
    physical_complete = all(row["physical_id"] for row in observed)
    distinct = {}
    for row in observed:
        distinct.setdefault(row["physical_id"] or key(row["path"]), row)
    allocated_unknown = sum(
        row["allocated_bytes"] is None or row["physical_id"] is None for row in distinct.values()
    )
    allocated_known = sum(
        row["allocated_bytes"] or 0 for row in distinct.values() if row["physical_id"]
    )
    by_category = {}
    by_reference = dict.fromkeys(("referenced", "uncertain", "orphan_candidate"), 0)
    groups = {}
    for row in observed:
        category = by_category.setdefault(row["category"], {"files": 0, "logical_bytes": 0})
        category["files"] += 1
        category["logical_bytes"] += row["logical_bytes"]
        by_reference[row["reference_status"]] += 1
        if row["sha256"]:
            group = groups.setdefault(
                row["sha256"], {"sha256": row["sha256"], "bytes": row["logical_bytes"], "paths": []}
            )
            group["paths"].append(row["path"])
    content_complete = content_hashes and not unknown and all(row["sha256"] for row in observed)
    summary = {
        "files": len(observed),
        "directories": sum(row["kind"] == "directory" for row in entries),
        "links": sum(row["kind"] == "link" for row in entries),
        "unknown_entries": len(unknown),
        "logical_bytes": sum(row["logical_bytes"] for row in observed),
        "logical_complete": not unknown,
        "distinct_file_bytes": sum(row["logical_bytes"] for row in distinct.values())
        if physical_complete and not unknown
        else None,
        "physical_identity_complete": physical_complete and not unknown,
        "allocated_bytes": allocated_known
        if not allocated_unknown and physical_complete and not unknown
        else None,
        "allocated_known_bytes": allocated_known,
        "allocated_unknown_files": allocated_unknown,
        "unique_content_bytes": sum(group["bytes"] for group in groups.values())
        if content_complete
        else None,
        "content_complete": content_complete,
        "by_category": dict(sorted(by_category.items())),
        "by_reference": by_reference,
    }
    return summary, [groups[digest] for digest in sorted(groups)]
