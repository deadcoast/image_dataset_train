import hashlib
import json
from pathlib import Path

import pytest
from PIL import Image


@pytest.fixture
def previous(tmp_path, monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[1] / "scripts"))
    import matched_comparison as match

    engine = match.engine
    monkeypatch.setattr(engine, "SIZES", ("8 × 8",))
    monkeypatch.setattr(engine, "saved_step", lambda _: 1750)
    monkeypatch.setattr(engine, "load_renderer", lambda *_: pytest.fail("Unexpected GPU load"))
    model = tmp_path / "base.safetensors"
    model.touch()
    config = {"process": [{"model": {"name_or_path": str(model)}}]}

    def checkpoint(name):
        folder = tmp_path / name
        path = folder / "weights" / "adapter.safetensors"
        path.parent.mkdir(parents=True)
        path.write_bytes(name.encode())
        (folder / "training.json").write_text(json.dumps({"config": config}))
        return path

    candidate, baseline = checkpoint("candidate"), checkpoint("previous")
    rows = [
        {"step": 1750, "run": "unrelated", "lora_sha256": "other"},
        {
            "step": 1750,
            "run": "previous",
            "label": "Saved baseline",
            "lora_sha256": hashlib.sha256(baseline.read_bytes()).hexdigest(),
        },
    ]
    paths = []
    for prompt in ("outdoors", "indoors"):
        folder = tmp_path / "previous" / "grids" / prompt
        folder.mkdir(parents=True)
        settings = engine.defaults("subject")
        settings.pop("strength")
        settings["prompt"] = prompt
        record = dict(
            model=str(model),
            scheduler=settings["sampler"],
            settings=settings,
            rows=rows,
            strengths=[0.5, 1.0],
            prompts=[prompt],
            seeds=[42, 137],
            prompt_labels=[prompt.title()],
            title=prompt,
            review_pick="outdated",
        )
        paths.append(folder / "settings.json")
        paths[-1].write_text(json.dumps(record), encoding="utf-8")
        for i, name in enumerate(engine.grid_files(record)):
            Image.new("RGB", (8, 8), (i, 0, 0)).save(folder / name)
    return match, (tmp_path / "candidate", baseline, candidate, paths)


def test_only_renders_new_column_once_across_grids(previous, monkeypatch):
    match, args = previous
    engine = match.engine
    events = []

    def render(label, index, case):
        events.append(case)
        return Image.new("RGB", (8, 8), (20 + index, 0, 0))

    def load(model, settings, count):
        events.append(count)
        return object(), render

    monkeypatch.setattr(engine, "load_renderer", load)
    monkeypatch.setattr(engine, "install_adapter", lambda pipe, weights: events.append(weights))
    monkeypatch.setattr(engine, "activate", lambda pipe, strength: events.append(strength))
    assert match.compare(*args, dry_run=True) == [] and not events
    saved = match.compare(*args)
    assert events == [
        4,
        args[2],
        1.0,
        ("outdoors", 42),
        ("outdoors", 137),
        ("indoors", 42),
        ("indoors", 137),
    ]
    for i, folder in enumerate(saved):
        data = json.loads((folder / "settings.json").read_text(encoding="utf-8"))
        assert data["prompt_labels"] == [data["title"].title()]
        assert [row["label"] for row in data["rows"]] == ["Saved baseline", "candidate"]
        assert data["strengths"] == [1.0] and "review_pick" not in data
        red = []
        for name in engine.grid_files(data):
            with Image.open(folder / name) as im:
                red.append(im.getpixel((0, 0))[0])
        assert red == [0, 4, 20 + 2 * i, 5, 9, 21 + 2 * i]
    # A comparison already containing the same candidate costs no extra renders.
    before = events.copy()
    assert match.compare(*args) == saved
    assert events == before
    match.compare(*args[:3], [saved[0] / "settings.json"])
    assert events == before
    args[2].write_bytes(b"replaced candidate")
    with pytest.raises(ValueError, match="SHA-256"):
        match.compare(*args[:3], [saved[0] / "settings.json"])
    assert events == before


def test_checks_all_sources_before_loading_any_model(previous):
    match, args = previous
    path = args[-1][-1]
    record = json.loads(path.read_text(encoding="utf-8"))
    for changed, error in [
        ({"seeds": [137, 42]}, "seed"),
        ({"strengths": [0.5]}, "strength"),
        ({"model": str(args[1])}, "base model"),
        ({"scheduler": "Euler"}, "sampler"),
        ({"settings": {**record["settings"], "guidance": 7}}, "CFG"),
    ]:
        path.write_text(json.dumps({**record, **changed}), encoding="utf-8")
        with pytest.raises(ValueError, match=error):
            match.compare(*args)
    args[1].write_bytes(b"changed in place")
    with pytest.raises(ValueError, match="SHA-256"):
        match.compare(*args)
    assert not (args[0] / "grids").exists()


def test_recheck_one_prompt_and_seed_then_expand_without_repeating(previous, monkeypatch):
    match, args = previous
    engine = match.engine
    path = args[-1][0]
    args = (*args[:3], [path])
    source = json.loads(path.read_text(encoding="utf-8"))
    source["prompts"].append("standing")
    source["prompt_labels"].append("Full body")
    path.write_text(json.dumps(source), encoding="utf-8")
    for i, name in enumerate(engine.grid_files(source)):
        Image.new("RGB", (8, 8), (i, 0, 0)).save(path.parent / name)

    events = []

    def render(label, index, case):
        events.append(case)
        return Image.new("RGB", (8, 8), (99, 0, 0))

    monkeypatch.setattr(engine, "load_renderer", lambda *_: (object(), render))
    monkeypatch.setattr(engine, "install_adapter", lambda *_: None)
    monkeypatch.setattr(engine, "activate", lambda *_: None)
    saved = match.compare(*args, prompt_number=2, seed=137)
    assert events == [("standing", 137)]
    record = json.loads((saved[0] / "settings.json").read_text(encoding="utf-8"))
    assert record["prompts"] == ["standing"] == [record["settings"]["prompt"]]
    assert record["seeds"] == [137] == [record["settings"]["seed"]]
    assert record["prompt_labels"] == ["Full body"]
    red = []
    for name in engine.grid_files(record):
        with Image.open(saved[0] / name) as im:
            red.append(im.getpixel((0, 0))[0])
    assert red == [15, 19, 99]

    assert match.compare(*args, prompt_number=2, seed=137) == saved
    match.compare(*args, prompt_number=2)
    assert events == [("standing", 137), ("standing", 42)]
    match.compare(*args, prompt_number=2, seed=42)
    assert len(events) == 2
    match.compare(*args, seed=42)
    assert events[2:] == [("outdoors", 42)]
    with pytest.raises(ValueError, match="prompt number"):
        match.compare(*args, prompt_number=0)
    with pytest.raises(ValueError, match="Seed 41"):
        match.compare(*args, seed=41)

    # A sweep with another checkpoint in the middle can satisfy a later individual retry.
    sweep = dict(record, rows=[record["rows"][0], {"step": 87, "run": "other"}, record["rows"][1]])
    sweep["prompts"] = ["another pose"]
    sweep["settings"] = dict(record["settings"], prompt="another pose")
    images = [Image.new("RGB", (8, 8), (i, 0, 0)) for i in range(4)]
    engine.save_grid(args[0], sweep, images)
    available = {}
    retry = dict(sweep, rows=record["rows"])
    match._existing(args[0], retry, available)
    with Image.open(available[("another pose", 137)]) as im:
        assert im.getpixel((0, 0))[0] == 3
    changed = dict(retry, settings=dict(retry["settings"], pose_steps=6))
    incompatible = {}
    match._existing(args[0], changed, incompatible)
    assert not incompatible
