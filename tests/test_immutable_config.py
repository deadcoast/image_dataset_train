"""Validated settings keep their meaning despite caller and output mutations."""

from __future__ import annotations

import copy
import hashlib
import json
import operator
from dataclasses import FrozenInstanceError, replace
from pathlib import Path
from types import MappingProxyType

import numpy as np
import pytest
from test_preparation import collection as collection

from image_dataset_train.captions import CAPTION_VERSION, caption_record, rules_identity
from image_dataset_train.config import (
    CaptionConfig,
    Config,
    ExportConfig,
    SubsetRule,
    TaggingConfig,
    ValidationConfig,
    config_values,
    load_config,
)
from image_dataset_train.dataset_catalog import query_catalog
from image_dataset_train.model_bundle import Label
from image_dataset_train.preparation import (
    _config,
    _digest,
    _settings,
    _write_config,
    prepare_directory,
    resume_preparation,
)
from image_dataset_train.saved_caption_rules import resolve_saved_caption_rules

# Captured from the preserved 0.26 implementation, before SC12 implementation.
# These literals are intentionally independent of the new serializer.
LEGACY_RULES = {
    "general_threshold": 0.4,
    "character_threshold": 0.8,
    "keep_characters": True,
    "uncertainty_margin": 0.125,
    "drop_tags": ["low_quality", "low_quality"],
    "tag_thresholds": {"猫": 0.625, "blue_hair": 0.25},
    "trigger": "Artist STYLE",
    "force_tags": ["hand drawn", "ink", "ink"],
    "subset_rules": [
        {
            "name": "portrait 猫",
            "all_tags": ["blue_hair", "blue_hair"],
            "any_tags": ["1girl", "solo"],
            "none_tags": ["low_quality"],
            "expect_tags": ["猫"],
        }
    ],
}
LEGACY_RULES_SHA256 = "dbe99b259bdc89521ee21d882f228b62131a2b2e9d3d84bf9c6be0e088b5bb83"
LEGACY_TOML_TAIL = """
min_short_side = 64
max_long_side = 2048
max_decode_pixels = 50000000
max_file_bytes = 268435456

[tagging]
model = "swinv2-v3"
device = "cpu"
batch_size = 2

[export]
validation_ratio = 0.25
seed = 27
resolution = 512
repeats = 2
split_strategy = "semantic"

[captions]
general_threshold = 0.4
character_threshold = 0.8
keep_characters = true
uncertainty_margin = 0.125
drop_tags = ["low_quality", "low_quality"]
trigger = "Artist STYLE"
force_tags = ["hand drawn", "ink", "ink"]

[captions.tag_thresholds]
"猫" = 0.625
"blue_hair" = 0.25

[[captions.subset_rules]]
name = "portrait 猫"
all_tags = ["blue_hair", "blue_hair"]
any_tags = ["1girl", "solo"]
none_tags = ["low_quality"]
expect_tags = ["猫"]
"""
TAG_FIELDS = ("all_tags", "any_tags", "none_tags", "expect_tags")
LABELS = [
    Label(0, "blue_hair", 0),
    Label(1, "1girl", 0),
    Label(2, "solo", 0),
    Label(3, "low_quality", 0),
    Label(4, "猫", 0),
    Label(5, "general", 9),
]


def inputs():
    values = copy.deepcopy(LEGACY_RULES)
    values["trigger"] = " Artist  STYLE "
    values["force_tags"][0] = " hand   drawn "
    values["subset_rules"][0]["name"] = " PORTraIT 猫 "
    return values


def configured(root: Path, rules: CaptionConfig) -> Config:
    return Config(
        source=root / "source 猫",
        runs=root / "runs",
        validation=ValidationConfig(min_short_side=64, max_long_side=2048),
        models=root / "models",
        scores=root / "scores",
        tagging=TaggingConfig(device="cpu", batch_size=2),
        captions=rules,
        reviews=root / "reviews",
        exports=root / "exports",
        export=ExportConfig(validation_ratio=0.25, seed=27, resolution=512, repeats=2),
    )


@pytest.mark.parametrize("nested_as_object", [False, True])
def test_input_aliases_cannot_change_validated_nested_rules(nested_as_object):
    raw = inputs()
    nested = raw["subset_rules"][0]
    arrays = [nested[field] for field in TAG_FIELDS]
    if nested_as_object:
        raw["subset_rules"][0] = SubsetRule(**nested)
    rules = CaptionConfig(**raw)
    raw["drop_tags"].append("new_tag")
    raw["tag_thresholds"]["blue_hair"] = False
    raw["force_tags"].clear()
    raw["subset_rules"].clear()
    nested["name"] = "changed"
    for values in arrays:
        values.append("unvalidated")
    assert config_values(rules) == LEGACY_RULES
    assert rules_identity(rules, 0.35) == LEGACY_RULES_SHA256


@pytest.mark.parametrize("field", TAG_FIELDS)
def test_each_nested_rule_array_rejects_direct_mutation(field):
    rules = CaptionConfig(**inputs())
    subset = rules.subset_rules[0]
    tags = getattr(subset, field)
    with pytest.raises(AttributeError):
        tags.append("new_tag")
    with pytest.raises(TypeError):
        operator.setitem(tags, 0, "new_tag")
    with pytest.raises(FrozenInstanceError):
        setattr(subset, field, ("new_tag",))
    assert config_values(rules) == LEGACY_RULES


@pytest.mark.parametrize("field", ["drop_tags", "force_tags", "subset_rules"])
def test_caption_collections_reject_direct_mutation(field):
    rules = CaptionConfig(**inputs())
    values = getattr(rules, field)
    with pytest.raises(AttributeError):
        values.clear()
    with pytest.raises(TypeError):
        operator.setitem(values, 0, "invalid")
    with pytest.raises(FrozenInstanceError):
        setattr(rules, field, ())
    assert rules_identity(rules, 0.35) == LEGACY_RULES_SHA256


@pytest.mark.parametrize("wrapped", [False, True])
def test_thresholds_copy_the_input_and_refuse_mutation(wrapped):
    source = {"blue_hair": 0.25}
    value = MappingProxyType(source) if wrapped else source
    rules = CaptionConfig(tag_thresholds=value)
    source["blue_hair"] = float("nan")
    source["new_tag"] = 1
    assert dict(rules.tag_thresholds) == {"blue_hair": 0.25}
    with pytest.raises(TypeError):
        operator.setitem(rules.tag_thresholds, "blue_hair", 0.9)
    with pytest.raises(TypeError):
        operator.delitem(rules.tag_thresholds, "blue_hair")
    with pytest.raises(AttributeError):
        rules.tag_thresholds.clear()


def test_serialization_returns_fresh_mutable_plain_values(tmp_path):
    config = configured(tmp_path, CaptionConfig(**inputs()))
    exported = config_values(config)
    assert exported["source"] == config.source and isinstance(exported["source"], Path)
    saved = exported["captions"]
    assert saved == LEGACY_RULES
    assert json.loads(json.dumps(saved, ensure_ascii=False)) == LEGACY_RULES
    saved["tag_thresholds"].clear()
    saved["drop_tags"].append("invalid")
    saved["force_tags"].reverse()
    saved["subset_rules"][0]["all_tags"].clear()
    saved["subset_rules"][0]["name"] = "changed"
    saved["subset_rules"].append({"name": "not validated"})
    exported["validation"]["min_short_side"] = -1
    assert config_values(config)["captions"] == LEGACY_RULES
    assert config.validation.min_short_side == 64
    assert rules_identity(config.captions, 0.35) == LEGACY_RULES_SHA256


def test_replacement_revalidates_without_reusing_mutable_inputs(tmp_path):
    config = configured(tmp_path, CaptionConfig(**inputs()))
    rules = replace(config.captions, character_threshold=0.9)
    replacement_tags = ["blue_hair", "猫"]
    subset = replace(rules.subset_rules[0], all_tags=replacement_tags)
    replacement_rules = [subset]
    changed = replace(config, captions=replace(rules, subset_rules=replacement_rules))
    replacement_tags.clear()
    replacement_rules.clear()
    assert changed.captions.character_threshold == 0.9
    assert changed.captions.subset_rules[0].all_tags == ("blue_hair", "猫")
    assert config_values(config.captions) == LEGACY_RULES
    assert replace(config) == config
    with pytest.raises(FrozenInstanceError):
        config.captions = changed.captions
    with pytest.raises(FrozenInstanceError):
        changed.captions.character_threshold = 1.1


@pytest.mark.parametrize("field", ["validation", "tagging", "captions", "export"])
@pytest.mark.parametrize("kind", ["serialized_mapping", "list", "none", "wrong_settings"])
def test_root_config_rejects_unvalidated_nested_values(tmp_path, field, kind):
    config = configured(tmp_path, CaptionConfig(**inputs()))
    before = config_values(config)
    choices = {
        "serialized_mapping": config_values(getattr(config, field)),
        "list": [],
        "none": None,
        "wrong_settings": CaptionConfig() if field == "validation" else ValidationConfig(),
    }
    invalid = choices[kind]
    arguments = {
        "source": config.source,
        "runs": config.runs,
        "validation": config.validation,
        "tagging": config.tagging,
        "captions": config.captions,
        "export": config.export,
    }
    arguments[field] = invalid
    with pytest.raises(ValueError, match=field):
        Config(**arguments)
    with pytest.raises(ValueError, match=field):
        replace(config, **{field: invalid})
    assert config_values(config) == before


@pytest.mark.parametrize(
    ("field", "changes"),
    [
        ("validation", {"min_short_side": 128}),
        ("tagging", {"batch_size": 8}),
        ("captions", {"trigger": "new trigger"}),
        ("export", {"repeats": 3}),
    ],
)
def test_root_config_accepts_separately_validated_replacements(tmp_path, field, changes):
    config = configured(tmp_path, CaptionConfig(**inputs()))
    before = config_values(config)
    child = replace(getattr(config, field), **changes)
    changed = replace(config, **{field: child})
    assert getattr(changed, field) is child and changed != config
    assert _config(_settings(changed)) == changed
    assert config_values(config) == before
    assert replace(changed) == changed


@pytest.mark.parametrize(
    "changes",
    [
        {"drop_tags": None},
        {"drop_tags": "blue_hair"},
        {"drop_tags": {"blue_hair"}},
        {"drop_tags": [False]},
        {"tag_thresholds": []},
        {"tag_thresholds": {"blue_hair": False}},
        {"tag_thresholds": {"blue_hair": float("nan")}},
        {"tag_thresholds": {"": 0.5}},
        {"force_tags": "phrase"},
        {"force_tags": [True]},
        {"force_tags": ["two, phrases"]},
        {"subset_rules": None},
        {"subset_rules": [None]},
        {"subset_rules": [{"all_tags": ["blue_hair"]}]},
        {"subset_rules": [{"name": "x", "all_tags": ["blue_hair"], "unknown": []}]},
        {"subset_rules": [{"name": "x", "all_tags": ["blue_hair"], "none_tags": ["blue_hair"]}]},
    ],
)
def test_changed_config_rejects_invalid_values_and_preserves_original(changes):
    rules = CaptionConfig(**inputs())
    with pytest.raises(ValueError):
        replace(rules, **changes)
    assert config_values(rules) == LEGACY_RULES


def test_rule_json_and_digest_match_the_026_contract():
    rules = CaptionConfig(**inputs())
    policy = {
        "version": "wd-caption-v2",
        "rules": LEGACY_RULES,
        "default_general_threshold": 0.35,
    }
    expected = json.dumps(policy, sort_keys=True, ensure_ascii=False).encode()
    assert hashlib.sha256(expected).hexdigest() == LEGACY_RULES_SHA256
    assert rules_identity(rules, 0.35) == LEGACY_RULES_SHA256
    assert config_values(rules) == LEGACY_RULES
    assert rules_identity(replace(rules, trigger="different"), 0.35) != LEGACY_RULES_SHA256
    assert rules_identity(rules, 0.5) != LEGACY_RULES_SHA256


def test_checkpoint_and_toml_preserve_legacy_values_order_and_identity(tmp_path):
    config = configured(tmp_path, CaptionConfig(**inputs()))
    saved = _settings(config)
    expected = {
        **{
            name: str((tmp_path / name).resolve())
            for name in ("runs", "models", "scores", "reviews", "exports")
        },
        "source": str((tmp_path / "source 猫").resolve()),
        "validation": {
            "min_short_side": 64,
            "max_long_side": 2048,
            "max_decode_pixels": 50_000_000,
            "max_file_bytes": 268_435_456,
        },
        "tagging": {"model": "swinv2-v3", "revision": None, "device": "cpu", "batch_size": 2},
        "captions": copy.deepcopy(LEGACY_RULES),
        "export": {
            "validation_ratio": 0.25,
            "seed": 27,
            "resolution": 512,
            "repeats": 2,
            "split_strategy": "semantic",
        },
    }
    assert saved == expected
    expected_digest = hashlib.sha256(
        json.dumps(expected, ensure_ascii=False, sort_keys=True).encode()
    ).hexdigest()
    assert _digest(saved) == expected_digest
    assert _config(json.loads(json.dumps(saved, ensure_ascii=False))) == config
    target = tmp_path / "configuration 猫.toml"
    _write_config(target, config)
    original = target.read_bytes()
    assert b"\r" not in original
    assert original.decode("utf-8").split("[validation]", 1)[1] == LEGACY_TOML_TAIL
    reloaded = load_config(target)
    assert reloaded == config and _settings(reloaded) == expected
    second = tmp_path / "second.toml"
    _write_config(second, reloaded)
    assert second.read_bytes() == original
    saved["captions"]["tag_thresholds"].clear()
    saved["captions"]["subset_rules"][0]["all_tags"].clear()
    assert _digest(_settings(config)) == expected_digest


def test_historical_saved_rules_resolve_without_current_shape_leaking():
    saved = {
        "caption_version": CAPTION_VERSION,
        "caption_rules": copy.deepcopy(LEGACY_RULES),
        "caption_rules_sha256": LEGACY_RULES_SHA256,
        "default_general_threshold": 0.35,
    }
    resolved = resolve_saved_caption_rules(saved, LABELS)
    assert config_values(resolved.rules) == LEGACY_RULES
    assert resolved.rules_sha256 == LEGACY_RULES_SHA256
    assert resolved.thresholds(LABELS[:5]) == {
        "blue_hair": 0.25,
        "1girl": 0.4,
        "solo": 0.4,
        "low_quality": 0.4,
        "猫": 0.625,
    }
    saved["caption_rules"]["subset_rules"][0]["all_tags"].clear()
    assert rules_identity(resolved.rules, 0.35) == LEGACY_RULES_SHA256


@pytest.mark.parametrize("field", ["drop_tags", "force_tags", "subset_rules", "all_tags"])
def test_saved_rule_reader_still_requires_persisted_array_shapes(field):
    value = copy.deepcopy(LEGACY_RULES)
    parent = value["subset_rules"][0] if field == "all_tags" else value
    parent[field] = tuple(parent[field])
    with pytest.raises(ValueError):
        resolve_saved_caption_rules(
            {
                "caption_version": CAPTION_VERSION,
                "caption_rules": value,
                "caption_rules_sha256": LEGACY_RULES_SHA256,
                "default_general_threshold": 0.35,
            },
            LABELS,
        )


def test_caption_result_and_trace_are_fresh_public_lists():
    rules = CaptionConfig(**inputs())
    scores = np.asarray([0.9, 0.9, 0.9, 0.1, 0.9, 0.9], dtype=np.float32)
    trace = {}
    result = caption_record(LABELS, scores, rules, 0.35, trace=trace)
    additions = result["caption_additions"]["force_tags"]
    assert additions == ["hand drawn", "ink", "ink"]
    assert result["subset_proposal"]["value"] == "portrait 猫"
    assert result["caption_rules_sha256"] == LEGACY_RULES_SHA256
    additions.clear()
    for field, key in (
        ("all_tags", "required"),
        ("any_tags", "required"),
        ("none_tags", "forbidden"),
        ("expect_tags", "expected"),
    ):
        values = trace["subset_rules"][0][field][key]
        assert isinstance(values, list)
        assert values == LEGACY_RULES["subset_rules"][0][field]
        values.clear()
    assert config_values(rules) == LEGACY_RULES
    fresh = caption_record(LABELS, scores, rules, 0.35)
    assert fresh["caption_additions"]["force_tags"] == ["hand drawn", "ink", "ink"]
    json.dumps(fresh, ensure_ascii=False)


def test_directory_job_and_export_keep_validated_settings_after_input_edits(collection):
    base, workspace = collection
    raw = inputs()
    config = replace(base, captions=CaptionConfig(**raw))
    expected_settings = _settings(config)
    expected_settings["captions"] = copy.deepcopy(LEGACY_RULES)
    expected_digest = hashlib.sha256(
        json.dumps(expected_settings, sort_keys=True, ensure_ascii=False).encode()
    ).hexdigest()
    original_sources = {p.name: p.read_bytes() for p in config.source.iterdir()}
    raw["drop_tags"].append("not_in_the_validated_rules")
    raw["tag_thresholds"].clear()
    raw["subset_rules"][0]["all_tags"].clear()
    prepared = prepare_directory(config, workspace, captions="existing", progress=lambda _: None)
    assert prepared["status"] == "completed" and prepared["human_accepted"] is False
    job = json.loads((Path(prepared["job"]) / "job.json").read_text(encoding="utf-8"))
    assert job["settings"] == expected_settings and job["settings_sha256"] == expected_digest
    assert load_config(Path(prepared["config"])) == config
    resumed = resume_preparation(workspace, progress=lambda _: None)
    assert resumed["outputs"] == prepared["outputs"]
    rows = query_catalog(Path(prepared["outputs"]["export"]["path"]))
    assert len(rows) == 3 and {row["caption"] for row in rows} == {
        "caption a",
        "caption b",
        "caption c",
    }
    assert {p.name: p.read_bytes() for p in config.source.iterdir()} == original_sources
