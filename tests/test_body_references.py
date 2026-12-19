import hashlib
import json

from PIL import Image
from test_training import trainer as trainer
from test_training_refine import prior as prior

from image_dataset_train import training
from image_dataset_train.cli import main
from image_dataset_train.training_pairs import read_pairs


def test_refine_adds_only_reviewed_unique_originals(prior, tmp_path, monkeypatch):
    old, output, cmd = prior
    first, second = tmp_path / "front view.png", tmp_path / "walking.png"
    Image.new("RGB", (10, 16), "blue").save(first)
    Image.new("RGB", (12, 18), "orange").save(second)
    first.with_suffix(".txt").write_text("old-id, standing, blue shirt")
    reserved = old / "images/held.png"
    Image.new("RGB", (12, 14), "red").save(reserved)
    files = [first, second, first, reserved, old / "images/original.png"]
    cmd += ["--body-references", *map(str, files), "--reduce-head-weight"]
    assert main([arg for arg in cmd if arg != "--review-before-training"]) == 2
    assert not output.exists()
    calls = []

    def review(run, pairs, warning):
        calls.append("review")
        assert "Added 2" in warning and "Skipped 3" in warning
        assert len(pairs) == 4
        for item, path in zip(pairs[2:], files[:2], strict=True):
            assert item["source"] == str(path)
            assert item["origin_hash"] == hashlib.sha256(path.read_bytes()).hexdigest()
            assert item["head_attenuation_end"] == 0.18 and not item["crop"]
            assert (run / "images" / item["file_name"]).read_bytes() == path.read_bytes()
        assert pairs[2]["text"] == "old-id, standing, blue shirt"
        assert pairs[3]["text"] == "old-id, solo, adult woman, full body"
        (run / "images" / pairs[2]["file_name"]).with_suffix(".txt").write_text("old-id, side")

    monkeypatch.setattr(training, "review", review)
    monkeypatch.setattr(training.subprocess, "run", lambda *a, **kw: calls.append("fit"))
    assert main(cmd) == 0
    assert calls == ["review", "fit"]
    assert read_pairs(output)[2]["text"] == "old-id, side"
    mask_name = read_pairs(output)[2]["file_name"]
    with Image.open(output / "masks" / mask_name) as mask:
        assert mask.getpixel((5, 0)) < 50
        assert mask.getpixel((5, 8)) == 255
    assert first.with_suffix(".txt").read_text() == "old-id, standing, blue shirt"
    assert not second.with_suffix(".txt").exists()
    assert json.loads((output / "training.json").read_text())["meta"]["held_out"] == 5
