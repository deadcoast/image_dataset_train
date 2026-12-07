import hashlib
import io
import json
from copy import deepcopy
from pathlib import Path

import pytest
from PIL import Image
from test_exports import reviewed as reviewed

import image_dataset_train.qa as qa_module
from image_dataset_train.exporting import (
    _caption,
    _caption_candidate,
    _caption_from_candidate,
    _normalized_caption,
    export_dataset,
)
from image_dataset_train.inventory import file_sha256
from image_dataset_train.qa import create_qa, read_qa
from image_dataset_train.qa_distributions import (
    build_distributions,
    caption_observation,
    verify_distributions,
)

INPUT = {"input_kind": "groups", "input_run_id": "saved-groups", "input_run_sha256": "f" * 64}


def entry(path="a.png", *, width=128, height=256, caption="a cat", **kwargs):
    sha = kwargs.pop("sha256", hashlib.sha256(path.encode()).hexdigest())
    state = caption_observation(caption, "sidecar")
    return {
        "id": hashlib.sha256(f"0\0{path}\0{sha}".encode()).hexdigest(),
        "source_path": path,
        "sha256": sha,
        "decision": "include",
        "split": "train",
        "pilot": False,
        "width": width,
        "height": height,
        "caption": caption if state["state"] in {"available", "known_empty"} else "",
        "caption_observation": state,
        **kwargs,
    }


def metric(entries, name, population="snapshot"):
    return build_distributions(entries, **INPUT)["populations"][population]["metrics"][name]


def test_empty_populations_have_no_invented_measurements():
    report = build_distributions([], **INPUT)
    assert set(report["populations"]) == {"snapshot", "included", "train", "validation", "pilot"}
    for population in report["populations"].values():
        assert population["images"] == population["unique_images"] == 0
        for value in population["metrics"].values():
            assert [
                value[key]
                for key in ("total", "available", "unavailable", "invalid", "known_empty")
            ] == [0] * 5
            assert value["statistics"] == dict.fromkeys(("min", "median", "p95", "max"))
            assert value["examples"] == {"smallest": [], "largest": []}
            assert sum(bucket["count"] for bucket in value["bins"]) == 0


def test_populations_overlap_and_aliases_do_not_change_denominators():
    rows = [
        entry("a.png", pilot=True),
        entry("alias.png", sha256=hashlib.sha256(b"a.png").hexdigest(), split="validation"),
        entry("excluded.png", decision="exclude", split="train"),
        entry("pending.png", decision="unreviewed", split="validation", pilot=True),
    ]
    result = build_distributions(rows, **INPUT)
    assert {
        name: (value["images"], value["unique_images"])
        for name, value in result["populations"].items()
    } == {
        "snapshot": (4, 3),
        "included": (2, 1),
        "train": (1, 1),
        "validation": (1, 1),
        "pilot": (2, 2),
    }
    assert metric(rows, "short_side")["available"] == 4
    assert result == build_distributions(list(reversed(rows)), **INPUT)


@pytest.mark.parametrize("width,height", [(None, None), (None, 10), (10, None)])
def test_missing_geometry_is_not_zero_and_caption_is_independent(width, height):
    rows = [entry(width=width, height=height)]
    for name in ("short_side", "long_side", "pixel_area", "aspect_ratio"):
        value = metric(rows, name)
        assert value["unavailable"] == 1 and value["available"] == value["invalid"] == 0
        assert value["statistics"]["min"] is None
    assert metric(rows, "caption_words")["statistics"]["min"] == 2


@pytest.mark.parametrize(
    "width,height",
    [
        (True, 8),
        (8, False),
        (0, 8),
        (-1, 8),
        (1.5, 8),
        ("12", 8),
        ([], 8),
        (float("nan"), 8),
        (8, float("inf")),
        (None, -1),
    ],
)
def test_invalid_geometry_does_not_erase_valid_caption_measurements(width, height):
    report = build_distributions([entry(width=width, height=height)], **INPUT)
    values = report["populations"]["snapshot"]["metrics"]
    assert all(
        values[name]["invalid"] == 1
        for name in ("short_side", "long_side", "pixel_area", "aspect_ratio")
    )
    assert values["caption_words"]["available"] == 1
    json.dumps(report, allow_nan=False)


@pytest.mark.parametrize(
    "width,height,valid",
    [
        (2**27, 2**27, {"short_side", "long_side", "aspect_ratio"}),
        (2**54, 1, {"short_side", "aspect_ratio"}),
        (10**400, 1, {"short_side"}),
        (1, 10**400, {"short_side"}),
    ],
)
def test_derived_numeric_limits_apply_to_each_metric(width, height, valid):
    values = build_distributions([entry(width=width, height=height)], **INPUT)["populations"][
        "snapshot"
    ]["metrics"]
    for name in ("short_side", "long_side", "pixel_area", "aspect_ratio"):
        assert values[name]["available"] == int(name in valid)
        assert values[name]["invalid"] == int(name not in valid)


@pytest.mark.parametrize(
    "name,dimensions,expected",
    [
        (
            "short_side",
            [(1, 10000), (63, 10000), (64, 10000), (256, 10000), (4096, 10000)],
            [2, 1, 1, 0, 0, 0, 0, 1],
        ),
        ("long_side", [(1, 255), (1, 256), (1, 1024), (1, 16384)], [1, 1, 0, 1, 0, 0, 0, 1]),
        ("pixel_area", [(1, 65535), (1, 65536), (1024, 1024), (8192, 8192)], [1, 1, 0, 1, 0, 0, 1]),
        ("aspect_ratio", [(1, 4), (1, 2), (1, 1), (3, 2), (2, 1), (3, 1)], [1, 1, 1, 1, 1, 1]),
    ],
)
def test_geometry_bins_are_fixed_and_half_open(name, dimensions, expected):
    result = metric(
        [entry(f"{index}.png", width=w, height=h) for index, (w, h) in enumerate(dimensions)], name
    )
    assert [bucket["count"] for bucket in result["bins"]] == expected
    assert result["bins"][-1]["upper"] is None
    assert sum(expected) == result["available"]


@pytest.mark.parametrize(
    "name,lengths,expected",
    [
        (
            "caption_characters",
            [0, 1, 80, 81, 160, 161, 320, 321, 640, 641, 1000, 1001, 2000, 2001],
            [1, 2, 2, 2, 2, 2, 2, 1],
        ),
        (
            "caption_words",
            [0, 1, 10, 11, 25, 26, 50, 51, 100, 101, 200, 201, 500, 501],
            [1, 2, 2, 2, 2, 2, 2, 1],
        ),
    ],
)
def test_caption_bins_include_known_empty_and_long_tail(name, lengths, expected):
    rows = [
        entry(
            f"{index}.png",
            caption=("x" * n if name == "caption_characters" else " ".join(["x"] * n)),
        )
        for index, n in enumerate(lengths)
    ]
    result = metric(rows, name)
    assert [bucket["count"] for bucket in result["bins"]] == expected
    assert result["known_empty"] == 1


@pytest.mark.parametrize(
    "count,expected_median,expected_p95",
    [(1, 1, 1), (2, 1.5, 2), (3, 2, 3), (20, 10.5, 19), (21, 11, 20)],
)
def test_conventional_median_and_nearest_rank_p95(count, expected_median, expected_p95):
    rows = [entry(f"{n}.png", width=n, height=100) for n in range(1, count + 1)]
    assert metric(rows, "short_side")["statistics"] == {
        "min": 1,
        "median": expected_median,
        "p95": expected_p95,
        "max": count,
    }


def test_finite_extreme_ratios_do_not_overflow_even_median():
    rows = [entry("a.png", width=10**308, height=1), entry("b.png", width=10**308, height=1)]
    result = metric(rows, "aspect_ratio")
    assert result["statistics"] == {"min": 1e308, "median": 1e308, "p95": 1e308, "max": 1e308}
    json.dumps(result, allow_nan=False)


def test_subnormal_even_median_uses_conventional_midpoint_rounding():
    rows = [entry("a.png", width=1, height=10**323), entry("b.png", width=1, height=2 * 10**323)]
    result = metric(rows, "aspect_ratio")
    assert result["statistics"] == {"min": 5e-324, "median": 1e-323, "p95": 1e-323, "max": 1e-323}


def test_preview_records_exif_dimensions_before_thumbnail_scaling():
    raw, preview = io.BytesIO(), io.BytesIO()
    image = Image.new("RGB", (960, 640), "white")
    exif = image.getexif()
    exif[274] = 6
    image.save(raw, format="JPEG", exif=exif)
    width, height = qa_module._preview(raw.getvalue(), preview, 1000000)
    assert (width, height) == (640, 960)
    with Image.open(preview) as thumbnail:
        assert thumbnail.size == (427, 640)
    rows = [entry(width=width, height=height)]
    assert metric(rows, "short_side")["statistics"]["min"] == 640
    assert metric(rows, "long_side")["statistics"]["min"] == 960


def test_unicode_counts_codepoints_not_graphemes_bytes_or_tokens():
    text = "猫 e\u0301 👩\u200d🔬"
    rows = [
        entry(caption=text),
        entry("empty.png", caption=""),
        entry("missing.png", caption=None),
        entry("invalid.png", caption="bad\0text"),
        entry("typed.png", caption=42),
    ]
    chars, words = metric(rows, "caption_characters"), metric(rows, "caption_words")
    assert chars["statistics"] == {"min": 0, "median": 4.0, "p95": 8, "max": 8}
    assert words["statistics"] == {"min": 0, "median": 1.5, "p95": 3, "max": 3}
    assert (chars["available"], chars["unavailable"], chars["invalid"], chars["known_empty"]) == (
        2,
        1,
        2,
        1,
    )


def test_examples_are_stable_exact_limited_and_reverse_value_only():
    rows = [entry(f"{name}.png", width=10, height=20) for name in "hgfedcba"]
    result = metric(rows, "short_side")
    for side in ("smallest", "largest"):
        examples = result["examples"][side]
        assert [row["source_path"] for row in examples] == [f"{name}.png" for name in "abcde"]
        assert all(set(row) == {"image_id", "source_path", "sha256", "value"} for row in examples)
    rows.append(entry("z.png", width=99, height=100))
    assert metric(rows, "short_side")["examples"]["largest"][0]["source_path"] == "z.png"


def test_inputs_outputs_are_detached_and_identity_changes_with_measurements():
    rows = [entry()]
    before = deepcopy(rows)
    result = build_distributions(rows, **INPUT)
    result["populations"]["snapshot"]["metrics"]["short_side"]["examples"]["smallest"][0][
        "value"
    ] = 1
    assert rows == before
    initial = build_distributions(rows, **INPUT)
    rows[0]["width"] = 127
    changed = build_distributions(rows, **INPUT)
    assert initial["entry_measurements_sha256"] != changed["entry_measurements_sha256"]
    assert (
        initial["populations"]["snapshot"]["membership_sha256"]
        == changed["populations"]["snapshot"]["membership_sha256"]
    )


@pytest.mark.parametrize(
    "change",
    ["duplicate", "id", "hash", "pilot", "caption_bool", "caption_count", "state", "empty_state"],
)
def test_malformed_saved_entry_observations_are_rejected(change):
    rows = [entry()]
    if change == "duplicate":
        rows.append(deepcopy(rows[0]))
    elif change == "id":
        rows[0]["id"] = "a" * 64
    elif change == "hash":
        rows[0]["sha256"] = "z" * 64
    elif change == "pilot":
        rows[0]["pilot"] = 0
    elif change == "caption_bool":
        rows[0]["caption_observation"]["words"] = True
    elif change == "caption_count":
        rows[0]["caption_observation"]["characters"] = 0
    elif change == "state":
        rows[0]["caption_observation"]["state"] = "unknown"
    else:
        rows[0]["caption_observation"]["state"] = "known_empty"
    with pytest.raises(ValueError):
        build_distributions(rows, **INPUT)


def _rewrite(report, metadata, data):
    (report / "summary.json").write_text(json.dumps(data["summary"]), encoding="utf-8")
    (report / "entries.jsonl").write_text(
        "".join(json.dumps(row) + "\n" for row in data["entries"]), encoding="utf-8"
    )
    for name in ("summary.json", "entries.jsonl"):
        metadata["files"][name] = file_sha256(report / name)
    (report / "run.json").write_text(json.dumps(metadata), encoding="utf-8")


@pytest.mark.parametrize(
    "change",
    [
        "count",
        "bool_count",
        "bin",
        "sample",
        "definition",
        "input_hash",
        "input_id",
        "geometry",
        "caption_state",
        "schema_bool",
    ],
)
def test_rehashed_summary_cannot_hide_contradictions(reviewed, change):
    config, groups, drafts = reviewed
    report, _ = create_qa(config, groups, captions_run=drafts)
    metadata, data = read_qa(report)
    dist = data["summary"]["distributions"]
    value = dist["populations"]["snapshot"]["metrics"]["short_side"]
    if change == "count":
        value["available"] += 1
    elif change == "bool_count":
        value["invalid"] = False
    elif change == "bin":
        value["bins"][0]["count"] += 1
    elif change == "sample":
        value["examples"]["smallest"][0]["sha256"] = "a" * 64
    elif change == "definition":
        dist["definitions"]["geometry_basis"] = "invented"
    elif change == "input_hash":
        metadata["input_run_sha256"] = "a" * 64
    elif change == "input_id":
        metadata["input_run_id"] = "different-run"
    elif change == "geometry":
        data["entries"][0]["width"] += 1
    elif change == "caption_state":
        data["entries"][0]["caption_observation"]["state"] = "invalid"
    else:
        dist["schema_version"] = True
    _rewrite(report, metadata, data)
    with pytest.raises(ValueError, match="QA|caption"):
        read_qa(report)


@pytest.mark.parametrize("kind", ["groups", "export"])
def test_saved_geometry_binding_and_source_offline_replay(reviewed, kind, monkeypatch):
    config, groups, drafts = reviewed
    selected = groups
    if kind == "export":
        selected, _ = export_dataset(config, groups, captions_run=drafts)
    report, summary = create_qa(config, selected, captions_run=drafts if kind == "groups" else None)
    metadata, data = read_qa(report)
    dist = summary["distributions"]
    assert dist["input"] == {
        "kind": kind,
        "run_id": json.loads((selected / "run.json").read_bytes())["run_id"],
        "run_sha256": file_sha256(selected / "run.json"),
    }
    assert dist["input"]["run_sha256"] == metadata["input_run_sha256"]
    assert ("source-display" if kind == "groups" else "published-image") in dist["definitions"][
        "geometry_basis"
    ]
    config.source.rename(config.source.with_name("offline-source"))
    selected.rename(selected.with_name("offline-input"))
    monkeypatch.setattr(
        qa_module, "_preview", lambda *a, **kw: pytest.fail("No image decoding on saved read")
    )
    assert read_qa(report)[1] == data


def test_historical_absence_and_future_schema_are_not_reconstructed(reviewed):
    config, groups, drafts = reviewed
    report, _ = create_qa(config, groups, captions_run=drafts)
    metadata, data = read_qa(report)
    data["summary"].pop("distributions")
    for row in data["entries"]:
        row.pop("caption_observation")
    _rewrite(report, metadata, data)
    assert "distributions" not in read_qa(report)[1]["summary"]
    future = {"schema_version": 99, "future": "opaque"}
    data["summary"]["distributions"] = future
    _rewrite(report, metadata, data)
    assert read_qa(report)[1]["summary"]["distributions"] == future


@pytest.mark.parametrize("target", ["run", "groups", "caption_run", "caption_manifest"])
def test_input_drift_during_qa_never_publishes_wrong_identity(reviewed, monkeypatch, target):
    config, groups, drafts = reviewed
    selected = {
        "run": groups / "run.json",
        "groups": groups / "groups.jsonl",
        "caption_run": drafts / "run.json",
        "caption_manifest": drafts / "manifest.jsonl",
    }[target]
    original_preview = qa_module._preview
    changed = False

    def change(*args, **kwargs):
        nonlocal changed
        result = original_preview(*args, **kwargs)
        if not changed:
            selected.write_bytes(selected.read_bytes() + b"\n")
            changed = True
        return result

    monkeypatch.setattr(qa_module, "_preview", change)
    before = {p.name for p in config.runs.iterdir()}
    with pytest.raises(ValueError, match="QA input changed"):
        create_qa(config, groups, captions_run=drafts)
    assert all(
        name.startswith(".pending-qa-") for name in {p.name for p in config.runs.iterdir()} - before
    )


def test_qa_observations_use_existing_captured_reads_and_decodes(reviewed, monkeypatch):
    config, groups, drafts = reviewed
    reads, decodes = [], []
    original_source, original_preview = qa_module._source_bytes, qa_module._preview

    def read(root, relative, digest, limit):
        reads.append(relative)
        return original_source(root, relative, digest, limit)

    def preview(raw, destination, limit):
        decodes.append(destination)
        return original_preview(raw, destination, limit)

    monkeypatch.setattr(qa_module, "_source_bytes", read)
    monkeypatch.setattr(qa_module, "_preview", preview)
    report, _ = create_qa(config, groups, captions_run=drafts)
    entries = read_qa(report)[1]["entries"]
    assert len(decodes) == len(entries) == 5
    assert sorted(reads) == ["a.png", "a.txt", "alias.png", "alias.txt", "b.png", "c.png", "e.png"]
    assert {row["source_path"]: row["caption_observation"]["state"] for row in entries} == {
        "a.png": "available",
        "alias.png": "available",
        "b.png": "available",
        "c.png": "available",
        "e.png": "unavailable",
    }


@pytest.mark.parametrize(
    "raw,state",
    [
        (b" \n\t", "known_empty"),
        (b"\xef\xbb\xbf", "known_empty"),
        (b"bad\0text", "invalid"),
        (b"\xff", "invalid"),
        ("猫\nword".encode(), "available"),
    ],
)
def test_raw_caption_observation_preserves_training_validation(reviewed, monkeypatch, raw, state):
    config, groups, drafts = reviewed
    original_source = qa_module._source_bytes

    def read(root, relative, digest, limit):
        return raw if relative == "a.txt" else original_source(root, relative, digest, limit)

    monkeypatch.setattr(qa_module, "_source_bytes", read)
    report, _ = create_qa(config, groups, captions_run=drafts)
    row = next(row for row in read_qa(report)[1]["entries"] if row["source_path"] == "a.png")
    assert row["caption_observation"]["state"] == state
    if state == "available":
        assert row["caption"] == "猫 word"
    else:
        assert row["caption"] == "" and "caption_missing" in row["findings"]
        assert row["caption_observation"]["characters"] == (0 if state == "known_empty" else None)


def test_caption_candidate_extraction_preserves_precedence_normalization_and_error():
    member = {
        "source_path": "a.png",
        "sha256": "a" * 64,
        "sidecar_path": "a.txt",
        "sidecar_sha256": "b" * 64,
        "caption_override": " override\ncaption ",
    }
    drafts = {("a.png", "a" * 64): {"caption": "draft caption"}}
    assert _caption(member, b"sidecar caption", drafts) == (
        "override caption",
        {"kind": "override", "rule_version": None},
    )
    member.pop("caption_override")
    candidate, provenance = _caption_candidate(member, b"\xef\xbb\xbf sidecar\ncaption ", drafts)
    assert _caption_from_candidate(member, candidate, provenance) == _caption(
        member, b"\xef\xbb\xbf sidecar\ncaption ", drafts
    )
    assert _normalized_caption(candidate) == "sidecar caption"
    assert _caption(member, None, drafts)[0] == "draft caption"
    with pytest.raises(ValueError, match="Missing or empty caption for a.png; save an override."):
        _caption(member, b" \n", drafts)


def test_pure_verifier_has_no_external_read_dependency(monkeypatch):
    rows = [entry()]
    saved = build_distributions(rows, **INPUT)
    monkeypatch.setattr(
        Path,
        "open",
        lambda *args, **kwargs: pytest.fail("Pure distribution validation opened a file"),
    )
    verify_distributions(INPUT, rows, saved)
