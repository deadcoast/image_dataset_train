"""Read-only snapshot comparison, with optional immutable report publication."""

from __future__ import annotations

import json
import unicodedata
from pathlib import Path

from image_dataset_train.config import load_config
from image_dataset_train.snapshot_comparison import compare_snapshots, publish_comparison

COMMANDS = frozenset({"snapshot-compare"})
CONTEXT_ORDER = (
    "source_occurrences",
    "source_contents",
    "review_revision",
    "review_records",
    "model",
    "inference_runtime",
    "caption_rules",
    "publisher_implementation",
)


def _text(value, limit: int = 96) -> str:
    """Keep recorded names readable without emitting control characters or large objects."""
    if value is None:
        return "not recorded"
    rendered = _path_text(json.dumps(str(value), ensure_ascii=False))
    return rendered if len(rendered) <= limit else rendered[: limit - 1] + "…"


def _digest(value) -> str:
    return value[:16] + "…" if isinstance(value, str) and value else "not recorded"


def _path_text(value) -> str:
    return "".join(
        json.dumps(character, ensure_ascii=True)[1:-1]
        if unicodedata.category(character) in {"Cc", "Cf", "Cs"}
        else character
        for character in str(value)
    )


def _changed_fields(before: dict, after: dict, limit: int = 6) -> str:
    fields = []

    def visit(left, right, prefix):
        if len(fields) > limit:
            return
        if isinstance(left, dict) and isinstance(right, dict):
            for key in sorted(left.keys() | right.keys()):
                path = f"{prefix}.{key}" if prefix else key
                if key not in left or key not in right:
                    fields.append(path)
                else:
                    visit(left[key], right[key], path)
                if len(fields) > limit:
                    break
        elif json.dumps(left, sort_keys=True) != json.dumps(right, sort_keys=True):
            fields.append(prefix)

    visit(before, after, "")
    shown = ", ".join(_text(field, 80) for field in fields[:limit])
    return shown + (" (more in --json)" if len(fields) > limit else "")


def _value_summary(name: str, value: dict | None, *, available: bool) -> str:
    if not isinstance(value, dict):
        return ""
    if name == "source_occurrences":
        return (
            f"{value.get('occurrences', 'unknown')} occurrences; "
            f"membership SHA256 {_digest(value.get('membership_sha256'))}"
        )
    if name == "source_contents":
        return (
            f"{value.get('unique_contents', 'unknown')} unique contents; "
            f"contents SHA256 {_digest(value.get('contents_sha256'))}"
        )
    if name == "review_revision":
        return f"revision {value.get('revision', 'unknown')}"
    if name == "review_records":
        return (
            f"{value.get('images', 'unknown')} image records, "
            f"{value.get('pairs', 'unknown')} pair records; "
            f"records SHA256 {_digest(value.get('records_sha256'))}"
        )
    if name == "model":
        return (
            f"{_text(value.get('repo'))} @ {_text(value.get('revision'), 48)}; "
            f"artifact SHA256 {_digest(value.get('artifact_id'))}"
        )
    if name == "inference_runtime":
        runtime = value.get("runtime") or {}
        providers = runtime.get("providers")
        selected = (
            ", ".join(_text(provider, 48) for provider in providers[:4])
            if providers
            else "not recorded"
        )
        if providers and len(providers) > 4:
            selected += f" (+{len(providers) - 4} more)"
        return (
            f"providers {selected}; requested {_text(value.get('requested_device'), 32)}; "
            f"ONNX Runtime {_text(runtime.get('onnxruntime'), 32)}; "
            f"preprocessing {_text(value.get('preprocessing'), 64)}"
        )
    if name == "caption_rules":
        rules = value.get("caption_rules")
        override_recorded = isinstance(rules, dict) and "general_threshold" in rules
        override = rules["general_threshold"] if override_recorded else "not recorded"
        default = value.get("default_general_threshold", "not recorded")
        override_text = "not recorded"
        if override_recorded:
            override_text = (
                "none"
                if override is None
                else str(override)
                if type(override) in (int, float)
                else _text(override, 48)
            )
        default_text = (
            str(default)
            if type(default) in (int, float)
            else "not recorded"
            if "default_general_threshold" not in value
            else _text(default, 48)
        )
        effective = "not established"
        if available and override_recorded:
            effective = default_text if override is None else override_text
        return (
            f"version {_text(value.get('caption_version'), 48)}; "
            f"effective general threshold {effective}; "
            f"rule override {override_text}; "
            f"saved default {default_text}; "
            f"rules SHA256 {_digest(value.get('caption_rules_sha256'))}"
        )
    if name == "publisher_implementation":
        return (
            f"version {_text(value.get('version'), 48)}; "
            f"payload SHA256 {_digest(value.get('payload_sha256'))}"
        )
    return ""


def _observation_summary(name: str, observation: dict) -> str:
    availability = observation["availability"]
    value = _value_summary(name, observation.get("value"), available=availability == "available")
    parts = [value] if availability == "available" else [availability]
    if availability != "available" and value:
        parts.append("partial: " + value)
    missing = observation.get("missing_fields", [])
    if missing:
        fields = ", ".join(_text(field, 64) for field in missing[:4])
        if len(missing) > 4:
            fields += f" (+{len(missing) - 4} more)"
        parts.append("missing: " + fields)
    if availability != "available" and observation.get("reason"):
        parts.append("reason: " + _text(observation["reason"], 180))
    return "; ".join(part for part in parts if part)


def _print_provenance(result: dict) -> None:
    provenance = result.get("provenance")
    if not provenance:
        print(
            "Processing provenance: unavailable; not recorded in this historical comparison "
            "and not recomputed."
        )
        return
    if provenance.get("schema_version") != 1:
        print("Processing provenance: unavailable; the saved provenance version is unsupported.")
        return
    print("Frozen processing context (independent of occurrence-record changes):")
    for name in CONTEXT_ORDER:
        context = provenance["contexts"][name]
        print(f"  {context['label']}: {context['status']}. {context['reason']}")
        if name in {"review_records", "inference_runtime", "caption_rules"}:
            print(f"    Scope: {context['scope']}")
        if context["status"] == "inapplicable":
            continue
        if context["status"] == "changed" and all(
            side["availability"] == "available" for side in (context["before"], context["after"])
        ):
            fields = _changed_fields(context["before"]["value"], context["after"]["value"])
            if fields:
                print(f"    Changed fields: {fields}")
        before = _observation_summary(name, context["before"])
        after = _observation_summary(name, context["after"])
        if before == after and context["status"] != "changed":
            if before:
                print(f"    Both: {before}")
        else:
            print(f"    Before: {before}")
            print(f"    After: {after}")
    print(
        "Original source media were not revalidated. "
        "Full context values and evidence are in --json."
    )


def _print_comparison(result: dict) -> None:
    counts = result["summary"]
    print(
        f"Snapshot comparison: {result['kind']}; "
        f"{'changes found in' if result['changed'] else 'no changes to'} occurrence records"
    )
    for side in ("before", "after"):
        selected = result["inputs"][side]
        print(f"{side.title()}: {_path_text(selected['run'])}")
        print(f"  run.json SHA256: {selected['run_sha256']}")
    print(
        f"Occurrences: {counts['before_occurrences']} -> {counts['after_occurrences']}; "
        f"unique contents: {counts['before_unique_contents']} "
        f"-> {counts['after_unique_contents']}"
    )
    print(
        f"Added: {counts['added']}; removed: {counts['removed']}; "
        f"changed source content: {counts['changed_content']}"
    )
    print(
        f"Caption text changes: {counts['caption_changes']}; "
        f"caption provenance changes: {counts['caption_provenance_changes']}"
    )
    print(f"annotations: {counts['annotation_changes']}; decisions: {counts['decision_changes']}")
    print(
        f"Group merges: {counts['group_merges']}; group splits: {counts['group_splits']}; "
        f"split moves: {counts['split_moves']}"
    )
    if not result["availability"]["effective_captions"]:
        print(
            "Group captions compare saved overrides; "
            "effective captions and training splits are unavailable."
        )
    _print_provenance(result)
    if result.get("report"):
        print(f"Comparison report: {_path_text(Path(result['report']) / 'comparison.json')}")


def register_commands(commands) -> None:
    parser = commands.add_parser(
        "snapshot-compare", help="verify and compare two group or export snapshots"
    )
    parser.add_argument("--before", type=Path, required=True)
    parser.add_argument("--after", type=Path, required=True)
    output = parser.add_mutually_exclusive_group()
    output.add_argument("--output", type=Path, help="publish a comparison receipt under this root")
    output.add_argument(
        "--publish", action="store_true", help="publish a receipt under configured runs"
    )
    parser.add_argument(
        "--config", type=Path, help="configuration for --publish; otherwise not required"
    )
    parser.add_argument("--json", action="store_true")


def run_command(args) -> int:
    try:
        if args.config is not None and not args.publish:
            raise ValueError(
                "--config requires --publish; read-only comparison needs no configuration"
            )
        output = (
            load_config(args.config or Path("config.toml")).runs if args.publish else args.output
        )
        if output is None:
            result = compare_snapshots(args.before, args.after)
        else:
            directory, comparison = publish_comparison(args.before, args.after, output_root=output)
            result = {**comparison, "report": str(directory)}
    except (ValueError, OSError) as exc:
        if args.json:
            print(
                json.dumps(
                    {
                        "status": "failed",
                        "error": {"type": type(exc).__name__, "message": str(exc)},
                    },
                    indent=2,
                )
            )
        else:
            print(f"Snapshot comparison failed: {exc}")
        return 2
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True))
    else:
        _print_comparison(result)
    return 0
