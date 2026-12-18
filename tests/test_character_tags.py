from image_dataset_train.character_tags import (
    character_caption,
    conflicting_traits,
    identity_traits,
)


def test_identity_needs_a_clear_consensus():
    captions = ["black hair, blue eyes", "black_hair, blue eyes", "red hair, blue eyes"]
    traits = identity_traits(captions)
    assert traits == {"blue eyes", "black hair"}
    assert conflicting_traits(captions[-1], traits)
    for ambiguous in ("red eyes", "red hair, black hair", "red hair, gradient hair"):
        assert not conflicting_traits(ambiguous, traits)
    assert not identity_traits(captions[:2])
    assert not identity_traits(["brown hair", "white hair"] * 3)


def test_crop_captions_match_visible_framing():
    text = (
        "My_Hero, black hair, green eyes, smile, solo, shirt, standing, white shirt, "
        "red skirt, leather boots, full body, looking back, twintails, simple background, "
        "blue background, smile"
    )
    traits = {"black hair", "green eyes"}
    original = character_caption(text, "My_Hero", "", traits).split(", ")
    assert original[:2] == ["My_Hero", "full body"]
    assert {"white shirt", "red skirt", "leather boots", "standing"} <= set(original)
    assert not {"my hero", "black hair", "green eyes", "shirt", "simple background"} & set(original)
    for framing in ("portrait", "upper body"):
        tags = character_caption(text, "My_Hero", framing, traits, crop=True).split(", ")
        assert tags[:2] == ["My_Hero", framing]
        assert {"twintails", "looking back", "blue background", "smile"} <= set(tags)
        assert not {"red skirt", "leather boots", "standing", "full body"} & set(tags)
        assert ("white shirt" in tags) == (framing == "upper body")
        assert len(tags) == len(set(tags))


def test_prioritize_scene_over_excess_tags():
    text = ", ".join(f"detail {n}" for n in range(30)) + ", indoors, sitting, nsfw, red dress"
    tags = character_caption(text, "sample", "full body", set()).split(", ")
    assert len(tags) <= 18
    assert {"indoors", "sitting", "nsfw", "red dress"} <= set(tags)
