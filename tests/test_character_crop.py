from PIL import Image

from image_dataset_train.character_crop import crop_box


def test_crop_tracks_offset_head_on_plain_backdrop_and_scales():
    for k in (1, 2):
        image = Image.new("RGB", (400 * k, 600 * k), "white")
        image.paste("navy", (230 * k, 40 * k, 330 * k, 125 * k))
        image.paste("teal", (200 * k, 125 * k, 360 * k, 560 * k))
        original = image.tobytes()
        portrait = crop_box(image, "portrait")
        torso = crop_box(image, "upper body")
        assert portrait and torso
        x0, y0, x1, y1 = portrait
        assert 0 < x0 < 230 * k < 330 * k < x1 <= image.width
        assert 0 <= y0 < 40 * k < 125 * k < y1 < torso[3] < image.height
        assert abs((x0 + x1) / 2 - 280 * k) < 6 * k
        assert image.tobytes() == original


def test_crop_declines_inconclusive_silhouette():
    image = Image.new("RGB", (400, 600), "black")
    assert crop_box(image, "portrait") is None
    image.paste("white", (100, 90, 200, 140))
    assert crop_box(image, "portrait") is None
    image.paste("white", (0, 300, 400, 600))
    assert crop_box(image, "upper body") is None
