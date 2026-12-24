"""Claude's desk: where ChopScene leaves its questions for Claude and picks up the answers.

ChopScene cannot call Claude. Claude, working in the person's own Claude Code session, runs `chopscene.py wait`; that
program ends as soon as there is something here, which gives Claude the question. Claude sends the answer back with
`chopscene.py answer`. An answer that cannot be used is refused with the reasons, so Claude can correct it.
"""
from __future__ import annotations

import itertools
import os
import threading
import time
from typing import Callable

from . import cancel

SEEN_SECONDS = 35.0           # one wait request lasts up to 20 s, so this long without one means nobody is waiting
WORKING_SECONDS = 15 * 60.0   # a question that was picked up is being worked on, at most this long
BETWEEN_SECONDS = 90.0        # Claude just answered and will be waiting again in a moment

_cond = threading.Condition()
_tasks: list[dict] = []       # questions that need an answer, oldest first
_notes: list[dict] = []       # news for the chat: no answer needed
_ids = itertools.count(1)
_seen = 0.0
_answered = 0.0


def is_mock() -> bool:
    """Developer testing without Claude: ready-made answers."""
    return os.environ.get("CHOPSCENE_MOCK_CLAUDE") == "1"


def connected() -> bool:
    now = time.time()
    if is_mock() or now - _seen < SEEN_SECONDS or now - _answered < BETWEEN_SECONDS:
        return True
    return any(t["taken"] and now - t["taken"] < WORKING_SECONDS for t in list(_tasks))


def state() -> dict:
    with _cond:
        return {"connected": connected(), "working": any(t["taken"] for t in _tasks), "waiting": len(_tasks)}


def ask(kind: str, jid: str, text: str, read: Callable[[dict], object], *, mock: Callable[[], dict] | None = None,
        give_up: float | None = None, wanted: Callable[[], bool] | None = None):
    """Leave a question and wait for the answer. `read` turns the answer into the result, or raises ValueError with what is
    wrong. With `give_up`, returns None when Claude has been away for that many seconds; with `wanted`, as soon as that says no."""
    cancel.check()
    if is_mock():
        return read(mock() if mock else {})
    task = {"id": f"t{next(_ids)}", "kind": kind, "project": jid, "text": text, "read": read, "taken": None,
            "done": threading.Event(), "result": None}
    with _cond:
        _tasks.append(task)
        _cond.notify_all()
    away = None
    try:
        while not task["done"].wait(0.3):
            cancel.check()
            if wanted and not wanted():
                return None
            if give_up is not None:
                away = None if connected() else (away or time.time())
                if away and time.time() - away > give_up:
                    return None
        return task["result"]
    finally:
        with _cond:
            if task in _tasks:
                _tasks.remove(task)


def tell(kind: str, jid: str | None, text: str) -> None:
    """News for the chat. Only the newest of its kind for a project is kept."""
    with _cond:
        _notes[:] = [n for n in _notes if (n["kind"], n["project"]) != (kind, jid)]
        _notes.append({"id": None, "kind": kind, "project": jid, "text": text})
        _cond.notify_all()


def forget(jid: str) -> None:
    """The project is gone: nothing about it is news any more."""
    with _cond:
        _notes[:] = [n for n in _notes if n["project"] != jid]


def next_item(wait: float, fresh: bool = False) -> dict | None:
    """The next question or piece of news. `fresh`: Claude just started waiting, so a question it was given before and never
    answered (the session was closed, for example) is handed out again."""
    global _seen
    end = time.time() + wait
    with _cond:
        _seen = time.time()
        if fresh:
            for t in _tasks:
                t["taken"] = None
        while True:
            item = next((t for t in _tasks if not t["taken"]), None)
            if item:
                item["taken"] = time.time()
            elif _notes:
                item = _notes.pop(0)
            left = end - time.time()
            if item or left <= 0:
                _seen = time.time()
                return {k: item[k] for k in ("id", "kind", "project", "text")} if item else None
            _cond.wait(min(left, 5.0))
            _seen = time.time()


def answer(tid: str, data: dict) -> str:
    """Hand in an answer. Raises KeyError when nobody is waiting for it any more, ValueError when it cannot be used."""
    global _answered
    with _cond:
        task = next((t for t in _tasks if t["id"] == tid), None)
    if task is None or task["done"].is_set():
        raise KeyError(tid)
    task["result"] = task["read"](data)
    _answered = time.time()
    task["done"].set()
    return task["kind"]
