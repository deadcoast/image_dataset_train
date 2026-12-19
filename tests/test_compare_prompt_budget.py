from pathlib import Path
from types import SimpleNamespace

import pytest


class Clip:
    def __init__(self, limit):
        self.model_max_length = limit

    def __call__(self, text, *, truncation, verbose):
        assert not truncation
        return SimpleNamespace(input_ids=["<start>", *text.split(), "<end>"])

    def decode(self, ids, *, skip_special_tokens):
        assert skip_special_tokens
        return " ".join(ids)


@pytest.fixture
def engine(monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[1] / "scripts"))
    import compare_sdxl

    return compare_sdxl


@pytest.mark.parametrize("limits", [(6, 10), (10, 6)])
def test_clip_boundary_and_negative_prompt(engine, limits):
    pipe = SimpleNamespace(tokenizer=Clip(limits[0]), tokenizer_2=Clip(limits[1]))
    text = "adult woman black leotard"
    engine.check_prompt_budget(pipe, [text], text)
    with pytest.raises(ValueError, match="Prompt 1.*7 tokens.*limit 6.*barefoot"):
        engine.check_prompt_budget(pipe, [text + " barefoot"], "")
    with pytest.raises(ValueError, match="Negative prompt.*extra limbs"):
        engine.check_prompt_budget(pipe, [text], "bad hands bad anatomy extra limbs")


def test_truncation_message_includes_the_entire_split_word(engine):
    class SplitClip(Clip):
        def __call__(self, text, **options):
            return super().__call__(text.replace("leotard", "le otard"), **options)

    pipe = SimpleNamespace(tokenizer=SplitClip(6), tokenizer_2=Clip(6))
    with pytest.raises(ValueError, match="keep “leotard, barefoot”"):
        engine.check_prompt_budget(pipe, ["adult woman black leotard, barefoot"], "")


def test_no_grid_cell_renders_when_a_later_prompt_overflows(engine, tmp_path, monkeypatch):
    model = tmp_path / "base.safetensors"
    model.touch()
    weights = tmp_path / "checkpoint.safetensors"
    weights.touch()
    row = {"step": 80, "weights": str(weights)}
    pipe = SimpleNamespace(tokenizer=Clip(20), tokenizer_2=Clip(6))
    monkeypatch.setattr(engine, "plan_grid", lambda *_: ([row], [1.0]))
    monkeypatch.setattr(engine, "load_renderer", lambda *_: (pipe, pytest.fail))
    prompts = ["adult woman", "adult woman walking in black leotard"]
    request = dict(
        model=model,
        checkpoints=[weights],
        strengths=[1.0],
        settings=dict(engine.defaults(""), negative_prompt=""),
        prompts=prompts,
        seeds=[42, 137, 2026],
    )
    with pytest.raises(ValueError, match="Prompt 2.*black leotard"):
        engine.grid(tmp_path, request)
    assert prompts[1] == "adult woman walking in black leotard"
    assert not (tmp_path / "grids").exists()
