"""Stage only the selected pairs from an earlier Trainime run."""

import hashlib
import json
import re
import shutil
from pathlib import Path

from PIL import Image

from image_dataset_train.config import ExportConfig
from image_dataset_train.training_pairs import read_pairs, scene_warning, write_pairs
from image_dataset_train.training_progress import report


def _sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def _append_references(args, target, pairs, stems, meta, reserved):
    if not args.review_before_training:
        raise ValueError("Review the new full-body images and captions before training.")
    seen = {p.get("origin_hash") for p in pairs} | reserved
    seen.update(_sha(target / p["file_name"]) for p in pairs)
    if meta.get("export"):
        manifest = Path(meta["export"]) / "manifest.jsonl"
        if manifest.is_file():
            for line in manifest.read_text(encoding="utf-8").splitlines():
                row = json.loads(line)
                if row["split"] != "train":
                    seen.add(row["image_sha256"])
    for selected in args.body_references:
        image = selected.expanduser().resolve(strict=True)
        suffix = image.suffix.lower()
        if suffix not in {".png", ".jpg", ".jpeg", ".webp"} or not image.is_file():
            raise ValueError(f"Unsupported full-body reference: {image.name}")
        digest = _sha(image)
        if digest in seen:
            continue
        seen.add(digest)
        with Image.open(image) as original:
            original.verify()
        caption = image.with_suffix(".txt")
        text = ""
        if caption.is_file():
            text = " ".join(caption.read_text(encoding="utf-8-sig").split())
        text = text or "solo, adult woman, full body"
        if args.trigger and args.trigger.casefold() not in {
            tag.strip().casefold() for tag in text.split(",")
        }:
            text = f"{args.trigger}, {text}"
        stem = f"body-{digest[:16]}"
        if stem in stems:
            raise ValueError(f"Duplicate training filename: {stem}")
        stems.add(stem)
        dest = target / (stem + suffix)
        shutil.copyfile(image, dest)
        dest.with_suffix(".txt").write_text(text, encoding="utf-8")
        item = dict(
            file_name=dest.name,
            source=str(image),
            origin_hash=digest,
            crop=None,
            framing="full body",
            text=text,
            excluded=False,
            added_reference=True,
            flags=["New full-body reference. Check the caption and pose."],
        )
        if args.reduce_head_weight:
            item["head_attenuation_end"] = 0.18
        pairs.append(item)


def refine_pairs(args, output):
    if args.workspace or args.captions:
        raise ValueError("Refining reuses the previous captions. Omit --workspace and --captions.")
    previous = args.refine_run.expanduser().resolve(strict=True)
    images = previous / "images"
    for path in (images, previous / "training.json", previous / "pairs.jsonl"):
        if path.resolve(strict=True) != path:
            raise ValueError(f"Expected a local run file or directory: {path}")
    try:
        plan = json.loads((previous / "training.json").read_text(encoding="utf-8"))
        config = plan["config"]
        name = config["name"]
        task = config["process"][0]
        dataset = task["datasets"][0]
        resolution = dataset.get("resolution", 1024)
        settings = ExportConfig(
            resolution=max(resolution) if isinstance(resolution, list) else resolution,
            repeats=dataset.get("num_repeats", 1),
        )
        meta = plan.get("meta", {})
        trigger = task.get("trigger_word")
        preset = meta.get("preset") or (
            "character" if meta.get("mivim_preset") == "balanced" else "original"
        )
    except (TypeError, KeyError, AttributeError, IndexError) as error:
        raise ValueError("Cannot read the previous training configuration.") from error
    if not isinstance(name, str) or not re.fullmatch(r"[A-Za-z0-9_-]+", name):
        raise ValueError("Invalid previous training name.")
    final = previous / "weights" / name / f"{name}.safetensors"
    if not final.is_file() or final.resolve() != final or not final.stat().st_size:
        raise ValueError("Select a completed training run with its final LoRA.")
    if args.trigger and args.trigger != trigger:
        raise ValueError("Refining keeps the previous trigger. Omit --trigger.")
    args.trigger = trigger
    args.preset = preset if preset != "original" else "keep"
    source = meta.get("source") or str(images)
    if any(
        output.is_relative_to(Path(p).resolve())
        for p in (previous, source, meta.get("export"))
        if p
    ):
        raise ValueError("Choose an output outside the source, export and previous run.")

    pairs = []
    stems = set()
    reserved = set(meta.get("validation_hashes", []))
    selection = previous / "selection.json"
    if selection.is_file():
        for filename in json.loads(selection.read_text(encoding="utf-8")).get("validation", []):
            path = Path(source) / Path(filename).name
            if path.is_file():
                reserved.add(_sha(path))
    for row in read_pairs(previous):
        if not isinstance(row, dict):
            raise ValueError("Invalid training pair.")
        if row.get("excluded") or row.get("split", "train") != "train":
            if row.get("split", "train") != "train":
                held = images / Path(row["file_name"]).name
                if row.get("origin_hash"):
                    reserved.add(row["origin_hash"])
                if held.is_file():
                    reserved.add(_sha(held))
            continue
        filename = row.get("file_name")
        if not isinstance(filename, str) or re.search(r"[/\\:]", filename):
            raise ValueError("Invalid training filename.")
        image = images / filename
        if image.suffix.lower() not in {".png", ".jpg", ".jpeg", ".webp"}:
            raise ValueError(f"Unsupported training image: {filename}")
        if image.stem.casefold() in stems:
            raise ValueError(f"Duplicate training pair: {filename}")
        stems.add(image.stem.casefold())
        caption = image.with_suffix(".txt")
        for path in (image, caption):
            if not path.is_file() or path.resolve() != path or not path.stat().st_size:
                raise ValueError(f"Missing or linked training file: {path.name}")
        # Direct copies retain the origin hash. Legacy runs may re-encode.
        same_bytes = (
            (meta.get("export") or preset == "curated" or row.get("added_reference"))
            and not row.get("crop")
            and Path(row.get("source", filename)).suffix.lower() != ".bmp"
        )
        if same_bytes and row.get("origin_hash"):
            with image.open("rb") as stream:
                if hashlib.file_digest(stream, "sha256").hexdigest() != row["origin_hash"]:
                    raise ValueError(
                        f"Image disagrees with the previous training manifest: {filename}"
                    )
        else:
            with Image.open(image) as staged:
                staged.verify()
        text = " ".join(caption.read_text(encoding="utf-8-sig").split())
        if not text or text != " ".join(str(row.get("text", "")).split()):
            raise ValueError(f"Caption disagrees with the previous training manifest: {filename}")
        row.update(text=text, excluded=False)
        row.setdefault("flags", [])
        row.setdefault("source", filename)
        row.setdefault("crop", None)
        pairs.append(row)
    if not pairs:
        raise ValueError("The previous run has no training pairs.")
    output.mkdir(parents=True)
    report(output, "Preparing", f"Reusing {len(pairs)} training pairs from {previous.name}.")
    target = output / "images"
    target.mkdir()
    for row in pairs:
        image = images / row["file_name"]
        for path in (image, image.with_suffix(".txt")):
            shutil.copyfile(path, target / path.name)
    notice = ""
    if getattr(args, "body_references", None):
        initial = len(pairs)
        _append_references(args, target, pairs, stems, meta, reserved)
        added = len(pairs) - initial
        skipped = len(args.body_references) - added
        notice = f"Added {added} full-body references. "
        if skipped:
            notice += f"Skipped {skipped} duplicates or validation images. "
    write_pairs(output, pairs)
    metadata = dict(
        preset=preset,
        source=source,
        held_out=meta.get("held_out"),
        traits=meta.get("traits", []),
        compare_to=previous.name,
        compare_to_label=meta.get("display_name") or previous.name,
        refined_from=str(previous),
        warning=(notice + scene_warning(pairs)).strip(),
    )
    if meta.get("export"):
        metadata["export"] = meta["export"]
    if reserved:
        metadata["validation_hashes"] = sorted(reserved)
    return previous, settings, metadata, pairs
