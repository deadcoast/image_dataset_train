import hashlib
import json
from pathlib import Path

import pytest
from PIL import Image, ImageDraw
from test_training import trainer as trainer

from image_dataset_train import preview_pick, training
from image_dataset_train.cli import main
from image_dataset_train.training_pairs import read_pairs, stage_curated


@pytest.fixture
def selection(tmp_path):
    source = tmp_path / "selected looks"
    source.mkdir()
    frames = []
    for i, pose in enumerate(("FRONT_STANDING", "LOOKBACK_GAZE", "CLOSE_UP", "YOUR_NUMBER")):
        image = Image.new("RGB", (64, 96), "white")
        ImageDraw.Draw(image).rectangle((16 + i, 10, 48, 86), fill="blue")
        path = source / f"extra-time-{i}.png"
        image.save(path)
        text = "ruth-warbux, solo, adult woman, white background, " + ", ".join(
            f"tag {n}" for n in range(20)
        )
        path.with_suffix(".txt").write_text(text + "\n", encoding="utf-8")
        frames.append(
            dict(
                image=path.name,
                sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                caption=text,
                look="extra-time",
                pose=pose,
            )
        )
    manifest = dict(trigger="ruth-warbux", frames=frames)
    (source / "selection.json").write_text(json.dumps(manifest), encoding="utf-8")
    (source / "unselected.png").touch()
    return source, manifest


@pytest.mark.parametrize("edit", [False, True])
def test_curated_training_uses_only_private_selected_pairs(selection, trainer, monkeypatch, edit):
    source, manifest = selection
    args, output = trainer
    before = {p.name: p.read_bytes() for p in source.iterdir()}
    launch = training.subprocess.run
    calls = []

    def review(run, pairs, warning):
        assert [p["text"] for p in pairs] == [f["caption"] for f in manifest["frames"]]
        assert pairs[2]["pose"] == "CLOSE_UP" and pairs[2]["look"] == "extra-time"
        assert "4/4" in warning and len(list((run / "images").iterdir())) == 8
        if edit:
            (run / "images/extra-time-0.txt").write_text("white background, smile")
            (run / "exclude.json").write_text('["extra-time-3.png"]')
        calls.append("review")

    def fit(command, **kwargs):
        assert Path(command[1]).name == "clip_budget.py"
        calls.append("fit")

    def watch(folder, command, cwd, env, total):
        launch(command, cwd=cwd, env=env)
        calls.append("train")

    monkeypatch.setattr(training, "_export", lambda *_: pytest.fail("Unexpected rescan"))
    monkeypatch.setattr(training, "review", review)
    monkeypatch.setattr(training.subprocess, "run", fit)
    monkeypatch.setattr(training, "watch", watch)
    monkeypatch.setattr(preview_pick, "suggest", lambda *_: None)
    args.extend([str(source), "--preset", "curated", "--quick", "--review-before-training"])
    if edit:
        args.extend(["--trigger", "ruth-warbux"])
    assert main(args) == 0
    assert calls == ["fit", "review"] + (["fit"] if edit else []) + ["train"]
    job = json.loads((output / "training.json").read_text(encoding="utf-8"))
    task, meta = job["config"]["process"][0], job["meta"]
    assert task["trigger_word"] == "ruth-warbux" and task["sample"]["prompts"]
    assert meta["preset"] == "curated" and meta["quick"]
    assert meta["originals"] == meta["background_masks"] == (3 if edit else 4)
    assert meta["crops"] == meta["held_out"] == 0
    assert not (output / "images/unselected.png").exists()
    if edit:
        assert read_pairs(output)[0]["text"] == "ruth-warbux, white background, smile"
    assert {p.name: p.read_bytes() for p in source.iterdir()} == before


@pytest.mark.parametrize("change", ["hash", "caption", "trigger", "duplicate", "path"])
def test_curated_rejects_changed_or_unsafe_selection(selection, tmp_path, change):
    source, manifest = selection
    frame = manifest["frames"][0]
    if change == "hash":
        (source / frame["image"]).write_bytes(b"changed")
    elif change == "caption":
        (source / frame["image"]).with_suffix(".txt").write_text("ruth-warbux, different")
    elif change == "trigger":
        manifest["trigger"] = "another"
    elif change == "duplicate":
        manifest["frames"].append(frame)
    else:
        frame["image"] = "../escape.png"
    (source / "selection.json").write_text(json.dumps(manifest), encoding="utf-8")
    with pytest.raises(ValueError):
        stage_curated(source, tmp_path, None)


def test_curated_requires_compatible_source_and_trigger(selection, trainer):
    source, _ = selection
    args, output = trainer
    args.extend(["--preset", "curated"])
    assert main([*args, "--run", str(source)]) == 2
    assert main([*args, str(source), "--captions", "model"]) == 2
    assert main([*args, str(source), "--trigger", "other"]) == 2
    assert not (output / "training.json").exists()
