"""Frame a single standing figure against a plain backdrop, or abstain."""

from statistics import median

from PIL import Image


def crop_box(image: Image.Image, framing: str) -> tuple[int, int, int, int] | None:
    """Estimate the head from the upper silhouette of a tagged solo full-body image."""
    if framing not in {"portrait", "upper body"} or not 0.4 <= image.width / image.height <= 1.5:
        return None
    # Use a small, aspect-preserving sample. Check the side borders rather than
    # the top and bottom, which the hair and feet can legitimately touch.
    h = min(128, image.height)
    if h < 48:
        return None
    w = round(image.width * h / image.height)
    pixels = image.resize((w, h), Image.Resampling.BOX).convert("RGB").load()
    border = [pixels[x, y] for y in range(h) for x in (0, w - 1)]
    red, green, blue = (median(channel) for channel in zip(*border, strict=True))

    def difference(rgb):
        r, g, b = rgb
        return max(abs(r - red), abs(g - green), abs(b - blue))

    if sum(difference(p) > 18 for p in border) > len(border) * 0.05:
        return None
    rows = [[x for x in range(w) if difference(pixels[x, y]) > 40] for y in range(h)]
    active = [y for y, r in enumerate(rows) if len(r) >= 2]
    if len(active) < h * 0.55:
        return None
    top = active[0]
    height = active[-1] + 1 - top
    if top > h * 0.32 or len(active) < height * 0.92:
        return None

    # Locate the head independently of the frame center and any outstretched arms.
    head = rows[top : top + round(0.18 * height)]
    xs = [x for r in head for x in r]
    left, right = min(xs), max(xs) + 1
    span = right - left
    if not 0.08 * height <= span <= 0.5 * height or left == 0 or right == w:
        return None
    if len(xs) < len(head) * span * 0.32:
        return None

    # Include a margin around hair and headwear. Keep an upper-body view
    # deep enough to include the waist even when the head is narrow.
    fraction = 0.28 if framing == "portrait" else 0.46
    depth = max(height * fraction, span * 0.95)
    width = min(w, depth * 1.14)
    x = max(0, min((left + right - width) / 2, w - width))
    y = max(0, top - height * 0.035)
    return (
        round(x * image.width / w),
        round(y * image.height / h),
        round((x + width) * image.width / w),
        round((top + depth) * image.height / h),
    )
