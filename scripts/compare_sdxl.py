"""Local SDXL comparison worker. Runs in the trainer environment, outside the UI."""

import base64
import hashlib
import io
import json
import math
import os
import re
import sys
import traceback
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

SIZES = ("832 × 1216", "1024 × 1024", "1216 × 832", "768 × 1024", "1024 × 768")
SAMPLERS = ("Euler a", "Euler")
ticket = None


def saved_step(weights):
    """Read the trainer's step from the header without loading weights into memory."""
    with weights.open("rb") as stream:
        size = int.from_bytes(stream.read(8), "little")
        if not 0 < size <= 16 * 1024 * 1024:
            raise ValueError("Invalid weights header")
        header = json.loads(stream.read(size))
        info = json.loads(header.pop("__metadata__")["training_info"])
        if (
            max(item["data_offsets"][1] for item in header.values())
            != weights.stat().st_size - size - 8
        ):
            raise ValueError("Incomplete weights")
        return int(info["step"])


def defaults(trigger):
    portrait = (
        "masterpiece, best quality, anime illustration, mature adult woman, age 32, solo, "
        "head and shoulders portrait, fully clothed, emerald green turtleneck sweater, "
        "warm smile, looking at viewer, sunlit bookshop, warm afternoon light"
    )
    return {
        "prompt": f"{trigger}, {portrait}" if trigger else portrait,
        "negative_prompt": (
            "lowres, worst quality, low quality, blurry, bad anatomy, bad hands, "
            "extra limbs, missing limbs, extra fingers, multiple views, text, watermark"
        ),
        "sampler": "Euler a",
        "size": SIZES[0],
        "seed": 42,
        "steps": 28,
        "guidance": 5.5,
        "strength": 0.8,
    }


def validate(options):
    result = {}
    result["sampler"] = options.get("sampler", "Euler")
    if result["sampler"] not in SAMPLERS:
        raise ValueError("Choose Euler or Euler a.")
    for key in ("prompt", "negative_prompt"):
        result[key] = options[key].strip()
    if not result["prompt"]:
        raise ValueError("Enter a prompt for the comparison.")
    if options["size"] not in SIZES:
        raise ValueError("Select a supported image size.")
    result["size"] = options["size"]
    for key, cast, low, high in (
        ("seed", int, 0, 4294967295),
        ("steps", int, 1, 100),
        ("guidance", float, 1, 20),
        ("strength", float, 0.01, 2),
    ):
        try:
            value = cast(str(options[key]))
            if not math.isfinite(value) or not low <= value <= high:
                raise ValueError
        except ValueError:
            raise ValueError(f"Set {key} between {low} and {high}.") from None
        result[key] = value
    return result


def progress(message, percent):
    if ticket is not None and not ticket.is_file():
        raise InterruptedError("Generation cancelled.")
    print(json.dumps({"message": message, "percent": percent}), flush=True)


def load_renderer(model, settings, count):
    os.environ.update(HF_HUB_OFFLINE="1", HF_HUB_DISABLE_TELEMETRY="1", TRANSFORMERS_OFFLINE="1")
    progress("Starting local inference", 2)
    import torch
    from diffusers import (
        EulerAncestralDiscreteScheduler,
        EulerDiscreteScheduler,
        StableDiffusionXLPipeline,
    )
    from huggingface_hub.constants import HF_HUB_CACHE

    if not torch.cuda.is_available():
        raise RuntimeError("CUDA is unavailable in this AI Toolkit environment.")
    cache = Path(HF_HUB_CACHE) / "models--stabilityai--stable-diffusion-xl-base-1.0"
    revision = (cache / "refs/main").read_text().strip() if (cache / "refs/main").is_file() else ""
    config = cache / "snapshots" / revision
    if not (config / "model_index.json").is_file():
        raise FileNotFoundError(f"Missing SDXL configuration and tokenizers in {cache}.")
    progress("Loading the SDXL base model", 6)
    pipe = StableDiffusionXLPipeline.from_single_file(
        str(model), config=str(config), local_files_only=True, torch_dtype=torch.float16
    )
    scheduler = (
        EulerAncestralDiscreteScheduler
        if settings["sampler"] == "Euler a"
        else EulerDiscreteScheduler
    )
    extra = {"timestep_spacing": "linspace"} if settings["sampler"] == "Euler a" else {}
    pipe.scheduler = scheduler.from_config(
        pipe.scheduler.config, prediction_type="epsilon", **extra
    )
    pipe.set_progress_bar_config(disable=True)
    pipe.to("cuda")
    width, height = map(int, settings["size"].split(" × "))
    steps = settings["steps"]
    shape = (
        1,
        pipe.unet.config.in_channels,
        height // pipe.vae_scale_factor,
        width // pipe.vae_scale_factor,
    )

    def render(label, number, case=None):
        start = 14 + 82 * number // count
        progress(label, start)
        prompt, seed = case or (settings["prompt"], settings["seed"])
        # Restart the complete noise sequence per cell. Euler a also consumes noise at each step.
        generator = torch.Generator(device="cpu").manual_seed(seed)
        noise = torch.randn(shape, generator=generator, dtype=torch.float32).to(
            device="cuda", dtype=pipe.unet.dtype
        )

        def update(pipeline, index, timestep, values):
            progress(
                f"{label}  ·  {index + 1} / {steps}",
                14 + 82 * (number * steps + index + 1) // (steps * count),
            )
            return values

        return pipe(
            prompt=prompt,
            negative_prompt=settings["negative_prompt"],
            width=width,
            height=height,
            guidance_scale=settings["guidance"],
            num_inference_steps=steps,
            latents=noise,
            generator=generator,
            callback_on_step_end=update,
        ).images[0]

    return pipe, render


def install_adapter(pipe, weights):
    pipe.load_lora_weights(
        str(weights.parent),
        weight_name=weights.name,
        adapter_name="comparison",
        local_files_only=True,
        use_safetensors=True,
    )


def activate(pipe, strength):
    pipe.set_adapters("comparison", adapter_weights=strength)
    if pipe.get_active_adapters() != ["comparison"]:
        raise RuntimeError("Expected exactly one active LoRA.")


def generate(model, weights, settings):
    pipe, render = load_renderer(model, settings, 2)
    before = render("Without LoRA", 0)
    progress("Applying LoRA", 55)
    install_adapter(pipe, weights)
    activate(pipe, settings["strength"])
    after = render("With LoRA", 1)
    if before.tobytes() == after.tobytes():
        raise RuntimeError("Both images were identical. Check the selected LoRA and strength.")
    return before, after


def strengths(values):
    if isinstance(values, str):
        values = values.replace(",", " ").split()
    try:
        levels = [float(value) for value in values]
    except (TypeError, ValueError):
        raise ValueError("Enter strengths separated by spaces or commas.") from None
    if not levels or any(not 0.01 <= value <= 2 for value in levels):
        raise ValueError("Use strengths from 0.01 to 2. The base is included automatically.")
    if len(set(levels)) != len(levels):
        raise ValueError("Each strength must be different.")
    return levels


def run_label(folder):
    folder = Path(folder)
    try:
        meta = json.loads((folder / "training.json").read_text(encoding="utf-8")).get("meta", {})
        if meta.get("display_name"):
            return str(meta["display_name"])
        # Names generated by the folder launcher end with the local start time.
        match = re.fullmatch(r"(.+)-(\d{8}-\d{6})", folder.name)
        if match and meta.get("preset"):
            stamp = datetime.strptime(match[2], "%Y%m%d-%H%M%S")
            return f"{match[1]}  ·  {stamp:%b %d, %H:%M}"
        return folder.name
    except (OSError, ValueError, TypeError, AttributeError):
        return folder.name


def weight_run(run, weights):
    """Accept this run or a sibling trained against the same base checkpoint."""
    run = run.resolve()
    if weights.suffix.lower() != ".safetensors" or not weights.is_file():
        raise ValueError("Choose a saved .safetensors LoRA.")
    if weights.is_relative_to(run / "weights"):
        return run
    if weights.is_relative_to(run.parent):
        parts = weights.relative_to(run.parent).parts
        if len(parts) >= 3 and parts[1] == "weights":
            sibling = run.parent / parts[0]

            def base(folder):
                config = json.loads((folder / "training.json").read_text(encoding="utf-8"))[
                    "config"
                ]
                return Path(config["process"][0]["model"]["name_or_path"]).resolve()

            if (sibling / "training.json").is_file() and base(sibling) == base(run):
                return sibling
    raise ValueError("Select a LoRA from this training run or another run using the same base.")


def plan_grid(run, paths, levels):
    levels = strengths(levels)
    if not paths or len(paths) * len(levels) > 64:
        raise ValueError("Select checkpoints and strengths for 1–64 combinations.")
    rows = []
    folders = []
    for path in paths:
        weights = Path(path).resolve(strict=True)
        folders.append(weight_run(run, weights))
        rows.append({"step": saved_step(weights), "weights": str(weights)})
    if len({(folder, row["step"]) for folder, row in zip(folders, rows, strict=True)}) != len(rows):
        raise ValueError("Select one checkpoint per training step in each run.")
    if len(set(folders)) > 1 or folders[0] != run.resolve():
        meta = json.loads((run / "training.json").read_text(encoding="utf-8")).get("meta", {})
        for folder, entry in zip(folders, rows, strict=True):
            entry["label"] = run_label(folder)
            if folder.name == meta.get("compare_to"):
                entry["label"] = meta.get("compare_to_label") or entry["label"]
            entry["run"] = folder.name
        return sorted(
            rows,
            key=lambda item: (item["run"] != meta.get("compare_to"), item["run"], item["step"]),
        ), levels
    return sorted(rows, key=lambda row: row["step"]), levels


def grid_axes(prompts, seeds, variants):
    if isinstance(prompts, str):
        prompts = prompts.splitlines()
    prompts = [p.strip() for p in prompts if p.strip()]
    if isinstance(seeds, str):
        seeds = seeds.replace(",", " ").split()
    try:
        seeds = [int(str(s)) for s in seeds]
        if any(not 0 <= s <= 4294967295 for s in seeds):
            raise ValueError
    except (TypeError, ValueError):
        raise ValueError("Enter whole-number seeds from 0 to 4294967295.") from None
    if not prompts or not seeds:
        raise ValueError("Enter at least one prompt and seed.")
    if len(set(prompts)) != len(prompts) or len(set(seeds)) != len(seeds):
        raise ValueError("Remove duplicate prompts or seeds.")
    count = len(prompts) * len(seeds) * variants
    if not 1 <= count <= 64:
        raise ValueError(f"{count} LoRA images selected. Reduce the grid to 1–64 before rendering.")
    return prompts, seeds


def grid_cases(record):
    settings = record["settings"]
    return [
        (p, s)
        for p in record.get("prompts", [settings["prompt"]])
        for s in record.get("seeds", [settings["seed"]])
    ]


def grid_files(record):
    cases = grid_cases(record)
    for i, (_, seed) in enumerate(cases):
        prefix = "" if len(cases) == 1 else f"p{i // len(record['seeds']) + 1:02}-seed-{int(seed)}-"
        yield prefix + "base.png"
        for number, row in enumerate(record["rows"], 1):
            column = f"run-{number:02}-" if "run" in row else ""
            for strength in record["strengths"]:
                yield prefix + column + f"step-{int(row['step'])}-weight-{float(strength)}.png"


def save_grid(run, record, images):
    if __package__:
        from .grid_sheet import sheet
    else:
        from grid_sheet import sheet
    folder = run / "grids" / f"{datetime.now(UTC):%Y%m%dT%H%M%SZ}-{uuid4().hex[:8]}"
    folder.mkdir(parents=True)
    for name, image in zip(grid_files(record), images, strict=True):
        image.save(folder / name)
    sheet(record, images).save(folder / "grid.png")
    draft = folder / "settings.tmp"
    draft.write_text(json.dumps(record, indent=2, ensure_ascii=False), encoding="utf-8")
    draft.rename(folder / "settings.json")
    return folder


def grid(run, request):
    rows, levels = plan_grid(run, request["checkpoints"], request["strengths"])
    options = request["settings"]
    prompts, seeds = grid_axes(
        request.get("prompts", [options["prompt"]]),
        request.get("seeds", [options["seed"]]),
        len(rows) * len(levels),
    )
    settings = validate({**options, "prompt": prompts[0], "seed": seeds[0], "strength": 1})
    del settings["strength"]
    model = Path(request["model"]).resolve(strict=True)
    if not model.is_file() or model.suffix.lower() != ".safetensors":
        raise ValueError("Select a local SDXL .safetensors checkpoint.")
    per_case = len(rows) * len(levels) + 1
    total = per_case * len(prompts) * len(seeds)
    images = []
    record = {
        "model": str(model),
        "settings": settings,
        "scheduler": settings["sampler"],
        "rows": rows,
        "strengths": levels,
    }
    if total > per_case:
        record.update(prompts=prompts, seeds=seeds)
    if request.get("title"):
        record["title"] = str(request["title"])
    if request.get("prompt_labels") and len(request["prompt_labels"]) == len(prompts):
        record["prompt_labels"] = list(request["prompt_labels"])

    def accept(image):
        offset = len(images) % per_case
        if offset and image.tobytes() == images[-offset].tobytes():
            raise RuntimeError("A cell matched the base exactly. Check the selected LoRA.")
        if request.get("stream") or not request.get("save", True):
            buffer = io.BytesIO()
            image.save(buffer, "PNG")
            print(
                json.dumps(
                    {
                        "grid_cell": len(images),
                        "png": base64.b64encode(buffer.getvalue()).decode("ascii"),
                    }
                ),
                flush=True,
            )
        images.append(image)

    for row in rows:
        with Path(row["weights"]).open("rb") as stream:
            row["lora_sha256"] = hashlib.file_digest(stream, "sha256").hexdigest()
    pipe, render = load_renderer(model, settings, total)
    for case in grid_cases(record):
        if images:
            pipe.unload_lora_weights()
        accept(render(f"{len(images) + 1}/{total}  ·  Base", len(images), case))
        for index, row in enumerate(rows):
            progress(f"Loading step {row['step']:,}", 14 + 82 * len(images) // total)
            if index:
                pipe.unload_lora_weights()
            install_adapter(pipe, Path(row["weights"]))
            for value in levels:
                activate(pipe, value)
                label = f"{len(images) + 1}/{total}  ·  {row['step']} × {value:g}"
                accept(render(label, len(images), case))
    progress("Finishing grid", 98)
    record["created"] = datetime.now(UTC).isoformat()
    result = {"grid": record}
    if request.get("save", True):
        result["result"] = str(save_grid(run, record, images))
    return result


def compare(run, request):
    if "checkpoints" in request:
        return grid(run, request)
    settings = validate(request["settings"])
    model = Path(request["model"]).resolve(strict=True)
    weights = Path(request["weights"]).resolve(strict=True)
    weight_run(run, weights)
    if any(not p.is_file() or p.suffix.lower() != ".safetensors" for p in (model, weights)):
        raise ValueError("Select local .safetensors files for the model and LoRA.")
    before, after = generate(model, weights, settings)
    progress("Finishing both originals", 98)
    with weights.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    record = {
        "created": datetime.now(UTC).isoformat(),
        "model": str(model),
        "weights": str(weights),
        "lora_sha256": digest,
        "scheduler": settings["sampler"],
        "settings": settings,
    }
    if not request.get("save", True):
        previews = []
        for image in (before, after):
            buffer = io.BytesIO()
            image.save(buffer, "PNG")
            previews.append(base64.b64encode(buffer.getvalue()).decode("ascii"))
        return {"preview": previews, "record": record}
    return {"result": str(save_pair(run, record, before, after))}


def save_pair(run, record, before, after):
    now = datetime.now(UTC)
    folder = run / "comparisons" / f"{now:%Y%m%dT%H%M%SZ}-{uuid4().hex[:8]}"
    folder.mkdir(parents=True)
    before.save(folder / "without.png")
    after.save(folder / "with.png")
    # Publish the history entry only once both files exist.
    draft = folder / "settings.tmp"
    draft.write_text(json.dumps(record, indent=2, ensure_ascii=False), encoding="utf-8")
    draft.rename(folder / "settings.json")
    return folder


if __name__ == "__main__":
    try:
        request = json.load(sys.stdin.buffer)
        if "ticket" in request:
            ticket = Path(request["ticket"])
        print(json.dumps(compare(Path(sys.argv[1]).resolve(strict=True), request)), flush=True)
    except InterruptedError:
        print(json.dumps({"cancelled": True}), flush=True)
    except Exception as error:
        traceback.print_exc()
        print(json.dumps({"error": str(error) or type(error).__name__}), flush=True)
        raise SystemExit(1) from error
