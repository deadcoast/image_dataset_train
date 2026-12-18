import json

from image_dataset_train.preview_pick import _pick, _recurring, suggest

TRAITS = {"blue eyes", "black hair"}
PROMPTS = ["solo, white shirt", "solo, green sweater"]


def test_pick_matches_traits_and_avoids_extra_people():
    matches = [TRAITS | {"white shirt"}, TRAITS | {"green sweater"}]
    predictions = {
        250: [TRAITS, TRAITS],
        500: matches,
        750: [TRAITS | {"2girls", "white shirt", "freckles"}, TRAITS | {"green sweater"}],
        1000: [TRAITS | {"freckles"}, {"green sweater"}],
    }
    pick = _pick(TRAITS, {"freckles"}, PROMPTS, predictions)
    assert pick["step"] == 500
    assert "blue eyes 2/2" in pick["reason"] and "black hair 2/2" in pick["reason"]


def test_pick_abstains_without_repeated_evidence_and_breaks_ties():
    weak = {250: [TRAITS, set()], 500: [set(), {"blue eyes"}]}
    assert _pick(TRAITS, set(), PROMPTS, weak) is None
    same = {step: [TRAITS, TRAITS] for step in (250, 500, 750, 1000)}
    pick = _pick(TRAITS, set(), PROMPTS, same)
    assert pick["step"] == 500 and "Tied" in pick["reason"]
    assert _pick(TRAITS, set(), PROMPTS, {500: same[500]}) is None


def test_recurring_uses_distinct_sources_and_missing_model_is_optional(tmp_path, monkeypatch):
    pairs = [
        {"text": "solo, freckles, twintails"},
        {"text": "solo, freckles, twintails", "crop": [0, 0, 10, 10]},
        {"text": "solo, freckles, long hair"},
    ]
    (tmp_path / "pairs.jsonl").write_text("\n".join(map(json.dumps, pairs)))
    assert _recurring(tmp_path) == {"freckles"}
    (tmp_path / "training.json").write_text(
        json.dumps({"meta": {"preset": "character", "traits": sorted(TRAITS)}})
    )
    record = {
        "rows": [{"step": 250}, {"step": 500}],
        "prompts": PROMPTS,
        "seeds": [137],
        "strengths": [1.0],
    }
    (tmp_path / "settings.json").write_text(json.dumps(record))
    monkeypatch.setenv("TRAINIME_HOME", str(tmp_path))
    assert suggest(tmp_path, tmp_path) is None
    assert not (tmp_path / "models").exists()
