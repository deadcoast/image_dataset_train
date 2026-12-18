import json
import os
from pathlib import Path
from types import SimpleNamespace

import pytest
from PIL import Image, ImageDraw
from test_preparation import collection as collection

from image_dataset_train import preparation, training
from image_dataset_train.cli import main
from image_dataset_train.exporting import verify_export
from image_dataset_train.training_pairs import backdrop_mask, read_pairs


@pytest.fixture
def trainer(tmp_path, monkeypatch):
    toolkit = tmp_path / "AI Toolkit"
    python = toolkit / ".venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    python.parent.mkdir(parents=True)
    python.touch()
    (toolkit / "run.py").touch()
    model = tmp_path / "local XL.safetensors"
    model.touch()
    output = tmp_path / "new run"
    args = [
        "train",
        "--toolkit",
        str(toolkit),
        "--base-model",
        str(model),
        "--output",
        str(output),
        "--steps",
        "12",
        "--name",
        "example",
        "--offline",
    ]

    def launch(command, *, cwd, env):
        assert cwd == toolkit and env["HF_HUB_OFFLINE"] == "1"
        assert command == [str(python), "-u", "run.py", str(output / "training.json")]
        config = json.loads((output / "training.json").read_text())["config"]
        process = config["process"][0]
        assert process["train"]["steps"] == 12
        assert process["model"]["name_or_path"] == str(model)
        assert process["datasets"][0]["folder_path"] == str(output / "images")
        weights = Path(process["training_folder"]) / config["name"]
        weights.mkdir(parents=True)
        (weights / "example.safetensors").write_bytes(b"test trainer output")
        return SimpleNamespace(returncode=0)

    monkeypatch.setattr(training, "subprocess", SimpleNamespace(run=launch))
    return args, output


def test_train_from_folder_uses_only_training_pairs(collection, trainer):
    config, workspace = collection
    args, output = trainer
    before = {p.name: p.read_bytes() for p in config.source.iterdir()}
    assert (
        main(
            [
                *args,
                str(config.source),
                "--workspace",
                str(workspace),
                "--captions",
                "existing",
                "--trigger",
                "example",
            ]
        )
        == 0
    )
    export = Path(preparation.job_status(workspace)["outputs"]["export"]["path"])
    assert verify_export(export)["split_images"]["validation"] > 0
    originals = {
        p.name: p.read_bytes() for p in (export / "train").iterdir() if p.suffix in {".txt", ".png"}
    }
    assert {p.name: p.read_bytes() for p in (output / "images").iterdir()} == originals
    assert {p.name: p.read_bytes() for p in config.source.iterdir()} == before
    assert main([*args, "--run", str(export)]) == 2  # never overwrite a previous run


def test_train_rejects_modified_export_and_missing_result(collection, trainer, monkeypatch):
    config, workspace = collection
    args, output = trainer
    prepared = preparation.prepare_directory(config, workspace, captions="existing")
    export = Path(prepared["outputs"]["export"]["path"])
    caption = next((export / "train").glob("*.txt"))
    original = caption.read_bytes()
    caption.write_text("changed")
    args.extend(["--run", str(export)])
    assert main(args) == 2 and not output.exists()
    caption.write_bytes(original)
    monkeypatch.setattr(training.subprocess, "run", lambda *a, **kw: SimpleNamespace(returncode=0))
    assert main(args) == 2 and (output / "training.json").exists()


def test_character_review_then_matched_previews(collection, trainer, monkeypatch):
    config, workspace = collection
    args, output = trainer
    source = {p.name: p.read_bytes() for p in config.source.iterdir()}
    calls = []
    launch = training.subprocess.run

    def fit(command, **kwargs):
        assert Path(command[1]).name == "clip_budget.py"
        calls.append("fit")

    def review(folder, pairs, warning):
        assert len(pairs) == 2 and folder == output
        (folder / "exclude.json").write_text(json.dumps([pairs[1]["file_name"]]))
        target = folder / "images" / pairs[0]["file_name"]
        target.with_suffix(".txt").write_text("green shirt", encoding="utf-8")
        calls.append("review")

    def watch(folder, command, cwd, env, total=0):
        assert folder == output
        if total:
            assert total == 12
            launch(command, cwd=cwd, env=env)
            calls.append("train")
        else:
            assert Path(command[2]).name == "training_preview.py"
            calls.append("preview")
            return str(folder / "grids" / "preview")

    monkeypatch.setattr(training.subprocess, "run", fit)
    monkeypatch.setattr(training, "review", review)
    monkeypatch.setattr(training, "watch", watch)
    args += [
        str(config.source),
        "--workspace",
        str(workspace),
        "--character",
        "--review-before-training",
    ]
    assert main(args) == 0
    assert calls == ["fit", "review", "fit", "train", "preview"]
    plan = json.loads((output / "training.json").read_text(encoding="utf-8"))
    task = plan["config"]["process"][0]
    assert task["trigger_word"] == "example" and not task["train"]["disable_sampling"]
    assert task["save"]["save_every"] == task["sample"]["sample_every"] == 3
    assert len(task["sample"]["prompts"]) == 2 and not task["sample"]["walk_seed"]
    assert plan["meta"]["held_out"] == plan["meta"]["excluded"] == 1
    assert [row["text"] for row in read_pairs(output)] == ["example, green shirt"]
    assert len(list((output / "images").glob("*.png"))) == 1
    assert {p.name: p.read_bytes() for p in config.source.iterdir()} == source


def test_repeated_white_backdrops_protect_enclosed_white_areas():
    image = Image.new("RGB", (128, 128), "white")
    assert backdrop_mask(image) is None
    ImageDraw.Draw(image).rectangle((24, 24, 104, 104), outline="black", width=4)
    mask = backdrop_mask(image)
    assert mask.getpixel((0, 0)) == 0
    assert mask.getpixel((64, 64)) == 255
