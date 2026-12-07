"""Inspect bounded split candidates and explicitly export one saved choice."""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import replace
from pathlib import Path

from image_dataset_train.atomic_json import json_error_message
from image_dataset_train.commands import command_value, display_command
from image_dataset_train.config import load_config

COMMANDS = frozenset({"split-preview"})
EXPORT_OPTIONS = ("validation_ratio", "seed", "resolution", "repeats", "split_strategy")
SELECTION_OPTIONS = ("split_preview", "candidate", "expected_preview_sha256")


def _preview_arguments(parser) -> None:
    selector = parser.add_mutually_exclusive_group(required=True)
    selector.add_argument("--groups", type=Path, help="one published group snapshot")
    selector.add_argument("--workspace", type=Path, help="saved preparation workspace")
    parser.add_argument("--job", help="exact saved job; workspace default is its current job")
    parser.add_argument(
        "--config", type=Path, help="manual default: config.toml; workspace default: saved settings"
    )
    parser.add_argument(
        "--candidate",
        action="append",
        nargs=3,
        type=int,
        metavar=("SEED", "PASSES", "SHORTLIST"),
        help="additional candidate; up to seven unique extras (passes 1..32, shortlist 1..64)",
    )
    parser.add_argument(
        "--output",
        type=Path,
        help="save an immutable preview file in an existing separate directory",
    )
    parser.add_argument(
        "--json", action="store_true", help="preview, artifact identity and exact commands"
    )


def register_commands(commands) -> None:
    parser = commands.add_parser(
        "split-preview", help="compare bounded split candidates without publishing an export"
    )
    _preview_arguments(parser)


def selected_export_requested(args) -> bool:
    return args.command == "export" and (
        args.workspace is not None
        or args.job is not None
        or any(getattr(args, name) is not None for name in SELECTION_OPTIONS)
    )


def _error(args, exc, *, read_only: bool) -> int:
    result = {
        "status": "failed",
        "read_only": read_only,
        "error": {"type": type(exc).__name__, "message": json_error_message(exc)},
    }
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(f"Split operation failed: {json_error_message(exc)}", file=sys.stderr)
    return 2


def _cancelled(args, *, read_only: bool, error=None) -> int:
    detail = json_error_message(error) if error is not None else ""
    if args.json:
        result = {"status": "cancelled", "read_only": read_only}
        if detail:
            result["error"] = {"type": type(error).__name__, "message": detail}
        print(json.dumps(result, ensure_ascii=False))
    else:
        print(
            "Cancelled. Existing snapshots and any retained publication evidence are kept.",
            file=sys.stderr,
        )
        if detail:
            print(detail, file=sys.stderr)
    return 130


def _commands(preview, artifact, config_path) -> list[dict]:
    if artifact is None or preview["selection_eligibility"] == "prepared_preview_only":
        return []
    binding = preview["preparation_binding"]
    if binding is not None:
        selector = ["--workspace", binding["workspace"], "--job", binding["job_id"]]
    else:
        selector = [
            "--groups",
            preview["source_snapshot"]["groups_run"],
            "--config",
            str(config_path),
        ]
    return [
        command_value(
            [
                "dataset",
                "export",
                *selector,
                "--split-preview",
                artifact["path"],
                "--candidate",
                candidate["candidate_id"],
                "--expected-preview-sha256",
                artifact["sha256"],
                "--json",
            ],
            label=(
                f"Export candidate {candidate['candidate_id'][:12]} "
                f"(seed {candidate['export_settings']['seed']})"
            ),
        )
        for candidate in preview["candidates"]
    ]


def _show_preview(result) -> None:
    preview = result["preview"]
    print(f"Split candidates for: {preview['source_snapshot']['groups_run']}")
    print("The configured default is shown first. No candidate is selected automatically.")
    for candidate in preview["candidates"]:
        diagnostics = candidate["split_plan"]["diagnostics"]
        budget, start, end = candidate["search_budget"], diagnostics["start"], diagnostics["end"]
        print(
            f"{'Default' if candidate['is_default'] else 'Candidate'} "
            f"{candidate['candidate_id']} | seed {candidate['export_settings']['seed']} | "
            f"passes {budget['passes']}, shortlist {budget['swap_representatives_per_side']}"
        )
        print(
            f"  Image-count error: {start['image_count_error']:.12g} -> "
            f"{end['image_count_error']:.12g}; "
            f"category error: {start['category_error']:.12g} -> {end['category_error']:.12g}; "
            f"termination: {diagnostics['search']['termination']}"
        )
        search = diagnostics["search"]
        print(
            f"  Accepted moves/swaps: {search['accepted_moves']}/{search['accepted_swaps']}; "
            f"evaluated passes: {search['passes_evaluated']}; "
            f"limits: {', '.join(search['limits_reached']) or 'none reached'}"
        )
        structure = diagnostics["structure"]
        print(
            f"  Single-group categories: {len(structure['single_group_strata'])}; "
            f"unreviewed labels/subsets: {structure['labels_unreviewed_images']}/"
            f"{structure['subsets_unreviewed_images']}"
        )
    bounds = preview["bounds"]
    print(
        f"Search delta evaluations: {bounds['observed']['candidate_delta_evaluations']} observed; "
        f"{bounds['upper_bound']['candidate_delta_evaluations']} bounded. "
        "These counts do not bound elapsed time or memory."
    )
    print(
        "Source bytes were not revalidated. Split comparison is not dataset acceptance "
        "or a global-optimality claim."
    )
    if preview["selection_eligibility"] == "prepared_preview_only":
        print(
            "This prepared snapshot is inspection-only. Use --workspace to bind its saved job "
            "before selecting an export."
        )
    if result["artifact"] is None:
        print(
            "Use --output <preview.json> in a separate existing directory "
            "to save an exportable comparison."
        )
    else:
        print(f"Saved preview: {result['artifact']['path']}")
        print(f"Exact preview SHA256: {result['artifact']['sha256']}")
    for command in result["next_commands"]:
        print(command["label"] + ": " + display_command(command))


def run_command(args) -> int:
    read_only = args.output is None
    try:
        from image_dataset_train.split_candidates import (
            SplitCandidateSpec,
            preview_split_candidates,
            write_split_preview,
        )

        candidates = tuple(SplitCandidateSpec(*values) for values in (args.candidate or []))
        if args.workspace is not None:
            from image_dataset_train.preparation_selection import preview_prepared_splits

            config = load_config(args.config) if args.config is not None else None
            preview = preview_prepared_splits(
                args.workspace, job_id=args.job, candidates=candidates, config=config
            )
            config_path = None
        else:
            if args.job is not None:
                raise ValueError("--job requires --workspace")
            config_path = (args.config or Path("config.toml")).expanduser().absolute()
            preview = preview_split_candidates(
                load_config(config_path), args.groups, candidates=candidates
            )
        artifact = write_split_preview(preview, args.output) if args.output is not None else None
        result = {
            "status": "previewed",
            "read_only": read_only,
            "preview": preview,
            "artifact": artifact,
            "next_commands": _commands(preview, artifact, config_path),
        }
    except KeyboardInterrupt as exc:
        return _cancelled(args, read_only=read_only, error=exc)
    except Exception as exc:
        return _error(args, exc, read_only=read_only)
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        _show_preview(result)
    return 0


def run_selected_export(args) -> int:
    try:
        from image_dataset_train.split_candidates import SplitSelection, selected_export_config

        if not all(getattr(args, name) is not None for name in SELECTION_OPTIONS):
            raise ValueError(
                "Selection requires --split-preview, --candidate "
                "and --expected-preview-sha256 together"
            )
        selection = SplitSelection(args.split_preview, args.candidate, args.expected_preview_sha256)
        overrides = {
            name: getattr(args, name) for name in EXPORT_OPTIONS if getattr(args, name) is not None
        }

        def progress(message):
            print(message, file=sys.stderr, flush=True)

        if args.workspace is not None:
            from image_dataset_train.preparation_selection import export_prepared_split

            if args.job is None:
                raise ValueError("Workspace selection requires the exact --job from its preview")
            directory, summary = export_prepared_split(
                args.workspace,
                job_id=args.job,
                selection=selection,
                output=args.output,
                config=load_config(args.config) if args.config is not None else None,
                captions_run=args.captions,
                export_overrides=overrides,
                progress=progress,
            )
        else:
            from image_dataset_train.exporting import export_dataset

            if args.job is not None:
                raise ValueError("--job requires --workspace")
            config = selected_export_config(
                load_config(args.config or Path("config.toml")),
                selection,
                export_overrides=overrides,
            )
            if args.output is not None:
                config = replace(config, exports=args.output)
            directory, summary = export_dataset(
                config,
                args.groups,
                captions_run=args.captions,
                progress=progress,
                split_selection=selection,
            )
        result = {
            "run": str(directory),
            **summary,
            "human_accepted": False,
            "selection": {
                "candidate_id": selection.candidate_id,
                "preview_sha256": selection.preview_sha256,
            },
        }
    except KeyboardInterrupt as exc:
        return _cancelled(args, read_only=False, error=exc)
    except Exception as exc:
        return _error(args, exc, read_only=False)
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(f"Verified training pairs: {directory}")
        print(f"Selected candidate: {selection.candidate_id}")
        print(
            f"Images: {summary['images']}; groups: {summary['groups']}; "
            f"splits: {summary['split_images']}"
        )
        print(
            "Chosen split assignments are archived with this export. "
            "Dataset acceptance is separate."
        )
    return 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="dataset split-preview")
    _preview_arguments(parser)
    parser.set_defaults(command="split-preview")
    return run_command(parser.parse_args(argv))
