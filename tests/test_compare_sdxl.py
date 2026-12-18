import base64
import io
import json
from pathlib import Path

import pytest
from PIL import Image


@pytest.fixture
def pair(tmp_path, monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[1] / "scripts"))
    import compare_sdxl as engine

    weights = tmp_path / "weights" / "test.safetensors"
    weights.parent.mkdir()
    weights.write_bytes(b"adapter")
    base = tmp_path / "base.safetensors"
    base.touch()
    request = {"settings": engine.defaults("example"), "model": str(base), "weights": str(weights)}
    images = Image.new("RGB", (4, 4), "red"), Image.new("RGB", (4, 4), "blue")
    monkeypatch.setattr(engine, "generate", lambda *args: images)
    return engine, request, images


def test_private_preview_stays_in_memory_until_saved(tmp_path, pair):
    engine, request, images = pair
    request["save"] = False
    result = engine.compare(tmp_path, request)
    assert len(result["preview"]) == 2 and not (tmp_path / "comparisons").exists()
    folder = engine.save_pair(tmp_path, result["record"], *images)
    record = json.loads((folder / "settings.json").read_text(encoding="utf-8"))
    assert record["settings"] == request["settings"]
    for name, original in zip(("without", "with"), images, strict=True):
        with Image.open(folder / f"{name}.png") as saved:
            assert saved.tobytes() == original.tobytes()


def test_cancel_and_invalid_strength_publish_nothing(tmp_path, pair, monkeypatch):
    engine, request, _ = pair
    monkeypatch.setattr(engine, "ticket", tmp_path / "closed")
    with pytest.raises(InterruptedError):
        engine.compare(tmp_path, request)
    request["settings"]["strength"] = "nan"
    with pytest.raises(ValueError, match="strength"):
        engine.compare(tmp_path, request)
    assert not (tmp_path / "comparisons").exists()


def test_grid_rejects_ambiguous_or_oversized_plans(tmp_path, pair):
    engine, request, _ = pair
    for levels in ("", "0", "0.8, .80", "nan", "2.01"):
        with pytest.raises(ValueError, match="strength"):
            engine.plan_grid(tmp_path, [request["weights"]], levels)
    with pytest.raises(ValueError, match="training run"):
        engine.plan_grid(tmp_path, [request["model"]], "1")
    with pytest.raises(ValueError, match="64"):
        engine.plan_grid(tmp_path, [request["weights"]] * 33, "0.8 1")


def test_private_grid_streams_one_base_then_isolated_rows_and_can_be_saved(
    tmp_path, pair, monkeypatch, capsys
):
    engine, request, _ = pair
    late = Path(request.pop("weights"))
    early = late.with_name("other.safetensors")
    for file, step in ((late, 1250), (early, 250)):
        header = json.dumps(
            {
                "__metadata__": {"training_info": json.dumps({"step": step})},
                "test": {"data_offsets": [0, 1]},
            }
        ).encode()
        file.write_bytes(len(header).to_bytes(8, "little") + header + b"x")
    request.update(checkpoints=[late, early], strengths="1.2, 0.8", save=False)
    request["settings"].pop("strength")

    class Pipeline:
        active = None
        strength = 0

        def load_lora_weights(self, folder, weight_name, **kwargs):
            assert self.active is None
            self.active = Path(folder) / weight_name

        def unload_lora_weights(self):
            self.active = None

        def set_adapters(self, name, adapter_weights):
            self.strength = adapter_weights

        def get_active_adapters(self):
            return ["comparison"] if self.active else []

        def render(self, label, index):
            row = [None, early, late].index(self.active)
            return Image.new("RGB", (4, 4), (row, round(10 * self.strength), index))

    def load(model, settings, count):
        assert settings == request["settings"] and count == 5
        pipe = Pipeline()
        return pipe, pipe.render

    monkeypatch.setattr(engine, "load_renderer", load)
    result = engine.compare(tmp_path, request)
    assert "result" not in result and not (tmp_path / "grids").exists()
    record = result["grid"]
    assert [row["step"] for row in record["rows"]] == [250, 1250]
    assert record["strengths"] == [1.2, 0.8]
    events = map(json.loads, capsys.readouterr().out.splitlines())
    images = []
    for event in events:
        if "grid_cell" in event:
            assert event["grid_cell"] == len(images)
            with Image.open(io.BytesIO(base64.b64decode(event["png"]))) as image:
                images.append(image.copy())
    assert [image.getpixel((0, 0)) for image in images] == [
        (0, 0, 0),
        (1, 12, 1),
        (1, 8, 2),
        (2, 12, 3),
        (2, 8, 4),
    ]
    folder = engine.save_grid(tmp_path, record, images)
    assert json.loads((folder / "settings.json").read_text(encoding="utf-8")) == record
    with Image.open(folder / "grid.png") as sheet:
        sheet.verify()
    for name, original in zip(engine.grid_files(record), images, strict=True):
        with Image.open(folder / name) as saved:
            assert saved.tobytes() == original.tobytes()
