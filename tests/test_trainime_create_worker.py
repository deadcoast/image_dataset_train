import hashlib
import json
from datetime import datetime
from pathlib import Path
from unittest.mock import Mock

import pytest
from PIL import Image


@pytest.mark.parametrize("mode", ["standard", "detail", "failure", "cancel"])
def test_create_preserves_standard_and_publishes_only_finished_passes(
    tmp_path, monkeypatch, capsys, mode
):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[1] / "scripts"))
    import compare_sdxl as engine

    model = tmp_path / "base.safetensors"
    model.touch()
    weights = tmp_path / "weights" / "stride.safetensors"
    weights.parent.mkdir()
    weights.write_bytes(b"trained adapter")
    settings = dict(engine.defaults("ruth"), seed=137, strength=1.0)
    scene = "Café"
    pipe = Mock()
    pipe.get_active_adapters.return_value = ["comparison"]
    first = Image.new("RGB", (8, 12), "blue")
    detail = Image.new("RGB", (12, 18), "green")
    render = Mock(return_value=first)
    load = Mock(return_value=(pipe, render))
    monkeypatch.setattr(engine, "load_renderer", load)
    monkeypatch.setattr(engine, "saved_step", lambda _: 80)
    error = {"failure": RuntimeError, "cancel": InterruptedError}.get(mode)
    refine = Mock(return_value=detail, side_effect=error)
    monkeypatch.setattr(engine, "refine_detail", refine)
    request = dict(
        action="create",
        model=model,
        weights=weights,
        scene=scene,
        settings=settings,
        fine=mode != "standard",
    )
    if error:
        with pytest.raises(error):
            engine.compare(tmp_path, request)
        (folder,) = (tmp_path / "creations").iterdir()
    else:
        folder = Path(engine.compare(tmp_path, request)["result"])

    load.assert_called_once_with(model, settings, 1, studio=True)
    pipe.load_lora_weights.assert_called_once()
    pipe.set_adapters.assert_called_once_with("comparison", adapter_weights=1.0)
    render.assert_called_once()
    if mode == "standard":
        refine.assert_not_called()
    else:
        refine.assert_called_once_with(pipe, first, settings)
        assert json.loads(capsys.readouterr().out.splitlines()[0]) == {"standard": str(folder)}

    record = json.loads((folder / "settings.json").read_text(encoding="utf-8"))
    assert datetime.fromisoformat(record.pop("created")).tzinfo is not None
    expected = dict(
        scene=scene,
        model=str(model),
        base_file=[model.stat().st_size, model.stat().st_mtime_ns],
        weights=str(weights),
        generator="Trainime SDXL",
        lora_sha256=hashlib.sha256(weights.read_bytes()).hexdigest(),
        step=80,
        settings=settings,
        image="standard.png",
        resolution=list(first.size),
    )
    files = {"standard.png": first}
    if mode == "detail":
        files["detail.png"] = detail
        expected.update(
            image="detail.png",
            resolution=list(detail.size),
            refinement={"scale": 1.5, "steps": 24, "strength": 0.30},
        )
    assert record == expected
    assert {file.name for file in folder.iterdir()} == {*files, "settings.json"}
    for name, original in files.items():
        with Image.open(folder / name) as saved:
            assert saved.size == original.size and saved.tobytes() == original.tobytes()
    if not error:
        assert engine.compare(tmp_path, request) == {"result": str(folder), "reused": True}
        assert load.call_count == 1
        assert render.call_count == 1
        changed = dict(request, settings=dict(settings, seed=42))
        assert "reused" not in engine.compare(tmp_path, changed)
        assert render.call_count == 2
