"""Base-install-compatible generated CF15 fixtures; no inference or model download."""

import hashlib
import json
from pathlib import Path
from uuid import uuid4

from PIL import Image, ImageDraw

from image_dataset_train.atomic_json import atomic_json
from image_dataset_train.captions import CAPTION_VERSION, rules_identity
from image_dataset_train.config import (
    CaptionConfig,
    Config,
    ExportConfig,
    ValidationConfig,
    config_values,
)
from image_dataset_train.exporting import export_dataset
from image_dataset_train.implementation import implementation_identity
from image_dataset_train.model_bundle import fingerprint
from image_dataset_train.reviews import publish_groups, review_image, review_pair, review_status
from image_dataset_train.runs import run_scan
from image_dataset_train.similarity import propose_similar


def generated_caption_metadata(*, rules=None, threshold=0.35):
    """A syntactically valid invented record, explicitly not inference evidence."""
    rules = rules or CaptionConfig()
    model = {
        "schema_version": 1,
        "family": "wd-v3",
        "model": "generated-test-model",
        "repo": "generated/fixture-model",
        "revision": "a" * 40,
        "files": {"model.onnx": "b" * 64, "selected_tags.csv": "c" * 64},
        "label_count": 1,
    }
    model["artifact_id"] = fingerprint({key: model[key] for key in ("repo", "revision", "files")})
    runtime = {
        "onnxruntime": "generated-ort",
        "numpy": "generated-numpy",
        "pillow": "generated-pillow",
        "python": "generated-python",
        "machine": "generated-machine",
        "providers": ["CPUExecutionProvider"],
        "provider_options": {"CPUExecutionProvider": {}},
    }
    metadata = {
        "model": model,
        "runtime": runtime,
        "preprocessing": "generated-preprocessing-v1",
        "requested_device": "cpu",
        "provider_fallback": None,
        "batch_size": 1,
        "caption_version": CAPTION_VERSION,
        "caption_rules": config_values(rules),
        "default_general_threshold": threshold,
        "caption_rules_sha256": rules_identity(rules, threshold),
    }
    metadata["cache_namespace"] = fingerprint(
        {
            "artifact_id": model["artifact_id"],
            "preprocessing": metadata["preprocessing"],
            "runtime": runtime,
        }
    )
    return metadata


def make_caption_run(config, groups, *, metadata=None, rules=None, threshold=0.35):
    group = json.loads((groups / "run.json").read_bytes())
    directory = config.runs / ("generated-caption-" + uuid4().hex)
    directory.mkdir()
    members = [
        member
        for line in (groups / "groups.jsonl").read_bytes().splitlines()
        for member in json.loads(line)["members"]
    ]
    rows = [
        {
            "source_path": member["source_path"],
            "sha256": member["sha256"],
            "decision": "tagged",
            "caption": "generated draft",
        }
        for member in members
    ]
    raw = "".join(json.dumps(row, sort_keys=True) + "\n" for row in rows).encode()
    (directory / "manifest.jsonl").write_bytes(raw)
    value = {
        "schema_version": 1,
        "stage": "tagging",
        "status": "completed",
        "run_id": directory.name,
        "source": group["source"],
        "inventory_manifest_sha256": group["inventory_manifest_sha256"],
        "manifest_sha256": hashlib.sha256(raw).hexdigest(),
        "metrics": {
            "implementation": implementation_identity(),
            "elapsed_seconds": 0.0,
            "timing_scope": "generated_metadata_fixture",
            "payload_bytes": len(raw),
            "payload_files": 1,
        },
        **(
            generated_caption_metadata(rules=rules, threshold=threshold)
            if metadata is None
            else metadata
        ),
    }
    atomic_json(directory / "run.json", value)
    return directory


def make_comparison_fixture(root: Path):
    root.mkdir(parents=True, exist_ok=True)
    source = root / "source"
    source.mkdir()
    for index, name in enumerate(("a", "b", "c")):
        image = Image.new("RGB", (96, 128), "white")
        ImageDraw.Draw(image).rectangle((index * 6, 3, index * 6 + 4, 30), fill="black")
        image.save(source / (name + ".png"))
        (source / (name + ".txt")).write_text("same effective caption", encoding="utf-8")
    config = Config(
        source,
        root / "runs",
        ValidationConfig(),
        reviews=root / "reviews",
        exports=root / "exports",
        export=ExportConfig(validation_ratio=0.25),
    )
    inventory, _ = run_scan(config)
    similarity, _ = propose_similar(config, inventory, max_distance=64)
    for pair in review_status(config, similarity, limit=100)["pairs"]:
        review_pair(config, similarity, pair["pair_id"], "distinct", "Generated fixture")
    for name in ("a.png", "b.png", "c.png"):
        review_image(config, similarity, name, decision="include", reason="Generated fixture")
    groups, _ = publish_groups(config, similarity)
    captions = make_caption_run(config, groups)
    exported, _ = export_dataset(config, groups, captions_run=captions)
    return config, groups, captions, exported
