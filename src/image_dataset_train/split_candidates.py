"""Bounded, explicit comparisons and immutable selection evidence for new exports."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, replace
from pathlib import Path

from image_dataset_train.atomic_json import atomic_json
from image_dataset_train.config import Config, ExportConfig, ValidationConfig, config_values
from image_dataset_train.exporting import (
    GroupSnapshot,
    _snapshot_bytes,
    capture_group_snapshot,
)
from image_dataset_train.implementation import (
    implementation_identity,
    validate_implementation_identity,
)
from image_dataset_train.splitting import (
    SplitSearchBudget,
    _same_values,
    balance_report,
    plan_splits,
    split_work_bound,
    verify_split_diagnostics,
)
from image_dataset_train.storage_inventory_files import unlinked, within

LIMITS = {
    "candidates": 8,
    "candidate_delta_evaluations": 2_000_000,
    "reviewed_feature_terms": 100_000_000,
}
WORK_KEYS = ("candidate_delta_evaluations", "reviewed_feature_terms")


def _hash(value) -> str:
    return hashlib.sha256(
        json.dumps(
            value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False
        ).encode("utf-8")
    ).hexdigest()


def _sha(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def _checksum(value) -> bool:
    return (
        isinstance(value, str) and len(value) == 64 and all(c in "0123456789abcdef" for c in value)
    )


def _object(value, keys, label):
    if not isinstance(value, dict) or set(value) != set(keys):
        raise ValueError(f"Invalid {label} fields")


def _settings(value, kind):
    _object(value, config_values(kind()), kind.__name__)
    return kind(**value)


@dataclass(frozen=True)
class SplitCandidateSpec:
    seed: int
    passes: int = 32
    swap_representatives_per_side: int = 64

    def __post_init__(self):
        if type(self.seed) is not int:
            raise ValueError("Candidate seed must be an integer")
        self.budget()

    def budget(self) -> SplitSearchBudget:
        return SplitSearchBudget(self.passes, self.swap_representatives_per_side)


@dataclass(frozen=True)
class SplitSelection:
    preview: Path
    candidate_id: str
    preview_sha256: str

    def __post_init__(self):
        if (
            not isinstance(self.preview, Path)
            or not _checksum(self.candidate_id)
            or not _checksum(self.preview_sha256)
        ):
            raise ValueError(
                "Split selection requires a preview path and full candidate/file SHA256 values"
            )


def _included(snapshot: GroupSnapshot):
    return [
        (group["group_id"], member)
        for group in snapshot.groups
        for member in group["members"]
        if member["review_decision"] == "include"
    ]


def _specs(settings, candidates):
    default = SplitCandidateSpec(settings.seed)
    extras = set()
    for candidate in candidates:
        if not isinstance(candidate, SplitCandidateSpec):
            raise ValueError("Candidates must be explicit validated seed/budget specifications")
        if candidate != default:
            extras.add(candidate)
        if len(extras) + 1 > LIMITS["candidates"]:
            raise ValueError("At most eight split candidates, including the default, are supported")
    return [
        default,
        *sorted(extras, key=lambda c: (c.seed, c.passes, c.swap_representatives_per_side)),
    ]


def _preview(config, snapshot, candidates, preparation_binding=None):
    included = _included(snapshot)
    if not included:
        raise ValueError("No included images to compare")
    specs = _specs(config.export, candidates)
    bounds = [
        split_work_bound(included, replace(config.export, seed=s.seed), s.budget()) for s in specs
    ]
    total = {key: sum(bound[key] for bound in bounds) for key in WORK_KEYS}
    if any(total[key] > LIMITS[key] for key in WORK_KEYS):
        raise ValueError(
            "Split comparison exceeds the aggregate search-work bound; "
            "request fewer candidates or smaller budgets"
        )
    records = []
    for index, (spec, bound) in enumerate(zip(specs, bounds, strict=True)):
        settings = replace(config.export, seed=spec.seed)
        plan = plan_splits(included, settings, budget=spec.budget())
        record = {
            "is_default": index == 0,
            "export_settings": config_values(settings),
            "settings_sha256": _hash(config_values(settings)),
            "search_budget": {
                "passes": spec.passes,
                "swap_representatives_per_side": spec.swap_representatives_per_side,
            },
            "work_upper_bound": bound,
            "assignments_sha256": _hash(plan["assignments"]),
            "plan_sha256": _hash(plan),
            "split_plan": plan,
        }
        records.append({"candidate_id": _hash(record), **record})
    prepared = bool(snapshot.metadata.get("preparation_policy"))
    reference = {
        "export": config_values(config.export),
        "validation": config_values(config.validation),
    }
    result = {
        "schema_version": 1,
        "kind": "split-candidate-preview",
        "source_snapshot": snapshot.identity(),
        "reference_settings": reference,
        "reference_settings_sha256": _hash(reference),
        "implementation": implementation_identity(),
        "preparation_binding": preparation_binding,
        "bounds": {
            "limits": dict(LIMITS),
            "upper_bound": total,
            "observed": {
                "candidate_delta_evaluations": sum(
                    r["split_plan"]["diagnostics"]["search"]["move_scores_evaluated"]
                    + r["split_plan"]["diagnostics"]["search"]["swap_pairs_evaluated"]
                    for r in records
                )
            },
        },
        "candidates": records,
        "selection_eligibility": "prepared_job_export"
        if preparation_binding
        else "prepared_preview_only"
        if prepared
        else "reviewed_export",
        "source_revalidated": False,
        "human_accepted": False,
    }
    result["preview_id"] = _hash(result)
    _validate_preview(result, included=included)
    snapshot.verify()
    return result


def preview_split_candidates(config: Config, groups_run: Path, *, candidates=()) -> dict:
    return _preview(config, capture_group_snapshot(groups_run, allow_prepared=True), candidates)


def _validate_preview(value, *, included=None):
    _object(
        value,
        {
            "schema_version",
            "kind",
            "preview_id",
            "source_snapshot",
            "reference_settings",
            "reference_settings_sha256",
            "implementation",
            "preparation_binding",
            "bounds",
            "candidates",
            "selection_eligibility",
            "source_revalidated",
            "human_accepted",
        },
        "split preview",
    )
    if (
        type(value["schema_version"]) is not int
        or value["schema_version"] != 1
        or value["kind"] != "split-candidate-preview"
        or value["source_revalidated"] is not False
        or value["human_accepted"] is not False
    ):
        raise ValueError("Unsupported split preview contract")
    if value["preview_id"] != _hash(
        {key: item for key, item in value.items() if key != "preview_id"}
    ):
        raise ValueError("Split preview content identity mismatch")
    reference = value["reference_settings"]
    _object(reference, {"export", "validation"}, "reference settings")
    base = _settings(reference["export"], ExportConfig)
    _settings(reference["validation"], ValidationConfig)
    if value["reference_settings_sha256"] != _hash(reference):
        raise ValueError("Split preview settings identity mismatch")
    validate_implementation_identity(value["implementation"])
    source = value["source_snapshot"]
    _object(
        source,
        {
            "groups_run",
            "run_sha256",
            "run_id",
            "source",
            "review_revision",
            "files",
            "preparation_policy",
        },
        "source snapshot",
    )
    if (
        any(
            not isinstance(source[k], str) or not Path(source[k]).is_absolute()
            for k in ("groups_run", "source")
        )
        or not _checksum(source["run_sha256"])
        or not isinstance(source["run_id"], str)
        or not source["run_id"]
        or type(source["review_revision"]) is not int
        or source["review_revision"] < 0
    ):
        raise ValueError("Invalid split source snapshot identity")
    names = {"groups.jsonl", "reviews.json", "summary.json"}
    if source["preparation_policy"] is not None:
        if not isinstance(source["preparation_policy"], str) or not source["preparation_policy"]:
            raise ValueError("Invalid split preparation policy")
        names |= {"preparation.json", "base-groups.jsonl", "base-groups-run.json"}
    _object(source["files"], names, "source artifact hashes")
    if not all(_checksum(v) for v in source["files"].values()):
        raise ValueError("Invalid source artifact checksum")
    binding = value["preparation_binding"]
    if binding is not None:
        from image_dataset_train.preparation_selection import validate_preparation_binding

        validate_preparation_binding(binding)
    eligibility = (
        "prepared_job_export"
        if binding
        else "prepared_preview_only"
        if source["preparation_policy"]
        else "reviewed_export"
    )
    if (
        value["selection_eligibility"] != eligibility
        or binding
        and not source["preparation_policy"]
    ):
        raise ValueError("Split selection eligibility differs from its evidence")
    records = value["candidates"]
    if not isinstance(records, list) or not 1 <= len(records) <= LIMITS["candidates"]:
        raise ValueError("Invalid number of split candidates")
    specs, seen = [], set()
    observed = 0
    aggregate = dict.fromkeys(WORK_KEYS, 0)
    for index, record in enumerate(records):
        _object(
            record,
            {
                "candidate_id",
                "is_default",
                "export_settings",
                "settings_sha256",
                "search_budget",
                "work_upper_bound",
                "assignments_sha256",
                "plan_sha256",
                "split_plan",
            },
            "split candidate",
        )
        if (
            record["candidate_id"]
            != _hash({k: v for k, v in record.items() if k != "candidate_id"})
            or record["candidate_id"] in seen
        ):
            raise ValueError("Split candidate identity is invalid or repeated")
        seen.add(record["candidate_id"])
        if type(record["is_default"]) is not bool or record["is_default"] != (index == 0):
            raise ValueError("The current/default split candidate must be first")
        settings = _settings(record["export_settings"], ExportConfig)
        if replace(settings, seed=base.seed) != base or record["settings_sha256"] != _hash(
            record["export_settings"]
        ):
            raise ValueError("Candidate settings differ beyond the explicit seed")
        _object(
            record["search_budget"], {"passes", "swap_representatives_per_side"}, "search budget"
        )
        budget = SplitSearchBudget(**record["search_budget"])
        spec = SplitCandidateSpec(
            settings.seed, budget.passes, budget.swap_representatives_per_side
        )
        specs.append(spec)
        plan = record["split_plan"]
        _object(
            plan,
            {
                "algorithm",
                "strategy",
                "seed",
                "validation_ratio",
                "assignments",
                "optimization_passes",
                "search_limit_reached",
                "balance",
                "diagnostics",
            },
            "candidate split plan",
        )
        if (
            not isinstance(plan["assignments"], dict)
            or any(
                not isinstance(k, str) or v not in {"train", "validation"}
                for k, v in plan["assignments"].items()
            )
            or type(plan["optimization_passes"]) is not int
            or plan["optimization_passes"] < 0
            or type(plan["search_limit_reached"]) is not bool
        ):
            raise ValueError("Invalid candidate assignment or optimization accounting")
        _object(
            plan["diagnostics"],
            {"schema_version", "objective", "start", "end", "search", "structure"},
            "candidate diagnostics",
        )
        if (
            not isinstance(plan, dict)
            or record["plan_sha256"] != _hash(plan)
            or record["assignments_sha256"] != _hash(plan.get("assignments"))
        ):
            raise ValueError("Candidate plan or assignment identity mismatch")
        if (
            any(plan.get(k) != getattr(settings, k) for k in ("seed", "validation_ratio"))
            or plan.get("strategy") != settings.split_strategy
        ):
            raise ValueError("Candidate plan settings do not reconcile")
        search = plan["diagnostics"]["search"]
        _object(
            search,
            {
                "attempted",
                "not_attempted_reasons",
                "termination",
                "budgets",
                "passes_evaluated",
                "accepted_moves",
                "accepted_swaps",
                "move_scores_evaluated",
                "legal_moves_evaluated",
                "swap_pairs_evaluated",
                "shortlist_limited_passes",
                "limits_reached",
                "last_pass",
            },
            "candidate search diagnostics",
        )
        for key in (
            "passes_evaluated",
            "accepted_moves",
            "accepted_swaps",
            "move_scores_evaluated",
            "legal_moves_evaluated",
            "swap_pairs_evaluated",
            "shortlist_limited_passes",
        ):
            if type(search[key]) is not int or search[key] < 0:
                raise ValueError("Invalid candidate search counter")
        if search["budgets"] != {
            **record["search_budget"],
            "swap_pairs_per_pass": budget.swap_representatives_per_side**2,
        }:
            raise ValueError("Candidate plan budget does not reconcile")
        _object(record["work_upper_bound"], WORK_KEYS, "candidate work bounds")
        if any(type(v) is not int or v < 0 for v in record["work_upper_bound"].values()):
            raise ValueError("Invalid candidate work bound")
        work = search["move_scores_evaluated"] + search["swap_pairs_evaluated"]
        if (
            type(work) is not int
            or work < 0
            or work > record["work_upper_bound"]["candidate_delta_evaluations"]
        ):
            raise ValueError("Candidate work exceeds its admitted bound")
        observed += work
        for key in WORK_KEYS:
            aggregate[key] += record["work_upper_bound"][key]
        if included is not None:
            verify_split_diagnostics(included, plan)
            if not _same_values(
                plan["balance"],
                balance_report(included, plan["assignments"], settings.validation_ratio),
            ):
                raise ValueError("Candidate balance does not match its frozen assignments")
            if record["work_upper_bound"] != split_work_bound(included, settings, budget):
                raise ValueError("Candidate work bound does not match its snapshot")
    if specs != _specs(base, specs[1:]):
        raise ValueError("Candidate specifications are duplicated or out of deterministic order")
    expected_bounds = {
        "limits": LIMITS,
        "upper_bound": aggregate,
        "observed": {"candidate_delta_evaluations": observed},
    }
    if not _same_values(value["bounds"], expected_bounds) or any(
        aggregate[k] > LIMITS[k] for k in WORK_KEYS
    ):
        raise ValueError("Split comparison aggregate work does not reconcile")
    return value


def _read_preview(path, expected=None):
    if expected is not None and not _checksum(expected):
        raise ValueError("Expected preview checksum must be a full lowercase SHA256")
    raw = _snapshot_bytes(path)
    if expected is not None and _sha(raw) != expected:
        raise ValueError("Split preview file changed; inspect and select its exact checksum")
    try:
        value = _validate_preview(json.loads(raw))
    except (KeyError, TypeError, AttributeError, OverflowError) as exc:
        raise ValueError("Malformed split candidate preview") from exc
    return value, raw


def read_split_preview(path: Path, *, expected_sha256=None) -> dict:
    return _read_preview(path, expected_sha256)[0]


def _selected(value, candidate_id):
    matches = [c for c in value["candidates"] if c["candidate_id"] == candidate_id]
    if len(matches) != 1:
        raise ValueError("Selected split candidate is absent from the exact preview")
    return matches[0]


def selected_export_config(
    base_config: Config, selection: SplitSelection, *, export_overrides=None
) -> Config:
    preview, _ = _read_preview(selection.preview, selection.preview_sha256)
    reference = {
        "export": config_values(base_config.export),
        "validation": config_values(base_config.validation),
    }
    if reference != preview["reference_settings"]:
        raise ValueError("Configuration differs from the frozen preview settings; compare again")
    candidate = _selected(preview, selection.candidate_id)
    for key, value in (export_overrides or {}).items():
        numeric_ratio = key == "validation_ratio" and type(value) in {int, float}
        if (
            key not in candidate["export_settings"]
            or not numeric_ratio
            and type(value) is not type(candidate["export_settings"][key])
            or value != candidate["export_settings"][key]
        ):
            raise ValueError(
                f"Explicit export override conflicts with the selected candidate: {key}"
            )
    return replace(base_config, export=ExportConfig(**candidate["export_settings"]))


def write_split_preview(document: dict, path: Path) -> dict:
    serialized = (
        json.dumps(document, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False) + "\n"
    )
    if len(serialized.encode("utf-8")) > 64 * 1024 * 1024:
        raise ValueError("Split preview exceeds the 64 MiB metadata limit; use fewer candidates")
    document = json.loads(serialized)
    _validate_preview(document)
    path = unlinked(path)
    source = document["source_snapshot"]
    protected = [Path(source["source"]), Path(source["groups_run"])]
    binding = document["preparation_binding"]
    if binding:
        protected.append(Path(binding["workspace"]) / "jobs")
    if any(within(path, root) or within(root, path) for root in protected):
        raise ValueError(
            "Preview output must be separate from source and selected artifact/job trees"
        )
    if not path.parent.is_dir():
        raise ValueError("Preview output parent directory must already exist")
    for parent in (path.parent, *path.parent.parents):
        if any((parent / name).exists() for name in ("run.json", "job.json")):
            raise ValueError(
                "Preview output must be outside published artifacts and job control trees"
            )
    try:
        path.lstat()
    except FileNotFoundError:
        pass
    else:
        raise FileExistsError(f"Preview output already exists; it was left unchanged: {path}")
    atomic_json(path, document, overwrite=False)
    raw = _snapshot_bytes(path)
    if json.loads(raw) != document:
        raise ValueError("Preview output changed after publication; preserve it and inspect")
    return {"path": str(path), "sha256": _sha(raw), "preview_id": document["preview_id"]}


@dataclass
class ResolvedSplitSelection:
    request: SplitSelection
    preview: dict
    raw: bytes
    candidate: dict
    snapshot: GroupSnapshot
    receipt: dict

    def verify_current(self):
        self.snapshot.verify()
        if _snapshot_bytes(self.request.preview) != self.raw:
            raise ValueError("Selected split preview changed during export")


def resolve_split_selection(config, snapshot, selection, *, preparation_binding=None):
    if not isinstance(selection, SplitSelection):
        raise ValueError("Selected export requires a validated explicit selection request")
    preview, raw = _read_preview(selection.preview, selection.preview_sha256)
    _validate_preview(preview, included=_included(snapshot))
    if preview["source_snapshot"] != snapshot.identity():
        raise ValueError("Selected group snapshot changed or differs from the preview")
    if preview["implementation"] != implementation_identity():
        raise ValueError("Implementation changed since comparison; create a new split preview")
    if (
        preview["preparation_binding"] != preparation_binding
        or preview["selection_eligibility"] == "prepared_preview_only"
    ):
        raise ValueError("Prepared split selection requires its exact guarded job context")
    candidate = _selected(preview, selection.candidate_id)
    if (
        config_values(config.export) != candidate["export_settings"]
        or config_values(config.validation) != preview["reference_settings"]["validation"]
    ):
        raise ValueError("Export settings differ from the selected frozen candidate")
    receipt = {
        "schema_version": 1,
        "kind": "split-selection",
        "preview_sha256": _sha(raw),
        "preview_id": preview["preview_id"],
        "candidate_id": selection.candidate_id,
        "source_snapshot": preview["source_snapshot"],
        "reference_settings_sha256": preview["reference_settings_sha256"],
        "export_settings": candidate["export_settings"],
        "validation_settings": preview["reference_settings"]["validation"],
        "settings_sha256": candidate["settings_sha256"],
        "assignments_sha256": candidate["assignments_sha256"],
        "plan_sha256": candidate["plan_sha256"],
        "preparation_binding": preparation_binding,
        "human_accepted": False,
    }
    result = ResolvedSplitSelection(selection, preview, raw, candidate, snapshot, receipt)
    result.verify_current()
    return result


def verify_split_selection(snapshot: GroupSnapshot, preview_raw: bytes, receipt: dict, plan: dict):
    preview = _validate_preview(json.loads(preview_raw), included=_included(snapshot))
    candidate = _selected(preview, receipt.get("candidate_id"))
    expected = {
        "schema_version": 1,
        "kind": "split-selection",
        "preview_sha256": _sha(preview_raw),
        "preview_id": preview["preview_id"],
        "candidate_id": candidate["candidate_id"],
        "source_snapshot": preview["source_snapshot"],
        "reference_settings_sha256": preview["reference_settings_sha256"],
        "export_settings": candidate["export_settings"],
        "validation_settings": preview["reference_settings"]["validation"],
        "settings_sha256": candidate["settings_sha256"],
        "assignments_sha256": candidate["assignments_sha256"],
        "plan_sha256": candidate["plan_sha256"],
        "preparation_binding": preview["preparation_binding"],
        "human_accepted": False,
    }
    if (
        receipt != expected
        or snapshot.identity() != preview["source_snapshot"]
        or plan != candidate["split_plan"]
    ):
        raise ValueError(
            "Archived split selection does not match its frozen snapshot and assignments"
        )
    if preview["selection_eligibility"] == "prepared_preview_only":
        raise ValueError("An inspection-only prepared preview cannot authorize an export")
    return ExportConfig(**candidate["export_settings"])
