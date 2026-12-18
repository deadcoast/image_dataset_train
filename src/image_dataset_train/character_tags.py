"""Condense comma-separated character tags for the framing actually trained."""

from collections import Counter

_COLORS = (
    "black brown blonde blond red orange pink purple blue aqua green grey gray silver "
    "white yellow gold violet teal amber hazel"
).split()
_HAIR = {f"{color} hair" for color in _COLORS}
_EYES = {f"{color} eyes" for color in _COLORS}
_FRAMES = {"portrait", "upper body", "full body", "cowboy shot", "lower body", "close-up"}
_VIEW = {
    "looking back",
    "from behind",
    "from side",
    "profile",
    "looking at viewer",
    "looking away",
    "from above",
    "from below",
    "head tilt",
    "selfie",
}
_EXPRESSION = {
    "smile",
    "open mouth",
    "closed eyes",
    "tongue out",
    "frown",
    "crying",
    "angry",
    "grin",
    "surprised",
    "one eye closed",
    "blush",
}
_POSE = {"standing", "sitting", "walking", "lying", "on one knee", "kneeling", "squatting"}
_HAIRSTYLE = ("tails", "ponytail", "braid", "braids", "bangs", "bun", "buns", "sidelocks")
_HEAD = (
    "hair",
    "eyes",
    "hat",
    "headwear",
    "headband",
    "hairband",
    "mask",
    "glasses",
    "earrings",
    "ears",
    "horns",
    "fangs",
    "nose",
    "freckles",
    "hair ornament",
    "ribbon",
)
_TOP = (
    "shirt",
    "blouse",
    "bra",
    "top",
    "dress",
    "jacket",
    "hoodie",
    "bodysuit",
    "sweater",
    "jumpsuit",
    "swimsuit",
    "coat",
    "collar",
    "necktie",
    "sleeves",
    "bandages",
    "cape",
    "uniform",
    "corset",
    "necklace",
    "shoulders",
    "cleavage",
    "topless",
    "nude",
)
_BOTTOM = (
    "boots",
    "heels",
    "shoes",
    "socks",
    "footwear",
    "barefoot",
    "shorts",
    "jeans",
    "leggings",
    "panties",
    "pants",
    "skirt",
    "thighhighs",
    "pantyhose",
    "stockings",
)
_NOISE = {
    "teeth",
    "toes",
    "toenails",
    "toenail polish",
    "feet",
    "stomach",
    "kneepits",
    "arms",
    "legs",
    "thighs",
    "collarbone",
    "jewelry",
    "holding",
    "lips",
    ":d",
    ":)",
}


def _tags(text: str) -> list[str]:
    tags = (s.strip().lower().replace("_", " ") for s in text.split(","))
    return list(dict.fromkeys(tag for tag in tags if tag))


def identity_traits(captions: list[str]) -> set[str]:
    """Bind a color to the trigger only with clear, repeated evidence."""
    if len(captions) < 3:
        return set()
    counts = Counter(tag for caption in captions for tag in _tags(caption))
    traits = set()
    for colors in (_HAIR, _EYES):
        dominant = [tag for tag in colors if counts[tag] * 3 >= len(captions) * 2]
        if len(dominant) == 1:
            traits.add(dominant[0])
    return traits


def conflicting_traits(text: str, traits: set[str]) -> bool:
    """Leave ambiguous, missing and intentionally multicolored tags alone."""
    tags = set(_tags(text))
    hair = tags & _HAIR
    if tags & {"gradient hair", "multicolored hair", "two-tone hair", "streaked hair"}:
        return False
    return bool(traits & _HAIR) and len(hair) == 1 and not hair & traits


def character_caption(
    text: str, trigger: str, framing: str, traits: set[str], *, crop: bool = False
) -> str:
    """Preserve descriptive tags while removing redundant or out-of-frame detail."""
    tags = _tags(text)
    if not framing:
        framing = next((tag for tag in tags if tag in _FRAMES), "")
    skip = _NOISE | _FRAMES | {trigger.strip().lower().replace("_", " ")}
    if trigger:
        skip |= traits
        if traits & _EYES and set(tags) & traits & _EYES:
            skip |= _EYES
    if any(t.endswith(" background") and t != "simple background" for t in tags):
        skip.add("simple background")
    # Prefer specific clothing tags such as "black dress" over "dress".
    for tag in tags:
        if " " in tag and tag.endswith(_TOP + _BOTTOM + _HEAD):
            skip.add(tag.rsplit(" ", 1)[1])
    if "walking" in tags:
        skip.add("standing")

    def priority(tag: str) -> int:
        if tag in {"solo", "1girl", "1boy", "1woman", "1man"}:
            return 0
        if tag in _VIEW or tag in _EXPRESSION or tag.endswith(_HAIRSTYLE):
            return 1
        if tag.endswith("background") or tag in {"indoors", "outdoors", "scenery"}:
            return 2
        if tag.endswith(_HEAD) or tag in {"nsfw", "explicit", "rating:explicit"}:
            return 3
        if not crop and tag in _POSE:
            return 1
        if framing != "portrait" and tag.endswith(_TOP):
            return 3
        if not crop:
            return 3 if tag.endswith(_BOTTOM) else 4
        return 5

    keep = [tag for tag in tags if tag not in skip and priority(tag) < 5]
    ordered = [trigger.strip(), framing, *sorted(keep, key=priority)]
    return ", ".join(t for t in ordered[:18] if t)
