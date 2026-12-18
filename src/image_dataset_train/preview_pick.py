"""Suggest a character checkpoint by visible tags in matched local previews."""

import json
import re
from collections import Counter
from pathlib import Path

from PIL import Image

from image_dataset_train.diagnostics import app_home
from image_dataset_train.model_bundle import MODELS, bundle_path, load_bundle

_FEATURES = {
    "blunt bangs",
    "twintails",
    "twin braids",
    "side braid",
    "ponytail",
    "hair bun",
    "double bun",
    "freckles",
    "glasses",
    "facial hair",
    "beard",
    "scar",
    "horns",
    "pointy ears",
    "cat ears",
    "animal ears",
    "heterochromia",
    "mole under eye",
}
_MULTIPLE = {"2girls", "3girls", "2boys", "3boys", "multiple girls", "multiple boys"}


def _recurring(run):
    counts = Counter()
    total = 0
    with (run / "pairs.jsonl").open(encoding="utf-8") as stream:
        for line in stream:
            item = json.loads(line)
            if item.get("crop"):
                continue  # A second view of an image is not independent evidence.
            tags = {t.strip().lower().replace("_", " ") for t in item["text"].split(",")}
            counts.update(tags & _FEATURES)
            total += 1
    return {tag for tag, n in counts.items() if n >= 2 and n * 4 >= total}


def _pick(traits, features, prompts, predictions):
    """Compare repeated traits first, then other features and requested scene tags."""
    if len(traits | features) < 2 or len(prompts) < 2 or len(predictions) < 2:
        return None
    ranked = {}
    primary = traits or features
    for step, frames in predictions.items():
        counts = Counter()
        scene = 0
        for tags, prompt in zip(frames, prompts, strict=True):
            requested = {t.strip().lower() for t in prompt.split(",")}
            if "solo" in requested and (tags & _MULTIPLE or {"1girl", "1boy"} <= tags):
                break
            counts.update(tags & (traits | features))
            scene += len((tags & requested) - traits - features - {"solo", "1girl", "1boy"})
        else:
            if len(counts) < 2 or not any(counts[t] * 2 > len(frames) for t in primary):
                continue
            stable = sum(counts[t] for t in primary)
            ranking = (stable, counts.total(), scene)
            ranked[step] = ranking, counts
    if not ranked:
        return None
    # A tie gives no evidence that more training helped. Favor the middle checkpoint.
    middle = (min(predictions) + max(predictions)) / 2
    step = max(ranked, key=lambda s: (ranked[s][0], -abs(s - middle), -s))
    ranking, counts = ranked[step]
    tied = sum(rank == ranking for rank, _ in ranked.values()) > 1
    best = sorted(counts, key=lambda t: (-counts[t], t not in traits, t))[:2]
    evidence = ", ".join(f"{tag} {counts[tag]}/{len(prompts)}" for tag in best)
    lead = "Tied on tags" if tied else "Preview tags"
    return {"step": step, "reason": f"{lead} · {evidence}. Check likeness by eye."}


def _samples(run, plan):
    config = plan["config"]
    sample = config["process"][0]["sample"]
    folder = run / "weights" / config["name"] / "samples"
    prompts = sample["prompts"]
    files = {}
    for path in sorted(folder.glob("*.*")):
        match = re.search(r"__(\d+)_(\d+)$", path.stem)
        if match and path.suffix.lower() in {".jpg", ".jpeg", ".png"}:
            step, index = map(int, match.groups())
            files.setdefault(step, {})[index] = path
    return prompts, {
        step: [frames[i] for i in range(len(prompts))]
        for step, frames in files.items()
        if step > 0 and set(frames) == set(range(len(prompts)))
    }


def suggest(run: Path, grid: Path | None) -> dict | None:
    """Use only the cached CPU tagger. Preview files remain usable without it."""
    try:
        plan = json.loads((run / "training.json").read_text(encoding="utf-8"))
        meta = plan.get("meta", {})
        if meta.get("preset") != "character":
            return None
        traits = set(meta.get("traits", []))
        features = _recurring(run)
        if grid is None:
            prompts, files = _samples(run, plan)
        else:
            record = json.loads((grid / "settings.json").read_text(encoding="utf-8"))
            steps = [int(row["step"]) for row in record["rows"]]
            prompts = record.get("prompts", [])
            seeds = record.get("seeds", [])
            if (
                len(set(steps)) != len(steps)
                or any("run" in row for row in record["rows"])
                or record["strengths"] != [1.0]
                or len(seeds) != 1
            ):
                return None
            files = {
                step: [
                    grid / f"p{i:02}-seed-{int(seeds[0])}-step-{step}-weight-1.0.png"
                    for i in range(1, len(prompts) + 1)
                ]
                for step in steps
            }
        if (
            len(files) < 2
            or len(prompts) < 2
            or len(prompts) * len(files) > 64
            or len(traits | features) < 2
        ):
            return None
        from image_dataset_train.wd_tagger import WDTagger, prepare_image

        model = "swinv2-v3"
        bundle = load_bundle(bundle_path(app_home() / "models", model), model=model)
        tagger = WDTagger(bundle, device="cpu")
        threshold = MODELS[model].suggested_general_threshold
        labels = [label for label in bundle.labels if label.category == 0]
        predictions = {step: [] for step in files}
        for step, paths in files.items():
            for path in paths:
                with Image.open(path) as image:
                    scores = tagger.predict(prepare_image(image, tagger.size)[None])[0]
                predictions[step].append(
                    {
                        label.name.replace("_", " ")
                        for label in labels
                        if scores[label.index] >= threshold
                    }
                )
        return _pick(traits, features, prompts, predictions)
    except (ImportError, OSError, ValueError, RuntimeError, KeyError, TypeError, AttributeError):
        return None
