import json
from pathlib import Path

import pytest
from PIL import Image
from test_training import trainer as trainer

from image_dataset_train import preview_pick, training
from image_dataset_train.cli import main
from image_dataset_train.training_pairs import read_pairs, write_pairs


@pytest.fixture
def prior(tmp_path, trainer, monkeypatch):
    args, output = trainer
    folder = tmp_path / "original"
    images = folder / "images"
    images.mkdir(parents=True)
    final = folder / "weights" / "old" / "old.safetensors"
    final.parent.mkdir(parents=True)
    final.write_bytes(b"saved")
    meta = dict(
        display_name="Previous",
        preset="character",
        source=str(tmp_path / "source"),
        export=str(tmp_path / "prior export"),
        held_out=5,
        traits=["blue eyes"],
    )
    task = dict(trigger_word="old-id", datasets=[{"resolution": [768], "num_repeats": 1}])
    (folder / "training.json").write_text(
        json.dumps(dict(config=dict(name="old", process=[task]), meta=meta))
    )
    pairs = []
    for name in ("original", "crop", "ignored", "held", "extra"):
        Image.new("RGB", (12, 10), "green").save(images / f"{name}.png")
        (images / f"{name}.txt").write_text("old-id, green shirt")
        if name != "extra":
            pairs.append(dict(file_name=f"{name}.png", text="old-id, green shirt", source="1.png"))
    pairs[1].update(crop=[0, 0, 12, 10], flags=["Automatic crop"], framing="portrait")
    pairs[2]["excluded"] = True
    pairs[3]["split"] = "validation"
    (images / "unused.npz").touch()
    write_pairs(folder, pairs)
    launch = training.subprocess.run

    def watch(run, command, cwd, env, total):
        assert run == output and total == 12
        launch(command, cwd=cwd, env=env)

    monkeypatch.setattr(training, "watch", watch)
    monkeypatch.setattr(training, "_export", lambda *_: pytest.fail("Unexpected rescan"))
    monkeypatch.setattr(preview_pick, "suggest", lambda *_: None)
    return (
        folder,
        output,
        [*args, "--refine-run", str(folder), "--quick", "--review-before-training"],
    )


@pytest.mark.parametrize("edit", [False, True])
def test_refine_only_reuses_selected_pairs_and_fits_changes(prior, monkeypatch, edit):
    folder, output, command = prior
    calls = []

    def review(run, pairs, warning):
        calls.append("review")
        assert {p.name for p in (run / "images").iterdir()} == {
            "original.png",
            "original.txt",
            "crop.png",
            "crop.txt",
        }
        assert pairs[1]["flags"] == ["Automatic crop"] and pairs[1]["framing"] == "portrait"
        assert pairs[1]["crop"] == [0, 0, 12, 10] and pairs[1]["source"] == "1.png"
        if edit:
            (run / "images/crop.txt").write_text("old-id, edited")
            (run / "exclude.json").write_text('["original.png"]')

    def fit(args, **kwargs):
        assert Path(args[1]).name == "clip_budget.py"
        calls.append("fit")

    monkeypatch.setattr(training, "review", review)
    monkeypatch.setattr(training.subprocess, "run", fit)
    assert main(command) == 0
    assert calls == (["review", "fit"] if edit else ["review"])
    assert (folder / "images/crop.txt").read_text() == "old-id, green shirt"
    pairs = read_pairs(output)
    assert len(pairs) == (1 if edit else 2)
    assert pairs[-1]["text"] == ("old-id, edited" if edit else "old-id, green shirt")
    plan = json.loads((output / "training.json").read_text(encoding="utf-8"))
    assert plan["config"]["process"][0]["trigger_word"] == "old-id"
    meta = plan["meta"]
    assert meta["preset"] == "character" and meta["held_out"] == 5 and meta["quick"]
    assert meta["compare_to"] == folder.name and meta["compare_to_label"] == "Previous"
    assert meta["source"] == str(folder.parent / "source")


def test_refine_rejects_unsafe_or_incomplete_sources_before_staging(prior):
    folder, output, command = prior
    rows = read_pairs(folder)
    for name in ("../other.png", "C:/other.png", "crop.jpg", "missing.png", "bad.npz"):
        write_pairs(folder, [*rows, {**rows[0], "file_name": name}])
        assert main(command) == 2 and not output.exists()
    write_pairs(folder, [{**rows[0], "origin_hash": "0" * 64}])
    assert main(command) == 2 and not output.exists()
    write_pairs(folder, rows)
    (folder / "images/crop.txt").write_text("edited outside Trainime")
    assert main(command) == 2 and not output.exists()


def test_continue_uses_only_selected_checkpoint_and_keeps_parent(prior, monkeypatch):
    folder, output, command = prior
    plan = json.loads((folder / "training.json").read_text())
    task = plan["config"]["process"][0]
    task["network"] = dict(type="lora", linear=16, linear_alpha=16)
    task["model"] = {"name_or_path": command[command.index("--base-model") + 1]}
    (folder / "training.json").write_text(json.dumps(plan))
    weights = folder / "weights/old/old_000000500.safetensors"
    header = json.dumps(
        {
            "__metadata__": {"training_info": json.dumps({"step": 500})},
            "tensor": {"data_offsets": [0, 1]},
        }
    ).encode()
    raw = len(header).to_bytes(8, "little") + header + b"x"
    weights.write_bytes(raw)
    other = folder.parent / "unrelated.safetensors"
    other.write_bytes(raw)
    monkeypatch.setattr(training, "review", lambda *_: None)
    assert main([*command, "--from-checkpoint", str(other)]) == 2
    assert not output.exists()
    assert main([*command, "--from-checkpoint", str(weights)]) == 0
    result = json.loads((output / "training.json").read_text())
    assert result["meta"]["parent_step"] == 500
    new = result["config"]["process"][0]
    assert new["network"]["pretrained_lora_path"] == str(weights)
    assert new["train"]["steps"] == 12 and weights.read_bytes() == raw
