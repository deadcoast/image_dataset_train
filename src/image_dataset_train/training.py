"""Train an SDXL epsilon LoRA with the user's local AI Toolkit environment."""

from __future__ import annotations

import hashlib
import io
import json
import os
import re
import subprocess
import tomllib
from datetime import UTC, datetime
from pathlib import Path

from PIL import Image

from image_dataset_train.atomic_json import atomic_json
from image_dataset_train.config import ExportConfig
from image_dataset_train.diagnostics import app_home
from image_dataset_train.exporting import _checked, _rows, verified_export_metadata
from image_dataset_train.preparation import default_workspace, preparation_config, prepare_directory
from image_dataset_train.training_pairs import (
    apply_review,
    prepare_pairs,
    read_pairs,
    scene_warning,
    stage_curated,
    trigger_word,
    weight_backdrops,
)
from image_dataset_train.training_progress import TrainingStopped, report, review, watch
from image_dataset_train.training_refine import refine_pairs
from image_dataset_train.training_scenes import default_scenes


def _export(args, output=None) -> Path:
    if args.run is not None:
        if args.workspace or args.captions:
            raise ValueError("--workspace and --captions apply only when preparing a source folder")
        return args.run.expanduser().resolve(strict=True)
    workspace = args.workspace or default_workspace(args.source)
    print(f"Preparation workspace: {workspace}", flush=True)
    captions = args.captions or "model"
    if args.preset and not args.captions:
        from image_dataset_train.inventory import IMAGE_EXTENSIONS, _walk

        if all(
            p.with_suffix(".txt").is_file()
            for p in _walk(args.source)
            if p.suffix.lower() in IMAGE_EXTENSIONS
        ):
            captions = "existing"
    result = prepare_directory(
        preparation_config(args.source, workspace),
        workspace,
        captions=captions,
        new=bool(args.preset and not args.workspace),
        progress=(lambda msg: report(output, "Preparing", msg)) if output else None,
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
                "resolution": [min(768, resolution)]
                if args.quick
                else ([768, 1024] if resolution == 1024 else [resolution]),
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
    if args.preset == "curated":
        if not args.source:
            raise ValueError("Use --preset curated with the folder containing selection.json.")
        if args.workspace or args.captions:
            raise ValueError("Curated pairs are already prepared. Omit --workspace and --captions.")
    if args.from_checkpoint and not args.refine_run:
        raise ValueError("--from-checkpoint needs --refine-run from the same training run.")
    if args.quick:
        args.steps = min(args.steps, 750)
        if not args.preset and not args.refine_run:
            args.preset = "character"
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
    managed = bool(args.preset or args.review_before_training or args.refine_run)
    if args.refine_run and args.preset:
        raise ValueError("Refining reuses the previous preset. Omit --preset and --character.")
    if args.preset and any(
        output.is_relative_to(folder.expanduser().resolve())
        for folder in (args.source, args.run)
        if folder
    ):
        raise ValueError("Choose an output outside the source or export.")
    if args.preset:
        output.mkdir(parents=True)
        message = (
            "Checking selected images and captions against selection.json."
            if args.preset == "curated"
            else "Checking your images and captions for quality and duplicates."
        )
        report(output, "Preparing", message)
    try:
        return _run(args, model, output, python, toolkit, managed)
    except TrainingStopped:
        report(output, "Stopped", "Stopped. Completed checkpoints are still available.")
        return 130
    except Exception as error:
        if managed and output.is_dir():
            report(output, "Failed", str(error)[-450:])
        raise


def _prepare_export(args, output, managed):
    export = _export(args, output if args.preset else None)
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
    manifest = _checked(export, "manifest.jsonl", files["manifest.jsonl"])
    if not args.preset:
        output.mkdir(parents=True)
    _stage_pairs(export, output / "images", manifest)
    metadata = dict(
        source=source, export=str(export), held_out=counts["split_images"].get("validation", 0)
    )
    if managed:
        report(output, "Preparing", "Balancing views and fitting captions to the model.")
        rows = [r for r in _rows(manifest) if r["split"] == "train"]
        clean = args.preset not in (None, "keep")
        if clean and not args.trigger:
            args.trigger = trigger_word(rows, args.name)
        metadata.update(prepare_pairs(output, rows, args.preset if clean else None, args.trigger))
    return export, settings, metadata, train


def _starting_weights(previous, path, model):
    """Only continue from a complete LoRA saved with this training setup."""
    previous = previous.resolve(strict=True)
    config = json.loads((previous / "training.json").read_text(encoding="utf-8"))["config"]
    task = config["process"][0]
    network = task.get("network", {})
    if (
        Path(task["model"]["name_or_path"]).resolve() != model
        or network.get("type") != "lora"
        or network.get("linear") != 16
        or network.get("linear_alpha") != 16
    ):
        raise ValueError("Use the original base model and a rank 16 Trainime LoRA.")
    path = path.expanduser().resolve(strict=True)
    if path.parent != previous / "weights" / config["name"] or path.suffix != ".safetensors":
        raise ValueError("Select a checkpoint from the run you are refining.")
    with path.open("rb") as stream:
        size = int.from_bytes(stream.read(8), "little")
        if not 0 < size <= 16 * 1024 * 1024:
            raise ValueError("Invalid checkpoint header.")
        try:
            header = json.loads(stream.read(size))
            step = int(json.loads(header.pop("__metadata__")["training_info"])["step"])
            end = max(t["data_offsets"][1] for t in header.values())
        except (ValueError, TypeError, KeyError, AttributeError, IndexError) as error:
            raise ValueError("Cannot read the checkpoint's training step.") from error
        if step <= 0 or end <= 0 or end + 8 + size != path.stat().st_size:
            raise ValueError("Incomplete checkpoint.")
        stream.seek(0)
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    return path, step, digest


def _run(args, model, output, python, toolkit, managed):
    previous = {}
    if args.from_checkpoint:
        parent, step, digest = _starting_weights(args.refine_run, args.from_checkpoint, model)
    if args.refine_run:
        export, settings, metadata, pairs = refine_pairs(args, output)
        previous = {
            item["file_name"]: item["text"] for item in pairs if not item.get("added_reference")
        }
        train = sum(not item["crop"] for item in pairs)
    elif args.preset == "curated":
        export = args.source.expanduser().resolve(strict=True)
        args.trigger, pairs = stage_curated(export, output, args.trigger)
        settings = ExportConfig(validation_ratio=0)
        metadata = dict(
            source=str(export),
            preset="curated",
            held_out=0,
            traits=[],
            warning=scene_warning(pairs),
        )
        train = len(pairs)
    else:
        export, settings, metadata, train = _prepare_export(args, output, managed)
    validation = metadata["held_out"]
    held_out = (
        f"{validation} reserved for validation."
        if validation is not None
        else "Previous validation count unavailable."
    )
    env = dict(os.environ, PYTHONUTF8="1", HF_HUB_DISABLE_TELEMETRY="1")
    env.pop("PYTHONPATH", None)
    if args.offline:
        env["HF_HUB_OFFLINE"] = "1"
    if managed:
        clean = args.preset not in (None, "keep")

        def fit_captions():
            budget = Path(__file__).with_name("clip_budget.py")
            subprocess.run(
                [str(python), str(budget), str(output)], cwd=toolkit, env=env, check=True
            )

        if clean and not args.refine_run:
            fit_captions()
        if args.review_before_training:
            pairs = read_pairs(output)
            if args.preset == "curated" and not args.refine_run:
                previous = {p["file_name"]: p["text"] for p in pairs}
            review(output, pairs, metadata["warning"])
        kept = apply_review(output, args.trigger if clean and not args.refine_run else None)
        if (
            clean
            and args.review_before_training
            and any(previous.get(p["file_name"]) != p["text"] for p in kept)
        ):
            fit_captions()
            kept = read_pairs(output)
        metadata["warning"] = scene_warning(kept)
        metadata["crops"] = sum(bool(p["crop"]) for p in kept)
        metadata["originals"] = len(kept) - metadata["crops"]
        metadata["excluded"] = train - metadata["originals"]
        train = len(kept)
        report(
            output,
            "Preparing",
            f"{metadata['originals']} originals and {metadata['crops']} crops. "
            f"{held_out} {metadata['warning']}",
        )
    config = _training_config(args, model, output, settings)
    if managed:
        config["meta"] = metadata
        task = config["config"]["process"][0]
        if args.from_checkpoint:
            # Review can stay open for a long time. Toolkit silently starts from
            # scratch when the selected path no longer exists.
            if _starting_weights(args.refine_run, parent, model) != (parent, step, digest):
                raise ValueError("The selected checkpoint changed during review.")
            task["network"]["pretrained_lora_path"] = str(parent)
            task["train"]["lr"] = 0.00008
            metadata.update(parent_step=step, parent_sha256=digest)
        prior_data = {}
        if args.refine_run:
            prior = json.loads((export / "training.json").read_text(encoding="utf-8"))
            prior_data = prior["config"]["process"][0]["datasets"][0]
            for key in ("flip_x", "caption_dropout_rate"):
                if key in prior_data:
                    task["datasets"][0][key] = prior_data[key]
        if args.preset in ("character", "curated") or any(
            p.get("head_attenuation_end") for p in kept
        ):
            metadata["background_masks"] = weight_backdrops(output, kept)
            if metadata["background_masks"]:
                task["datasets"][0].update(
                    mask_path=str(output / "masks"),
                    mask_min_value=prior_data.get("mask_min_value", 0.25),
                )
        scenes = default_scenes(output, args.preset, args.trigger)
        metadata["prompt_labels"] = list(scenes)
        every = min(250, max(1, args.steps // (3 if args.quick else 4)))
        metadata["quick"] = args.quick
        task["save"]["save_every"] = every
        task["train"].update(disable_sampling=False, skip_first_sample=True)
        task["sample"] = dict(
            sampler="euler_a",
            sample_every=every,
            seed=137,
            walk_seed=False,
            width=832,
            height=1216,
            sample_steps=28,
            guidance_scale=5.5,
            neg="lowres, worst quality, blurry, bad anatomy, text, watermark",
            prompts=list(scenes.values()),
        )
    job = output / "training.json"
    job.write_text(json.dumps(config, indent=2), encoding="utf-8")
    weights = output / "weights" / args.name / f"{args.name}.safetensors"
    print(f"Training {train} pairs for {args.steps} steps from {export}")
    print(held_out)
    print(f"Training config: {job}\nLoRA destination: {weights}", flush=True)
    command = [str(python), "-u", "run.py", str(job)]
    if managed:
        report(
            output,
            "Training",
            f"Loading the model for {train} images. {metadata['warning']}",
            0,
            args.steps,
        )
        watch(output, command, toolkit, env, args.steps)
    elif subprocess.run(command, cwd=toolkit, env=env).returncode:
        raise RuntimeError(f"Trainer stopped. See {output}")
    if not weights.is_file() or not weights.stat().st_size:
        raise RuntimeError(f"Training stopped without a confirmed final LoRA. See {output}")
    print(f"Saved LoRA: {weights}")
    if managed:
        from image_dataset_train.preview_pick import suggest

        preview = Path(__file__).resolve().parents[2] / "scripts" / "training_preview.py"
        message = (
            "LoRA saved. Open View results to compare versions, or Export LoRA to save a copy."
        )
        if args.quick:
            report(output, "Preview", "Checking the existing training previews.")
            if candidate := suggest(output, None):
                atomic_json(output / "suggestion.json", candidate)
            message = (
                "Quick run complete. See Training previews or Compare with saved test. "
                "No extra grid rendered."
            )
        elif preview.is_file():
            report(output, "Preview", "Rendering matched examples for each checkpoint.")
            try:
                grid = watch(output, [str(python), "-u", str(preview), str(output)], toolkit, env)
                if not grid:
                    raise RuntimeError("Comparison was not saved.")
                if candidate := suggest(output, Path(grid)):
                    atomic_json(output / "suggestion.json", candidate)
            except (OSError, RuntimeError, ValueError) as error:
                message = f"LoRA saved. Preview needs attention. {error}"
        else:
            message = f"LoRA saved. See live samples beside the weights in {weights.parent}."
        report(output, "Complete", message, args.steps, args.steps)
    return 0
