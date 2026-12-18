"""Render matched checkpoint previews in Trainime after a completed local training run."""

import json
import re
import sys
from pathlib import Path

if __package__:
    from . import compare_sdxl as engine
else:
    import compare_sdxl as engine


def checkpoints(run, name, goal):
    if not re.fullmatch(r"[A-Za-z0-9_-]+", name):
        raise ValueError("Invalid training name")
    folder = run / "weights" / name
    final = folder / f"{name}.safetensors"
    if engine.saved_step(final) != goal:
        raise ValueError("The final LoRA does not match the requested training steps.")
    earlier = {}
    for path in sorted(folder.glob(f"{name}_[0-9]*.safetensors")):
        step = engine.saved_step(path)
        if 0 < step < goal:
            earlier[step] = path
    return [earlier[step] for step in sorted(earlier)[-8:]] + [final]


def default_scenes(run, preset, trigger):
    # The rendering worker runs in the separate AI Toolkit environment.
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
    from image_dataset_train.training_scenes import default_scenes as shared_scenes

    return shared_scenes(run, preset, trigger)


def scenes(run, job, meta):
    trigger = (job.get("trigger_word") or "").strip()
    labels = meta.get("prompt_labels") or []
    configured = job.get("sample", {}).get("prompts") or []
    if isinstance(configured, str):
        configured = configured.splitlines()
    selected = {}
    for i, raw in enumerate(configured):
        # AI Toolkit permits per-sample flags. All comparisons share one set of render settings.
        text = re.split(r"\s+--[a-zA-Z]", raw, maxsplit=1)[0]
        text = text.replace("[trigger]", trigger).strip(" ,\t\r\n")
        if text and text not in selected:
            selected[text] = labels[i] if i < len(labels) else f"Scene {i + 1}"
    if not selected:
        defaults = default_scenes(run, meta.get("preset", "character"), trigger)
        return list(defaults.values()), list(defaults)
    return list(selected), list(selected.values())


def preview(run):
    plan = json.loads((run / "training.json").read_text(encoding="utf-8"))
    config = plan["config"]
    job = config["process"][0]
    paths = checkpoints(run, config["name"], job["train"]["steps"])
    prompts, labels = scenes(run, job, plan.get("meta", {}))
    settings = engine.defaults(job.get("trigger_word"))
    settings.update(prompt=prompts[0], seed=137, strength=1.0)
    engine.grid_axes(prompts, [settings["seed"]], len(paths))
    starter = {"prompts": prompts, "seeds": [settings["seed"]], "settings": settings}
    result = engine.grid(
        run,
        {
            **starter,
            "title": "Training preview" if len(prompts) > 1 else f"Preview · {labels[0]}",
            "prompt_labels": labels,
            "model": job["model"]["name_or_path"],
            "checkpoints": paths,
            "strengths": [settings["strength"]],
        },
    )
    try:
        with (run / "grids" / "starter.json").open("x", encoding="utf-8") as stream:
            json.dump(starter, stream, indent=2, ensure_ascii=False)
    except FileExistsError:
        pass  # Preserve the user's own prompt set on repeat previews.
    return result["result"]


if __name__ == "__main__":
    folder = preview(Path(sys.argv[1]).resolve(strict=True))
    print(json.dumps({"message": "Preview saved", "percent": 100, "result": folder}), flush=True)
