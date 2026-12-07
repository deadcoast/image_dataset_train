"""Source-bound native-pixel delivery for pair inspection; no review writes."""

import io
import json
from contextlib import contextmanager
from dataclasses import replace
from hashlib import sha256
from threading import Thread
from urllib.error import HTTPError
from urllib.parse import parse_qs, urlencode, urlsplit
from urllib.request import urlopen

import pytest
from PIL import Image, ImageDraw, ImageOps
from test_exports import reviewed as reviewed

from image_dataset_train.config import Config, ValidationConfig
from image_dataset_train.exporting import export_dataset
from image_dataset_train.qa import create_qa
from image_dataset_train.review_ui import ReviewSession, make_server
from image_dataset_train.reviews import _image_key, publish_groups, review_link
from image_dataset_train.runs import run_scan
from image_dataset_train.similarity import propose_similar


def snapshot(root):
    return {
        path.relative_to(root).as_posix(): sha256(path.read_bytes()).hexdigest()
        for path in root.rglob("*")
        if path.is_file()
    }


@pytest.fixture
def inspection(tmp_path, monkeypatch):
    monkeypatch.setenv("TRAINIME_HOME", str(tmp_path / "home"))
    source = tmp_path / "source [猫]"
    source.mkdir()
    alpha = Image.new("RGBA", (1009, 671), (12, 34, 56, 0))
    ImageDraw.Draw(alpha).rectangle((501, 211, 507, 215), fill=(53, 179, 241, 91))
    alpha.save(source / "alpha wide.png")
    (source / "alias.png").write_bytes((source / "alpha wide.png").read_bytes())
    tall = Image.new("RGB", (513, 1271), (91, 127, 237))
    ImageDraw.Draw(tall).rectangle((222, 577, 224, 579), fill=(19, 29, 39))
    tall.save(source / "tall.png")
    oriented = Image.new("RGB", (1081, 743), (251, 197, 137))
    ImageDraw.Draw(oriented).rectangle((0, 0, 251, 127), fill=(13, 93, 157))
    exif = Image.Exif()
    exif[274] = 6
    oriented.save(source / "rotated.jpg", exif=exif)
    palette = Image.new("P", (37, 29), 0)
    palette.putpalette([17, 31, 79, 139, 223, 47] + [0] * 762)
    palette.putpixel((11, 19), 1)
    palette.save(source / "palette.png", transparency=bytes([0, 151]))
    Image.new("LA", (43, 31), (97, 123)).save(source / "gray alpha.png")
    for path in source.iterdir():
        path.with_suffix(".txt").write_text("generated assistant fixture", encoding="utf-8")
    config = Config(
        source,
        tmp_path / "runs",
        ValidationConfig(min_short_side=1),
        reviews=tmp_path / "reviews",
        models=tmp_path / "models",
        scores=tmp_path / "scores",
        exports=tmp_path / "exports",
    )
    inventory, _ = run_scan(config)
    similarity, _ = propose_similar(config, inventory, max_distance=64)
    review_link(
        config,
        similarity,
        ["alpha wide.png", "tall.png"],
        "related",
        "Generated assistant fixture relationship",
    )
    groups, _ = publish_groups(config, similarity)
    report, _ = create_qa(config, groups)
    return config, report


def selected(session, path):
    result = session.compare(path, "tall.png" if path != "tall.png" else "alpha wide.png")
    pair = result["pair"]
    side = "left" if pair["left_source_path"] == path else "right"
    identifier = pair[f"{side}_image"].removeprefix("pair-image/")
    return pair, side, identifier


@contextmanager
def serving(inspection):
    config, report = inspection
    with make_server(config, report) as server:
        worker = Thread(target=server.serve_forever, daemon=True)
        worker.start()
        try:
            yield server
        finally:
            server.shutdown()
            worker.join(timeout=5)
            assert not worker.is_alive()


def fetch(server, relative):
    try:
        response = urlopen(server.url + relative, timeout=10)
    except HTTPError as error:
        response = error
    with response:
        assert response.headers["Cache-Control"] == "no-store"
        assert response.headers["X-Content-Type-Options"] == "nosniff"
        return response.status, response.headers["Content-Type"], response.read()


def test_registered_full_urls_bind_each_selected_path_and_hash(inspection, tmp_path):
    session = ReviewSession(*inspection)
    before = snapshot(tmp_path)
    pairs = session.pairs(decision="all")["pairs"]
    aliases = session.compare("alias.png", "alpha wide.png")["pair"]
    assert aliases["left_sha256"] == aliases["right_sha256"]
    assert aliases["left_full_image"] != aliases["right_full_image"]
    for pair in [*pairs, aliases]:
        for side in ("left", "right"):
            row = {
                "source_path": pair[f"{side}_source_path"],
                "sha256": pair[f"{side}_sha256"],
            }
            identifier = _image_key(row)
            assert pair[f"{side}_image"] == "pair-image/" + identifier
            assert pair[f"{side}_full_image"] == f"pair-image/{identifier}?resolution=full"
            assert session.pair_images[identifier] == row
    assert snapshot(tmp_path) == before


@pytest.mark.parametrize(
    "name",
    ["alpha wide.png", "alias.png", "tall.png", "rotated.jpg", "palette.png", "gray alpha.png"],
)
def test_full_pixels_match_oriented_native_source_with_transparency(inspection, tmp_path, name):
    session = ReviewSession(*inspection)
    _, _, identifier = selected(session, name)
    before = snapshot(tmp_path)
    raw, mime = session.pair_image(identifier, resolution="full")
    assert mime == "image/png"
    with Image.open(session.assessments.source / name) as source:
        expected = ImageOps.exif_transpose(source).convert("RGBA")
    with Image.open(io.BytesIO(raw)) as actual:
        assert actual.format == "PNG"
        assert actual.size == expected.size
        assert actual.mode == "RGBA"
        assert actual.tobytes() == expected.tobytes()
        assert actual.getexif().get(274, 1) == 1
    if name == "rotated.jpg":
        assert expected.size == (743, 1081)
    if name == "alpha wide.png":
        assert expected.getpixel((503, 213)) == (53, 179, 241, 91)
    assert snapshot(tmp_path) == before


def test_preview_stays_bounded_while_full_response_retains_small_details(inspection):
    session = ReviewSession(*inspection)
    _, _, identifier = selected(session, "alpha wide.png")
    preview, preview_type = session.pair_image(identifier)
    explicit, explicit_type = session.pair_image(identifier, resolution="preview")
    full, full_type = session.pair_image(identifier, resolution="full")
    assert preview == explicit and preview_type == explicit_type == "image/jpeg"
    assert full_type == "image/png"
    with Image.open(io.BytesIO(preview)) as small, Image.open(io.BytesIO(full)) as native:
        assert small.size == (640, 426) and small.mode == "RGB"
        assert native.size == (1009, 671)
        assert native.getpixel((503, 213)) == (53, 179, 241, 91)


@pytest.mark.parametrize("change", ["missing", "changed", "byte-limit", "pixel-limit"])
def test_full_read_rejects_unavailable_or_out_of_policy_source_and_retries(
    inspection, tmp_path, change
):
    session = ReviewSession(*inspection)
    _, _, identifier = selected(session, "alpha wide.png")
    source = session.assessments.source / "alpha wide.png"
    original = source.read_bytes()
    config = session.config
    if change == "missing":
        source.rename(source.with_suffix(".offline"))
    elif change == "changed":
        source.write_bytes(b"changed source content")
    else:
        limits = {"max_file_bytes": 1} if change == "byte-limit" else {"max_decode_pixels": 10}
        session.config = replace(config, validation=replace(config.validation, **limits))
    before = snapshot(tmp_path)
    with pytest.raises((OSError, ValueError)):
        session.pair_image(identifier, resolution="full")
    assert snapshot(tmp_path) == before
    if change == "missing":
        source.with_suffix(".offline").rename(source)
    elif change == "changed":
        source.write_bytes(original)
    session.config = config
    raw, mime = session.pair_image(identifier, resolution="full")
    assert mime == "image/png"
    with Image.open(io.BytesIO(raw)) as result:
        assert result.size == (1009, 671)


def test_missing_alias_does_not_silently_read_another_path(inspection):
    session = ReviewSession(*inspection)
    pair = session.compare("alias.png", "alpha wide.png")["pair"]
    (session.assessments.source / "alias.png").rename(session.assessments.source / "offline.bin")
    with pytest.raises(FileNotFoundError):
        session.pair_image(pair["left_image"].removeprefix("pair-image/"), resolution="full")
    raw, _ = session.pair_image(pair["right_image"].removeprefix("pair-image/"), resolution="full")
    with Image.open(io.BytesIO(raw)) as result:
        assert result.size == (1009, 671)


@pytest.mark.parametrize(
    "fault",
    [
        "invalid-bytes",
        "svg",
        "animated",
        "decoder-warning",
        "decoder-error",
        "decoder-syntax",
        "decoder-eof",
    ],
)
def test_full_decoder_failures_are_http_errors_without_evidence_writes(
    inspection, tmp_path, monkeypatch, fault
):
    with serving(inspection) as server:
        session = server.review_sessions[""]
        source = session.assessments.source / "unreadable.png"
        if fault == "animated":
            first = Image.new("RGBA", (23, 19), (1, 2, 3, 4))
            second = Image.new("RGBA", (23, 19), (5, 6, 7, 8))
            first.save(source, "PNG", save_all=True, append_images=[second], duration=100)
        else:
            source.write_bytes(
                b"<svg xmlns='http://www.w3.org/2000/svg'/>"
                if fault == "svg"
                else b"invalid pixels"
            )
        row = {"source_path": source.name, "sha256": sha256(source.read_bytes()).hexdigest()}
        identifier = _image_key(row)
        # Model a decoder failure after identity verification, not source drift.
        session.pair_images[identifier] = row
        if fault.startswith("decoder-"):

            def fail_open(*_args, **_kwargs):
                kind = {
                    "decoder-warning": Image.DecompressionBombWarning,
                    "decoder-error": Image.DecompressionBombError,
                    "decoder-syntax": SyntaxError,
                    "decoder-eof": EOFError,
                }[fault]
                raise kind("Generated decoder safety rejection")

            monkeypatch.setattr("image_dataset_train.review_ui.Image.open", fail_open)
        before = snapshot(tmp_path)
        status, mime, raw = fetch(server, f"pair-image/{identifier}?resolution=full")
        assert status == 400 and mime.startswith("application/json")
        assert json.loads(raw)["error"]
        assert snapshot(tmp_path) == before


@pytest.mark.parametrize(
    "query",
    [
        "resolution=original",
        "resolution=",
        "resolution=FULL",
        "resolution=full&resolution=preview",
        "resolution=full&resolution=full",
        "resolution=full&retry=one&retry=two",
        "resolution=full&unrecognized=yes",
    ],
)
def test_http_rejects_ambiguous_resolution_without_source_reads(inspection, monkeypatch, query):
    with serving(inspection) as server:
        session = server.review_sessions[""]
        _, _, identifier = selected(session, "alpha wide.png")

        def unexpected(*_args, **_kwargs):
            raise AssertionError("Malformed mode must not read source pixels")

        monkeypatch.setattr("image_dataset_train.review_ui._source_bytes", unexpected)
        status, mime, raw = fetch(server, f"pair-image/{identifier}?{query}")
        assert status == 400 and mime.startswith("application/json")
        assert "resolution" in json.loads(raw)["error"]


def test_http_full_and_preview_routes_are_fresh_read_only_and_bound_to_source(inspection, tmp_path):
    with serving(inspection) as server:
        before = snapshot(tmp_path)
        query = urlencode({"left": "alpha wide.png", "right": "rotated.jpg"})
        status, _, raw = fetch(server, "api/compare?" + query)
        assert status == 200
        pair = json.loads(raw)["pair"]
        path = pair["left_full_image"]
        assert parse_qs(urlsplit(path).query) == {"resolution": ["full"]}
        status, mime, full = fetch(server, path + "&retry=first-load")
        assert status == 200 and mime.startswith("image/png")
        with Image.open(io.BytesIO(full)) as result:
            assert result.size == (1009, 671)
            assert result.getpixel((503, 213)) == (53, 179, 241, 91)
        status, mime, preview = fetch(server, pair["left_image"] + "?retry=legacy")
        assert status == 200 and mime.startswith("image/jpeg")
        with Image.open(io.BytesIO(preview)) as result:
            assert max(result.size) == 640
        assert snapshot(tmp_path) == before
        source = inspection[0].source / pair["left_source_path"]
        original = source.read_bytes()
        source.write_bytes(b"modified after the previous image request")
        changed = snapshot(tmp_path)
        status, mime, error = fetch(server, path + "&retry=next-load")
        assert status == 400 and mime.startswith("application/json")
        assert "changed since inventory" in json.loads(error)["error"]
        assert snapshot(tmp_path) == changed
        source.write_bytes(original)
        status, _, retried = fetch(server, path + "&retry=restored")
        assert status == 200 and retried == full
        assert snapshot(tmp_path) == before


def test_unknown_full_identifier_is_rejected_without_writes(inspection, tmp_path):
    with serving(inspection) as server:
        before = snapshot(tmp_path)
        status, mime, raw = fetch(server, "pair-image/unknown?resolution=full")
        assert status == 400 and mime.startswith("application/json")
        assert json.loads(raw)["error"]
        assert snapshot(tmp_path) == before


def test_published_report_inspects_original_source_without_export_fallback(reviewed, tmp_path):
    config, groups, drafts = reviewed
    exported, _ = export_dataset(config, groups, captions_run=drafts)
    report, _ = create_qa(config, exported)
    session = ReviewSession(config, report)
    pair = session.compare("a.png", "b.png")["pair"]
    identifier = pair["left_image"].removeprefix("pair-image/")
    assert session.data["summary"]["split_state"] == "published"
    assert session.assessments.source == config.source.resolve()
    before = snapshot(tmp_path)
    original, mime = session.pair_image(identifier, resolution="full")
    assert mime == "image/png"
    assert snapshot(tmp_path) == before
    # The valid published copy remains readable, but is not the pair's source.
    offline = config.source.with_name("offline-source")
    config.source.rename(offline)
    changed = snapshot(tmp_path)
    with pytest.raises(FileNotFoundError):
        session.pair_image(identifier, resolution="full")
    report_image = next(
        key for key, row in session.entries.items() if row["source_path"] == "a.png"
    )
    assert session.image(report_image)[0]
    assert snapshot(tmp_path) == changed
    offline.rename(config.source)
    assert session.pair_image(identifier, resolution="full") == (original, mime)
    assert snapshot(tmp_path) == before
