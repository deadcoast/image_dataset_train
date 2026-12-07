"""Detached observations of current work, independent of durable job state.

Observers are optional and best effort: an ordinary observer exception disables
that observer. Interrupts still propagate, after disabling the observer so a
terminal notification cannot replace the original interruption. Legacy callbacks
keep their existing behavior.
"""

from __future__ import annotations

from collections.abc import Callable
from contextlib import contextmanager
from dataclasses import dataclass
from functools import wraps
from uuid import uuid4

ProgressObserver = Callable[[dict], None]


@dataclass
class _Sink:
    observer: ProgressObserver | None
    invocation_id: str
    job_id: str | None
    sequence: int = 0

    def send(self, event: dict) -> None:
        self.sequence += 1
        if self.observer is None:
            return
        value = {
            "schema_version": 1,
            "invocation_id": self.invocation_id,
            "job_id": self.job_id,
            "sequence": self.sequence,
            **event,
        }
        try:
            self.observer(value)
        except BaseException as exc:
            self.observer = None
            if not isinstance(exc, Exception):
                raise


class ProgressReporter:
    """Share invocation ordering while binding observations to a real attempt."""

    def __init__(
        self,
        observer: ProgressObserver | None,
        *,
        stage: str,
        job_id: str | None = None,
        attempt: str | None = None,
        disposition: str = "executed",
        _sink: _Sink | None = None,
    ) -> None:
        self._sink = _sink or _Sink(observer, uuid4().hex, job_id)
        self.stage = stage
        self.attempt = attempt
        self.disposition = disposition

    def child(self, stage: str, *, attempt=None, disposition="executed") -> ProgressReporter:
        return ProgressReporter(
            None, stage=stage, attempt=attempt, disposition=disposition, _sink=self._sink
        )

    def emit(
        self,
        scope: str,
        event: str,
        metric: str | None,
        unit: str | None,
        completed: int | None,
        total: int | None,
        **details,
    ) -> None:
        self._sink.send(
            {
                "stage": self.stage,
                "attempt": self.attempt,
                "disposition": self.disposition,
                "scope": scope,
                "event": event,
                "metric": metric,
                "unit": unit,
                "completed": completed,
                "total": total,
                **details,
            }
        )

    def message(self, message: str) -> None:
        self.emit("work", "message", None, None, None, None, message=message)

    @contextmanager
    def stage_boundary(self):
        try:
            self.emit("stage", "started", "checkpoint", "receipts", 0, 1)
            yield
        except BaseException as exc:
            # Preserve the operation's original failure even if another observer
            # interrupts while receiving its terminal observation.
            try:
                self.emit("stage", terminal_event(exc), "checkpoint", "receipts", 0, 1)
            except BaseException:
                pass
            raise
        else:
            # The caller has durably checkpointed or verified the existing receipt.
            self.emit("stage", "completed", "checkpoint", "receipts", 1, 1)


def terminal_event(exc: BaseException) -> str:
    return "cancelled" if isinstance(exc, KeyboardInterrupt) else "failed"


class ProgressCallback:
    """Keep the legacy text callback callable without changing stage hook signatures."""

    def __init__(self, callback: Callable[[str], None], reporter: ProgressReporter) -> None:
        self.callback = callback
        self.reporter = reporter

    def __call__(self, message: str) -> None:
        self.callback(message)


class WorkProgress:
    def __init__(self, reporter: ProgressReporter) -> None:
        self.reporter = reporter
        self.metrics: dict[str, tuple[str, int, int | None]] = {}

    def define(self, metric: str, unit: str, total: int | None = None) -> None:
        self.metrics[metric] = (unit, 0, total)
        self.reporter.emit("work", "started", metric, unit, 0, total)

    def update(self, metric: str, completed: int) -> None:
        unit, previous, total = self.metrics[metric]
        if completed == previous:
            return
        self.metrics[metric] = (unit, completed, total)
        self.reporter.emit("work", "progress", metric, unit, completed, total)

    def finish(self, event: str) -> None:
        for metric, (unit, completed, total) in self.metrics.items():
            self.reporter.emit("work", event, metric, unit, completed, total)

    def message(self, message: str) -> None:
        self.reporter.message(message)


def observed_work(stage: str):
    """Add lifecycle observations around a leaf without changing its public callback."""

    def decorate(function):
        @wraps(function)
        def wrapped(*args, **kwargs):
            observer = kwargs.get("on_progress")
            reporter = (
                observer
                if isinstance(observer, ProgressReporter)
                else ProgressReporter(observer, stage=stage)
            )
            work = WorkProgress(reporter)
            kwargs["on_progress"] = work
            try:
                result = function(*args, **kwargs)
            except BaseException as exc:
                try:
                    work.finish(terminal_event(exc))
                except BaseException:
                    pass
                raise
            work.finish("completed")
            return result

        return wrapped

    return decorate
