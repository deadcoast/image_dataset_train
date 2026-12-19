"""Import a read-only copy of Ruth's current Morph B selections into Trainime."""

import hashlib
import json
import re
import tempfile
from pathlib import Path

from PIL import Image

LIBRARY = Path(__file__).resolve().parents[1] / "data" / "characters" / "ruth"
TRIGGER = "ruth-warbux"
CORE = ("extra-time", "blooming-confidence", "rain-check", "side-pocket")
POSES = {"FRONT_STANDING": "Front", "LOOKBACK_GAZE": "Lookback", "CLOSE_UP": "Portrait"}
FACE = ("extra-time", "CLOSE_UP")
BODY = ("blooming-confidence", "FRONT_STANDING")
STEP = ("extra-time", "YOUR_NUMBER")


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def name(value):
    return value.replace("-", " ").replace("_", " ").title()


def label_for(frame):
    pose = frame["pose"]
    return name(frame["look"]) + " · " + POSES.get(pose, name(pose))


def current_frames(root):
    season = read(root / "morphs/soccer-season.json")
    if (season["default_morph"], season["reference_look"]) != ("B", BODY[0]):
        raise ValueError("The season standard has changed. Review the new reference first.")
    # Identical filenames in looks/normalized depict a different body type.
    ref = Path(season["reference_folder"])
    if ref != Path("morphs/T1/B"):
        raise ValueError("Unexpected Morph B reference folder.")
    for comparison in read(root / ref.parent / "manifest.json")["comparisons"]:
        for frame in comparison["frames"]:
            if frame["morph"] == "B" and frame["slug"] in CORE[1:]:
                if Path(frame["path"]).parent != ref:
                    raise ValueError("Reference frame is outside the Morph B folder.")
                yield frame["path"], frame, "Build reference", "T1"
    manifests = {
        file.relative_to(root).as_posix(): read(file)
        for file in sorted((root / "rotations").glob("*/manifest.json"))
    }
    for file, batch in manifests.items():
        queue = batch.get("revision_queue", {})
        if queue.get("status") == "completed":
            if queue.get("revision_manifest") not in manifests:
                raise ValueError(f"Missing revised selections for {file}")
            continue
        if batch.get("morph") != "B":
            continue
        if batch.get("creator_status") == "approved" or batch.get("status") == "creator-approved":
            status = "Creator approved"
        elif batch.get("review_status") == "self_reviewed":
            status = "Self-reviewed"
        else:
            continue
        folder = (root / file).parent
        captions = {}
        for line in (folder / "captions.jsonl").read_text(encoding="utf-8-sig").splitlines():
            row = json.loads(line)
            key = row.get("path") or row["file"]
            if key in captions:
                raise ValueError(f"Duplicate caption for {key}")
            captions[key] = row
        for path in batch["selected"]:
            if not path.startswith(("looks/normalized/", "looks/cosplay/")):
                raise ValueError(f"Unexpected selection in {file}")
            yield path, captions[path], status, folder.name


def catalog(root, tags):
    frames = []
    groups = {}
    hashes = set()
    for path, row, status, batch in current_frames(root):
        match = re.fullmatch(
            r"[/a-zA-Z0-9_-]+/canon-ruth-morph-anime-([A-Z_]+)-([a-z0-9-]+)\.png", path
        )
        if not match or row.get("morph", "B") != "B":
            raise ValueError(f"Unexpected reference {path}")
        pose, look = match.groups()
        digest = row["sha256"]
        if digest in hashes or not re.fullmatch("[a-f0-9]{64}", digest):
            raise ValueError(f"Invalid or duplicated image hash for {path}")
        hashes.add(digest)
        groups.setdefault(look, []).append(pose)
        # Only offer frames with a fitted, reviewed set of variable tags.
        try:
            description = tags(look, pose) if status != "Self-reviewed" else ""
        except KeyError:
            description = ""
        frames.append(
            dict(
                look=look,
                pose=pose,
                status=status,
                batch=batch,
                path=path,
                sha256=digest,
                original=row["caption"],
                tags=description,
            )
        )
    for look in {*groups, *CORE}:
        poses = [pose if pose in POSES else "ACTION" for pose in groups.get(look, [])]
        expected = list(POSES)[:2] if look in CORE[1:] else [*POSES, "ACTION"]
        if sorted(poses) != sorted(expected):
            raise ValueError(f"Incomplete or repeated views of {look}")
    if not any((f["look"], f["pose"]) == STEP for f in frames):
        raise ValueError("Missing Extra Time step reference")
    return sorted(
        frames,
        key=lambda f: (
            CORE.index(f["look"]) if f["look"] in CORE else len(CORE),
            f["status"],
            f["look"],
            list(POSES).index(f["pose"]) if f["pose"] in POSES else 3,
        ),
    )


def photo(frame, library=LIBRARY):
    digest = frame["sha256"]
    if not re.fullmatch("[a-f0-9]{64}", digest):
        raise ValueError("Invalid reference ID")
    return library / "images" / (digest + ".png")


def checked_bytes(path, frame):
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != frame["sha256"]:
        raise ValueError(f"Image differs from the selected version of {label_for(frame)}")
    return raw


def snapshot(source, library=LIBRARY):
    if __package__:
        from .ruth_captions import tags
    else:
        from ruth_captions import tags

    root = source.resolve(strict=True)
    if library.resolve().is_relative_to(root):
        raise ValueError("Keep the Trainime copy separate from the character database.")
    frames = catalog(root, tags)
    previous = library / "catalog.json"
    if previous.is_file():
        # A revised drawing can reuse the same path. Keep it available for
        # comparison without silently reusing the previous drawing's tags.
        reviewed = {
            (f["look"], f["pose"]): f.get("reviewed_image", f["sha256"])
            for f in read(previous)
            if f["tags"] or f.get("reviewed_image")
        }
        for frame in frames:
            expected = reviewed.get((frame["look"], frame["pose"]))
            if expected and expected != frame["sha256"]:
                frame.update(tags="", reviewed_image=expected)
    (library / "images").mkdir(parents=True, exist_ok=True)
    # Reuse unchanged images. Publish only after every frame has been checked.
    with tempfile.TemporaryDirectory(dir=library) as staging:
        temp = Path(staging)
        for frame in frames:
            path = (root / frame["path"]).resolve(strict=True)
            if not path.is_relative_to(root):
                raise ValueError("Reference outside the database")
            raw = checked_bytes(path, frame)
            target = photo(frame, library)
            if target.is_file() and target.read_bytes() == raw:
                continue
            copied = temp / target.name
            copied.write_bytes(raw)
            with Image.open(copied) as image:
                if image.format != "PNG" or image.size != (1024, 1536):
                    raise ValueError(f"Unexpected image format or size for {path.name}")
                image.verify()
            copied.replace(target)
        data = temp / "catalog.json"
        data.write_text(json.dumps(frames, indent=2, ensure_ascii=False), encoding="utf-8")
        data.replace(previous)
    return frames


def training_caption(frame):
    if not frame["tags"] or frame["status"] == "Self-reviewed":
        raise ValueError("This frame is for visual reference only.")
    return f"{TRIGGER}, solo, adult woman, {frame['tags']}, white background"


def prepare_selection(frames, library=LIBRARY):
    if not frames:
        raise ValueError("Select a look for training.")
    entries = []
    for frame in frames:
        look, pose = frame["look"], frame["pose"]
        if not re.fullmatch("[a-z0-9-]+", look) or not re.fullmatch("[A-Z_]+", pose):
            raise ValueError("Invalid look or pose")
        entries.append(
            dict(
                look=look,
                pose=pose,
                sha256=frame["sha256"],
                caption=training_caption(frame),
                image=f"{look}-{pose.lower()}.png",
            )
        )
    raw = json.dumps(dict(trigger=TRIGGER, frames=entries), indent=2).encode("utf-8")
    target = library / "sets" / hashlib.sha256(raw).hexdigest()[:16]
    if target.exists():
        if (target / "selection.json").read_bytes() != raw:
            raise ValueError("The saved selection has been edited.")
        return target
    target.parent.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=target.parent) as work:
        folder = Path(work) / "selection"
        folder.mkdir()
        for frame, item in zip(frames, entries, strict=True):
            dest = folder / item["image"]
            dest.write_bytes(checked_bytes(photo(frame, library), frame))
            dest.with_suffix(".txt").write_text(item["caption"], encoding="utf-8")
        (folder / "selection.json").write_bytes(raw)
        folder.rename(target)
    return target


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("database", type=Path)
    imported = snapshot(parser.parse_args().database)
    print(
        f"Copied {len(imported)} frames in {len({f['look'] for f in imported})} looks to {LIBRARY}"
    )
