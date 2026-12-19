"""Fixed clothed preview scenes shared by the trainer and the comparison viewer."""


def character_subject(run):
    women = men = 0
    for path in (run / "images").glob("*.txt"):
        tags = {tag.strip() for tag in path.read_text(encoding="utf-8-sig").lower().split(",")}
        women += bool({"1girl", "adult woman"} & tags)
        men += bool({"1boy", "adult man"} & tags)
    if women > 2 * men:
        return "adult woman"
    if men > 2 * women:
        return "adult man"
    return "adult"


def default_scenes(run, preset, trigger):
    prefix = f"{trigger}, " if trigger else ""
    if preset == "curated" and trigger in ("ruth-warbux", "ruth-mk02"):
        # Test the face without spelling out her eye color or freckles. Use a
        # new outfit and setting for the stride, away from the white studio.
        subject = f"{prefix}solo, adult woman, black side braid, bangs, fully clothed"
        return {
            "Ruth portrait": f"{subject}, face close-up, open smile, gold hoops, "
            "navy jersey, white background, anime illustration, best quality",
            "Walking on the track": f"{subject}, full body, walking towards viewer, "
            "front heel down, trailing heel raised, relaxed arms, green jacket, black jeans, "
            "white sneakers, outdoor running track, sunlight, anime illustration, best quality",
        }
    if preset == "style":
        return {
            "Coastal town": prefix + "coastal town at sunset, harbor, stone bridges, calm water",
            "Still life": prefix + "ceramic vase, wildflowers, wooden table, morning sunlight",
        }
    if preset == "concept":
        subject = trigger or "main subject"
        return {
            "Studio": f"{subject}, centered composition, soft studio light, simple background",
            "Outdoors": f"{subject}, outdoors, garden path, golden afternoon light",
        }
    subject = f"{prefix}solo, {character_subject(run)}, fully clothed, general"
    return {
        "Café portrait": f"{subject}, upper body portrait, looking at viewer, gentle smile, "
        "denim jacket, white shirt, outdoor cafe, warm sunlight, best quality",
        "Park walk": f"{subject}, full body, walking, side view, green sweater, black jeans, "
        "ankle boots, park path, autumn trees, best quality",
    }
