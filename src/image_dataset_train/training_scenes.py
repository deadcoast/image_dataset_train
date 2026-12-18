"""Fixed clothed preview scenes shared by the trainer and the comparison viewer."""


def character_subject(run):
    counts = {"1girl": 0, "1boy": 0}
    for path in (run / "images").glob("*.txt"):
        tags = {tag.strip() for tag in path.read_text(encoding="utf-8-sig").lower().split(",")}
        for tag in counts:
            counts[tag] += tag in tags
    if counts["1girl"] > 2 * counts["1boy"]:
        return "adult woman"
    if counts["1boy"] > 2 * counts["1girl"]:
        return "adult man"
    return "adult"


def default_scenes(run, preset, trigger):
    prefix = f"{trigger}, " if trigger else ""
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
