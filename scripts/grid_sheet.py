"""Render a labeled, prompt-free contact sheet from a Trainime comparison."""

from math import ceil
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

INK, TEAL, MUTED = "#192b38", "#076b63", "#496173"
PAPER, WASH, MINT = "#ffffff", "#eff4f5", "#9ce5d9"


def _font(size, bold=False):
    for face in (
        ("segoeuib.ttf", "DejaVuSans-Bold.ttf") if bold else ("segoeui.ttf", "DejaVuSans.ttf")
    ):
        try:
            return ImageFont.truetype(face, size)
        except OSError:
            pass
    return ImageFont.load_default(size=size)


def sheet(record, images, *, tile_width=310):
    """Keep each comparison row next to its matching baseline, even after wrapping."""
    rows, strengths = record["rows"], record["strengths"]
    settings = record["settings"]
    prompts = len(record.get("prompts", [None]))
    seeds = record["seeds"] if "seeds" in record else [settings["seed"]]
    cases = prompts * len(seeds)
    variants = len(rows) * len(strengths)
    if not cases or not variants or len(images) != cases * (1 + variants):
        raise ValueError("Expected a baseline and every step and strength per prompt and seed.")
    if any(image.size != images[0].size for image in images):
        raise ValueError("All grid images must have the same size.")

    named = any(row.get("label") for row in rows)
    multi = cases > 1 or named
    tile = max(190 if multi else 100, tile_width)
    height = round(tile * images[0].height / images[0].width)
    gap, edge, gutter = 8, 18, 114
    if multi:
        # Balance wrapped rows so the final row isn't just a single orphaned cell.
        groups = ceil(variants / 5)
        per_group = ceil(variants / groups)
        gutter = 174
        display_rows = cases * groups
    else:
        per_group = len(strengths)
        display_rows = len(rows)
    columns = per_group + 1
    width = 2 * edge + gutter + columns * (tile + gap) - gap
    heading, stripe = 112, 68 if named else 44
    pitch = height + stripe + 14
    canvas = Image.new("RGB", (width, heading + display_rows * pitch + 6), WASH)
    draw = ImageDraw.Draw(canvas)
    title, sub, number = _font(31, True), _font(17), _font(23, True)
    small = _font(15, True)

    def text(x, y, value, font, color, anchor="lm", limit=None):
        if limit and draw.textlength(value, font=font) > limit:
            while value and draw.textlength(value + "…", font=font) > limit:
                value = value[:-1]
            value += "…"
        draw.text((x, y), value, fill=color, font=font, anchor=anchor)

    run = record.get("title") or (
        "Compare LoRAs" if named else Path(rows[0]["weights"]).parent.name
    )
    model = Path(record["model"]).name
    right = width - edge
    seed = f"Prompts  {prompts}    ·    Seeds  {len(seeds)}" if multi else f"Seed  {seeds[0]}"
    details = (
        f"{settings.get('sampler', 'Euler')}   ·   {settings['steps']} sampling steps   ·   "
        f"Guidance {settings['guidance']:g}   ·   {settings['size']}"
    )
    if settings.get("pose_steps"):
        details += f"   ·   {settings['pose_steps']} base-only steps"
    draw.rectangle((0, 0, width, heading - 1), fill=INK)
    text(edge, 21, "TRAINIME   /   MODEL COMPARISON", small, MINT)
    text(right, 51, seed, number, PAPER, "rm")
    text(right, 85, details, sub, "#d4e0e6", "rm")
    text(edge, 51, run, title, PAPER, limit=width - 3 * edge - draw.textlength(seed, font=number))
    text(
        edge, 85, model, sub, "#d4e0e6", limit=width - 3 * edge - draw.textlength(details, font=sub)
    )

    if multi:
        combinations = [(row, weight) for row in rows for weight in strengths]
        scenes = record.get("prompt_labels", [])
        for case in range(cases):
            prompt, seed_idx = divmod(case, len(seeds))
            offset = case * (variants + 1)
            baseline = images[offset].resize((tile, height), Image.Resampling.LANCZOS)
            for group in range(groups):
                top = heading + (case * groups + group) * pitch
                mid = top + stripe // 2
                center = edge + gutter // 2
                scene = scenes[prompt] if prompt < len(scenes) else f"Prompt {prompt + 1}"
                text(center, mid, scene, sub, TEAL, "mm", gutter - 10)
                text(center, top + stripe + height // 2 - 12, "SEED", small, MUTED, "mm")
                text(center, top + stripe + height // 2 + 12, str(seeds[seed_idx]), sub, INK, "mm")
                x = edge + gutter
                text(x + tile // 2, mid, "Without LoRA", number, MUTED, "mm")
                canvas.paste(baseline, (x, top + stripe))
                start = group * per_group
                for index in range(start, min(start + per_group, variants)):
                    x += tile + gap
                    row, weight = combinations[index]
                    caption = f"{row['step']:,} steps   ·   Strength {weight}"
                    if named:
                        text(
                            x + tile // 2,
                            mid - 12,
                            row.get("label", "LoRA"),
                            number,
                            TEAL,
                            "mm",
                            tile,
                        )
                    text(x + tile // 2, mid + (14 if named else 0), caption, small, INK, "mm", tile)
                    image = images[offset + 1 + index]
                    canvas.paste(
                        image.resize((tile, height), Image.Resampling.LANCZOS), (x, top + stripe)
                    )
        return canvas

    baseline = images[0].resize((tile, height), Image.Resampling.LANCZOS)
    for row, checkpoint in enumerate(rows):
        top = heading + row * pitch
        text(edge + gutter // 2, top + stripe // 2, "STEP", small, MUTED, "mm")
        text(
            edge + gutter // 2,
            top + stripe + height // 2,
            f"{checkpoint['step']:,}",
            number,
            INK,
            "mm",
            gutter - 8,
        )
        for col in range(columns):
            x = edge + gutter + col * (tile + gap)
            if col == 0:
                image, caption, color = baseline, "Without LoRA", MUTED
            else:
                source = images[row * len(strengths) + col]
                image = source.resize((tile, height), Image.Resampling.LANCZOS)
                caption, color = f"× {strengths[col - 1]:g}", TEAL
            text(x + tile // 2, top + stripe // 2, caption, number, color, "mm")
            canvas.paste(image, (x, top + stripe))
    return canvas
