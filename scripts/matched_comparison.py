"""Compare a checkpoint with a saved Trainime column at strength 1.0."""

import argparse
import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path

from PIL import Image

if __package__:
    from . import compare_sdxl as engine
else:
    import compare_sdxl as engine


def _column(record, weights, levels, *, required):
    for index, row in enumerate(record["rows"]):
        if row.get("lora_sha256") == weights["lora_sha256"] and row["step"] == weights["step"]:
            return 1 + index * len(levels) + levels.index(1.0), row.get("label")
        if row.get("weights") and Path(row["weights"]).resolve() == Path(weights["weights"]):
            raise ValueError(
                "A saved checkpoint's SHA-256 or step has changed. Choose another grid."
            )
    if required:
        raise ValueError("No saved baseline matches this checkpoint's SHA-256 and training step.")
    return None, None


def _prepare(path, model, rows, prompt_number=None, seed=None):
    source = json.loads(path.read_text(encoding="utf-8"))
    if Path(source["model"]).resolve(strict=True) != model:
        raise ValueError("The saved grid and training run use different base models.")
    levels = engine.strengths(source["strengths"])
    if 1.0 not in levels:
        raise ValueError("Choose a grid with the baseline at strength 1.0.")
    baseline, baseline_label = _column(source, rows[0], levels, required=True)
    candidate, candidate_label = _column(source, rows[1], levels, required=False)
    stride = 1 + len(levels) * len(source["rows"])
    settings = engine.validate({**source["settings"], "strength": 1.0})
    del settings["strength"]
    if source["scheduler"] != settings["sampler"]:
        raise ValueError("The saved sampler and scheduler disagree.")
    prompts = source.get("prompts", [settings["prompt"]])
    seeds = source.get("seeds", [settings["seed"]])
    if engine.grid_axes(prompts, seeds, stride - 1) != (prompts, seeds) or (
        prompts[0],
        seeds[0],
    ) != (settings["prompt"], settings["seed"]):
        raise ValueError("The saved prompt or seed list disagrees with the grid settings.")

    record = {k: source[k] for k in ("title", "prompt_labels") if k in source}
    if prompt_number is not None:
        if not 1 <= prompt_number <= len(prompts):
            raise ValueError(f"Choose a prompt number from 1 to {len(prompts)}.")
        prompts = [prompts[prompt_number - 1]]
        labels = source.get("prompt_labels", [])
        record["prompt_labels"] = [
            labels[prompt_number - 1] if prompt_number <= len(labels) else f"Prompt {prompt_number}"
        ]
    if seed is not None:
        if seed not in seeds:
            raise ValueError(f"Seed {seed} is not in the saved test.")
        seeds = [seed]
    engine.grid_axes(prompts, seeds, 2)
    settings.update(prompt=prompts[0], seed=seeds[0])

    # Preserve the two source columns by index, even if the original grid contains
    # multiple strengths or identically numbered checkpoints from different runs.
    names = list(engine.grid_files(source))
    dimensions = tuple(map(int, settings["size"].split(" × ")))
    controls = []
    for index, (prompt, original_seed) in enumerate(engine.grid_cases(source)):
        if prompt not in prompts or original_seed not in seeds:
            continue
        offset = index * stride
        files = [path.parent / names[offset + i] for i in (0, baseline, candidate) if i is not None]
        for file in files:
            with Image.open(file) as image:
                if image.size != dimensions or image.format != "PNG":
                    raise ValueError(f"Wrong format or size for saved grid image {file.name}")
                image.verify()
        controls.append(files)

    # The source's picks and review notes refer to columns that may no longer exist.
    left, right = (dict(row) for row in rows)
    if baseline_label:
        left["label"] = baseline_label
    if candidate_label:
        right["label"] = candidate_label
    record.update(
        settings=settings,
        model=str(model),
        scheduler=settings["sampler"],
        strengths=[1.0],
        prompts=prompts,
        seeds=seeds,
        rows=[left, right],
        control_source=[str(path.parent)],
    )
    return record, controls


def _existing(run, record, available):
    """Reopen a completed comparison or reuse matching rows from narrower or wider tests."""
    wanted = set(engine.grid_cases(record))
    dimensions = tuple(map(int, record["settings"]["size"].split(" × ")))
    for path in sorted((run / "grids").glob("*/settings.json"), reverse=True):
        try:
            saved = json.loads(path.read_text(encoding="utf-8"))
            keys = ("model", "scheduler", "strengths")
            if any(saved.get(key) != record[key] for key in keys):
                continue
            # A checkpoint sweep may have tested this exact candidate together
            # with several siblings. Reuse only its column and the matching case.
            column, _ = _column(saved, record["rows"][1], saved["strengths"], required=False)
            if column is None:
                continue
            stride = 1 + len(saved["rows"]) * len(saved["strengths"])
            if not (path.parent / "grid.png").is_file():
                continue
            cases = engine.grid_cases(saved)
            settings = dict(record["settings"], prompt=cases[0][0], seed=cases[0][1])
            if settings != saved["settings"]:
                continue
            exact = all(saved.get(key) == value for key, value in record.items())
            for i, name in enumerate(engine.grid_files(saved)):
                case = cases[i // stride]
                candidate = i % stride == column and case in wanted
                if not exact and not candidate:
                    continue
                file = path.parent / name
                with Image.open(file) as image:
                    if image.size != dimensions or image.format != "PNG":
                        raise ValueError("Invalid cached image")
                    image.verify()
                if candidate:
                    available.setdefault(case, file)
            if exact:
                return path.parent
        except (AttributeError, IndexError, KeyError, OSError, SyntaxError, TypeError, ValueError):
            continue
    return None


def compare(run, baseline, candidate, grids, *, prompt_number=None, seed=None, dry_run=False):
    """Validate every control before loading the GPU, then generate missing cells only."""
    run, baseline, candidate = (Path(p).resolve(strict=True) for p in (run, baseline, candidate))
    plan = json.loads((run / "training.json").read_text(encoding="utf-8"))["config"]
    model = Path(plan["process"][0]["model"]["name_or_path"]).resolve(strict=True)
    if not model.is_file() or model.suffix.lower() != ".safetensors":
        raise ValueError("Select a local SDXL checkpoint.")
    if engine.weight_run(run, candidate) != run:
        raise ValueError("The candidate must belong to the selected training run.")
    rows, _ = engine.plan_grid(run, [baseline, candidate], [1.0])
    rows.sort(key=lambda row: Path(row["weights"]) != baseline)
    for row in rows:
        with Path(row["weights"]).open("rb") as stream:
            row["lora_sha256"] = hashlib.file_digest(stream, "sha256").hexdigest()
    if rows[0]["lora_sha256"] == rows[1]["lora_sha256"]:
        raise ValueError("Choose a candidate different from the baseline.")
    paths = dict.fromkeys(Path(p).resolve(strict=True) for p in grids)
    if not paths:
        raise ValueError("Select a saved grid.")
    jobs = [_prepare(path, model, rows, prompt_number, seed) for path in paths]
    settings = jobs[0][0]["settings"]
    available = {}
    completed = {}
    for record, controls in jobs:
        if record["settings"] != dict(
            settings, prompt=record["settings"]["prompt"], seed=record["settings"]["seed"]
        ):
            raise ValueError(
                "Use the same sampler, size, steps, base-only steps, CFG and negative prompt."
            )
        cached = _existing(run, record, available)
        if cached:
            completed[record["control_source"][0]] = cached
            continue
        for case, files in zip(engine.grid_cases(record), controls, strict=True):
            if len(files) == 3:
                available[case] = files[2]
    cases = {case for record, _ in jobs for case in engine.grid_cases(record)}
    total = len(cases - available.keys())
    reused = sum(len(controls) * 3 for _, controls in jobs) - total
    renders = "render" if total == 1 else "renders"
    engine.progress(f"{reused} images reusable. {total} new {renders} needed.", 1)
    if dry_run:
        return []
    if total:
        pipe, render = engine.load_renderer(model, settings, total)
        engine.install_adapter(pipe, candidate)
        if not settings.get("pose_steps"):
            engine.activate(pipe, 1.0)

    saved = []
    generated = {}
    for record, controls in jobs:
        if cached := completed.get(record["control_source"][0]):
            saved.append(cached)
            continue
        images = []
        for case, files in zip(engine.grid_cases(record), controls, strict=True):
            for file in files[:2]:
                with Image.open(file) as image:
                    images.append(image.convert("RGB"))
            if case in available:
                with Image.open(available[case]) as image:
                    result = image.convert("RGB")
            else:
                if case not in generated:
                    index = len(generated)
                    label = f"{index + 1}/{total} · Step {rows[1]['step']:,} · Seed {case[1]}"
                    if settings.get("pose_steps"):
                        generated[case] = engine.render_adapter(
                            pipe, render, settings, 1.0, label, index, case
                        )
                    else:
                        generated[case] = render(label, index, case)
                result = generated[case]
            if result.tobytes() == images[-2].tobytes():
                raise RuntimeError(
                    "The candidate matched the base exactly. Check the selected LoRA."
                )
            images.append(result)
        engine.progress("Saving matched comparison", 14 + 82 * len(generated) // max(total, 1))
        record["created"] = datetime.now(UTC).isoformat()
        saved.append(engine.save_grid(run, record, images))
    return saved


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run", type=Path)
    parser.add_argument("--baseline", type=Path, required=True)
    parser.add_argument("--candidate", type=Path, required=True)
    parser.add_argument(
        "--grid", type=Path, action="append", required=True, help="Saved settings.json"
    )
    parser.add_argument("--ticket", type=Path)
    parser.add_argument("--prompt-number", type=int, help="Use one saved prompt, numbered from 1")
    parser.add_argument("--seed", type=int, help="Use one seed from the saved test")
    parser.add_argument(
        "--dry-run", action="store_true", help="Check saved controls without rendering"
    )
    args = parser.parse_args()
    engine.ticket = args.ticket
    try:
        results = compare(
            args.run,
            args.baseline,
            args.candidate,
            args.grid,
            prompt_number=args.prompt_number,
            seed=args.seed,
            dry_run=args.dry_run,
        )
        message = "Controls checked" if args.dry_run else "Comparison saved"
        print(
            json.dumps(
                dict(
                    result=results[-1] if results else None,
                    results=results,
                    message=message,
                    percent=100,
                ),
                default=str,
            ),
            flush=True,
        )
    except InterruptedError:
        print(json.dumps({"cancelled": True}), flush=True)
    except Exception as error:
        print(json.dumps({"error": str(error) or type(error).__name__}), flush=True)
        raise SystemExit(1) from error
