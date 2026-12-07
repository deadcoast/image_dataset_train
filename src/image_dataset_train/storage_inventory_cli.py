"""Dependency-light storage accounting and evidence navigation; never cleanup."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from image_dataset_train.commands import native_command

COMMANDS = frozenset({"storage"})


def _configure(parser):
    parser.add_argument("--home", type=Path, help="application data directory")
    parser.add_argument(
        "--collection",
        help="show one collection; shared references still inspect all registrations",
    )
    parser.add_argument(
        "--content-hashes",
        action="store_true",
        help="read file contents for verified equality groups; may be slow",
    )
    parser.add_argument("--json", action="store_true")


def register_commands(commands):
    _configure(
        commands.add_parser(
            "storage", help="inspect owned storage and retention evidence without changes"
        )
    )


def _display(value):
    return "".join(
        f"\\x{ord(char):02x}" if ord(char) < 32 or 127 <= ord(char) < 160 else char
        for char in str(value)
    )


def _render(result):
    summary = result["summary"]
    print(f"Storage: {result['status']}; {_display(result['home'])}")
    print(
        f"{summary['files']} files; {summary['logical_bytes']:,} measured logical bytes"
        + (" (partial)" if not summary["logical_complete"] else "")
    )
    allocated = (
        f"{summary['allocated_bytes']:,}" if summary["allocated_bytes"] is not None else "unknown"
    )
    print(f"Allocated file bytes: {allocated}; {summary['allocated_known_bytes']:,} known subtotal")
    distinct = (
        f"{summary['distinct_file_bytes']:,}"
        if summary["distinct_file_bytes"] is not None
        else "unknown"
    )
    print(f"Distinct file bytes: {distinct} (physical file identities)")
    content = (
        "not requested"
        if not result["selection"]["content_hashes"]
        else f"{summary['unique_content_bytes']:,}"
        if summary["unique_content_bytes"] is not None
        else "unknown"
    )
    print(f"Unique content bytes: {content}; equal copies still occupy separate file storage")
    print(
        "References: "
        + "; ".join(
            f"{value} {name.replace('_', ' ')}" for name, value in summary["by_reference"].items()
        )
    )
    for root in result["roots"]:
        print(f"  {', '.join(root['roles'])}: {root['status']}; {_display(root['path'])}")
    for error in result["errors"][:8]:
        print(f"  {_display(error['path'])}: {_display(error['message'])}")
    if len(result["errors"]) > 8:
        print(f"{len(result['errors']) - 8} additional observations; use --json for all evidence.")
    for command in result["commands"]:
        print(f"{command['label']}: {native_command(command)}")
    print("Backups, pending work and uncertain evidence are protected. No deletion is supported.")


def run_command(args):
    try:
        from image_dataset_train.storage_inventory import inventory_storage

        result = inventory_storage(
            args.home, collection=args.collection, content_hashes=args.content_hashes
        )
        if args.json:
            print(json.dumps(result, ensure_ascii=False, indent=2))
        else:
            _render(result)
        return 0
    except KeyboardInterrupt:
        print(
            json.dumps({"status": "cancelled", "read_only": True})
            if args.json
            else "Storage inspection cancelled; evidence is unchanged."
        )
        return 130
    except (OSError, ValueError, ImportError) as exc:
        result = {
            "status": "failed",
            "read_only": True,
            "error": {"type": type(exc).__name__, "message": str(exc)},
        }
        print(
            json.dumps(result, ensure_ascii=False, indent=2)
            if args.json
            else "Storage inspection failed: " + _display(exc)
        )
        return 2


def main(argv=None):
    parser = argparse.ArgumentParser(prog="dataset storage", description=__doc__)
    _configure(parser)
    return run_command(parser.parse_args(argv))
