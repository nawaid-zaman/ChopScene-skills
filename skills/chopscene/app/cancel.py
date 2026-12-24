"""Cooperative cancellation shared by every step of the pipeline.

Each job has an Event. The worker thread running a job's task is "bound" to it, so
low-level code (ffmpeg, Whisper, downloads, AI requests) can ask `is_cancelled()`
without being passed anything.  `Cancelled` derives from BaseException on purpose:
it must sail through the many `except Exception` blocks that would otherwise
swallow it and retry.
"""
from __future__ import annotations

import threading


class Cancelled(BaseException):
    """Raised inside a worker when the user pressed Cancel."""


_events: dict[str, threading.Event] = {}
_clip_events: dict[tuple[str, str], threading.Event] = {}
_lock = threading.Lock()
_local = threading.local()


class _Either:
    """Looks like an Event that is set when the project OR the clip being worked on is cancelled."""

    def __init__(self, *events: threading.Event):
        self._events = events

    def is_set(self) -> bool:
        return any(e.is_set() for e in self._events)

    def wait(self, timeout: float | None = None) -> bool:
        step, waited = 0.05, 0.0
        while not self.is_set():
            if timeout is not None and waited >= timeout:
                return False
            threading.Event().wait(step)
            waited += step
        return True


def event(jid: str) -> threading.Event:
    with _lock:
        return _events.setdefault(jid, threading.Event())


def clip_event(jid: str, cid: str) -> threading.Event:
    with _lock:
        return _clip_events.setdefault((jid, cid), threading.Event())


def request(jid: str) -> None:
    event(jid).set()


def request_clip(jid: str, cid: str) -> None:
    clip_event(jid, cid).set()


def clear(jid: str) -> None:
    event(jid).clear()


def clear_clip(jid: str, cid: str) -> None:
    clip_event(jid, cid).clear()


def forget(jid: str) -> None:
    with _lock:
        _events.pop(jid, None)
        for k in [k for k in _clip_events if k[0] == jid]:
            _clip_events.pop(k, None)


def bind(jid: str | None, cid: str | None = None) -> None:
    _local.jid = jid
    _local.cid = cid


def context() -> tuple[str | None, str | None]:
    """The (project, clip) this thread is working for, so a helper thread can be bound to the same ones."""
    return getattr(_local, "jid", None), getattr(_local, "cid", None)


def bind_clip(cid: str | None) -> None:
    """Narrow this worker to one clip, so Cancel on that clip stops only it."""
    _local.cid = cid


def job_cancelled() -> bool:
    jid = getattr(_local, "jid", None)
    return bool(jid and event(jid).is_set())


def current_event():
    jid = getattr(_local, "jid", None)
    if not jid:
        return None
    cid = getattr(_local, "cid", None)
    return _Either(event(jid), clip_event(jid, cid)) if cid else event(jid)


def is_cancelled() -> bool:
    ev = current_event()
    return bool(ev and ev.is_set())


def check() -> None:
    if is_cancelled():
        raise Cancelled()
