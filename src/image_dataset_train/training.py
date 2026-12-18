"""Train an SDXL epsilon LoRA with the user's local AI Toolkit environment."""

from __future__ import annotations

import io
import json
import os
import re
import subprocess
import tomllib
from datetime import UTC, datetime
from pathlib import Path

from PIL import Image

from image_dataset_train.config import ExportConfig
from image_dataset_train.diagnostics import app_home
from image_dataset_train.exporting import _checked, _rows, verified_export_metadata
from image_dataset_train.preparation import default_workspace, preparation_config, prepare_directory


def _export(args) -> Path:
    if args.run is not None:
        if args.workspace or args.captions:
            raise ValueError("--workspace and --captions apply only when preparing a source folder")
        return args.run.expanduser().resolve(strict=True)
    workspace = args.workspace or default_workspace(args.source)
    print(f"Preparation workspace: {workspace}", flush=True)
    result = prepare_directory(
        preparation_config(args.source, workspace),
        workspace,
        captions=args.captions or "model",
        offline=args.offline,
    )
    if result["status"] != "completed":
        raise ValueError(f'Preparation needs attention. Inspect dataset status "{workspace}"')
    from image_dataset_train.preparation_cli import _remember_collection, _render_registration

    _remember_collection(result, result)
    _render_registration(result)
    return Path(result["outputs"]["export"]["path"])


def _stage_pairs(export: Path, images: Path, manifest: bytes) -> None:
    # Toolkit writes size and latent caches into its dataset. Give it private copies.
    images.mkdir()
    for row in _rows(manifest):
        if row["split"] != "train":
            continue
        raw = _checked(export, row["image_path"], row["image_sha256"])
        caption = _checked(export, row["caption_path"], row["caption_sha256"])
        target = images / Path(row["image_path"]).name
        if target.suffix.lower() == ".bmp":
            # AI Toolkit skips BMP files during discovery.
            with Image.open(io.BytesIO(raw)) as image:
                image.save(target.with_suffix(".png"))
        elif target.suffix.lower() in {".png", ".jpg", ".jpeg", ".webp"}:
            target.write_bytes(raw)
        else:
            raise ValueError(f"Unsupported training image: {target.name}")
        target.with_suffix(".txt").write_bytes(caption)


def _training_config(args, model: Path, output: Path, settings: ExportConfig) -> dict:
    resolution = settings.resolution
    process = {
        "type": "sd_trainer",
        "training_folder": str(output / "weights"),
        "device": "cuda:0",
        "network": {"type": "lora", "linear": 16, "linear_alpha": 16},
        "save": {"dtype": "float16", "save_every": 250, "max_step_saves_to_keep": 8},
        "datasets": [
            {
                "folder_path": str(output / "images"),
                "caption_ext": "txt",
                "caption_dropout_rate": 0.05,
                "shuffle_tokens": False,
                "cache_latents_to_disk": True,
                "resolution": [768, 1024] if resolution == 1024 else [resolution],
                "num_repeats": settings.repeats,
            }
        ],
        "train": {
            "batch_size": 1,
            "steps": args.steps,
            "gradient_accumulation": 1,
            "train_unet": True,
            "train_text_encoder": False,
            "gradient_checkpointing": True,
            "noise_scheduler": "ddpm",
            "optimizer": "adamw8bit",
            "lr": 0.0001,
            "dtype": "bf16",
            "disable_sampling": True,
            "skip_first_sample": True,
        },
        "model": {"name_or_path": str(model), "arch": "sdxl", "is_xl": True, "is_v_pred": False},
    }
    if args.trigger:
        process["trigger_word"] = args.trigger
    return {"job": "extension", "config": {"name": args.name, "process": [process]}}


def train_lora(args) -> int:
    if args.steps <= 0 or not re.fullmatch(r"[A-Za-z0-9_-]+", args.name):
        raise ValueError("Use positive --steps and a --name with letters, digits, _ or -")
    local = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData" / "Local"))
    toolkit = (
        (args.toolkit or local / "MIVIM/LoRA Pipeline/trainer/ai-toolkit").expanduser().resolve()
    )
    python = toolkit / ".venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    if not python.is_file() or not (toolkit / "run.py").is_file():
        raise ValueError("Use --toolkit to select an AI Toolkit folder with run.py and .venv")
    model = args.base_model.expanduser().resolve()
    if not model.is_file() or model.suffix.lower() != ".safetensors":
        raise ValueError(f"Select a local SDXL epsilon .safetensors checkpoint: {model}")
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%S%fZ")
    output = (
        (args.output or app_home() / "training" / f"{args.name}-{stamp}").expanduser().resolve()
    )
    if output.exists():
        raise ValueError(f"Choose a new --output folder to preserve the existing run: {output}")
    export = _export(args)
    meta, counts = verified_export_metadata(export)
    train = counts["split_images"].get("train", 0)
    if not train:
        raise ValueError("The export has no training pairs")
    source = meta.get("source")
    if not isinstance(source, str) or not source:
        raise ValueError("Missing export source path")
    if output.is_relative_to(export) or output.is_relative_to(Path(source).resolve()):
        raise ValueError("Training output must be outside the source and export")
    files = meta["files"]
    adapter = tomllib.loads(_checked(export, "train.toml", files["train.toml"]).decode())
    dataset = adapter["datasets"][0]
    settings = ExportConfig(
        resolution=dataset.get("resolution"), repeats=dataset["subsets"][0].get("num_repeats")
    )
    config = _training_config(args, model, output, settings)
    manifest = _checked(export, "manifest.jsonl", files["manifest.jsonl"])
    output.mkdir(parents=True)
    _stage_pairs(export, output / "images", manifest)
    job = output / "training.json"
    job.write_text(json.dumps(config, indent=2), encoding="utf-8")
    weights = output / "weights" / args.name / f"{args.name}.safetensors"
    print(f"Training {train} pairs for {args.steps} steps from {export}")
    print(f"Held out: {counts['split_images'].get('validation', 0)} pairs")
    print(f"Training config: {job}\nLoRA destination: {weights}", flush=True)
    env = dict(os.environ, PYTHONUTF8="1", HF_HUB_DISABLE_TELEMETRY="1")
    # Keep the trainer's Python imports independent of the calling app.
    env.pop("PYTHONPATH", None)
    if args.offline:
        env["HF_HUB_OFFLINE"] = "1"
    result = subprocess.run([str(python), "-u", "run.py", str(job)], cwd=toolkit, env=env)
    if result.returncode or not weights.is_file() or not weights.stat().st_size:
        raise RuntimeError(f"Training stopped without a confirmed final LoRA. See {output}")
    print(f"Saved LoRA: {weights}")
    return 0
