# Inspect pair images at full resolution

Open a live reviewer with `dataset review-ui --run <qa-run>` and select
**Related pairs**. Each side loads the recorded source image at its native,
orientation-correct dimensions. Transparent areas appear over a checkerboard.
The displayed filename, dimensions and zoom percentage identify the image being
inspected. A small position map shows the visible portion of the whole image.

Use **Fit** to see the whole image, **100%** to inspect one decoded image pixel
per browser CSS pixel, and **+** or **−** to change magnification. Small images
stay at their native size in Fit mode. Drag inside a magnified image to pan;
movement stops at its image bounds. **Fit both images** restores whole-image
context without changing either relationship decision or reason.

**Synchronize views** aligns the other side to the last-operated image, then
applies zoom and relative-position changes to both sides. At a fixed magnification
both use the same image-pixel scale; their
visible areas can differ because their dimensions and aspect ratios differ.
Positions are bounded independently, so a fully visible dimension remains centered.
Fit mode fits each image to its own viewport. Turn synchronization off to inspect
the sides independently. Selecting another pair starts both sides in Fit mode.

## Keyboard inspection

Focus an image viewport by clicking it or using Tab. The following keys operate
that image while its viewport has focus:

| Key | Action |
| --- | --- |
| Arrow keys | Pan by a small step |
| Shift + arrow keys | Pan by a larger step |
| + or = | Zoom in |
| − | Zoom out |
| 1 | Set 100% |
| 0 or Home | Fit the image |

Arrow keys in an image viewport never move to another pair, including while an
image is unavailable. Outside the viewport, the existing
[pair navigation and save shortcuts](PAIR-REVIEW.md) remain available. Inspection
controls work while a relationship draft is unsaved; they do not save, discard or
rewrite that draft. Form fields retain their normal typing behavior.

## Unavailable images and recovery

A source file that is missing, has changed since inventory, exceeds configured
byte/pixel limits or cannot be decoded produces an unavailable-image message.
Only the affected side's inspection controls are disabled. Restore access to the
recorded source and choose **Retry left image** or **Retry right image**. Retry
checks the source again and retains the same pair's view settings and unsaved
form values. Keyboard focus moves from Retry to that image's viewport while it
loads; finishing the request does not pull focus away from another control.
Changed image content needs a new inventory and review; it is not
silently substituted into the old pair.

The viewer hides previous pixels while loading and ignores late responses for a
different pair. Choosing a different pair resets view state. A failed relationship
save keeps its draft; existing [conflict recovery](RELATIONSHIP-CONFLICTS.md) and
explicit pair reload remain separate actions. Inspection does not change a review
revision, write a derivative or grant dataset acceptance.

## Delivery contract

Live pair responses include `left_full_image` and `right_full_image`. These are
session-local URLs for `pair-image/<identity>?resolution=full`. The identity binds
the exact source path and SHA-256, so exact-byte aliases retain separate path
identities. Every request checks the recorded source bytes and configured limits.
Responses use `Cache-Control: no-store`; the browser also gives each load/retry a
fresh nonce to avoid reusing previously decoded pixels.

Full-resolution responses are decoded, EXIF-oriented RGBA PNGs created in memory,
with native spatial resolution and alpha. They are display images, not the
original encoded file or a guarantee of high-bit-depth or colorimetric fidelity.
Multi-frame images are rejected. This does not alter the source file, published
QA/export images or review history.

The existing `left_image`/`right_image` routes retain their bounded JPEG preview
contract. An older response with only a preview can still display it, but cannot
enable full-resolution inspection or claim 100% native pixels. Static QA reports
retain their existing snapshot behavior; pair inspection belongs to the live
reviewer. Human image-quality and dataset acceptance remain separately recorded.
