"""Create the exact training copies, separately from the reusable source export."""

from __future__ import annotations

import io
import json
import re
from collections import Counter
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageOps

from image_dataset_train.character_crop import crop_box
from image_dataset_train.character_tags import (
    character_caption,
    conflicting_traits,
    identity_traits,
)
from image_dataset_train.exporting import _checked, _path


def write_pairs(output, pairs):
    (output / "pairs.jsonl").write_text(
        "".join(json.dumps(p, ensure_ascii=False) + "\n" for p in pairs), encoding="utf-8"
    )


def read_pairs(output):
    return [
        json.loads(s) for s in (output / "pairs.jsonl").read_text(encoding="utf-8").splitlines()
    ]


def stage_curated(source: Path, output: Path, trigger: str | None):
    """Copy only the selected PNGs and their exact captions into the trainer's private folder."""
    manifest = _path(source, "selection.json")
    selection = json.loads(manifest.read_text(encoding="utf-8-sig"))
    if not isinstance(selection, dict):
        raise ValueError("Expected a selection.json object.")
    word = selection.get("trigger")
    if not isinstance(word, str) or not re.fullmatch(r"[\w-]{1,40}", word):
        raise ValueError("Missing or invalid trigger in selection.json.")
    if trigger is not None and trigger != word:
        raise ValueError(f"Use the selected trigger {word!r} or omit --trigger.")
    frames = selection.get("frames")
    if not isinstance(frames, list) or not frames:
        raise ValueError("No frames selected in selection.json.")

    images = output / "images"
    images.mkdir()
    names, hashes = set(), set()
    pairs = []
    for frame in frames:
        if not isinstance(frame, dict):
            raise ValueError("Expected a frame object in selection.json.")
        name = frame.get("image")
        if not isinstance(name, str) or not re.fullmatch(r"[\w-][\w .-]*\.png", name, re.I):
            raise ValueError(f"Expected a PNG filename without a folder in selection.json: {name}")
        digest = frame.get("sha256")
        raw = _checked(source, name, digest)
        if name.casefold() in names or digest in hashes:
            raise ValueError(f"Duplicate selected image: {name}")
        names.add(name.casefold())
        hashes.add(digest)
        with Image.open(io.BytesIO(raw)) as image:
            if image.format != "PNG":
                raise ValueError(f"Expected a PNG image: {name}")
            image.verify()
        target = images / name
        sidecar = target.with_suffix(".txt")
        caption = _path(source, sidecar.name).read_bytes()
        text = caption.decode("utf-8-sig").rstrip("\r\n")
        if text != frame.get("caption") or text.split(",", 1)[0].strip() != word:
            raise ValueError(f"Caption or trigger disagrees with selection.json: {sidecar.name}")
        target.write_bytes(raw)
        sidecar.write_bytes(caption)
        pairs.append(
            dict(
                file_name=name,
                source=str(source / name),
                origin_hash=digest,
                text=text,
                look=frame.get("look"),
                pose=frame.get("pose"),
                framing="close-up" if frame.get("pose") == "CLOSE_UP" else "full body",
                crop=None,
                flags=[],
                excluded=False,
            )
        )
    write_pairs(output, pairs)
    return word, pairs


def trigger_word(rows, name):
    # Preserve an existing distinctive shared identifier, never infer a common subject tag.
    first = {r["caption"].split(",")[0].strip() for r in rows}
    if len(first) == 1:
        word = first.pop()
        if re.fullmatch(r"[\w-]{2,40}", word) and ("-" in word or "_" in word):
            return word
    return name


def short_caption(text, trigger):
    tags = list(dict.fromkeys(s.strip() for s in text.split(",") if s.strip()))
    return ", ".join([trigger] + [s for s in tags if s.casefold() != trigger.casefold()][:17])


def scene_warning(pairs):
    originals = [p for p in pairs if not p["crop"] and not p["excluded"]]
    backgrounds = Counter()
    for item in originals:
        tags = {t.strip().lower().replace("_", " ") for t in item["text"].split(",")}
        backgrounds.update(
            t for t in tags if t.endswith(" background") and t != "simple background"
        )
    if backgrounds:
        tag, count = backgrounds.most_common(1)[0]
        if count >= 3 and count >= len(originals) * 0.8:
            return f"{count}/{len(originals)} originals have a {tag}. Scene variety is limited."
    return ""


def prepare_pairs(output: Path, rows, preset, trigger):
    """Use training members only. Flag uncertain cases and never modify export files."""
    images = output / "images"
    character = preset == "character"
    traits = identity_traits([r["caption"] for r in rows]) if character else set()
    frames = Counter()
    groups = Counter()
    sources = []
    items = []
    for row in rows:
        path = images / Path(row["image_path"]).name
        if path.suffix.lower() == ".bmp":
            path = path.with_suffix(".png")
        text = path.with_suffix(".txt").read_text(encoding="utf-8-sig").strip()
        tags = {s.strip().lower().replace("_", " ") for s in text.split(",")}
        frame = next(
            (
                s
                for s in ("portrait", "upper body", "full body", "cowboy shot", "close-up")
                if s in tags
            ),
            "",
        )
        flags = []
        group = row["group_id"]
        conflict = character and conflicting_traits(text, traits)
        if conflict:
            flags.append("Different hair color from the main character")
        if min(row["width"], row["height"]) < 512:
            flags.append("Short side under 512 pixels")
        if not conflict:
            groups[group] += 1
        repeated = groups[group] > 2 and not conflict
        if repeated:
            flags.append("Similar shot in a group already represented twice")
        if character and tags & {
            "multiple girls",
            "multiple boys",
            "multiple views",
            "2girls",
            "2boys",
        }:
            flags.append("Check for multiple subjects or views")
        entry = dict(
            file_name=path.name,
            source=row["source_path"],
            origin_hash=row["image_sha256"],
            crop=None,
            framing=frame,
            flags=flags,
            excluded=conflict or (character and repeated),
        )
        if character:
            caption = character_caption(text, trigger, frame, traits)
        elif preset:
            caption = short_caption(text, trigger)
        else:
            caption = text
        if preset:
            path.with_suffix(".txt").write_text(caption, encoding="utf-8")
        entry["text"] = caption
        items.append(entry)
        if not entry["excluded"]:
            frames[frame] += 1
            sources.append((entry, tags, text))
    # Balance views only when full-length shots dominate. Never add two crops of one image.
    target = max(0, 2 * frames["full body"] - len(sources))
    if character and target:
        for entry, tags, text in sources:
            if entry["framing"] != "full body" or not {"solo", "standing"} <= tags:
                continue
            if tags & {
                "sitting",
                "lying",
                "kneeling",
                "multiple views",
                "upside-down",
                "head out of frame",
                "faceless",
                "bent over",
                "from behind",
            }:
                continue
            if any("multiple" in flag for flag in entry["flags"]):
                continue
            view = "portrait" if frames["portrait"] * 2 < frames["upper body"] else "upper body"
            path = images / entry["file_name"]
            with Image.open(path) as image:
                box = crop_box(image, view)
                if not box or min(box[2] - box[0], box[3] - box[1]) < 224:
                    continue
                patch = image.crop(box)
                scale = max(1, 608 / max(patch.size))
                dest = path.with_name(f"{path.stem}-{view.replace(' ', '-')}.png")
                patch.resize(
                    (round(patch.width * scale), round(patch.height * scale)),
                    Image.Resampling.LANCZOS,
                ).save(dest)
            caption = character_caption(text, trigger, view, traits, crop=True)
            dest.with_suffix(".txt").write_text(caption, encoding="utf-8")
            items.append(
                {
                    **entry,
                    "file_name": dest.name,
                    "crop": box,
                    "framing": view,
                    "flags": ["Automatic crop"],
                    "text": caption,
                }
            )
            frames[view] += 1
            target -= 1
            if not target:
                break
    write_pairs(output, items)
    return {
        "traits": sorted(traits),
        "warning": scene_warning(items),
        "preset": preset or "original",
    }


def backdrop_mask(image):
    """Reduce only white space connected to the frame. Protect interior clothing and edges."""
    sample = image.convert("RGB")
    sample.thumbnail((256, 256))
    # Near-white in all channels. Add a border to connect disjoint areas along the edge.
    min_channel = sample.getchannel(0)
    for channel in (1, 2):
        min_channel = ImageChops.darker(min_channel, sample.getchannel(channel))
    white = min_channel.point(lambda x: 255 if x >= 244 else 0)
    padded = ImageOps.expand(white, 1, fill=255)
    ImageDraw.floodfill(padded, (0, 0), 128)
    mask = padded.crop((1, 1, white.width + 1, white.height + 1)).point(
        lambda x: 0 if x == 128 else 255
    )
    ratio = mask.histogram()[0] / (mask.width * mask.height)
    if not 0.15 <= ratio <= 0.92:
        return None
    return (
        mask.filter(ImageFilter.MaxFilter(5))
        .filter(ImageFilter.GaussianBlur(1.5))
        .resize(image.size)
    )


def weight_backdrops(output, pairs):
    """AI Toolkit reads loss masks by file stem from a separate folder."""
    white = {p["file_name"] for p in pairs if "white background" in p["text"].lower()}
    mixed = len(white) < 3 or len(white) < len(pairs) * 0.8
    if mixed and not any(p.get("head_attenuation_end") for p in pairs):
        return 0
    masks = output / "masks"
    masks.mkdir()
    count = 0
    for item in pairs:
        cut = item.get("head_attenuation_end", 0)
        on_white = item["file_name"] in white
        if not cut and (mixed or not on_white):
            continue
        path = output / "images" / item["file_name"]
        with Image.open(path) as image:
            mask = backdrop_mask(image) if on_white else None
            if cut:
                # Alternate hairstyles can contribute the pose without dominating identity.
                if not isinstance(cut, (int, float)) or not 0 < cut <= 0.5:
                    raise ValueError("Invalid head mask height.")
                if mask is None:
                    mask = Image.new("L", image.size, 255)
                box = (0, 0, mask.width, int(cut * mask.height))
                mask.paste(mask.crop(box).point(lambda value: round(value * 0.14)), (0, 0))
            if mask is not None:
                mask.save(masks / (path.stem + ".png"))
                count += 1
    return count


def apply_review(output, trigger):
    pairs = read_pairs(output)
    selected = output / "exclude.json"
    omitted = {item["file_name"] for item in pairs if item["excluded"]}
    if selected.is_file():
        omitted = set(json.loads(selected.read_text(encoding="utf-8")))
    kept = []
    for item in pairs:
        path = output / "images" / item["file_name"]
        caption = path.with_suffix(".txt")
        if path.name in omitted:
            dest = output / "excluded"
            dest.mkdir(exist_ok=True)
            for file in (path, caption):
                file.rename(dest / file.name)
            continue
        text = " ".join(caption.read_text(encoding="utf-8-sig").split())
        if not text:
            raise ValueError(f"Missing training caption for {item['source']}")
        if trigger and trigger.casefold() not in {
            tag.strip().casefold() for tag in text.split(",")
        }:
            text = f"{trigger}, {text}"
        if text != item["text"]:
            caption.write_text(text, encoding="utf-8")
        kept.append({**item, "text": text, "excluded": False})
    if not kept:
        raise ValueError("No images selected for training.")
    write_pairs(output, kept)
    if omitted:
        (output / "excluded" / "details.json").write_text(
            json.dumps([p for p in pairs if p["file_name"] in omitted], indent=2), encoding="utf-8"
        )
    return kept
