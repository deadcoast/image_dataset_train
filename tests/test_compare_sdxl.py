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


def test_optional_pose_steps_are_recorded_only_when_used(pair):
    engine, request, _ = pair
    settings = request["settings"]
    assert engine.validate(dict(settings, pose_steps="0")) == settings
    assert engine.validate(dict(settings, pose_steps="6"))["pose_steps"] == 6
    with pytest.raises(ValueError, match="Base-only"):
        engine.validate(dict(settings, pose_steps=settings["steps"]))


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


def test_prompt_and_seed_validation_and_legacy_sampler(pair):
    engine, request, _ = pair
    assert engine.grid_axes("first, tag\n\n second", "0, 137 2026", 2) == (
        ["first, tag", "second"],
        [0, 137, 2026],
    )
    for prompts, seeds in [
        ("", "0"),
        ("x\nx", "0"),
        ("x", ""),
        ("x", "-1"),
        ("x", "42,042"),
        ("x", "4294967296"),
        ("x", "1.2"),
    ]:
        with pytest.raises(ValueError):
            engine.grid_axes(prompts, seeds, 2)
    with pytest.raises(ValueError, match="64"):
        engine.grid_axes("a\nb", "0 1 2", 11)
    settings = request["settings"]
    assert settings.pop("sampler") == "Euler a"
    assert engine.validate(settings)["sampler"] == "Euler"


def test_full_body_presets_switch_cleanly_and_keep_the_scene(monkeypatch):
    pytest.importorskip("tkinter")
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[1] / "scripts"))
    from trainime_compare import BODY_PRESETS, full_body_prompt, softer_contours

    scene = (
        "example, solo, 35 year old adult woman, upper body portrait, jacket, anime illustration"
    )
    edited = scene
    for preset in BODY_PRESETS:
        edited = full_body_prompt(edited, preset)
        assert edited == full_body_prompt(scene, preset)
        assert edited.startswith("example, solo, full body, standing, feet visible, empty hands, ")
        assert edited.endswith("35 year old adult woman, jacket, anime illustration")
        assert "portrait" not in edited
    seated = full_body_prompt("example, seated, holding a cup, large_breasts", "Small · slim")
    assert "mature adult" in seated and "seated, holding a cup" in seated
    assert "empty hands" not in seated and "standing" not in seated
    assert "large_breasts" not in seated
    assert "standing" in full_body_prompt("id, running shorts, running shoes", "Medium · soft")
    side = full_body_prompt(
        "id, front view, standing, arms at sides, 35 year old adult woman, black leotard",
        "Small · slim",
        {"Upper chest": "shallow chest", "Bust": "medium breasts"},
        view="Side view",
    )
    assert "from side, profile" in side and "shallow chest" in side
    assert "medium breasts" in side and "small breasts" not in side
    assert "front view" not in side and "standing sideways" in side
    old = (
        "ruth, compact build, athletic, toned thighs, defined calves, fit, defined shoulders, "
        "firm glutes, 35 year old adult woman, navy shorts, outdoor track"
    )
    for name in BODY_PRESETS:
        revised = full_body_prompt(old, name)
        assert "navy shorts, outdoor track" in revised
        for tag in (
            "athletic",
            "toned thighs",
            "defined calves",
            "fit",
            "defined shoulders",
            "firm glutes",
        ):
            assert tag not in revised.split(", ")
    assert "toned thighs" in full_body_prompt(old, "Small · slim", {"Thighs": "toned thighs"})
    walking = full_body_prompt("id, standing, front view, 35 year old adult woman", "Small · slim",
                               view="Walking")
    assert "walking, facing right" in walking and "standing" not in walking
    assert "front view" not in walking
    avoid = softer_contours("blur, thick_thighs")
    assert avoid.startswith("blur, thick_thighs, muscular female")
    assert "thick thighs" not in avoid and softer_contours(avoid) == avoid


def test_medium_pair_replaces_legacy_build_and_keeps_manual_overrides(monkeypatch):
    pytest.importorskip("tkinter")
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[1] / "scripts"))
    from trainime_compare import BUILD_SETS, build_name, full_body_prompt

    old = (
        "ruth, solo, full body, from side, walking, facing right, looking ahead, mid-stride, "
        "medium build, soft waist, medium breasts, rounded hips, soft thighs, "
        "moderate chest depth, 35 year old adult woman, black leotard, barefoot, anime illustration"
    )
    pair = BUILD_SETS["Medium pair • natural and soft"]
    natural, soft = [full_body_prompt(old, name, view="Walking") for name in pair]
    assert build_name(old) == build_name(soft) == pair[1]
    assert build_name(natural) == pair[0]
    for prompt in (natural, soft):
        assert prompt.count("small breasts") == 1
        assert "medium breasts" not in prompt and "mid-stride" not in prompt
        assert "heel down, trailing toes on ground, contact shadow" in prompt
        assert "35 year old adult woman, black leotard, barefoot" in prompt
    assert "straight hips, slender legs" in natural
    assert "soft belly, rounded hips, soft thighs" in soft
    standing = full_body_prompt(soft, pair[1], view="Front")
    assert "rounded hips, plump thighs" in standing
    assert full_body_prompt(standing, pair[1], view="Walking") == soft
    assert full_body_prompt(soft, pair[0], view="Walking") == natural
    custom = full_body_prompt(
        soft, pair[1], {"Bust": "medium breasts", "Hips": "straight hips"}, view="Front"
    )
    assert "medium breasts" in custom and "small breasts" not in custom
    assert "straight hips" in custom and "rounded hips" not in custom
    assert "trailing toes" not in custom and "contact shadow" not in custom


def test_foot_view_preserves_both_edges_of_a_long_stride(monkeypatch):
    pytest.importorskip("tkinter")
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[1] / "scripts"))
    from trainime_grid import frame_image

    image = Image.new("RGB", (832, 1216))
    image.putpixel((0, 1215), (255, 0, 0))
    image.putpixel((831, 1215), (0, 0, 255))
    feet = frame_image(image, "Feet + floor")
    assert feet.size == (832, 416)
    assert feet.tobytes() == image.crop((0, 800, 832, 1216)).tobytes()


def test_same_step_from_two_runs_retains_identity_and_separate_files(tmp_path, pair, monkeypatch):
    engine, request, _ = pair
    monkeypatch.setattr(engine, "saved_step", lambda _: 2000)

    def run(name, base, **meta):
        folder = tmp_path / name
        weights = folder / "weights" / name / "final.safetensors"
        weights.parent.mkdir(parents=True)
        weights.touch()
        config = {"process": [{"model": {"name_or_path": str(base)}}]}
        (folder / "training.json").write_text(
            json.dumps({"config": config, "meta": meta}), encoding="utf-8"
        )
        return weights

    original = run("first", request["model"])
    other = run("other", tmp_path / "other-base.safetensors")
    new = run(
        "updated",
        request["model"],
        display_name="Revised",
        compare_to="first",
        compare_to_label="Original",
    )
    folder = tmp_path / "updated"
    with pytest.raises(ValueError, match="same base"):
        engine.plan_grid(folder, [new, other], "1")
    with pytest.raises(ValueError, match="training step"):
        engine.plan_grid(folder, [new, new], "1")
    rows, levels = engine.plan_grid(folder, [new, original], "1")
    assert [item["label"] for item in rows] == ["Original", "Revised"]
    assert [item["weights"] for item in rows] == [str(original), str(new)]
    record = {
        "rows": rows,
        "strengths": levels,
        "settings": request["settings"],
        "model": request["model"],
    }
    names = list(engine.grid_files(record))
    assert len(set(names)) == 3
    images = [Image.new("RGB", (10, 10), color) for color in ("red", "blue", "green")]
    saved = engine.save_grid(folder, record, images)
    for name, tile in zip(names, images, strict=True):
        with Image.open(saved / name) as result:
            assert tile.tobytes() == result.tobytes()


@pytest.mark.parametrize("multi", [False, True])
def test_private_grid_streams_matching_bases_then_isolated_rows_and_can_be_saved(
    tmp_path, pair, monkeypatch, capsys, multi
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
    cases = [(request["settings"]["prompt"], 42)]
    if multi:
        request.update(prompts=[cases[0][0], "second scene"], seeds=[42, 137])
        cases = [(p, s) for p in request["prompts"] for s in request["seeds"]]

    class Pipeline:
        active = None
        strength = 0

        def load_lora_weights(self, folder, weight_name, **kwargs):
            assert self.active is None
            self.active = Path(folder) / weight_name

        def unload_lora_weights(self):
            self.active = None
            self.strength = 0

        def set_adapters(self, name, adapter_weights):
            self.strength = adapter_weights

        def get_active_adapters(self):
            return ["comparison"] if self.active else []

        def render(self, label, index, case):
            assert cases[index // 5] == case
            row = [None, early, late].index(self.active)
            return Image.new("RGB", (4, 4), (row, round(10 * self.strength), index))

    def load(model, settings, count):
        assert settings == request["settings"] and count == 5 * len(cases)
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
    assert engine.grid_cases(record) == cases
    assert len(set(engine.grid_files(record))) == 5 * len(cases)
    assert [image.getpixel((0, 0)) for image in images] == [
        (row, strength, i * 5 + j)
        for i in range(len(cases))
        for j, (row, strength) in enumerate([(0, 0), (1, 12), (1, 8), (2, 12), (2, 8)])
    ]
    folder = engine.save_grid(tmp_path, record, images)
    assert json.loads((folder / "settings.json").read_text(encoding="utf-8")) == record
    with Image.open(folder / "grid.png") as sheet:
        sheet.verify()
    for name, original in zip(engine.grid_files(record), images, strict=True):
        with Image.open(folder / name) as saved:
            assert saved.tobytes() == original.tobytes()
