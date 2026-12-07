"""Exclusive JSON publication shares durable staging and preserves ambiguous outcomes."""

import errno
import json

import pytest

from image_dataset_train import atomic_json as persistence


def test_exclusive_json_has_identical_serialization_and_no_pending_link(tmp_path):
    expected, actual = tmp_path / "replace.json", tmp_path / "exclusive.json"
    value = {"猫": [1, "literal\nvalue"], "empty": None}
    persistence.atomic_json(expected, value)
    persistence.atomic_json(actual, value, overwrite=False)
    assert actual.read_bytes() == expected.read_bytes()
    assert not list(tmp_path.glob(".pending-*"))


def test_racing_destination_survives_without_replace_fallback(tmp_path, monkeypatch):
    path = tmp_path / "result.json"
    link = persistence.os.link

    def race(source, destination):
        path.write_bytes(b"concurrent winner")
        return link(source, destination)

    monkeypatch.setattr(persistence.os, "link", race)
    monkeypatch.setattr(persistence.os, "replace", lambda *a: pytest.fail("overwrite fallback"))
    with pytest.raises(FileExistsError) as caught:
        persistence.atomic_json(path, {"new": 1}, overwrite=False)
    assert path.read_bytes() == b"concurrent winner"
    assert "unconfirmed" in " ".join(caught.value.__notes__)
    assert len(list(tmp_path.glob(".pending-*"))) == 1


@pytest.mark.parametrize("interrupt", [False, True])
def test_link_then_error_preserves_both_names_and_original_exception(
    tmp_path, monkeypatch, interrupt
):
    path = tmp_path / "result.json"
    error = KeyboardInterrupt("after link") if interrupt else OSError("after link")
    link = persistence.os.link

    def ambiguous(source, destination):
        link(source, destination)
        raise error

    monkeypatch.setattr(persistence.os, "link", ambiguous)
    with pytest.raises(type(error)) as caught:
        persistence.atomic_json(path, {"new": 1}, overwrite=False)
    assert caught.value is error
    pending = list(tmp_path.glob(".pending-*"))
    assert len(pending) == 1 and pending[0].samefile(path)
    assert json.loads(path.read_bytes()) == {"new": 1}
    assert "share one file" in " ".join(error.__notes__)


@pytest.mark.parametrize("remove_first", [False, True])
def test_published_target_survives_temporary_cleanup_failure(tmp_path, monkeypatch, remove_first):
    path = tmp_path / "result.json"
    unlink = persistence.os.unlink
    error = OSError("cleanup unavailable")

    def failed_cleanup(temporary, *args, **kwargs):
        if remove_first:
            unlink(temporary, *args, **kwargs)
        raise error

    monkeypatch.setattr(persistence.os, "unlink", failed_cleanup)
    with pytest.raises(OSError) as caught:
        persistence.atomic_json(path, {"new": 1}, overwrite=False)
    assert caught.value is error and json.loads(path.read_bytes()) == {"new": 1}
    assert "publication succeeded" in " ".join(error.__notes__)
    assert len(list(tmp_path.glob(".pending-*"))) == (0 if remove_first else 1)


def test_unsupported_exclusive_publication_has_no_copy_or_replace_fallback(tmp_path, monkeypatch):
    path = tmp_path / "result.json"
    error = OSError(errno.EOPNOTSUPP, "no hard links")

    def unsupported(*args):
        raise error

    monkeypatch.setattr(persistence.os, "link", unsupported)
    monkeypatch.setattr(persistence.os, "replace", lambda *a: pytest.fail("overwrite fallback"))
    with pytest.raises(OSError) as caught:
        persistence.atomic_json(path, {"new": 1}, overwrite=False)
    assert caught.value is error and not path.exists()
    assert len(list(tmp_path.glob(".pending-*"))) == 1


def test_exclusive_link_only_runs_after_complete_synced_bytes(tmp_path, monkeypatch):
    path = tmp_path / "result.json"
    fsync, link = persistence.os.fsync, persistence.os.link
    events = []

    def synced(descriptor):
        fsync(descriptor)
        events.append("synced")

    def publish(source, destination):
        assert events == ["synced"]
        from pathlib import Path

        assert json.loads(Path(source).read_bytes()) == {"new": 1}
        link(source, destination)
        events.append("published")

    monkeypatch.setattr(persistence.os, "fsync", synced)
    monkeypatch.setattr(persistence.os, "link", publish)
    persistence.atomic_json(path, {"new": 1}, overwrite=False)
    assert events == ["synced", "published"]
