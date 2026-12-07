"""Deterministic, filesystem-free measurements of a frozen QA entry population."""

from __future__ import annotations

import hashlib
import json
import math
import re

SCHEMA_VERSION = 1
EXAMPLE_LIMIT = 5
MAX_EXACT_INTEGER = 2**53 - 1
_SHA256 = re.compile(r"[0-9a-f]{64}\Z")
_METRICS = {
    "short_side": ("pixels", (0, 64, 256, 512, 768, 1024, 2048, 4096)),
    "long_side": ("pixels", (0, 256, 512, 1024, 2048, 4096, 8192, 16384)),
    "pixel_area": ("square_pixels", (0, 65536, 262144, 1048576, 4194304, 16777216, 67108864)),
    "aspect_ratio": ("width_per_height", (0, 0.5, 1, 1.5, 2, 3)),
    "caption_characters": ("unicode_code_points", (0, 1, 81, 161, 321, 641, 1001, 2001)),
    "caption_words": ("whitespace_words", (0, 1, 11, 26, 51, 101, 201, 501)),
}
_POPULATIONS = {
    "snapshot": "All snapshot occurrences",
    "included": "Included occurrences",
    "train": "Included training occurrences",
    "validation": "Included validation occurrences",
    "pilot": "Pilot occurrences",
}


def _canonical(value: object) -> bytes:
    return json.dumps(
        value, sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False
    ).encode("utf-8")


def _digest(value: object) -> str:
    return hashlib.sha256(_canonical(value)).hexdigest()


def _definitions(input_kind: str) -> dict:
    return {
        "population_unit": "Source-path occurrences; populations overlap and are not additive.",
        "unique_images": "Distinct source SHA256 values; context only, not metric denominators.",
        "geometry_basis": (
            "EXIF-oriented source-display dimensions before QA thumbnail scaling."
            if input_kind == "groups"
            else "EXIF-oriented published-image dimensions before QA thumbnail scaling."
        ),
        "caption_basis": "Effective snapshot caption after the existing whitespace normalization.",
        "caption_characters": "Python Unicode code points, not bytes, graphemes or model tokens.",
        "caption_words": (
            "Nonempty whitespace-separated words using Python str.split(); not tokens."
        ),
        "known_empty": (
            "Observed normalized empty text contributes zero; it is not a valid training caption."
        ),
        "bins": "Fixed half-open intervals [lower, upper); null upper is unbounded.",
        "median": (
            "Middle sorted value, or arithmetic mean of the two middle values for even counts."
        ),
        "p95": "Nearest rank: the ceil(0.95 * available)th sorted value, using one-based ranks.",
        "numeric_range": (
            "Integer measurements must be within 0..9007199254740991; ratios and medians use "
            "finite binary64 numbers. Positive geometry ratios must not underflow to zero."
        ),
        "examples": (
            "Up to five smallest and largest descriptive examples, not statistical defects; "
            "ties use source_path then image_id ascending."
        ),
    }


def caption_observation(text: object, origin: str) -> dict:
    """Measure an already normalized candidate without accepting it for training."""
    if text is None:
        state = "unavailable"
    elif not isinstance(text, str) or "\0" in text:
        state = "invalid"
    else:
        state = "available" if text else "known_empty"
    known = state in {"available", "known_empty"}
    return {
        "state": state,
        "origin": origin,
        "characters": len(text) if known else None,
        "words": len(text.split()) if known else None,
    }


def _measurement_entries(entries: list[dict]) -> list[dict]:
    if not isinstance(entries, list):
        raise ValueError("QA distribution entries must be a list")
    result, ids, paths = [], set(), set()
    for entry in entries:
        try:
            identifier, path, sha = entry["id"], entry["source_path"], entry["sha256"]
            if (
                not isinstance(identifier, str)
                or not isinstance(path, str)
                or not path
                or not isinstance(sha, str)
                or not _SHA256.fullmatch(sha)
                or identifier != hashlib.sha256(f"0\0{path}\0{sha}".encode()).hexdigest()
                or identifier in ids
                or path in paths
                or entry["decision"] not in {"include", "exclude", "unreviewed"}
                or entry["split"] not in {"train", "validation", "unassigned"}
                or type(entry["pilot"]) is not bool
            ):
                raise ValueError("QA distribution entry identity or membership is invalid")
            observation = entry["caption_observation"]
            if (
                not isinstance(observation, dict)
                or set(observation) != {"state", "origin", "characters", "words"}
                or observation["state"]
                not in {"available", "known_empty", "unavailable", "invalid"}
                or observation["origin"] not in {"override", "sidecar", "draft", "missing"}
                or not isinstance(entry["caption"], str)
            ):
                raise ValueError("QA caption observation is invalid")
            state = observation["state"]
            if state in {"available", "known_empty"}:
                if _canonical(observation) != _canonical(
                    caption_observation(entry["caption"], observation["origin"])
                ) or entry["caption"] != " ".join(entry["caption"].split()):
                    raise ValueError("QA caption observation contradicts its saved caption")
            elif (
                observation["characters"] is not None
                or observation["words"] is not None
                or entry["caption"] != ""
            ):
                raise ValueError("Unavailable QA caption measurements must not imply zero")
            ids.add(identifier)
            paths.add(path)
            result.append(
                {
                    key: entry[key]
                    for key in (
                        "id",
                        "source_path",
                        "sha256",
                        "decision",
                        "split",
                        "pilot",
                        "width",
                        "height",
                        "caption",
                        "caption_observation",
                    )
                }
            )
        except (KeyError, TypeError) as exc:
            raise ValueError("Invalid QA distribution entry") from exc
    return sorted(result, key=lambda row: (row["source_path"], row["id"]))


def _value(entry: dict, metric: str) -> tuple[str, int | float | None]:
    if metric.startswith("caption_"):
        observation = entry["caption_observation"]
        state = observation["state"]
        if state in {"available", "known_empty"}:
            return "available", observation[metric.removeprefix("caption_")]
        return state, None
    width, height = entry["width"], entry["height"]
    if any(
        value is not None and (type(value) is not int or value <= 0) for value in (width, height)
    ):
        return "invalid", None
    if width is None or height is None:
        return "unavailable", None
    try:
        value = {
            "short_side": lambda: min(width, height),
            "long_side": lambda: max(width, height),
            "pixel_area": lambda: width * height,
            "aspect_ratio": lambda: width / height,
        }[metric]()
        if (
            type(value) is int
            and value > MAX_EXACT_INTEGER
            or type(value) is float
            and (not math.isfinite(value) or value <= 0)
        ):
            return "invalid", None
        return "available", value
    except OverflowError:
        return "invalid", None


def _bins(metric: str) -> list[dict]:
    edges = _METRICS[metric][1]
    return [
        {
            "lower": lower,
            "upper": edges[index + 1] if index + 1 < len(edges) else None,
            "label": (
                f"[{lower}, {edges[index + 1]})" if index + 1 < len(edges) else f"[{lower}, +inf)"
            ),
            "count": 0,
        }
        for index, lower in enumerate(edges)
    ]


def _median(values: list[int | float]) -> int | float | None:
    if not values:
        return None
    middle = len(values) // 2
    if len(values) % 2:
        return values[middle]
    lower, upper = values[middle - 1], values[middle]
    combined = lower + upper
    # Use the conventional arithmetic midpoint, including subnormal rounding.
    # Only the overflow case needs the equivalent difference-based expression.
    return combined / 2 if math.isfinite(combined) else lower + (upper - lower) / 2


def _metric(entries: list[dict], name: str) -> dict:
    bins, measured = _bins(name), []
    result = {
        "unit": _METRICS[name][0],
        "total": len(entries),
        "available": 0,
        "unavailable": 0,
        "invalid": 0,
        "known_empty": 0,
    }
    for entry in entries:
        state, value = _value(entry, name)
        result[state] += 1
        if state != "available":
            continue
        result["known_empty"] += int(
            name.startswith("caption_") and entry["caption_observation"]["state"] == "known_empty"
        )
        measured.append(
            {
                "image_id": entry["id"],
                "source_path": entry["source_path"],
                "sha256": entry["sha256"],
                "value": value,
            }
        )
        for bucket in bins:
            if value >= bucket["lower"] and (bucket["upper"] is None or value < bucket["upper"]):
                bucket["count"] += 1
                break
    ordered = sorted(measured, key=lambda row: (row["value"], row["source_path"], row["image_id"]))
    values = [row["value"] for row in ordered]
    result["statistics"] = {
        "min": values[0] if values else None,
        "median": _median(values),
        "p95": values[(95 * len(values) + 99) // 100 - 1] if values else None,
        "max": values[-1] if values else None,
    }
    result["bins"] = bins
    result["examples"] = {
        "smallest": ordered[:EXAMPLE_LIMIT],
        "largest": sorted(
            measured, key=lambda row: (-row["value"], row["source_path"], row["image_id"])
        )[:EXAMPLE_LIMIT],
    }
    return result


def _measurement_identity(entries: list[dict]) -> str:
    # Bind observed states/values, rather than serializing invalid raw dimensions
    # (which may include non-finite numbers). The enclosing QA manifest separately
    # binds the complete saved entries, including caption text and raw dimensions.
    return _digest(
        [
            {
                **{
                    key: row[key]
                    for key in (
                        "id",
                        "source_path",
                        "sha256",
                        "decision",
                        "split",
                        "pilot",
                        "caption_observation",
                    )
                },
                "measurements": {
                    metric: {"state": (value := _value(row, metric))[0], "value": value[1]}
                    for metric in _METRICS
                },
            }
            for row in entries
        ]
    )


def build_distributions(
    entries: list[dict], *, input_kind: str, input_run_id: str, input_run_sha256: str
) -> dict:
    """Measure saved occurrences only; never read a source, model or input snapshot."""
    if (
        not isinstance(input_kind, str)
        or input_kind not in {"groups", "export"}
        or not isinstance(input_run_id, str)
        or not input_run_id
        or not isinstance(input_run_sha256, str)
        or not _SHA256.fullmatch(input_run_sha256)
    ):
        raise ValueError("Invalid QA distribution input identity")
    entries = _measurement_entries(entries)
    populations = {}
    for name, label in _POPULATIONS.items():
        members = [
            entry
            for entry in entries
            if name == "snapshot"
            or name == "included"
            and entry["decision"] == "include"
            or name in {"train", "validation"}
            and entry["decision"] == "include"
            and entry["split"] == name
            or name == "pilot"
            and entry["pilot"]
        ]
        populations[name] = {
            "label": label,
            "images": len(members),
            "unique_images": len({entry["sha256"] for entry in members}),
            "membership_sha256": _digest(
                [{key: row[key] for key in ("id", "source_path", "sha256")} for row in members]
            ),
            "metrics": {metric: _metric(members, metric) for metric in _METRICS},
        }
    return {
        "schema_version": SCHEMA_VERSION,
        "input": {"kind": input_kind, "run_id": input_run_id, "run_sha256": input_run_sha256},
        "entry_measurements_sha256": _measurement_identity(entries),
        "definitions": _definitions(input_kind),
        "example_limit": EXAMPLE_LIMIT,
        "populations": populations,
    }


def verify_distributions(meta: dict, entries: list[dict], recorded: object) -> None:
    """Validate supported recorded measurements without upgrading historical/future data."""
    if (
        not isinstance(recorded, dict)
        or type(recorded.get("schema_version")) is not int
        or recorded["schema_version"] < 1
    ):
        raise ValueError("Invalid QA distribution schema")
    if recorded["schema_version"] != SCHEMA_VERSION:
        return  # Future schemas remain explicit unsupported data for the renderer.
    try:
        expected = build_distributions(
            entries,
            input_kind=meta["input_kind"],
            input_run_id=meta["input_run_id"],
            input_run_sha256=meta["input_run_sha256"],
        )
        if _canonical(recorded) != _canonical(expected):
            raise ValueError("QA distributions contradict their saved entries or input identity")
    except (KeyError, TypeError, OverflowError) as exc:
        raise ValueError("Invalid QA distribution metadata") from exc
