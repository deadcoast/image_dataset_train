"""One dependency-free JSON publication primitive for metadata and saved state."""

from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path

_NOTE_PREFIX = "Atomic JSON: "


def json_error_message(error: BaseException) -> str:
    """Retain this writer's recovery context when a caller renders only a message."""
    notes = (
        note
        for note in getattr(error, "__notes__", ())
        if isinstance(note, str) and note.startswith(_NOTE_PREFIX)
    )
    return "\n".join((str(error), *notes))


def atomic_json(path: Path, value: object, *, overwrite: bool = True) -> None:
    """Flush and synchronize an owned sibling file before replacing ``path``.

    JSON formatting and accepted values match the original writers. A failure
    preserves its original exception and adds destination/stage/cleanup notes.
    Before replacement, only this invocation's temporary file is cleaned up.
    Once replacement is attempted, an exception can arrive after it succeeded:
    leave the pending name untouched and report an unconfirmed outcome instead
    of deleting a potentially reused name. Inspect the target and pending path
    before retrying; a pending file alone never establishes publication.
    Parent directories remain available for recovery.

    This synchronizes file contents before atomic replacement. It does not sync
    directory metadata, promise power-loss durability, or coordinate concurrent
    writers. Callers retain their locks, revision checks and transaction ownership.
    A failed raw-descriptor close is not retried: the OS may already have closed
    it and reused its number, so that failure leaves closure unconfirmed.

    With ``overwrite=False``, publish by an exclusive sibling hard link instead
    of replacement. An existing destination survives even when created by a
    concurrent writer. Filesystems without hard-link publication fail without an
    overwrite fallback. Until the temporary link is removed, the two names refer
    to the same file and must not be edited as independent recovery copies.
    """
    if type(overwrite) is not bool:
        raise ValueError("overwrite must be a boolean")
    descriptor = None
    stream = None
    temporary = None
    stage = "creating the parent directory"
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        stage = "creating the temporary file"
        descriptor, temporary = tempfile.mkstemp(prefix=".pending-", dir=path.parent)
        stage = "opening the temporary stream"
        # Keep one explicit descriptor owner even if construction or close fails.
        stream = os.fdopen(descriptor, "w", encoding="utf-8", newline="\n", closefd=False)
        stage = "serializing/writing JSON"
        json.dump(value, stream, ensure_ascii=False, sort_keys=True, indent=2)
        stage = "writing the trailing newline"
        stream.write("\n")
        stage = "flushing the temporary file"
        stream.flush()
        stage = "synchronizing the temporary file"
        os.fsync(descriptor)
        stage = "closing the temporary stream"
        closing, stream = stream, None
        closing.close()
        stage = "closing the temporary descriptor"
        closing_descriptor, descriptor = descriptor, None
        os.close(closing_descriptor)
        # Set the boundary before the call: signal delivery may follow a successful
        # rename before Python can record success. Path existence cannot prove ownership.
        if overwrite:
            stage = "replacing the destination"
            os.replace(temporary, path)
        else:
            stage = "publishing without replacement"
            os.link(temporary, path)
            stage = "removing the published temporary link"
            os.unlink(temporary)
        return
    except BaseException as error:
        if stage in {"publishing without replacement", "removing the published temporary link"}:
            outcome = (
                "publication outcome is unconfirmed"
                if stage == "publishing without replacement"
                else "destination publication succeeded; temporary-link cleanup is unconfirmed"
            )
            error.add_note(f"{_NOTE_PREFIX}{outcome} while {stage}; target: {path}.")
            error.add_note(
                f"{_NOTE_PREFIX}pending path left untouched: {temporary}. "
                "If both names exist they may share one file; do not edit either as an "
                "independent copy. Inspect both names before retrying. No overwrite "
                "fallback, rollback or automatic retry was performed."
            )
            raise
        if stage == "replacing the destination":
            error.add_note(
                f"{_NOTE_PREFIX}publication outcome is unconfirmed while {stage}; target: {path}."
            )
            error.add_note(
                f"{_NOTE_PREFIX}pending path left untouched: {temporary}. "
                "Replacement may have succeeded and this name may have been reused. "
                "Inspect the destination and pending path before retrying the original "
                "operation; no rollback or automatic retry was performed."
            )
            raise
        error.add_note(f"{_NOTE_PREFIX}publication failed while {stage}; target: {path}.")
        if stage == "closing the temporary descriptor":
            error.add_note(
                f"{_NOTE_PREFIX}descriptor closure is unconfirmed; close was not retried "
                "because the descriptor may already have been closed and reused."
            )
        if stream is not None:
            try:
                stream.close()
            except BaseException as cleanup_error:
                error.add_note(
                    f"{_NOTE_PREFIX}temporary stream close failed: "
                    f"{type(cleanup_error).__name__}: {cleanup_error}"
                )
        if descriptor is not None:
            try:
                os.close(descriptor)
            except BaseException as cleanup_error:
                error.add_note(
                    f"{_NOTE_PREFIX}temporary descriptor close failed: "
                    f"{type(cleanup_error).__name__}: {cleanup_error}"
                )
        if temporary is not None:
            try:
                Path(temporary).unlink(missing_ok=True)
            except BaseException as cleanup_error:
                error.add_note(
                    f"{_NOTE_PREFIX}could not remove temporary file {temporary}: "
                    f"{type(cleanup_error).__name__}: {cleanup_error}. "
                    "It may remain; do not treat it as published. "
                    "Resolve the failure and retry the original operation."
                )
            else:
                error.add_note(f"{_NOTE_PREFIX}temporary file removed: {temporary}.")
        raise
