import hashlib
import json
from pathlib import Path

import pytest
from PIL import Image


@pytest.fixture
def db(monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[1] / "scripts"))
    import ruth_library

    return ruth_library


def test_snapshot_is_private_and_only_current_views_feed_the_trainer(tmp_path, db):
    root = tmp_path / "database"
    library = tmp_path / "app"

    def write(relative, data):
        file = root / relative
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(json.dumps(data) if isinstance(data, dict) else data)

    def image(folder, look, pose, number):
        path = f"{folder}/canon-ruth-morph-anime-{pose}-{look}.png"
        (root / folder).mkdir(parents=True, exist_ok=True)
        Image.new("RGB", (1024, 1536), (number, 124, 77)).save(root / path)
        return dict(
            file=path,
            caption="example",
            sha256=hashlib.sha256((root / path).read_bytes()).hexdigest(),
        )

    write(
        "morphs/soccer-season.json",
        dict(
            default_morph="B",
            reference_look=db.BODY[0],
            reference_folder="morphs/T1/B/",
        ),
    )
    refs = []
    for slug in db.CORE[1:]:
        for pose in list(db.POSES)[:2]:
            entry = image("morphs/T1/B", slug, pose, len(refs))
            refs.append(dict(path=entry.pop("file"), slug=slug, morph="B", **entry))
    write("morphs/T1/manifest.json", dict(comparisons=[dict(frames=refs)]))
    write(
        "rotations/old/manifest.json",
        dict(
            revision_queue=dict(
                status="completed", revision_manifest="rotations/new/manifest.json"
            ),
            morph="B",
            status="creator-approved",
            selected=["missing.png"],
        ),
    )
    rows = [
        image("looks/normalized/set", db.FACE[0], pose, i + 10)
        for i, pose in enumerate([*db.POSES, db.STEP[1]])
    ]
    write(
        "rotations/new/manifest.json",
        dict(morph="B", creator_status="approved", selected=[row["file"] for row in rows]),
    )
    write("rotations/new/captions.jsonl", "\n".join(map(json.dumps, rows)))
    before = {p: p.read_bytes() for p in root.rglob("*") if p.is_file()}
    frames = db.snapshot(root, library)
    assert len(frames) == 10
    assert {p: p.read_bytes() for p in root.rglob("*") if p.is_file()} == before
    (root / rows[0]["file"]).write_bytes(b"revision in progress")
    with pytest.raises(ValueError, match="differs"):
        db.snapshot(root, library)
    assert db.read(library / "catalog.json") == frames
    folder = db.prepare_selection(frames, library)
    assert len(list(folder.glob("*.txt"))) == 10
    assert len(list(folder.glob("*.png"))) == 10
    assert db.prepare_selection(frames, library) == folder
    with pytest.raises(ValueError, match="reference only"):
        db.prepare_selection([dict(frames[0], status="Self-reviewed")], library)
    with pytest.raises(ValueError, match="separate"):
        db.snapshot(root, root / "new")
    rows[0] = image("looks/normalized/set", db.FACE[0], "FRONT_STANDING", 99)
    write("rotations/new/captions.jsonl", "\n".join(map(json.dumps, rows)))
    for _ in range(2):
        updated = db.snapshot(root, library)
        assert updated[0]["sha256"] == rows[0]["sha256"] and not updated[0]["tags"]
        assert updated[1:] == frames[1:]
    assert db.photo(frames[0], library).is_file()


def test_pose_and_hair_follow_the_look_without_overriding_the_checkpoint(db):
    pytest.importorskip("tkinter")
    from ruth_captions import tags
    from trainime_create import compose, reference_scene

    for key, cue in [
        (db.FACE, "side braid"),
        (db.BODY, "braided crown"),
        (db.STEP, "trailing heel raised"),
    ]:
        frame = dict(look=key[0], pose=key[1], tags=tags(*key))
        for trigger in ("ruth-mk02", db.TRIGGER):
            scene = reference_scene(frame, trigger)
            options = compose(scene, scene["description"], 137)
            assert options["strength"] == 1.0 and options["seed"] == 137
            prompt = options["prompt"]
            assert prompt.startswith(trigger + ",") and cue in prompt
            assert "turquoise eyes" in prompt and "freckles" in prompt
            assert "twintails" not in prompt and "35 year old" not in prompt
